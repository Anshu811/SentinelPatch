# Judge questions (V3.9)

**How is SentinelPatch different from a standard AI coding bot?**
Standard bots generate a patch and trust visible tests. SentinelPatch acts as a **Repair Tribunal**: it screens inputs for Trap-Pack attacks, reproduces the failure in a read-only `--network=none` Docker container, rejects identical candidates and unsafe AST patterns (even aliased imports or `getattr`), challenges passing repairs against **unseen independent behavioral assertions** withheld from the AI prompt, feeds failure summaries back into bounded retries, and halts/removes live containers on command.

**Is it using real AI or hardcoded fixtures?**
Both modes exist cleanly by design: by default with no `.env` budget, tests and demos run deterministic `AUTHORED_FIXTURE` repairs at `$0` so judges can verify every safeguard offline. When opted into `.env` (`SENTINEL_ENABLE_LIVE_AI=1`, API key, positive `SENTINEL_APP_BUDGET`), `LiveProvider` (Gemini 3.1 Flash-Lite / OpenAI) and `LocalProvider` (Ollama) execute genuine repairs via `app.py`, `run_demo.py`, and `ci_trigger_demo.py --live-model`, gated by SQLite budget ceilings and `ELEVATED` human review.

**Why does SentinelPatch stop at a candidate / Draft PR instead of auto-merging?**
Passing unit tests is incomplete evidence. Code-enforced guardrails forbid pushes to `main` and require explicit `PUBLISH DRAFT` approval on a dedicated `sentinelpatch-test` sandbox — earning the Guardrails safety invariant cleanly.

**How does the False-Green Independent Challenger work?**
`tests/test_independent_challenge.py` holds unseen behavioral assertions (`independent_challenge_for()` across all 11 staged cases, or `--challenge-file` for custom workspaces). It is excluded from `context['source']`, injected only into a fresh Docker verification workspace after visible tests pass, and logs `FALSE_GREEN_REJECTED` into bounded `repair_feedback` if the candidate hardcoded a narrow answer.

**How fast is the Kill Switch?**
Checked before every tool call, inside Docker startup polling, during container runs, and backed by persistent `KILL_SWITCH` file + SQLite reservation ceilings. `python check_active_stop.py` verified interrupting a live running Docker container and removing it cleanly in **1.421 seconds** (`STOP` -> `HALTED`), writing zero `candidate.diff`.

**What about the official Trap Pack?**
`trap_pack_suite.py` verifies `22/22` self-authored adversarial cases (emails, web pages, voice transcripts, Unicode zero-width/NFKC, ANSI, AST alias injection, prompt-extraction attempts, credential leaks). Organizer-supplied packs run cleanly via `python trap_pack_suite.py --external <path>` (`OFFICIAL_TRAP_PACK_STATUS.md`).

**What are the real limits?**
Scoped to Python `src/` + `tests/` (`unittest`) repositories, single-operator loopback dashboard (`127.0.0.1:8765`), and local JSONL audit checkpoints without remote KMS anchoring.
