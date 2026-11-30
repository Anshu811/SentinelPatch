"""Read-only GitHub CI trigger for the exact authored SentinelPatch calculator demo.
No external writes, no webhook, no execution of remote workflow code. Optional local-model preview.
"""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

from github_draft_demo import cmd, verify_fixture
from sentinel.config import load_env_file, number
from sentinel.github_integration import list_workflow_runs, get_workflow_run_jobs
from sentinel.sandbox import SandboxRunner
from sentinel.agent import SentinelAgent
from sentinel.ai_backend import LiveProvider, LocalProvider, live_ai_status
from sentinel.fixtures import case_data, independent_challenge_for
from sentinel.patch_policy import snapshot
from sentinel.kill_switch import CircuitBreaker, Halted
from sentinel.state_store import StateStore

FIELDS = 'databaseId,attempt,headSha,headBranch,status,conclusion,event,workflowName'
TRACKED = {'src/logic.py', 'tests/test_logic.py', '.github/workflows/ci.yml'}


def read_json(args, repo):
    return json.loads(cmd(args, repo))


def _fetch_runs(remote, base, repo):
    try:
        return read_json([
            'gh', 'run', 'list', '--repo', remote, '--workflow', 'ci.yml',
            '--branch', 'main', '--commit', base, '--limit', '5', '--json', FIELDS,
        ], repo)
    except FileNotFoundError:
        if not os.getenv('GITHUB_TOKEN'):
            raise
        return list_workflow_runs(remote, 'main', base, limit=5)


def _fetch_run_info(remote, rid, repo):
    try:
        return read_json(['gh', 'run', 'view', str(rid), '--repo', remote, '--json', FIELDS + ',jobs'], repo)
    except FileNotFoundError:
        if not os.getenv('GITHUB_TOKEN'):
            raise
        return get_workflow_run_jobs(remote, rid)


def eligible(run, base):
    return (
        run['headSha'] == base and run['headBranch'] == 'main'
        and run['workflowName'] == 'SentinelPatch CI'
        and run['event'] in ('push', 'workflow_dispatch')
        and run['status'] == 'completed' and run['conclusion'] == 'failure'
    )


def test_step_failed(jobs):
    return any(
        job.get('name') == 'test' and job.get('conclusion') == 'failure'
        and any(step.get('name') == 'Run unit tests' and step.get('conclusion') == 'failure' for step in job.get('steps', []))
        for job in jobs
    )


def _run_model_preview(repo, dest, provider, breaker):
    expected, _ = case_data('calculator')
    if {k: v.replace(b'\r\n', b'\n') for k, v in snapshot(repo).items()} != expected:
        raise ValueError('Only the exact authorized synthetic calculator fixture is supported.')
    breaker.check()
    return SentinelAgent(
        repo,
        provider,
        SandboxRunner('docker'),
        dest,
        {'src/logic.py'},
        breaker,
        challenge_tests=independent_challenge_for('calculator'),
    ).run_remediation('Authorized synthetic CI failure')


def local_model_preview(repo, dest, model, breaker):
    return _run_model_preview(repo, dest, LocalProvider(model), breaker)


def live_model_preview(repo, dest, breaker):
    if not live_ai_status()['ready']:
        raise ValueError('Enable SENTINEL_ENABLE_LIVE_AI=1 and configure provider/model/pricing before --live-model.')
    return _run_model_preview(repo, dest, LiveProvider(), breaker)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo', required=True, type=Path)
    p.add_argument('--remote', required=True)
    p.add_argument('--watch', action='store_true', help='Poll for up to five minutes; stop on first eligible run')
    p.add_argument('--local-model', help='Explicit opt-in to an already installed local model; Docker only')
    p.add_argument('--live-model', action='store_true', help='Explicit opt-in to configured LiveProvider (Gemini/OpenAI); Docker + challenger')
    a = p.parse_args()
    if a.local_model and a.live_model:
        p.error('Specify either --local-model or --live-model, not both.')
    breaker = None
    root = Path(__file__).resolve().parent / 'runs'
    if a.live_model:
        load_env_file()
        app_budget = number('SENTINEL_APP_BUDGET', 0)
        job_budget = number('SENTINEL_BUDGET', 0.5)
        if app_budget <= 0 or job_budget <= 0:
            raise ValueError('Set positive SENTINEL_APP_BUDGET and SENTINEL_BUDGET before live AI CI runs.')
        breaker = CircuitBreaker(
            budget=job_budget,
            attempts=number('SENTINEL_ATTEMPTS', 3, integer=True, low=1, high=10),
            kill_file=root / 'KILL_SWITCH',
            shared_store=StateStore(root),
            shared_limit=app_budget,
        )
    return check_ci(a.repo, a.remote, watch=a.watch, root=root, breaker=breaker, local_model=a.local_model, live_model=a.live_model)


