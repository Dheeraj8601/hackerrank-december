# Final live execution

Verified the full local Ollama digest `a80c4f17acd55265feec403c7aef86be0c25983ab279d83f3bcd3abbcb5b8b72` for `llama3.2:latest`. Llama 3.2 3.2B Q4_K_M ran on CPU with context 4,096, output cap 240, temperature 0 and seed 42. The HTTP timeout was 90 seconds per attempt, with at most two transport attempts.

- Phase 5 source inference started `2026-12-13T07:08:45.1455608+05:30` and stopped `2026-12-13T07:31:42.8463593+05:30` (Asia/Kolkata), elapsed 23.0 minutes. The run was interrupted at the session checkpoint, before completion. New completed-case latency ranged from 22.70 to 160.41 s, median 30.21 s. Phase 4 estimated roughly 6.9 CPU hours for 500 serial cases, and completing that run in this session was impractical.
- **28 of 500** scored cases had verified completed live inference. **4** came from the compatible Phase 4 checkpoint manifest. **24** completed in Phase 5. Original source traces and checkpoints are retained in `.runs/phase5/live/`.
- **472** did not have complete live results and used the explicitly enabled deterministic decision path. All requests outside the table below followed that path. **3** recorded failed attempts are listed below and preserved as `prior_attempt` in the corresponding scored traces. Cases without that field lacked a completed live request and recorded a deterministic-only decision.
- The compatible Phase 4 manifest signature was `53502defdeb75b8128aaf31184f8fd22a176eab3f2047570132d8e6c8609e0eb`. Each reused record matched its case ID, model label, two completed call records and validated structured reading. Earlier incompatible checkpoint sets were retained separately. Final assembly recomputed rows with current evidence and rules and reused the original model readings. The model supplied neither financial arithmetic nor approvals.
- Seven successful live readings had mislabeled descriptive phrases or signed price references as ad restrictions. The final interpretation applies the source-backed rules and preserves the original hints in the traces. Regression tests cover all seven requests.

| Case | Live provenance | Inference case latency (seconds) | Final decision status |
| --- | --- | ---: | --- |
| `case_37` | Phase 5 inference | 160.41 | accepted |
| `case_38` | Phase 5 inference | 54.03 | accepted |
| `case_41` | Phase 5 inference | 52.65 | accepted |
| `case_43` | Phase 5 inference | 64.54 | accepted |
| `case_44` | Phase 5 inference | 38.95 | accepted |
| `case_46` | Phase 5 inference | 27.59 | accepted |
| `case_47` | Phase 5 inference | 58.94 | accepted |
| `case_48` | Phase 5 inference | 26.46 | accepted |
| `case_49` | Phase 5 inference | 26.61 | accepted |
| `case_50` | Phase 5 inference | 30.31 | accepted |
| `case_52` | Phase 5 inference | 30.12 | insufficient |
| `case_54` | Phase 5 inference | 29.50 | accepted |
| `case_57` | Phase 5 inference | 26.91 | accepted |
| `case_58` | Phase 5 inference | 27.50 | accepted |
| `case_59` | Phase 5 inference | 28.43 | accepted |
| `case_60` | Phase 5 inference | 43.03 | accepted |
| `case_61` | Phase 5 inference | 23.60 | insufficient |
| `case_62` | Phase 5 inference | 36.31 | accepted |
| `case_64` | Phase 5 inference | 46.51 | insufficient |
| `case_65` | Phase 5 inference | 24.30 | accepted |
| `case_67` | Phase 5 inference | 22.70 | accepted |
| `case_68` | Phase 5 inference | 28.97 | accepted |
| `case_70` | Phase 5 inference | 60.06 | accepted |
| `case_71` | Phase 5 inference | 83.35 | insufficient |
| `case_145` | Phase 4 checkpoint | 56.09 | accepted |
| `case_326` | Phase 4 checkpoint | 80.81 | accepted |
| `case_429` | Phase 4 checkpoint | 26.79 | insufficient |
| `case_442` | Phase 4 checkpoint | 78.74 | accepted |

## Recorded failures

- `case_36` — ModelError, 180.02 s, 1 recorded model calls.
- `case_55` — ValueError, 38.80 s, 1 recorded model calls.
- `case_63` — ValueError, 49.88 s, 1 recorded model calls.

The interrupted in-flight case was excluded from the live count and should be retried in any continuation. The packaged scored traces record a status for all 500 cases. The usage report counts tokens from the recorded model calls and marks unavailable counts as unknown.
