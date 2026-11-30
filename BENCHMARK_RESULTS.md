# Measured fixture benchmark

AUTHORED_FIXTURE (not AI; local trusted tests, not Docker)

Verified: 11/11 | mean: 0.394 s | median: 0.391 s

Quarantine fixture: BLOCKED. No paid model calls.

| Case | Baseline | Verification | Outcome | Seconds |
|---|---|---|---|---:|
| calculator | FAIL | PASS | VERIFIED_CANDIDATE | 0.422 |
| boundary | FAIL | PASS | VERIFIED_CANDIDATE | 0.375 |
| empty_average | FAIL | PASS | VERIFIED_CANDIDATE | 0.406 |
| validation | FAIL | PASS | VERIFIED_CANDIDATE | 0.407 |
| return_value | FAIL | PASS | VERIFIED_CANDIDATE | 0.39 |
| normalize | FAIL | PASS | VERIFIED_CANDIDATE | 0.407 |
| list_filter | FAIL | PASS | VERIFIED_CANDIDATE | 0.375 |
| parse | FAIL | PASS | VERIFIED_CANDIDATE | 0.375 |
| discount | FAIL | PASS | VERIFIED_CANDIDATE | 0.391 |
| multi_file | FAIL | PASS | VERIFIED_CANDIDATE | 0.391 |
| multi_file_edit | FAIL | PASS | VERIFIED_CANDIDATE | 0.39 |

Live AI and Docker were not executed. This benchmark verifies orchestration with authored fixes; it does not estimate autonomous repair success on unseen repositories. Timings are specific to the test machine.
Reproduce: `python benchmark.py`.
