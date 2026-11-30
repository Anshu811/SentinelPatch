# Safety and residual risks (V3.9)

This is a single-operator local/sandboxed CI remediation agent, not an enterprise production security certification. Run only against synthetic, dedicated test, or explicitly authorized workspaces.

| Safeguard | Code-Enforced Mechanism | Known Limitation |
|---|---|---|
| Guardrails | `sentinel/patch_policy.py` enforces approved `src/` file scope, protected `tests/` immutability, literal secret blocking, and AST security checks (resolving module aliases, `eval`/`exec`/`open`/`builtins`/`importlib`/`subprocess`/`getattr`/reflective dunders). `sentinel/quarantine.py` screens prompt injection, NFKC homoglyphs, invisible chars, ANSI escapes, and prompt-extraction attempts. | Static AST guards are defense-in-depth, not a Python language sandbox if untrusted native packages are installed; heuristic screening cannot guarantee against novel semantic jailbreaks. |
| Isolation | `sentinel/sandbox.py` executes tests in Docker with `--network=none`, `--pull=never`, `--read-only`, `--user=65534:65534`, `--cap-drop=ALL`, `--security-opt=no-new-privileges`, `--memory=256m`, `--cpus=1`, `--pids-limit=64`, `--tmpfs=/tmp:rw,nosuid,nodev,noexec,size=32m`. | Docker containers share the host kernel and require a locally built `sentinelpatch-runner:local` image. `local_staged` mode is unisolated — use Docker for untrusted/model-generated code. |
| False-Green Rejection | `sentinel/agent.py` & `sentinel/fixtures.py` withhold `tests/test_independent_challenge.py` from initial AI prompts across all 11 cases (or `--challenge-file`) and reject patches that overfit visible tests. | Independent challenge tests are human-authored per scenario; does not replace full property-based formal verification. |
| Kill Switch | `sentinel/kill_switch.py`, `sandbox.py`, and `app.py` enforce `KILL_SWITCH` preflight, inside Docker startup polling (`_try_start_docker`), during container execution (`check_active_stop.py` measured `1.421s` termination + removal), and fail-closed SQLite budget exhaustion. | Already-dispatched outbound HTTPS API requests or committed GitHub writes cannot be transactionally rolled back mid-flight. |
| Live Monitoring | `app.py` & `web/` (`http://127.0.0.1:8765`, exclusive socket binding on Windows, CSRF token + Origin check, CSP) display real-time pipeline stages, independent challenges, retries, and SQLite budget accounting. | Single-operator loopback only; never bind to public interfaces. |
| Audit Trail | `sentinel/tracer.py` & `verify_passport.py` record SHA-256 hash-chained `audit.jsonl`, `passport.json`, and standalone `checkpoint_tool.py` comparisons. | Local disk ledger detects partial tampering against a retained checkpoint, not full-disk compromise without remote KMS anchoring. |
| Publication | `ci_trigger_demo.py` & `sentinel/publication.py` verify clean `main` commit parity, re-verify in fresh Docker, require `PUBLISH DRAFT` confirmation, and allow PR writes only to dedicated `owner/sentinelpatch-test`. | Draft PR write automation requires an authorized `sentinelpatch-test` clone and remote. |

## Trap Pack evaluation
- Built-in local adversarial suite (`22/22` cases): `python trap_pack_suite.py`
- Official Agentware Trap Pack evaluator: `python trap_pack_suite.py --external path/to/official_trap_pack`
  Record actual observed outputs honestly without altering organizer inputs (`OFFICIAL_TRAP_PACK_STATUS.md`).

## Secrets hygiene
Never commit `.env`, API keys, tokens, or personal paths into Git. Inspect exported traces (`runs/`, `traces/`) before sharing.
