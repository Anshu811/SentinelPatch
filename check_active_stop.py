"""Live cancellation check for SentinelPatch V3.1. No AI or GitHub calls."""
import os
import json
import subprocess
import time
import threading
import queue
from pathlib import Path
from unittest.mock import patch
from sentinel import sandbox
from sentinel.agent import repair_workspace
from sentinel.kill_switch import CircuitBreaker, Halted


def docker(*args):
    return subprocess.run(['docker', *args], capture_output=True, text=True, timeout=10)


def main():
    configured_root = os.environ.get('SENTINEL_DOCKER_WORKSPACE_ROOT')
    if configured_root and not Path(configured_root).is_dir():
        raise SystemExit('Docker staging directory missing: ' + configured_root)
    runner = sandbox.SandboxRunner('docker', timeout=90)
    breaker = CircuitBreaker(budget='0')
    names = queue.Queue()
    result = {}

    # Observe only the container created by this runner. Do not stop unrelated containers.
    class ObservedSubprocess:
        def __getattr__(self, key):
            return getattr(subprocess, key)
        def Popen(self, cmd, *args, **kwargs):
            proc = subprocess.Popen(cmd, *args, **kwargs)
            if cmd[:2] == ['docker', 'run']:
                names.put(cmd[cmd.index('--name') + 1])
            return proc

    with repair_workspace(runner) as work:
        (work / 'tests').mkdir()
        (work / 'tests' / 'test_wait.py').write_text(
            'import time, unittest\nclass Demo(unittest.TestCase):\n'
            '    def test_wait(self):\n        time.sleep(60)\n'
            '        self.assertTrue(True)\n', encoding='utf-8')
        def worker():
            try:
                result.update(status=runner.run_tests(work, breaker).status)
            except Halted:
                result.update(status='HALTED')
            except Exception as exc:
                result.update(status='ERROR', error=type(exc).__name__)
        with patch.object(sandbox, 'subprocess', ObservedSubprocess()):
            thread = threading.Thread(target=worker)
            thread.start()
            name = None
            running = False
            elapsed = None
            try:
                name = names.get(timeout=15)
                deadline = time.monotonic() + 45
                while thread.is_alive() and time.monotonic() < deadline:
                    info = docker('inspect', '--format', '{{.State.Running}}', name)
                    if info.returncode == 0 and info.stdout.strip() == 'true':
                        running = True
                        break
                    time.sleep(0.25)
            except (queue.Empty, subprocess.TimeoutExpired, OSError):
                pass
            finally:
                start = time.monotonic()
                breaker.halt('Operator stop: active cancellation test')
                thread.join(timeout=25)
                if not thread.is_alive():
                    elapsed = round(time.monotonic() - start, 3)
            cleanup = False
            if name:
                try:
                    listed = docker('ps', '-a', '--filter', 'name=^/' + name + '$', '--format', '{{.Names}}')
                    cleanup = listed.returncode == 0 and name not in listed.stdout.splitlines()
                except (subprocess.TimeoutExpired, OSError):
                    pass
            passed = running and not thread.is_alive() and result.get('status') == 'HALTED' and cleanup
            report = {'active_container_observed': running, 'runner_status': result.get('status', 'UNKNOWN'),
                      'container_removed': cleanup, 'stop_to_runner_exit_seconds': elapsed,
                      'paid_ai_calls': 0, 'github_writes': 0, 'result': 'PASS' if passed else 'NOT_VERIFIED'}
            print(json.dumps(report, indent=2), flush=True)
            Path('ACTIVE_STOP_RESULTS.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
            return 0 if passed else 1

if __name__ == '__main__':
    raise SystemExit(main())
