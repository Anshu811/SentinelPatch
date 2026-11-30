# Changelog

## V3.9 (Final Autonomy & Security Hardening)
- **Autonomy (`ci_trigger_demo.py`, `sentinel/jobs.py`, `run_demo.py`, `sentinel/fixtures.py`)**:
  - Added `--live-model` (`LiveProvider` Gemini/OpenAI) end-to-end execution to `ci_trigger_demo.py` with shared SQLite `StateStore` budget breaker and hidden independent challenge enforcement (`_run_model_preview`, `live_model_preview`), plus `live_ai=True` support in `Manager.start_ci()`.
  - Expanded `independent_challenge_for()` from 2 scenarios to **all 11 staged scenarios** (`calculator`, `boundary`, `empty_average`, `validation`, `return_value`, `normalize`, `list_filter`, `parse`, `discount`, `multi_file`, `multi_file_edit`).
  - Added `--approve-all-src`, `--challenge-file`, `--challenge-case`, `--export-trace` (writes sanitized Passport traces to `traces/`), and automatic `.env` loading for `--live-workspace` in `run_demo.py`.
- **Security & Reliability (`sentinel/patch_policy.py`, `quarantine.py`, `agent.py`, `check_active_stop.py`, `trap_pack_suite.py`)**:
  - Hardened `validate_ast_safety()` with two-pass import alias resolution (`import os as _o`, `import builtins as _b`, `sys`, `open`), `getattr` target checks, and reflective dunder attribute blocking (`__subclasses__`, `__globals__`, `__builtins__`).
  - Added `system_prompt_extraction` and `unsafe_uri_scheme` screening in `sentinel/quarantine.py`, and recorded `independent challenge passed` directly inside `readiness_factors` in `sentinel/agent.py`.
  - Added `--external <path>` mode to `trap_pack_suite.py` for organizer Trap-Pack evaluation (`22/22` built-in adversarial cases pass) and fixed `check_active_stop.py` to fall back to portable temp staging instead of a hardcoded drive path.
- **Dashboard & Hygiene (`web/audit_viewer.html`, `web/app.js`, `app.py`, `tests/`)**:
  - Updated dashboard header to `3.9`, added `Use Live AI on CI failure` toggle (`#cilive`), rendered `Unique candidates`, `Independent challenge`, and `Retry feedback` inside the Safety Passport UI and job history badges, and styled `REJECTED` trace statuses.
  - Added 5 new test suites in `tests/test_v39.py` (`113` total unit tests) and scrubbed personal paths and previous-developer repository references across docs/tests.

## V3.9 — review update (Baseline preserved)
- Security hardening (`sentinel/config.py`, `sentinel/ai_backend.py`, `sentinel/github_integration.py`, `tests/test_v37.py`):
  - Replaced `CERT_NONE` SSL workaround with `verified_ssl_context()` using strict `CERT_REQUIRED` + Windows OS `ROOT`/`CA` trust store loading so HTTPS API calls verify certificates cleanly behind Windows proxies.
  - Restored Gemini authentication to the `x-goog-api-key` HTTP header (never query string URLs) and filtered Gemini `thought` parts out before JSON parsing.
  - Replaced a real user token accidentally left in `tests/test_v37.py` line 39 with a synthetic dummy token and added ZIP secret scanning.
- Server & UX reliability (`app.py`, `sentinel/jobs.py`, `web/audit_viewer.html`, `web/app.js`):
  - Added `ExclusiveHTTPServer` (`SO_EXCLUSIVEADDRUSE` on Windows) so stale duplicate servers cannot silently share loopback port `8765`, and reused `sentinel.config.load_env_file()` with inline comment handling.
  - Added non-blocking startup & post-job Docker readiness reporting (`ready (sentinelpatch-runner:local)`), updated UI header to `3.8`, and added mode/runner badges to the job history list.
