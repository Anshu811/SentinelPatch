"""SentinelPatch: verified fixture -> explicitly approved draft PR.
Only the authored calculator fixture is supported here. No live AI or webhook.
Run from the SentinelPatch project directory, not the target repository.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import uuid

from sentinel.agent import SentinelAgent
from sentinel.ai_backend import FixtureProvider
from sentinel.fixtures import case_data
from sentinel.patch_policy import snapshot, validate, sha_bytes
from sentinel.sandbox import SandboxRunner


def cmd(args, cwd):
    result = subprocess.run(args, cwd=cwd, check=True, text=True,
                            stdout=subprocess.PIPE, timeout=90)
    return result.stdout.strip()


def verify_fixture(repo, run_dir, runner, breaker=None):
    expected, proposal = case_data('calculator')
    original = snapshot(repo)
    if {k: v.replace(b'\r\n', b'\n') for k, v in original.items()} != expected:
        raise ValueError('Only the exact authored calculator fixture is supported.')
    patched, diff, changed, _ = validate(proposal, original, {'src/logic.py'})
    report = SentinelAgent(repo, FixtureProvider(proposal), runner, run_dir,
                           {'src/logic.py'}, breaker).run_remediation()
    if not (report['status'] == 'VERIFIED_CANDIDATE' and report['audit_valid']
            and report['test_integrity'] and report['original_unchanged']
            and report['patch_hash'] == sha_bytes(diff.encode())
            and report['changed_files'] == changed):
        raise RuntimeError('Candidate not verified; no publication. See ' + str(run_dir))
    return report, patched, diff, original


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', required=True, type=Path)
    parser.add_argument('--remote', required=True, help='Explicitly authorized owner/sentinelpatch-test')
    parser.add_argument('--publish', action='store_true', help='Offer to publish after review')
    args = parser.parse_args()
    repo = args.repo.resolve(strict=True)
    if args.remote.count('/') != 1 or args.remote.split('/')[1] != 'sentinelpatch-test':
        raise ValueError('Only the dedicated sentinelpatch-test repository is supported.')
    def git(*a): return cmd(['git', *a], repo)
    expected_url = 'https://github.com/' + args.remote + '.git'
    for remote_url in (git('remote','get-url','origin'),git('remote','get-url','--push','origin')):
        if remote_url.lower() != expected_url.lower():
            raise ValueError('Origin does not match the authorized test repository.')
    def check_clean():
        if git('branch','--show-current') != 'main' or git('status','--porcelain','--untracked-files=all'):
            raise ValueError('Start on a clean main branch.')
    check_clean()
    if set(git('ls-files').splitlines()) not in ({'src/logic.py','tests/test_logic.py'}, {'src/logic.py','tests/test_logic.py','.github/workflows/ci.yml'}):
        raise ValueError('Unexpected tracked files; refusing to publish.')
    base = git('rev-parse','HEAD')
    def check_remote():
        if git('ls-remote','--heads','origin','refs/heads/main').split() != [base,'refs/heads/main']:
            raise ValueError('Remote main changed or is unavailable.')
    check_remote()
    run_dir = Path(__file__).resolve().parent / 'runs' / ('github-' + uuid.uuid4().hex)
    report, patched, diff, original = verify_fixture(repo,run_dir,SandboxRunner('docker'))
    print('Status:',report['status'], '\nMode:',report['mode'], '\nBaseline:',report['baseline']['status'], '\nVerification:',report['verification']['status'], '\nPatch:\n'+diff)
    print('Evidence:',run_dir/'passport.json')
    if not args.publish:
        print('Preview only; no GitHub changes made.'); return
    if input('Create a new branch and DRAFT PR in '+args.remote+'? Type PUBLISH: ') != 'PUBLISH':
        print('Cancelled. No repository changes made.'); return
    check_clean(); check_remote()
    if git('rev-parse','HEAD') != base or snapshot(repo) != original:
        raise ValueError('Source changed since verification; refusing to publish.')
    branch = 'sentinelpatch/fixture-' + uuid.uuid4().hex[:12]
    print('Candidate branch:',branch,flush=True)
    git('switch','-c',branch)
    (repo/'src/logic.py').write_bytes(patched['src/logic.py'])
    git('add','--','src/logic.py')
    if git('diff','--cached','--name-only') != 'src/logic.py':
        raise ValueError('Unexpected staged changes; no push.')
    git('commit','-m','SentinelPatch: verified calculator fixture repair')
    if git('diff','--name-only',base,'HEAD') != 'src/logic.py' or snapshot(repo) != patched:
        raise ValueError('Committed candidate differs from verified workspace; no push.')
    check_remote()
    git('push','origin','HEAD:refs/heads/'+branch)
    body = ('Authored fixture repair (NOT live AI).\n\nDocker baseline: FAIL. Docker candidate: PASS. '
            'Protected tests unchanged. Audit chain verified.\n\nBase commit: '+base+'\nJob: '+report['job_id']+
            '\nPatch SHA-256: '+report['patch_hash']+'\nHuman review required; do not auto-merge.')
    url = cmd(['gh','pr','create','--repo',args.remote,'--base','main','--head',branch,
               '--draft','--title','SentinelPatch: verified calculator fixture repair','--body',body],repo)
    print('DRAFT PR:',url)
    (run_dir/'publication.json').write_text(json.dumps({'url':url,'branch':branch,'base':base,'approval':'PUBLISH','mode':'AUTHORED_FIXTURE'},indent=2),encoding='utf-8')
    print('Local checkout remains on candidate branch; main was not modified.')


if __name__ == '__main__':
    try: main()
    except (OSError,ValueError,RuntimeError,subprocess.SubprocessError) as exc:
        print('Stopped:',exc,file=sys.stderr)
        print('If publication had already started, inspect the candidate branch on GitHub before retrying.',file=sys.stderr)
        sys.exit(1)
