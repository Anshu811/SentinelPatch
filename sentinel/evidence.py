"""Local evidence helpers. Checkpoints must be retained independently to establish trust."""
import hashlib, json, math, statistics
from decimal import Decimal, InvalidOperation
from pathlib import Path

MAX_REPORT = 1_000_000

def bounded_json(path, maximum=MAX_REPORT):
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError('Expected a regular report file')
    with path.open('rb') as stream:
        raw = stream.read(maximum + 1)
    if len(raw) > maximum:
        raise ValueError('Report exceeds size limit')
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError('Expected a report object')
    return data

def checkpoint(report):
    from verify_passport import checks
    from sentinel.tracer import digest
    if not all(checks(report).values()):
        raise ValueError('Invalid passport')
    # Include entire exported object, not just ledger head, to bind the displayed evidence.
    return {'job_id': report['job_id'], 'count': report['checkpoint']['count'],
            'head': report['checkpoint']['head'], 'passport_sha256': digest(report)}

def matches_checkpoint(report, expected):
    try:
        return checkpoint(report) == expected
    except (ValueError, TypeError, KeyError, AttributeError, IndexError):
        return False

def analytics(reports):
    groups = {}
    for r in reports:
        mode = r.get('mode', 'UNKNOWN')
        g = groups.setdefault(mode, {'jobs': 0, 'verified': 0, 'blocked': 0, 'other': 0, 'times': [], 'attempts': {}, 'estimated_cost': Decimal(0), 'cost_records': 0})
        g['jobs'] += 1
        verified = r.get('status') == 'VERIFIED_CANDIDATE' and r.get('audit_valid') is True
        if verified: g['verified'] += 1
        elif r.get('status') == 'BLOCKED' and r.get('audit_valid') is True: g['blocked'] += 1
        else: g['other'] += 1
        seconds = r.get('seconds')
        if isinstance(seconds, (int, float)) and not isinstance(seconds,bool) and math.isfinite(seconds) and seconds >= 0 and r.get('audit_valid') is True: g['times'].append(seconds)
        attempts = r.get('attempts')
        if type(attempts) is int and 0 <= attempts <= 10 and r.get('audit_valid') is True: g['attempts'][str(attempts)] = g['attempts'].get(str(attempts),0)+1
        try:
            c = Decimal(str(r.get('estimated_cost_usd')))
            if c.is_finite() and c >= 0 and r.get('audit_valid') is True: g['estimated_cost'] += c; g['cost_records'] += 1
        except InvalidOperation: pass
    for g in groups.values():
        times = g.pop('times'); g['mean_seconds'] = round(statistics.mean(times),3) if times else None; g['median_seconds'] = round(statistics.median(times),3) if times else None
        g['timed_jobs'] = len(times); g['estimated_cost_usd'] = str(g.pop('estimated_cost'))
    return groups
