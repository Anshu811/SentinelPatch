"""Read-only event validation, local draft preparation, and optional GitHub REST API fallback."""
import hashlib, hmac, json, os, re, urllib.error, urllib.parse, urllib.request
from sentinel.config import verified_ssl_context


def validate_event(body, signature, secret, authorized_repo):
    if len(body) > 256000 or not secret or not signature:
        raise ValueError('Invalid event envelope')
    expected = 'sha256=' + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, signature):
        raise ValueError('Invalid event signature')
    obj = json.loads(body)
    if obj.get('action') != 'completed' or obj.get('repository', {}).get('full_name') != authorized_repo:
        raise ValueError('Unauthorized or unsupported event')
    run = obj.get('workflow_run', {})
    if run.get('conclusion') != 'failure' or not re.fullmatch('[0-9a-f]{40}', str(run.get('head_sha', ''))) or not isinstance(run.get('id'), int):
        raise ValueError('Expected completed failed workflow')
    return {'repository': authorized_repo, 'commit': run['head_sha'], 'run_id': run['id'], 'branch': str(run.get('head_branch', ''))[:200]}


def draft_preview(report):
    if report['status'] != 'VERIFIED_CANDIDATE' or not report['audit_valid']:
        raise ValueError('Verified candidate required')
    return {
        'title': 'SentinelPatch: candidate CI repair',
        'body': (
            f"Job: {report['job_id']}\nMode: {report['mode']}\n"
            f"Tests: {report['verification']['status']}\n"
            f"Patch SHA-256: {report['patch_hash']}\n"
            f"Estimated cost: ${report['estimated_cost_usd']}\n"
            "Human review required. This is a local preview, not a GitHub PR."
        ),
        'draft': True,
        'published': False,
    }


def _rest_request(method, path, payload=None, token=None):
    auth = token if token is not None else os.getenv('GITHUB_TOKEN', '')
    if not auth:
        raise ValueError('GITHUB_TOKEN not configured for REST fallback')
    url = f'https://api.github.com/{path.lstrip("/")}'
    data = None if payload is None else json.dumps(payload).encode('utf-8')
    headers = {
        'Authorization': f'Bearer {auth}',
        'Accept': 'application/vnd.github+json',
        'X-GitHub-Api-Version': '2022-11-28',
        'User-Agent': 'SentinelPatch/3.7',
    }
    if data is not None:
        headers['Content-Type'] = 'application/json'
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=15, context=verified_ssl_context()) as resp:
            raw = resp.read(262145)
            if len(raw) > 262144:
                raise ValueError('GitHub API response exceeded size cap')
            return json.loads(raw)
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f'GitHub API HTTP {exc.code}') from None


def list_workflow_runs(remote, branch, commit, limit=5, token=None):
    qs = urllib.parse.urlencode({'branch': branch, 'head_sha': commit, 'per_page': str(limit)})
    data = _rest_request('GET', f'repos/{remote}/actions/runs?{qs}', token=token)
    runs = []
    for r in data.get('workflow_runs', []):
        runs.append({
            'databaseId': r.get('id'),
            'attempt': r.get('run_attempt', 1),
            'headSha': r.get('head_sha'),
            'headBranch': r.get('head_branch'),
            'status': r.get('status'),
            'conclusion': r.get('conclusion'),
            'event': r.get('event'),
            'workflowName': r.get('name'),
        })
    return runs


def get_workflow_run_jobs(remote, run_id, token=None):
    run = _rest_request('GET', f'repos/{remote}/actions/runs/{int(run_id)}', token=token)
    jobs_resp = _rest_request('GET', f'repos/{remote}/actions/runs/{int(run_id)}/jobs', token=token)
    jobs = []
    for j in jobs_resp.get('jobs', []):
        jobs.append({
            'name': j.get('name'),
            'conclusion': j.get('conclusion'),
            'steps': [{'name': s.get('name'), 'conclusion': s.get('conclusion')} for s in j.get('steps', [])],
        })
    return {
        'databaseId': run.get('id'),
        'attempt': run.get('run_attempt', 1),
        'headSha': run.get('head_sha'),
        'headBranch': run.get('head_branch'),
        'status': run.get('status'),
        'conclusion': run.get('conclusion'),
        'event': run.get('event'),
        'workflowName': run.get('name'),
        'jobs': jobs,
    }


def check_repo_ci_status(remote, limit=5, token=None):
    """Read-only GitHub REST inspection of repository metadata and recent Actions runs."""
    if not isinstance(remote, str) or '..' in remote or not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', remote):
        raise ValueError('Invalid GitHub repository owner/name')
    repo_info = _rest_request('GET', f'repos/{remote}', token=token)
    runs_resp = _rest_request('GET', f'repos/{remote}/actions/runs?per_page={int(limit)}', token=token)
    runs = []
    for r in runs_resp.get('workflow_runs', [])[:int(limit)]:
        runs.append({
            'id': r.get('id'),
            'name': r.get('name'),
            'status': r.get('status'),
            'conclusion': r.get('conclusion'),
            'branch': r.get('head_branch'),
            'sha': str(r.get('head_sha', ''))[:12],
        })
    return {
        'repository': repo_info.get('full_name', remote),
        'visibility': repo_info.get('visibility', 'unknown'),
        'default_branch': repo_info.get('default_branch', 'main'),
        'total_runs': runs_resp.get('total_count', len(runs)),
        'runs': runs,
    }


def create_draft_pull_request(remote, head, base, title, body, token=None):
    data = _rest_request(
        'POST',
        f'repos/{remote}/pulls',
        payload={'title': title, 'body': body, 'head': head, 'base': base, 'draft': True},
        token=token,
    )
    url = data.get('html_url', '')
    if not re.fullmatch(r'https://github\.com/' + re.escape(remote) + r'/pull/[0-9]+', url, re.I):
        raise ValueError('Unexpected PR response; inspect GitHub.')
    return url
