# Three-minute demo (V3.9 Autonomous CI Repair Tribunal)

**0:00–0:20 | The Real Problem.** Developers waste hours reproducing failed CI builds and reviewing questionable fixes. Worse, naive AI coding agents often pass only the visible tests ("False Green") or introduce dangerous code. SentinelPatch is an unattended **Repair Tribunal** that proves every patch before human approval.

**0:20–1:25 | Unattended CI Trigger -> Live AI -> Docker -> Challenger.**
Show a failing GitHub Actions run (or run `python ci_trigger_demo.py --watch --live-model` / click **Run live AI repair** with **Docker (isolated)** without touching inputs mid-run).
Point out **02 / TRACE (Live activity)**:
1. `QUARANTINE: PASS` (blocks prompt injections/ANSI/Unicode attacks before any container runs)
2. `BASELINE: FAIL` (reproduces the real bug inside `--network=none --read-only` Docker)
3. `REPAIR_ATTEMPT` -> `PATCH_POLICY: PASS` (AST alias check & credential scan pass) -> `VERIFICATION: PASS`
4. `INDEPENDENT_CHALLENGE` (hidden behavioral tests withheld from the model catch False-Green fixes via `FALSE_GREEN_REJECTED`, pass sanitized `retry_feedback`, skip duplicate candidates, and reach `VERIFIED_CANDIDATE`).

**1:25–1:55 | Repair Safety Passport & Guardrails.**
Show the **04 / REVIEW — Repair Safety Passport**: `100%` evidence coverage across all 7 factors (including `independent challenge passed`), `Unique candidates`, `Retry feedback`, candidate diff, estimated cost (`~$0.0001`), and `SHADOW_ONLY` human boundary (`Approve & create draft PR` remains code-gated until explicit `PUBLISH DRAFT`). Export `passport.json` / show `traces/`.

**1:55–2:30 | Active Kill Switch & Trap Pack Defense.**
Show `python check_active_stop.py` (or **Emergency stop** on dashboard): active container halted + removed (`1.421 s` recorded), zero `candidate.diff` written. Click **Test quarantine** (`BLOCKED` in `0.015 s`), and cite `22/22` local adversarial checks + `113` unit tests.

**2:30–3:00 | Honest Scope & Close.**
Note Python `src/` + `tests/` scope cleanly, highlight the clean offline judge run (`python app.py` / `python final_check.py --docker`), and conclude: *"A passing test is not permission to ship — SentinelPatch makes autonomous AI repairs verifiable, stoppable, and safe to leave unattended."*
