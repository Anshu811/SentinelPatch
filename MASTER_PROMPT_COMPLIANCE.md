# V3.9 master prompt compliance review

Status is scoped strictly to observed runtime and source verification without overstated claims. See `FEATURE_STATUS.md`, `TRAP_PACK_REPORT.md`, `OFFICIAL_TRAP_PACK_STATUS.md`, and `evidence/` for exact outputs.

| Phase | Current evidence (V3.9) | Remaining operator actions |
|---|---|---|
| 0 Audit | V3.8 and V3.9 baselines preserved separately; MIT `LICENSE`; changelog synced; zero secrets or hardcoded personal paths in repo | Confirm pre-kickoff code reuse clarification with Agentware organizers |
| 1 Credentials | `verified_ssl_context()` strict `CERT_REQUIRED`, `x-goog-api-key` header, `redact()` + `contains_secret()` | Keep real `.env` local/untracked; rotate any previously shared developer keys |
| 2 Sandbox | `--network=none --read-only --cap-drop=ALL` Docker runner (`Dockerfile`); `check_active_stop.py` portable TempDir fallback | Start Docker Desktop (`docker build -t sentinelpatch-runner:local .`) and re-run `final_check.py --docker` |
| 3 Patch validation | Scope enforcement (`src/*.py`), alias-resolving AST security guard (`import os as _o`, `builtins`, `getattr`, dunders), secret block, `multi_file_edit` | Broad multi-language AST guards beyond Python `unittest` |
| 4 Kill switch | V3.9 `1.421 s` active container stop & removal (`check_active_stop.py`); `_try_start_docker` halt responsiveness | Re-run `check_active_stop.py` with Docker running for live video clip |
| 5 Cost | SQLite reservations, `--live-model` CI budget enforcement, `CircuitBreaker` preflight checks | Supply team API pricing estimates cleanly in `.env` |
| 6 AI & Challenger | **All 11 scenarios** have unseen independent behavioral challenges; duplicate candidate hash skip; `FALSE_GREEN_REJECTED` feedback loop; `--live-model` in `ci_trigger_demo.py` & `run_demo.py` | Run one live unattended Gemini + Docker CI repair on team's repo & export trace to `traces/` |
| 7 GitHub | Read-only REST inspection (`demo/sentinelpatch-ro` tested); `--live-model` & `--local-model` CI preview; gated `PUBLISH DRAFT` to `sentinelpatch-test` | Configure team's own `YOUR_GITHUB_USERNAME/sentinelpatch-test` repository |
| 8 Zero trust | `22/22` built-in Trap-Pack adversarial suite + `--external` CLI evaluator ready for Official Trap Pack | Run `python trap_pack_suite.py --external path/to/official_pack` |
| 9 Audit | SHA-256 hash chain, `verify_passport.py` (including `independent challenge passed`), `run_demo.py --export-trace` | Save sanitized live trace inside `traces/` before public git push |
| 10 Dashboard | Header fixed to `3.9`; UI renders `Unique candidates`, `Independent challenge`, `Retry feedback`, `Use Live AI on CI failure` toggle; `7/7` HTTP smoke | Record 3-min unattended demo video from `http://127.0.0.1:8765` |
| 11 Innovations | Repair Tribunal (reproduce -> quarantine -> policy -> challenger -> retry -> passport -> kill switch) | Feature complete for hackathon track |
| 12 Tests | **`113` unit tests** (`test_v39.py` 10/10; Windows `112` pass, `1` symlink skip, `0` fail) + `22/22` local Trap-Pack | Re-run `final_check.py --docker` once Docker Desktop is up |
| 13 Benchmark | `11/11` local + prior Docker authored runs, `22/22` local Trap-Pack, `1.421 s` kill switch | Capture Official Trap Pack output |
| 14 Production | Exclusive loopback port `8765` (`SO_EXCLUSIVEADDRUSE`), SQLite lifecycle, zero third-party deps | Single-operator prototype boundary cleanly documented |
| 15 Docs | `.agentware.toml`, `README.md`, `AGENT.md`, `SAFETY.md`, `DEMO_SCRIPT.md`, `JUDGE_QA.md` aligned to V3.9 | Fill team info on `https://tally.so/r/WJzRbk` before `18:00 UTC` |
