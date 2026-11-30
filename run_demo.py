"""SentinelPatch CLI: offline by default; live mode requires explicit opt-in."""
import argparse, json, os, uuid
from pathlib import Path
from sentinel.config import ROOT, RUNS, load_env_file, number, redact
from sentinel.jobs import run_fixture
from sentinel.fixtures import CASES, independent_challenge_for
from sentinel.agent import SentinelAgent
from sentinel.sandbox import SandboxRunner
from sentinel.ai_backend import LiveProvider, LocalProvider
from sentinel.kill_switch import CircuitBreaker
from sentinel.patch_policy import MAX_FILES
from sentinel.state_store import StateStore


def _discover_approved_src(workspace):
    src_dir = Path(workspace) / 'src'
    if not src_dir.is_dir():
        return []
    return sorted(
        p.relative_to(workspace).as_posix()
        for p in src_dir.rglob('*.py')
        if p.is_file() and not p.is_symlink()
    )[:MAX_FILES]


def _export_sanitized_trace(result, dest_dir):
    dest = Path(dest_dir)
    dest.mkdir(parents=True, exist_ok=True)
    trace_name = f"{result['mode'].lower()}_{result['job_id'][:12]}_passport.json"
    out = dest / trace_name
    out.write_text(redact(json.dumps(result, indent=2, ensure_ascii=False)) + '\n', encoding='utf-8')
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--case', choices=CASES, default='calculator')
    p.add_argument('--quarantine-demo', action='store_true')
    p.add_argument('--live-workspace', type=Path)
    p.add_argument('--approve-file', action='append', default=[])
    p.add_argument('--approve-all-src', action='store_true', help='Auto-approve up to 4 existing Python files under src/ in --live-workspace')
    p.add_argument('--challenge-file', type=Path, help='Optional hidden challenge unittest file (copied as tests/test_independent_challenge.py in Docker)')
    p.add_argument('--challenge-case', choices=CASES, help='Use hidden independent challenge tests from a named demo case')
    p.add_argument('--export-trace', action='store_true', help='Save sanitized Passport trace into traces/')
    p.add_argument('--allow-paid-and-source-upload', action='store_true')
    p.add_argument('--local-model', help='Exact already-installed local Ollama model name')
    p.add_argument('--allow-local-model', action='store_true', help='Confirm trusted local-only model service with cloud disabled')
    p.add_argument('--runner', choices=('docker', 'local_staged'), default='docker', help='Execution runner for live workspace mode')
    a = p.parse_args()
    if a.local_model and (not a.live_workspace or not a.allow_local_model or a.allow_paid_and_source_upload):
        p.error('Local model needs --live-workspace and --allow-local-model; do not combine with paid mode')
    if a.live_workspace:
        load_env_file()
        if not a.local_model and not a.allow_paid_and_source_upload:
            p.error('Live mode requires explicit consent to provider billing and source upload')
        approved = list(a.approve_file)
        if a.approve_all_src and not approved:
            approved = _discover_approved_src(a.live_workspace)
        if not approved:
            p.error('Specify existing authorized source files using --approve-file or --approve-all-src')
        challenge = {}
        if a.challenge_file:
            challenge = {'tests/test_independent_challenge.py': a.challenge_file.read_bytes()}
        elif a.challenge_case:
            challenge = independent_challenge_for(a.challenge_case)
        provider = LocalProvider(a.local_model) if a.local_model else LiveProvider()
        breaker = CircuitBreaker(
            0 if a.local_model else number('SENTINEL_BUDGET', .5),
            number('SENTINEL_ATTEMPTS', 3, integer=True, low=1, high=10),
            RUNS / 'KILL_SWITCH',
            StateStore(RUNS),
            number('SENTINEL_APP_BUDGET', 0),
        )
        job = uuid.uuid4().hex
        runner = SandboxRunner(
            a.runner,
            number('SENTINEL_TIMEOUT', 30, integer=True, low=1, high=300),
            os.getenv('SENTINEL_DOCKER_IMAGE', 'sentinelpatch-runner:local'),
        )
        agent = SentinelAgent(a.live_workspace, provider, runner, RUNS / job, approved, breaker, job, challenge_tests=challenge)
        result = agent.run_remediation()
    else:
        result = run_fixture(a.case, hostile=a.quarantine_demo, breaker=CircuitBreaker(kill_file=RUNS / 'KILL_SWITCH'))
    if a.export_trace:
        saved = _export_sanitized_trace(result, ROOT / 'traces')
        print('Sanitized Trace:', saved)
    print(json.dumps({k: v for k, v in result.items() if k not in ('events', 'diff')}, indent=2))
    print('Evidence:', RUNS / result['job_id'])
    return 0 if result['status'] in ('VERIFIED_CANDIDATE', 'NO_REPAIR_NEEDED', 'BLOCKED') else 1


if __name__ == '__main__':
    raise SystemExit(main())
