"""Explicitly approved draft PR for the exact synthetic CI fixture only."""
import json, re, tempfile, uuid, os
from pathlib import Path
from github_draft_demo import cmd, verify_fixture
from sentinel.github_integration import create_draft_pull_request
from sentinel.sandbox import SandboxRunner
from sentinel.patch_policy import snapshot
from verify_passport import checks

REMOTE = re.compile(r'[A-Za-z0-9-]+/sentinelpatch-test\Z')
KEY = re.compile(r'ci-([0-9]+)-([0-9]+)\Z')
TRACKED = {'src/logic.py', 'tests/test_logic.py', '.github/workflows/ci.yml'}


def eligible(report, remote):
    try:
        key = KEY.fullmatch(report['run_key'])
        event = report['ci_event_record']
        return bool(
            key and REMOTE.fullmatch(remote) and event['repository'] == remote
            and int(key[1]) == event['run_id'] and int(key[2]) == event['attempt']
            and re.fullmatch(r'[0-9a-f]{40}', event['commit']) and event['mode'] == 'AUTHORED_FIXTURE'
            and report['status'] == 'VERIFIED_CANDIDATE' and report['mode'] == 'AUTHORED_FIXTURE'
            and report['sandbox'] == 'docker' and report['audit_valid'] is True and all(checks(report).values())
            and report['changed_files'] == ['src/logic.py'] and not report.get('publication_record')
        )
    except (KeyError, TypeError, ValueError, AttributeError):
        return False


def publish(repo, remote, root, report, breaker):
    """No writes before fresh verification and explicit approval in Manager."""
    if not eligible(report, remote):
        raise ValueError('Publication requires a verified, unpublished CI fixture.')
    repo = Path(repo).resolve(strict=True)
    root = Path(root)
    dest = root / report['run_key']
    base = report['ci_event_record']['commit']
    if dest.is_symlink() or (dest / 'publication.json').exists():
        raise ValueError('Publication already attempted; inspect GitHub before retrying.')
    url = 'https://github.com/' + remote + '.git'

    def git(*a):
        breaker.check()
        return cmd(['git', *a], repo)

    def check_base():
        if any(git('remote', 'get-url', *a).lower() != url.lower() for a in [('origin',), ('--push', 'origin')]):
            raise ValueError('Unexpected origin.')
        if git('branch', '--show-current') != 'main' or git('status', '--porcelain', '--untracked-files=all') or git('rev-parse', 'HEAD') != base:
            raise ValueError('Expected clean main at reviewed commit.')
        if set(git('ls-files').splitlines()) != TRACKED:
            raise ValueError('Unexpected tracked files.')
        if git('ls-remote', '--heads', 'origin', 'refs/heads/main').split() != [base, 'refs/heads/main']:
            raise ValueError('Remote main changed.')

    check_base()
    fresh_key = 'github-' + uuid.uuid4().hex
    fresh, patched, _, original = verify_fixture(repo, root / fresh_key, SandboxRunner('docker'), breaker)
    if fresh['patch_hash'] != report['patch_hash']:
        raise ValueError('Candidate differs from reviewed patch.')
    check_base()
    if snapshot(repo) != original:
        raise ValueError('Workspace changed.')
    branch = 'sentinelpatch/approved-' + uuid.uuid4().hex[:12]
    record = {'approval': 'PUBLISH DRAFT', 'mode': 'AUTHORED_FIXTURE', 'base': base, 'branch': branch, 'verification_run': fresh_key, 'patch_hash': fresh['patch_hash'], 'status': 'STARTED'}

    def save(status, **kw):
        record.update(status=status, **kw)
        tmp = dest / 'publication.tmp'
        tmp.write_text(json.dumps(record, indent=2), encoding='utf-8')
        os.replace(tmp, dest / 'publication.json')

    with tempfile.TemporaryDirectory(prefix='sentinel-publish-') as temp:
        clone = Path(temp) / 'candidate'
        breaker.check()
        cmd(['git', 'clone', '--local', '--no-hardlinks', '--no-checkout', str(repo), str(clone)], repo)

        def cg(*a):
            breaker.check()
            return cmd(['git', *a], clone)

        cg('config', 'core.autocrlf', 'false')
        cg('remote', 'set-url', 'origin', url)
        cg('config', 'core.hooksPath', str(Path(temp) / 'no-hooks'))
        cg('switch', '-c', branch, base)
        if {k: v.replace(b'\r\n', b'\n') for k, v in snapshot(clone).items()} != {k: v.replace(b'\r\n', b'\n') for k, v in original.items()}:
            raise ValueError('Isolated checkout differs from verified source.')
        (clone / 'src/logic.py').write_bytes(patched['src/logic.py'])
        cg('add', '--', 'src/logic.py')
        if cg('diff', '--cached', '--name-only') != 'src/logic.py':
            raise ValueError('Unexpected staged changes.')
        cg('-c', 'user.name=SentinelPatch Demo', '-c', 'user.email=sentinelpatch-demo@users.noreply.github.com', 'commit', '-m', 'SentinelPatch: reviewed calculator fixture repair')
        if cg('diff', '--name-only', base, 'HEAD') != 'src/logic.py' or cg('rev-parse', 'HEAD:src/logic.py') != cg('hash-object', '--no-filters', 'src/logic.py') or (clone / 'src/logic.py').read_bytes() != patched['src/logic.py']:
            raise ValueError('Unexpected candidate changes.')
        check_base()
        breaker.check()
        save('STARTED')
        try:
            cg('push', 'origin', 'HEAD:refs/heads/' + branch)
            save('BRANCH_PUSHED')
            breaker.check()
            title = 'SentinelPatch: reviewed calculator fixture repair'
            body = 'Authored fixture, not live AI. Fresh Docker verification passed. Human review required. Patch SHA-256: ' + fresh['patch_hash']
            try:
                pr = cmd(['gh', 'pr', 'create', '--repo', remote, '--base', 'main', '--head', branch, '--draft', '--title', title, '--body', body], clone)
            except FileNotFoundError:
                if not os.getenv('GITHUB_TOKEN'):
                    raise
                pr = create_draft_pull_request(remote, branch, 'main', title, body)
            if not re.fullmatch(r'https://github\.com/' + re.escape(remote) + r'/pull/[0-9]+', pr, re.I):
                raise ValueError('Unexpected PR response; inspect GitHub.')
            save('DRAFT_CREATED', url=pr)
            return pr
        except Exception:
            save('INSPECT_REMOTE')
            raise
