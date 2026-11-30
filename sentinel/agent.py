"""Shadow-mode repair workflow: never writes to the original repository."""
import json, tempfile, time, uuid, os, shutil
from contextlib import contextmanager
from pathlib import Path
from sentinel.config import redact, contains_secret
from sentinel.kill_switch import CircuitBreaker, Halted
from sentinel.patch_policy import snapshot, copy_snapshot, validate, PolicyError, NoRepairProposed, sha_bytes
from sentinel.quarantine import QuarantineSanitizer as Q
from sentinel.tracer import AuditTracer


@contextmanager
def repair_workspace(runner):
    """Use an explicitly selected Docker-shareable staging root when configured."""
    root = os.environ.get('SENTINEL_DOCKER_WORKSPACE_ROOT') if runner.mode == 'docker' else None
    if not root:
        with tempfile.TemporaryDirectory(prefix='sentinel-') as tmp:
            yield Path(tmp)
        return
    parent = Path(root).resolve(strict=True)
    if not parent.is_dir():
        raise ValueError('Docker staging root must be an existing directory')
    path = parent / ('sentinel-' + uuid.uuid4().hex)
    path.mkdir()
    try:
        yield path
    finally:
        shutil.rmtree(path)


class SentinelAgent:
    def __init__(self, workspace, provider, runner, run_dir, approved, breaker=None, job_id=None, challenge_tests=None):
        self.workspace = Path(workspace)
        self.provider = provider
        self.runner = runner
        self.approved = set(approved)
        self.job_id = job_id or uuid.uuid4().hex
        self.run_dir = Path(run_dir)
        self.run_dir.mkdir(parents=True, exist_ok=True)
        self.tracer = AuditTracer(self.run_dir / 'audit.jsonl', self.job_id)
        self.breaker = breaker or CircuitBreaker()
        self.challenge_tests = dict(challenge_tests or {})
        if self.challenge_tests and (runner.mode != "docker" or any(k != "tests/test_independent_challenge.py" or not isinstance(v, bytes) or len(v) > 16000 for k,v in self.challenge_tests.items())):
            raise ValueError("Independent challenge requires Docker and an approved test file")

    def run_remediation(self, trigger_log='CI test failure'):
        start = time.monotonic()
        baseline = None
        verification = None
        changes = []
        diff = ''
        diagnosis = ''
        integrity = False
        policy = False
        original_unchanged = None
        status = 'FAILED'
        reason = 'No verified candidate'
        candidate = None
        seen_candidates = set()
        attempt_feedback = []
        challenge_results = []

        def log(event, state, **details):
            self.tracer.log_event(event, state, details)

        def screen(text):
            scan = Q.scan_for_injections(text)
            if scan['is_hostile']:
                log('QUARANTINE', 'BLOCKED', findings=scan['detected_signatures'])
                raise PolicyError('Input quarantined: ' + ', '.join(scan['detected_signatures']))

        try:
            log('PIPELINE_START', 'RUNNING', mode=self.provider.mode, runner=self.runner.mode)
            self.breaker.check()
            screen(trigger_log)
            log('QUARANTINE', 'PASS')
            original = snapshot(self.workspace)
            if set(self.challenge_tests) & set(original):
                raise PolicyError('Independent challenge path conflicts with original tests')
            decoded_sources = {}
            for k, v in original.items():
                try:
                    decoded_sources[k] = v.decode('utf-8')
                except UnicodeDecodeError as exc:
                    raise PolicyError(f'Non-UTF-8 file rejected: {k}') from exc
            if not self.approved or not self.approved.issubset({p for p in original if p.startswith('src/')}):
                raise PolicyError('Explicit approved source files required')
            with repair_workspace(self.runner) as tmp:
                base = Path(tmp) / 'baseline'
                copy_snapshot(original, base)
                baseline = self.runner.run_tests(base, self.breaker)
                log('BASELINE', baseline.status, seconds=baseline.seconds, exit_code=baseline.exit_code)
                if baseline.status == 'PASS':
                    status = 'NO_REPAIR_NEEDED'
                    reason = 'Original tests already pass'
                elif baseline.status != 'FAIL':
                    status = 'UNVERIFIED'
                    reason = 'Baseline could not reproduce an assertion failure: ' + baseline.status
                else:
                    screen(baseline.output)
                    latest = baseline.output
                    for attempt in range(self.breaker.max_attempts):
                        self.breaker.step()
                        log('REPAIR_ATTEMPT', 'RUNNING', attempt=self.breaker.attempts)
                        context = {
                            'trigger': Q.prune_error_log(trigger_log),
                            'test_output': Q.prune_error_log(latest),
                            'source': {k: redact(val) for k, val in decoded_sources.items()},
                            'approved_files': sorted(self.approved),
                            'repair_feedback': attempt_feedback[-3:],
                            'candidate_basis': 'Each proposal must be a complete replacement relative to the original source.',
                        }
                        # Detect hostile instructions before model calls, even in source.
                        for value in context['source'].values():
                            screen(value)
                        raw = self.provider.propose(context, self.breaker)
                        self.breaker.check()
                        patched, diff, changes, diagnosis = validate(raw, original, self.approved)
                        if redact(diff) != diff or contains_secret(diff):
                            raise PolicyError('Potential credential in patch; review required')
                        fingerprint = sha_bytes(json.dumps({k: sha_bytes(v) for k, v in patched.items()}, sort_keys=True).encode())
                        if fingerprint in seen_candidates:
                            log('DUPLICATE_CANDIDATE', 'SKIPPED', attempt=self.breaker.attempts, fingerprint=fingerprint)
                            attempt_feedback.append({'attempt': self.breaker.attempts, 'outcome': 'duplicate candidate; propose a different repair'})
                            continue
                        seen_candidates.add(fingerprint)
                        policy = True
                        log('PATCH_POLICY', 'PASS', files=changes)
                        trial = Path(tmp) / f'candidate-{attempt}'
                        copy_snapshot(patched, trial)
                        verification = self.runner.run_tests(trial, self.breaker)
                        self.breaker.check()
                        integrity = all(snapshot(trial).get(k) == v for k, v in original.items() if k.startswith('tests/'))
                        log('VERIFICATION', verification.status, test_integrity=integrity, seconds=verification.seconds)
                        if not integrity:
                            raise PolicyError('Protected test integrity changed')
                        screen(verification.output)
                        if snapshot(trial) != patched:
                            raise PolicyError('Candidate workspace changed during tests')
                        if verification.status == 'PASS' and self.challenge_tests:
                            challenge_files = {**patched, **self.challenge_tests}
                            challenge_dir = Path(tmp) / f'challenge-{attempt}'
                            copy_snapshot(challenge_files, challenge_dir)
                            challenge = self.runner.run_tests(challenge_dir, self.breaker)
                            self.breaker.check()
                            if snapshot(challenge_dir) != challenge_files:
                                raise PolicyError('Independent challenge workspace changed')
                            screen(challenge.output)
                            challenge_results.append({'attempt': self.breaker.attempts, 'result': challenge.as_dict()})
                            log('INDEPENDENT_CHALLENGE', challenge.status, attempt=self.breaker.attempts, seconds=challenge.seconds)
                            if challenge.status != 'PASS':
                                if challenge.status != 'FAIL':
                                    status = 'UNVERIFIED'
                                    reason = 'Independent challenge unavailable: ' + challenge.status
                                    break
                                latest = challenge.output
                                attempt_feedback.append({'attempt': self.breaker.attempts, 'outcome': 'FALSE_GREEN_REJECTED', 'failure_summary': Q.prune_error_log(latest)[:1200]})
                                log('FALSE_GREEN', 'REJECTED', attempt=self.breaker.attempts)
                                continue
                        if verification.status == 'PASS':
                            original_unchanged = snapshot(self.workspace) == original
                            if not original_unchanged:
                                raise PolicyError('Original workspace changed during job')
                            self.breaker.check()
                            candidate = diff
                            status = 'VERIFIED_CANDIDATE'
                            reason = 'Tests passed; human review required'
                            break
                        if verification.status != 'FAIL':
                            status = 'UNVERIFIED'
                            reason = 'Candidate verification unavailable: ' + verification.status
                            break
                        latest = verification.output
                        attempt_feedback.append({'attempt': self.breaker.attempts, 'outcome': verification.status, 'changed_files': changes, 'failure_summary': Q.prune_error_log(latest)[:1200]})
                        log('RETRY_DECISION', 'RETRY' if attempt + 1 < self.breaker.max_attempts else 'EXHAUSTED', attempt=self.breaker.attempts, fingerprint=fingerprint)
                    else:
                        status = 'FAILED'
                        reason = 'Attempt limit reached without verified repair'
            self.breaker.check()
        except Halted as e:
            status = 'HALTED'
            reason = str(e)
            candidate = None
        except NoRepairProposed as e:
            status = 'FAILED'
            diagnosis = str(e)
            reason = 'Provider declined repair: ' + str(e)
            candidate = None
        except PolicyError as e:
            status = 'BLOCKED'
            reason = str(e)
            candidate = None
        except Exception as e:
            status = 'UNVERIFIED'
            reason = 'Operation failed: ' + type(e).__name__ + '; ' + redact(str(e))[:300]
            candidate = None

        if status == 'VERIFIED_CANDIDATE' and candidate is not None:
            try:
                self.breaker.check()
                (self.run_dir / 'candidate.diff').write_text(candidate, encoding='utf-8')
            except Halted as e:
                status = 'HALTED'
                reason = str(e)
                candidate = None

        log('FINAL', status, reason=reason, attempts=self.breaker.attempts)
        audit = self.tracer.verify_disk()
        checkpoint = self.tracer.checkpoint()
        factors = {
            'baseline reproduced': bool(baseline and baseline.status == 'FAIL'),
            'candidate tests passed': bool(verification and verification.status == 'PASS'),
            'approved patch scope': policy,
            'trusted tests unchanged': integrity,
            'original workspace unchanged': original_unchanged is True,
            'audit chain valid': audit,
        }
        if self.challenge_tests:
            factors['independent challenge passed'] = bool(
                challenge_results
                and challenge_results[-1].get('attempt') == self.breaker.attempts
                and challenge_results[-1].get('result', {}).get('status') == 'PASS'
            )
        report = {
            'job_id': self.job_id,
            'status': status,
            'reason': redact(reason),
            'mode': self.provider.mode,
            'model': self.provider.model,
            'sandbox': self.runner.mode,
            'seconds': round(time.monotonic() - start, 3),
            'attempts': self.breaker.attempts,
            'unique_candidates': len(seen_candidates),
            'retry_feedback': attempt_feedback,
            'independent_challenges_required': bool(self.challenge_tests),
            'independent_challenges': challenge_results,
            'estimated_cost_usd': str(self.breaker.spent),
            'cost_accounting': self.breaker.accounting(),
            'diagnosis': redact(diagnosis),
            'changed_files': changes,
            'patch_hash': sha_bytes(candidate.encode()) if candidate else None,
            'diff': redact(candidate or ''),
            'baseline': baseline.as_dict() if baseline else None,
            'verification': verification.as_dict() if verification else None,
            'test_integrity': integrity,
            'original_unchanged': original_unchanged,
            'audit_valid': audit,
            'checkpoint': checkpoint,
            'readiness': round(100 * sum(factors.values()) / len(factors)) if status == 'VERIFIED_CANDIDATE' else 0,
            'readiness_factors': factors,
            'approval': 'NOT_APPROVED',
            'publication': 'SHADOW_ONLY',
            'events': self.tracer.snapshot(),
        }
        (self.run_dir / 'passport.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
        return report
