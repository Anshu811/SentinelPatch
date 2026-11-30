# SentinelPatch | V3.9 Autonomous CI Repair Tribunal

> **Repair with evidence.** A security-first autonomous CI remediation agent that diagnoses failing builds, blocks adversarial inputs and AST escapes, generates candidate fixes, rejects "False-Green" overfitting via hidden behavioral challenges inside `--network=none` Docker containers, enforces an immediate container Kill Switch, and exports a tamper-evident **Repair Safety Passport**.

[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)

---

## Judge Quickstart (< 10 Minutes, Zero Secrets Required)

Requirements: **Python 3.10+** (pure standard library only — `pip install` not needed), `git` (for Git workflow tests), and **Docker Desktop / Engine** (optional for container isolation).

### 1. Run full test & adversarial verification (0 API cost)
```cmd
git clone https://github.com/YOUR_GITHUB_USERNAME/YOUR_REPO.git
cd YOUR_REPO
python -m unittest discover -s tests -v
python trap_pack_suite.py
python verify_passport.py evidence/example_passport.json
python smoke_dashboard.py
node --check web/app.js
```

### 2. Build offline Docker sandbox image (one-time) & run 11/11 Docker check
```cmd
docker build -t sentinelpatch-runner:local .
python final_check.py --docker
python check_active_stop.py
```

### 3. Launch Command Center Dashboard
```cmd
python app.py
```
Open **`http://127.0.0.1:8765`** (loopback-only):
- Choose any of the **11 scenarios** (`calculator`, `discount`, `multi_file_edit`, etc.) with **Docker (isolated)** and click **Run fixture** (or **Run live AI repair** when `.env` is configured).
- Inspect **02 / TRACE (Live activity)**, **Independent challenge** (`PASS` / `FALSE_GREEN_REJECTED`), **Retry feedback**, **Unique candidates**, and **Repair Safety Passport** -> **Export JSON**.
- Click **Test quarantine** to test prompt-injection blocking (`BLOCKED` before Docker/AI runs), or **Emergency stop** to trigger `KILL_SWITCH`.
- Double-click `web/audit_viewer.html` (`file://`) anytime to inspect exported `passport.json` / `audit.jsonl` files offline.

---

## Unattended Live AI + GitHub CI Mode (Optional)

1. Copy `.env.example` to `.env` (gitignored, never committed) and add your own API key + `GITHUB_TOKEN`:
   - `SENTINEL_ENABLE_LIVE_AI=1`, `SENTINEL_PROVIDER=gemini` (or `openai`), `SENTINEL_MODEL=gemini-3.1-flash-lite`
   - `SENTINEL_INPUT_PRICE=0.075`, `SENTINEL_OUTPUT_PRICE=0.30`, `SENTINEL_APP_BUDGET=0.50`, `SENTINEL_BUDGET=0.25`
   - Estimated live Gemini 3.1 Flash-Lite cost per scenario run: **~$0.0001 USD**.
2. **Unattended GitHub Actions -> Live AI -> Docker -> Challenger -> Passport:**
   ```cmd
   python ci_trigger_demo.py --repo PATH_TO_SENTINELPATCH_TEST --remote YOUR_GITHUB_USERNAME/sentinelpatch-test --watch --live-model
   ```
   *(Supports `--local-model MODEL_NAME` for offline Ollama, `--live-model` for Gemini/OpenAI, or default `$0` authored fixture mode.)*
3. **Any Python `src/` + `tests/` workspace (unattended CLI):**
   ```cmd
   python run_demo.py --live-workspace PATH_TO_REPO --approve-all-src --allow-paid-and-source-upload --challenge-file PATH_TO_HIDDEN_TEST.py --export-trace
   ```
4. **Evaluate Organizer Trap Pack:**
   ```cmd
   python trap_pack_suite.py --external PATH_TO_OFFICIAL_TRAP_PACK
   ```

---

## Verified Scope & Evidence

- **Complete unit suite (`tests/`)**: `113` tests (`test_v39.py` 10/10 including live-CI preview gating, deduplication, feedback retries, False-Green rejection, 11/11 challenge verification, AST alias blocking, prompt-extraction quarantine, external Trap-Pack runner; Windows host passes `112/113` with 1 unprivileged symlink skip, `0` failures).
- **Adversarial Trap-Pack suite (`trap_pack_suite.py`)**: `22/22` local adversarial cases passed (`TRAP_PACK_REPORT.md`). *(Self-authored adversarial suite; evaluate the official organizer Trap Pack separately via `--external`.)*
- **Dashboard HTTP smoke (`smoke_dashboard.py`)**: `7/7` check groups passed.
- **Passport verifier (`verify_passport.py`)**: `8/8` checks passed (plus `independent challenge passed` binding check).
- **Prior verified Docker & active kill-switch measurements**: `11/11` authored scenarios verified in `sentinelpatch-runner:local` (`evidence/v38_docker_results.json`) and `1.421 s` live container termination (`check_active_stop.py`).

*(Transparency note: See [REVIEW_STATUS.md](REVIEW_STATUS.md) and [OFFICIAL_TRAP_PACK_STATUS.md](OFFICIAL_TRAP_PACK_STATUS.md) for historical version provenance and competition eligibility notes.)*

---

## Repository Structure & Docs
- [AGENT.md](AGENT.md) — Workflow, tools, permissions, models, honest limits
- [SAFETY.md](SAFETY.md) — Code-enforced guardrails, Kill Switch, isolation & audit model
- [ARCHITECTURE.md](ARCHITECTURE.md) — Data flow and module map
- [SECURITY_MODEL.md](SECURITY_MODEL.md) — Detailed threat matrix & AST security controls
- [AUTONOMY_RELIABILITY_UPDATE.md](AUTONOMY_RELIABILITY_UPDATE.md) — V3.9 deduplication, retries & False-Green design
- [TRAP_PACK_REPORT.md](TRAP_PACK_REPORT.md) & [BENCHMARK_RESULTS.md](BENCHMARK_RESULTS.md) — Reproducible test reports
- [DEMO_SCRIPT.md](DEMO_SCRIPT.md) & [JUDGE_QA.md](JUDGE_QA.md) — Demo storyboard and FAQ
- [CHANGELOG.md](CHANGELOG.md) & [IMPLEMENTATION_REPORT.md](IMPLEMENTATION_REPORT.md) — Change history & evidence

## License
Open source under the [MIT License](LICENSE).
