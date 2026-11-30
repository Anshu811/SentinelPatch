# V3.9 — autonomy and reliability review update

This is an independent prototype upgrade based on V3.8 Documentation Review. It is not a determination of Agentware eligibility. Historical pre-event code and evidence remain in this project; obtain organizer permission before reuse in a competition submission.

## Changes

- Candidate identity hashes prevent executing identical rejected candidates again. Duplicate proposals consume an attempt, but no additional sandbox test is started.
- Bounded repair feedback communicates previous outcomes and sanitized failure summaries. Each proposal remains relative to the original source.
- Candidate workspace integrity is checked after unsuccessful tests as well as successful tests.
- For staged calculator and discount cases only, the Docker model workflow runs separately authored challenge tests in a fresh workspace. These assertions are kept out of the initial model context. A failed challenge prevents candidate approval and provides feedback for the next bounded attempt. Infrastructure errors terminate as unverified. This is not general behavioral proof or hidden-test security isolation.
- The standalone passport verifier checks the challenge-pass record and matching audit event when challenge evidence is required. It verifies internal consistency, not authenticity.
- The existing CI polling CLI supports an explicit `--local-model` option. It retains the exact authorized synthetic calculator repository, clean main/commit validation, read-only GitHub operations, and duplicate run detection. The default fixture mode is unchanged. Model mode is a preview only; no PR publication. Requires Docker and an already installed trusted loopback-only local model with cloud disabled. No fallback or automatic model installation.
- The GUI already dispatches the staged model jobs; challenge evidence is recorded in the exported passport, not a new dedicated visualization. Other scenarios retain the original tests.

## Architectural references (inspiration, not imported agent implementations)

- mini-SWE-agent: https://mini-swe-agent.com/latest/ — bounded execution loops.
- OpenHands: https://github.com/OpenHands/benchmarks — reproducible evaluation.
- Anthropic: https://www.anthropic.com/engineering/building-effective-agents — evaluator-optimizer pattern.

## Verify locally

From the project directory with Python configured:

```
python -m unittest discover -s tests -p test_v39.py -v
python -m unittest discover -s tests -v
```

For existing Docker staging configuration, run `call LOCAL_SETUP.cmd` (if it exists and has correct paths). Use the existing dashboard and select a supported staged calculator or discount model run only with an authorized configured model. Export the passport and inspect `independent_challenges`. The existing GUI does not have a new challenge-specific view.

For the optional read-only synthetic CI preview, run the CLI with the already authorized checkout and remote, and the name of an already installed local model. Example Windows CMD syntax (replace the placeholders):

```
python ci_trigger_demo.py --repo PATH_TO_YOUR_TEST_REPO --remote OWNER/sentinelpatch-test --watch --local-model MODEL_NAME
python ci_trigger_demo.py --repo PATH_TO_YOUR_TEST_REPO --remote OWNER/sentinelpatch-test --watch --live-model
```

This route requires the actual local/remote main to match the exact calculator fixture and an eligible failed CI event. An already recorded event will not be replayed. No paid provider or publication is required. Do not expose tokens or use another person's account.

## Limitations

Docker, local model inference, live GitHub polling and official Trap Pack have not been executed in the upgrade environment. New integration tests use scripted providers and runners, not actual AI or Docker. The independent discount assertion experiment uses only fixed benign authored code in local subprocesses; see `evidence/v39_false_green_authored.json`. The pre-existing `local_staged` mode is unisolated; do not use it for generated or untrusted code. The official Trap Pack remains unavailable. No judge score or award is guaranteed. No video recorded.

## Verification in the upgrade environment

- Full suite: 108 tests passed in 52.713 seconds; no failures or skips.
- Five new scripted tests are included in that count.
- Authored discount experiment: both candidates pass the visible test; independent tests reject constant-return candidate and accept the correct authored candidate.
- No Docker, Ollama or live GitHub operations were run.
