# Phase 5 submission readiness

**Submission-ready with documented limitations.** The CSV and code archive passed reproduction and local validation. The final transcript archive includes three genuine Codex session exports, including the completed Phase 5 implementation and publication history.

| Check | Result |
| --- | --- |
| Scored output | 500 unique scored cases, exact eight-column header, five JSON arrays of objects per case |
| Rollout | 460 funded, 40 held, 549 placement lines, $58,120.00 allocated, $12,016.00 unallocated |
| Ollama | 28 completed live results used. 24 new in Phase 5 and 4 resumed. 472 deterministic fallback decisions, including 3 recorded unsuccessful live attempts |
| Review of 34 holds | 8 funded after served-window proof, 3 funded after catalog or creative proof, 2 conservative holds and 21 holds with insufficient evidence |
| Trace evaluator | 200 PASS, 300 REVIEW, 0 FAIL on scored cases |
| Independent audit | 500 cases passed structural, evidence, financial and decision checks |
| Worked samples | 37/37 allocations and unallocated balances match. 24 PASS, 13 REVIEW, 0 FAIL |
| Tests | 109 passed, including 31 unit and 78 integration |
| Original data | 131 of 131 SHA-256 hashes matched the saved Phase 4 baseline |
| Packaging | All ZIP levels passed CRC and path checks. The 28-file code ZIP and 500-record CSV retained their recorded hashes. The transcript has two root entries and three validated session exports. Credential pattern scans passed |
| Official scoring | No official evaluator score was obtained |

See the [34-case review](FINAL_HELD_CASE_REVIEW.md), [live execution report](FINAL_LIVE_EXECUTION.md), [independent output audit](FINAL_OUTPUT_AUDIT.md), and [package and trace inventory](SUBMISSION_PACKAGE_MANIFEST.md). Some creative judgments and case-specific comparisons still require manual review. The full 500-case live inference pass remains incomplete. The final run uses the conservative fallback path for all cases without completed inference.

| Artifact | Bytes | SHA-256 |
| --- | ---: | --- |
| `code.zip` | 335,071 | `2c646ab0781353aa81d80945056727ad07320eb88a246953e0a9132f9d090544` |
| `output.csv` | 2,781,769 | `4d1d22b63eecb921fddf566312a9ae0ef26c24715d0a8d80a0eca3c7a9bb88ca` |
| `chat_transcript.zip` | 3,036,166 | `82eade87daf6b5b4584c1463c1fb9e28b0e9623502274406b2797a65002f991e` |

The local checkout is on `main` at published implementation commit `b143cd6d6319e211704ab69702788112d0e3df6f`. Generated files, logs, staged rollouts and checkpoints are ignored. This packaging update changed the local transcript and the two verification reports. No Git commit, push, or submission upload occurred during transcript completion.
