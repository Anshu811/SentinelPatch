"""Locally supplied signed receipt -> existing read-only CI preview. No public listener."""
from sentinel.ci_event import validate_receipt,retain_receipt
from sentinel.kill_switch import CircuitBreaker
from pathlib import Path

def dispatch(body, signature, delivery, event, secret, repository, repo, root, breaker=None):
    breaker=breaker or CircuitBreaker(0)
    breaker.check()
    receipt=validate_receipt(body,signature,delivery,event,secret,repository)
    root=Path(root)
    if not retain_receipt(root/'receipts',receipt):
        return {'outcome':'DUPLICATE_RECEIPT','run_key':None}
    breaker.check()
    from ci_trigger_demo import check_ci
    # Receipt alone cannot authorize a repair: the CI run and exact local/remote main are rechecked.
    return check_ci(repo,repository,root=root,breaker=breaker,receipt=receipt)