- Docker sandbox & GitHub CI (`sentinel/sandbox.py`, `sentinel/github_integration.py`, `sentinel/jobs.py`):
  - Built `sentinelpatch-runner:local` and verified `11/11` live Docker authored fixtures (`final_check.py --docker`) plus live `gemini-3.1-flash-lite` + Docker repair (`VERIFIED_CANDIDATE`, `100%` readiness).
  - Updated `_try_start_docker()` to honor `breaker.check()` immediately on Emergency Stop and added a `docker build` hint when `No such image` occurs.
  - Added strictly read-only `check_repo_ci_status()` for `GITHUB_TOKEN` + `GITHUB_REPO` inspection while preserving `owner/sentinelpatch-test` draft PR restrictions.
- Added V3.8 unit tests in `tests/test_v37.py` (`103` total tests: `102` passed on Windows host, `1` Windows symlink skip).

## V3.7 — Trap-Pack hardening, AST safety, REST fallback & offline viewer
- Added MIT `LICENSE` file for OSI open-source compliance.
- Hardened `sentinel/quarantine.py`: added zero-width/invisible Unicode obfuscation detection, NFKC homoglyph normalization, ANSI terminal escape screening, HTML hidden comment injection checks, role-impersonation tags, conflicting `@unittest.skip` directive checks, and path-traversal screening.
- Hardened `sentinel/patch_policy.py`: added static AST security validation (`validate_ast_safety`) rejecting `eval`, `exec`, `compile`, `__import__`, `subprocess`, `socket`, `ctypes`, `os.system`, `os.environ`, and dynamic imports; added literal secret leak blocking via `contains_secret`.
- Expanded `sentinel/config.py`: added redaction and secret scanning for AWS keys, Slack tokens, JWTs, URL credentials, and Google tokens, plus an opt-in `load_env_file()` helper.
- Resolved `NoRepairProposed` handling between `sentinel/ai_backend.py`, `sentinel/patch_policy.py`, and `sentinel/agent.py` so honest empty-change refusals record `FAILED` cleanly rather than false `BLOCKED`; added fenced-JSON extraction (`extract_json_payload`) and strict non-UTF-8 source rejection.
- Added multi-file repair fixture `multi_file_edit` modifying both `src/logic.py` and `src/rates.py`, and wired gated `LiveProvider` (`SENTINEL_ENABLE_LIVE_AI=1`) into `sentinel/jobs.py`, `app.py`, and `web/audit_viewer.html` + `web/app.js`.
- Added pure-Python GitHub REST API fallbacks in `sentinel/github_integration.py`, `ci_trigger_demo.py`, and `sentinel/publication.py` when `gh` CLI is absent, plus optional receipt freshness window checks in `sentinel/ci_event.py`.
- Updated `web/audit_viewer.html` and `web/app.js` with relative asset links and an offline `file://` Passport/JSONL file inspector.
- Added `trap_pack_suite.py` (20 adversarial cases) and 12 new unit tests in `tests/test_v37.py` (101 total tests: 100 passed, 1 skipped `test_symlink` on Windows host).

## V3.6 — Local review and validation
- Persistent local display settings and bounded, explicitly reviewed metadata references.
- Stronger review classification for missing policy evidence and large patches.
- Bounded JSON POST validation, socket timeout and redacted error messages.
- Ten added tests; 89/89 pass; six HTTP smoke groups pass. No live model calls or external writes in this validation.

## V3.5 — reliability
- SQLite shared reservations and lifecycle records; fail closed on exhausted budget.
- Interrupted dashboard job classification without automatic replay; reject concurrent dashboard starts.
- Dashboard reliability and shared budget sections.
- Nine new tests; 79 total and four HTTP smoke checks passed.

## V3.4
- Thread-safe budget reservation/settlement and cost provenance.
- Expanded redaction, diff credential guard and malformed input checks.
- Authenticated receipt dispatch to read-only CI preview, with mocked integration tests.
- Local launcher configuration separated from portable code.
- 70 unit tests and four dashboard smoke checks passed in packaging environment.

## V3.3 — extended submission
- Added bounded JSON/ledger reads and configurable report display count.
- Added mode-separated analytics, effective settings and explicit dashboard theme switching.
- Added offline HMAC-validated CI receipt parsing with exclusive run/attempt receipt creation.
- Added separately retainable passport checkpoint and comparison command.

## Earlier V3.1–V3.2
- Integrated dashboard, Docker fixture execution, CI preview, shadow mode and safety passport.
- Added mock-tested dashboard draft publication and incident/risk summaries.
