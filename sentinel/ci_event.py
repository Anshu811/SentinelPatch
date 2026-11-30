"""Offline authenticated GitHub workflow_run receipt validation. No HTTP listener or remote writes."""
import hashlib, hmac, json, re, time
from pathlib import Path

MAX_BYTES = 262144


def validate_receipt(body, signature, delivery, event, secret, repository, *, delivered_at=None, now=None, max_age_seconds=300):
    if not isinstance(body, bytes) or len(body) > MAX_BYTES or not isinstance(secret, bytes) or len(secret) < 16:
        raise ValueError('Invalid receipt or secret configuration')
    if not isinstance(signature, str) or not re.fullmatch(r'sha256=[0-9a-f]{64}', signature):
        raise ValueError('Invalid signature format')
    if not hmac.compare_digest(signature, 'sha256=' + hmac.new(secret, body, hashlib.sha256).hexdigest()):
        raise ValueError('Signature mismatch')
    if delivered_at is not None:
        current = time.time() if now is None else float(now)
        if not isinstance(delivered_at, (int, float)) or isinstance(delivered_at, bool) or abs(current - float(delivered_at)) > max_age_seconds:
            raise ValueError('Stale or invalid receipt timestamp')
    if event != 'workflow_run' or not isinstance(delivery, str) or not re.fullmatch(r'[A-Za-z0-9-]{1,80}', delivery):
        raise ValueError('Unsupported event identity')
    if not isinstance(repository, str) or not re.fullmatch(r'[A-Za-z0-9-]+/sentinelpatch-test', repository):
        raise ValueError('Only configured test repository allowed')
    try:
        data = json.loads(body)
        run = data['workflow_run']
        repo = data['repository']['full_name']
        if (
            repo != repository or run['head_repository']['full_name'] != repository
            or data['action'] != 'completed' or run['status'] != 'completed'
            or run['conclusion'] != 'failure' or run['head_branch'] != 'main'
            or run['name'] != 'SentinelPatch CI' or run['event'] not in ('push', 'workflow_dispatch')
        ):
            raise ValueError('Event outside approved demo scope')
        rid, attempt, commit = run['id'], run['run_attempt'], run['head_sha']
        if type(rid) is not int or type(attempt) is not int or not 0 < rid < 10**20 or not 0 < attempt < 10000 or not isinstance(commit, str) or not re.fullmatch(r'[a-f0-9]{40}', commit):
            raise ValueError('Invalid run metadata')
    except (KeyError, TypeError, AttributeError, UnicodeError) as exc:
        raise ValueError('Malformed event') from exc
    return {'delivery': delivery, 'repository': repository, 'run_id': rid, 'attempt': attempt, 'commit': commit, 'status': 'RECEIVED_NOT_EXECUTED'}


def retain_receipt(root, receipt):
    # Exclusive create prevents duplicate run processing even if delivery IDs differ.
    path = Path(root)
    path.mkdir(parents=True, exist_ok=True)
    rid, attempt = receipt['run_id'], receipt['attempt']
    if type(rid) is not int or type(attempt) is not int or not 0 < rid < 10**20 or not 0 < attempt < 10000:
        raise ValueError('Invalid run identity')
    try:
        with (path / f'{rid}-{attempt}.json').open('x', encoding='utf-8') as f:
            json.dump(receipt, f, indent=2)
    except FileExistsError:
        return False
    return True
