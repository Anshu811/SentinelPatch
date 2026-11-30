# Pitch deck outline (6 slides — V3.9)

1. **SentinelPatch — Repair with evidence.** Zero-dependency Python + Docker autonomous CI remediation agent built for the Developer Workflow track.
2. **Problem:** Triaging failed CI consumes engineering time, while naive autonomous PR bots fall for prompt injections, leak credentials, or produce "False-Green" patches that only satisfy weak visible tests.
3. **Solution (The Repair Tribunal):** Unattended trigger -> Trap-Pack quarantine -> `--network=none` Docker reproduction -> AI patch (`Gemini` / `OpenAI` / `Ollama` / `$0` fixture) -> alias-aware AST & secret gate -> SHA-256 deduplication -> hidden Independent Behavioral Challenge -> bounded counterfactual retry -> SHA-256 Safety Passport -> human-gated draft PR.
4. **Differentiator:** Hidden independent behavioral challenger (False-Green detection across 11 scenarios), active container Kill Switch (`1.421s` verified container removal), strict `CERT_REQUIRED` TLS + AST safety, and SQLite budget accounting in pure Python stdlib.
5. **Measured results (V3.9):** `113` unit tests (`test_v39.py` 10/10; Windows `112` pass + 1 symlink skip, `0` fail), `22/22` local adversarial Trap-Pack checks, `7/7` dashboard HTTP smoke checks, `8/8` passport consistency checks, `11/11` Docker fixture verification, and `1.421s` live Kill Switch proof.
6. **Roadmap:** Multi-language test runners (`pytest`, Node, Go), remote KMS audit checkpoint anchoring, and broader repository PR workflows.

Honest disclosure: Distinguish verified authored/mocked benchmarks from unmocked external runs and never claim general autonomous accuracy outside Python `src/` + `tests/` workspaces.
