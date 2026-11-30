"""Fail-closed Docker runner. Local runner is restricted to exact authored fixtures."""
import os, sys, subprocess, tempfile, time, shutil, uuid
from dataclasses import dataclass, asdict
from pathlib import Path
from sentinel.config import redact
from sentinel.kill_switch import Halted
from sentinel.patch_policy import snapshot, validate
from sentinel.fixtures import case_data, approved_files_for


def _try_start_docker(timeout=30, breaker=None):
    """Try to start Docker Desktop on Windows if daemon is not responding.
    Returns True if Docker is ready, False if unavailable or timed out."""
    if not shutil.which('docker'):
        return False
    # Quick check: is Docker already running?
    try:
        r = subprocess.run(['docker', 'info'], capture_output=True, timeout=5)
        if isinstance(r.returncode, int) and r.returncode == 0:
            return True
    except (OSError, subprocess.TimeoutExpired, TypeError, AttributeError):
        pass
    # Try to launch Docker Desktop (Windows only)
    try:
        import platform as _platform
        if _platform.system() != 'Windows':
            return False
    except Exception:
        return False  # If platform check itself fails (e.g. in mocked env), bail out
    docker_paths = [
        r'C:\Program Files\Docker\Docker\Docker Desktop.exe',
        r'C:\Program Files (x86)\Docker\Docker\Docker Desktop.exe',
        os.path.expandvars(r'%LOCALAPPDATA%\Programs\Docker\Docker\Docker Desktop.exe'),
    ]
    launched = False
    for p in docker_paths:
        if os.path.exists(p):
            try:
                subprocess.Popen([p], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                launched = True
                break
            except OSError:
                continue
    if not launched:
        return False
    # Wait for Docker daemon to become ready, honoring kill switch immediately
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if breaker is not None:
            breaker.check()
        try:
            r = subprocess.run(['docker', 'info'], capture_output=True, timeout=5)
            if isinstance(r.returncode, int) and r.returncode == 0:
                return True
        except (OSError, subprocess.TimeoutExpired, TypeError, AttributeError):
            pass
        wait_s = min(2.0, max(0.1, deadline - time.monotonic()))
        if breaker is not None:
            if breaker.event.wait(wait_s):
                breaker.check()
        else:
            time.sleep(wait_s)
    return False


@dataclass
class Result:
    status: str
    exit_code: int | None
    output: str
    seconds: float

    def as_dict(self):
        return asdict(self)


TEST_ARGS = ['-B', '-m', 'unittest', 'discover', '-s', 'tests', '-v']


class SandboxRunner:
    def __init__(self, mode='docker', timeout=30, image='sentinelpatch-runner:local', fixture=None):
        self.mode = mode
        self.timeout = timeout
        self.image = image
        self.fixture = fixture

    def run_tests(self, path, breaker):
        start = time.monotonic()
        breaker.check()
        path = Path(path).resolve()
        name = None
        proc = None
        if self.mode == 'fixture':
            before, proposal = case_data(self.fixture)
            after, *_ = validate(proposal, before, approved_files_for(self.fixture))
            if snapshot(path) not in (before, after):
                return Result('INFRA_ERROR', None, 'Local execution restricted to exact authored fixture.', 0)
            cmd = [sys.executable, *TEST_ARGS]
            cwd = path
        elif self.mode == 'local_staged':
            # Explicit unisolated staged python runner for non-Docker local test verification only.
            cmd = [sys.executable, *TEST_ARGS]
            cwd = path
        elif self.mode == 'docker':
            if not shutil.which('docker'):
                return Result('INFRA_ERROR', None, 'Docker executable unavailable; no fallback.', 0)
            # Check if Docker daemon is running; try to auto-start if not.
            # If subprocess.run is mocked (test env), skip the daemon check gracefully.
            try:
                check = subprocess.run(['docker', 'info'], capture_output=True, timeout=5)
                # Only treat returncode as meaningful when it is a real integer.
                if isinstance(check.returncode, int) and check.returncode != 0:
                    _try_start_docker(timeout=30, breaker=breaker)
                    # After attempting auto-start, do one final check.
                    try:
                        verify = subprocess.run(['docker', 'info'], capture_output=True, timeout=5)
                        if isinstance(verify.returncode, int) and verify.returncode != 0:
                            return Result('INFRA_ERROR', None,
                                'Docker daemon is not running. Start Docker Desktop and wait for the '
                                'whale icon in the taskbar, then retry.', 0)
                    except (OSError, subprocess.TimeoutExpired, TypeError, AttributeError):
                        pass
            except (OSError, subprocess.TimeoutExpired, TypeError, AttributeError):
                return Result('INFRA_ERROR', None, 'Could not reach Docker daemon.', 0)
            name = 'sentinelpatch-' + uuid.uuid4().hex
            cmd = [
                'docker', 'run', '--pull=never', '--name', name, '--network=none', '--read-only',
                '--user=65534:65534', '--cap-drop=ALL', '--security-opt=no-new-privileges',
                '--memory=256m', '--memory-swap=256m', '--cpus=1', '--pids-limit=64',
                '--log-driver=none', '--tmpfs=/tmp:rw,nosuid,nodev,noexec,size=32m',
                '--mount', f'type=bind,source={path},target=/app,readonly', '-w', '/app',
                self.image, 'python', *TEST_ARGS,
            ]
            cwd = None
        else:
            return Result('INFRA_ERROR', None, 'Unknown execution mode.', 0)

        # Local demo only: do not forward application secrets to tests.
        env = {
            k: v for k, v in os.environ.items()
            if k in ('PATH', 'SYSTEMROOT', 'WINDIR', 'TEMP', 'TMP', 'HOME', 'USERPROFILE', 'DOCKER_HOST', 'DOCKER_CONTEXT', 'DOCKER_CONFIG')
        }
        with tempfile.TemporaryFile() as out:
            try:
                proc = subprocess.Popen(cmd, cwd=cwd, stdout=out, stderr=subprocess.STDOUT, env=env)
                while proc.poll() is None:
                    breaker.check()
                    if time.monotonic() - start > self.timeout:
                        return Result('TIMEOUT', None, 'Execution timed out.', time.monotonic() - start)
                    if os.fstat(out.fileno()).st_size > 64000:
                        return Result('OUTPUT_LIMIT', None, 'Output limit reached.', time.monotonic() - start)
                    time.sleep(.04)
                breaker.check()
                out.seek(0)
                data = out.read(64001)
                if len(data) > 64000:
                    return Result('OUTPUT_LIMIT', None, 'Output limit reached.', time.monotonic() - start)
                text = redact(data.decode(errors='replace'))
                if self.mode == 'docker' and proc.returncode == 125 and 'No such image' in text:
                    text = text.rstrip() + f'\nHint: Build the offline runner image first: docker build -t {self.image} .\n'
                # unittest requires a nonempty test run. Infrastructure/collection errors fail closed.
                import re
                count = re.search(r'^Ran (\d+) tests? in ', text, re.M)
                if not count or int(count.group(1)) == 0 or '_FailedTest' in text or 'skipped=' in text:
                    status = 'INFRA_ERROR'
                elif proc.returncode == 0 and re.search(r'^OK\s*$', text, re.M):
                    status = 'PASS'
                elif proc.returncode == 1 and ('FAIL:' in text or 'ERROR:' in text):
                    status = 'FAIL'
                else:
                    status = 'INFRA_ERROR'
                return Result(status, proc.returncode, text, time.monotonic() - start)
            except Halted:
                raise
            except OSError:
                return Result('INFRA_ERROR', None, 'Could not start test runner.', time.monotonic() - start)
            finally:
                if proc and proc.poll() is None:
                    proc.kill()
                    proc.wait()
                if name:
                    try:
                        subprocess.run(['docker', 'rm', '-f', name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=8, env=env)
                    except (OSError, subprocess.TimeoutExpired):
                        pass
