# SentinelPatch V3.9 — agent specification

**Track:** Developer Workflow (`Agentware`). **Scope:** Security-first autonomous CI remediation prototype scoped to Python `src/` + `tests/` (`unittest`) repositories.

## Autonomous workflow & tools
Given a GitHub CI failure (via `ci_trigger_demo.py --watch --live-model` / `--local-model`) or a staged/live repository (`run_demo.py --live-workspace ...`), SentinelPatch runs an unattended bounded loop:
1. **Input Quarantine (`sentinel/quarantine.py`)**: NFKC normalization, zero-width Unicode and ANSI escape blocking, hidden comment/role-tag/system-prompt-extraction detection, path traversal rejection.
2. **Baseline Reproduction (`sentinel/sandbox.py`)**: Executes `tests/` inside an isolated Docker container (`--network=none --pull=never --read-only --user=65534:65534 --cap-drop=ALL --security-opt=no-new-privileges --memory=256m --pids-limit=64`) to confirm failure (`BASELINE: FAIL`).
3. **Candidate Generation (`sentinel/ai_backend.py`)**: Uses `LiveProvider` (Google Gemini `gemini-3.1-flash-lite` or OpenAI over strict `CERT_REQUIRED` TLS + `x-goog-api-key` header) or `LocalProvider` (loopback Ollama), or deterministic `FixtureProvider` at `$0`.
4. **Policy & Deduplication Gate (`sentinel/patch_policy.py`, `agent.py`)**: Rejects protected test edits, AST bypass vectors (aliases, `eval`, `exec`, `subprocess`, `socket`, `builtins`, `importlib`, `getattr`, `__subclasses__`, `os.environ`), literal secrets (`contains_secret`), and identical failed candidates (`DUPLICATE_CANDIDATE`).
5. **Independent Behavioral Challenge (`sentinel/agent.py`, `fixtures.py`)**: After visible tests pass, executes unseen behavioral assertions (`tests/test_independent_challenge.py`, withheld from the initial model context) in a fresh Docker container across all 11 staged scenarios or custom `--challenge-file`. False-Green repairs trigger `FALSE_GREEN_REJECTED` feedback and retry cleanly.
6. **Kill Switch & Accounting (`sentinel/kill_switch.py`, `state_store.py`)**: SQLite preflight budget reservations + cooperative `KILL_SWITCH` file / active container termination.
7. **Evidence & Human Boundary (`sentinel/tracer.py`, `verify_passport.py`, `publication.py`)**: Exports SHA-256 hash-chained `audit.jsonl` + `passport.json` (`SHADOW_ONLY`). External branch/draft PR creation strictly requires explicit `PUBLISH DRAFT` confirmation on a dedicated `owner/sentinelpatch-test` sandbox.

| Component | Role |
|---|---|
| `sentinel/agent.py` | Bounded triage, deduplication, feedback retries, hidden challenger & verdict loop |
| `sentinel/jobs.py` | Single active dashboard job, lifecycle store, read-only & fixture CI orchestration |
| `sentinel/ai_backend.py` | `FixtureProvider` ($0), `LocalProvider` (Ollama), and `LiveProvider` (Gemini/OpenAI) |
| `sentinel/sandbox.py` | Docker `--network=none` container runner (`sentinelpatch-runner:local`) & local fixture verification |
| `sentinel/patch_policy.py`, `quarantine.py` | Scope enforcement, alias-aware AST safety guard, secret blocking & Trap-Pack input screening |
| `sentinel/kill_switch.py`, `state_store.py` | Cooperative halt, active container removal, attempt cap, SQLite budget reservation |
| `sentinel/tracer.py`, `verify_passport.py` | SHA-256 hash chain, independent challenge verification & passport consistency check |
| `ci_trigger_demo.py`, `sentinel/publication.py` | Unattended CI failure watcher (`--live-model` / `--local-model`) & draft PR human gate |

## Models & permissions
- **Zero-budget default (`AUTHORED_FIXTURE`)**: Requires zero API keys or external accounts.
- **Hosted AI opt-in (`LIVE_AI`)**: Requires `SENTINEL_ENABLE_LIVE_AI=1`, provider key (`GEMINI_API_KEY` or `OPENAI_API_KEY`), conservative token pricing, positive `SENTINEL_APP_BUDGET`, and explicit operator confirmation. Test runs with `gemini-3.1-flash-lite` cost `< $0.001` per scenario.
- **No silent merge**: SentinelPatch never pushes directly to `main` or auto-merges PRs.

## Honest limitations
- Scoped to Python `src/` + `tests/` (`unittest`) repositories (multi-language `pytest`/JS/Go runners are future work).
- `independent_challenge_for()` provides built-in unseen assertions for all 11 staged demo cases; arbitrary `--live-workspace` repositories can supply custom hidden assertions via `--challenge-file`.
- Official organizer Trap Pack inputs must be evaluated separately (`python trap_pack_suite.py --external <path>`) once downloaded; historical competition eligibility clarification rests with hackathon organizers.