def check_ci(repo, remote, *, watch=False, root=None, breaker=None, notify=print, receipt=None, local_model=None, live_model=False):
    if local_model and live_model:
        raise ValueError('Cannot combine local_model and live_model.')
    breaker = breaker or CircuitBreaker(budget=0)
    breaker.check()
    if not re.fullmatch(r'[A-Za-z0-9-]+/sentinelpatch-test', remote):
        raise ValueError('Only an explicitly authorized sentinelpatch-test repository is supported.')
    repo = Path(repo).resolve(strict=True)

    def git(*args):
        return cmd(['git', *args], repo)

    def checked_base():
        if git('remote', 'get-url', 'origin').lower() != ('https://github.com/' + remote + '.git').lower():
            raise ValueError('Unexpected origin.')
        if git('branch', '--show-current') != 'main' or git('status', '--porcelain', '--untracked-files=all'):
            raise ValueError('Expected a clean local main branch.')
        if set(git('ls-files').splitlines()) != TRACKED:
            raise ValueError('Unexpected tracked files.')
        base = git('rev-parse', 'HEAD')
        if git('ls-remote', '--heads', 'origin', 'refs/heads/main').split() != [base, 'refs/heads/main']:
            raise ValueError('Local main must match remote main.')
        return base

    base = checked_base()
    if receipt is not None and (receipt['repository'] != remote or receipt['commit'] != base):
        raise ValueError('Authenticated receipt does not match authorized main.')
    root = Path(root) if root is not None else Path(__file__).resolve().parent / 'runs'
    root.mkdir(exist_ok=True)
    deadline = time.monotonic() + (300 if watch else 0)
    while True:
        breaker.check()
        runs = _fetch_runs(remote, base, repo)
        for run in runs:
            if not eligible(run, base):
                continue
            rid = int(run['databaseId'])
            attempt = int(run['attempt'])
            if rid < 1 or attempt < 1:
                raise ValueError('Invalid run identity.')
            if receipt is not None and (rid != receipt['run_id'] or attempt != receipt['attempt']):
                continue
            dest = root / f'ci-{rid}-{attempt}'
            if dest.exists():
                notify(f'Already recorded: {dest.name}. No duplicate repair started.')
                return {'outcome': 'ALREADY_RECORDED', 'run_key': dest.name}
            info = _fetch_run_info(remote, rid, repo)
            if not eligible(info, base) or int(info['attempt']) != attempt or int(info['databaseId']) != rid:
                continue
            if not test_step_failed(info['jobs']):
                notify('Skipping failure not caused by the unit-test step.')
                continue
            if checked_base() != base:
                raise ValueError('Main changed during verification.')
            breaker.check()
            dest.mkdir(exist_ok=False)
            event = {
                'run_id': rid, 'attempt': attempt, 'repository': remote, 'commit': base,
                'trigger': 'AUTHENTICATED_RECEIPT' if receipt is not None else 'GITHUB_CI_POLL',
                'mode': 'LIVE_AI' if live_model else ('LOCAL_MODEL' if local_model else 'AUTHORED_FIXTURE'),
                'publication': 'PREVIEW_ONLY',
            }
            (dest / 'ci_event.json').write_text(json.dumps(event, indent=2), encoding='utf-8')
            notify(f'CI_FAILURE_DETECTED: {rid}')
            notify('Starting Docker repair preview automatically...')
            if live_model:
                report = live_model_preview(repo, dest, breaker)
                diff = report.get('diff', '')
            elif local_model:
                report = local_model_preview(repo, dest, local_model, breaker)
                diff = report.get('diff', '')
            else:
                report, _, diff, _ = verify_fixture(repo, dest, SandboxRunner('docker'), breaker)
            print('Status:', report['status'])
            print('Mode:', report['mode'])
            print('Baseline:', (report.get('baseline') or {}).get('status', 'NOT_EXECUTED'))
            print('Verification:', (report.get('verification') or {}).get('status', 'NOT_EXECUTED'))
            print('Patch:\n' + diff)
            print('Evidence:', dest / 'passport.json')
            print('Preview only; no new GitHub branch or PR created.')
            return {'outcome': report['status'], 'run_key': dest.name}
        if not watch or time.monotonic() >= deadline:
            notify('No eligible failed CI run found for current main.')
            return {'outcome': 'NO_FAILURE', 'run_key': None}
        print('No eligible failure yet; checking again in 15 seconds...', flush=True)
        breaker.event.wait(min(15, max(0, deadline - time.monotonic())))


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, RuntimeError, KeyError, Halted, subprocess.SubprocessError) as exc:
        print('Stopped:', exc, file=sys.stderr)
        sys.exit(1)
    except KeyboardInterrupt:
        print('Stopped by operator.')
        sys.exit(130)
