# Source review and residual risks (V3.9)

Scope: source audit and verification up to V3.9; not a formal penetration test or enterprise security certification.

| Control observed in source | Residual risk / status |
|---|---|
| Loopback bind, exclusive port socket (`SO_EXCLUSIVEADDRUSE`), Host/Origin/token checks, CSP, no-store | Designed strictly for local single-operator loopback use; never expose publicly. |
| Docker `--network=none`, `--pull=never`, `--read-only`, `--user=65534:65534`, `--cap-drop=ALL`, `--security-opt=no-new-privileges`, memory/CPU/PID caps | Shares host kernel; requires trusted local `sentinelpatch-runner:local` image. `local_staged` mode is unisolated and opt-in only. |
| Strict TLS (`verified_ssl_context()` with `CERT_REQUIRED` & `check_hostname=True` + Windows root CAs) & `x-goog-api-key` header | Protects API keys and GitHub tokens from MITM / URL query leakage during outbound HTTPS requests. |
| Approved source scope (`src/*.py`), syntax check, two-pass alias-aware AST filter (`eval`, `exec`, `open`, `builtins`, `importlib`, `sys`, `subprocess`, `socket`, `os.*`, `getattr`, reflective dunders) | Static AST guard blocks known Python evasion patterns cleanly, though Docker remains essential when running untrusted code. |
| Unseen Independent Behavioral Challenger (`tests/test_independent_challenge.py` across all 11 scenarios + `--challenge-file`) | Challenges False-Green patches after visible tests pass; relies on scenario/user challenge assertions rather than formal verification. |
| Protected test integrity & failed-candidate workspace immutability checks | Ensures `tests/` and staged workspaces stay unmodified across both passing and failing verification runs. |
| Unicode NFKC + invisible char stripping + ANSI/control + prompt extraction + secret leak screening | Heuristic screening is defense-in-depth, not a mathematical guarantee against novel semantic jailbreaks. |
| SHA-256 hash chain, `independent challenge passed` binding check in `verify_passport.py`, independent checkpoint tool | Detects local tampering relative to a retained checkpoint; no remote KMS attestation. |
| Cooperative stop, attempt cap, SQLite budget reservation, active-stop race & Docker startup halt check (`1.421 s` live removal measured) | Cancels local runners and Docker containers cleanly without writing `candidate.diff`; remote HTTP/GitHub calls remain non-transactional. |
| Publication eligibility, explicit confirmation, fresh verification, read-only `GITHUB_REPO` check & REST API fallback | Draft PR creation strictly limited to `owner/sentinelpatch-test`; never auto-merges PRs. |
