# Live Ollama evaluation

The application verified `llama3.2:latest` through the local Ollama catalog before running. The pinned SHA-256 digest is `a80c4f17acd55265feec403c7aef86be0c25983ab279d83f3bcd3abbcb5b8b72`. The model ran with a 4,096-token context on 100% CPU. Ollama showed a 2.6 GB loaded runner.

| Pass | Released case executions | Funded | Evidence holds | Processing fallbacks | Sum of case times |
| --- | ---: | ---: | ---: | ---: | ---: |
| Initial representative pilot | 11 | 3 | 6 | 2 | 545.40 s |
| First checkpointed retest | 5 | 3 | 1 | 1 | 142.26 s |
| Second checkpointed retest | 6 | 4 | 1 | 1 | 169.70 s |
| Verified code | 4 | 3 | 1 | 0 | 242.43 s |

Those are 26 live executions across 13 distinct released case IDs. The additional synthetic case withheld both CHAGEE contribution notes in memory and left the released files intact. It held the budget, with a 66.65-second case time. Actual request traces and timing data are under `.runs/phase4/pilot/`, `.runs/phase4/live/`, `.runs/phase4/live-final/`, `.runs/phase4/live-verified/` and `.runs/phase4/live-missing-finance/`.

The initial pilot covered all three objectives, a first-attempt routing floor, signed whole-order contribution, competing fixed offers and clearance holds. Its mean case time was 49.58 seconds, with a range of 23.52–85.31 seconds. That implies roughly 6.9 hours for 500 serial cases at the pilot mean. This estimate varies with CPU contention, generated response length and cache temperature. In the final four-case run the eight individual Ollama calls took 12.84–56.29 seconds, with a median of 25.95 seconds during concurrent replay and testing. The full 500-case live run remains outstanding.

The live pilot exposed unanchored or mislabeled hints. In the verified run:

- `case_145` funded the signed Nike reservation after normalizing the anchored product and market references. The calculated contribution and offer credit came from the source rows.
- `case_442` funded a signed Starbucks offer using the recorded bundle and secondary counts.
- `case_326` funded the scheduled-preview copy after verifying the wording and checklist in the catalog.
- `case_429` held the full Stripe budget because both first-attempt rates fell below the required floor despite passing the separate zero-misroute check.

The local runs recorded 50 model calls across 27 actual case executions, including retests and the synthetic fixture. Ollama reported 15,944 input tokens and 2,197 output tokens, totaling 18,141, or about 672 per execution. Hosted inference cost was $0. Local CPU and electricity costs were unmetered.

Run the remaining cases with the same code and inputs. The verified directory already contains checkpoints for four scored cases. A repeat invocation over the four IDs resumed all four without new inference.

```powershell
.\.venv\Scripts\python.exe code/main.py --checkpoint --directory .runs/phase4/live-verified
.\.venv\Scripts\python.exe code/evaluation/main.py .runs/phase4/live-verified
```

A changed code or dataset signature requires a fresh directory. Case failures are recorded and remain eligible for retry on a subsequent invocation. Review content-sensitive decisions and generate the full-run token and cost report from the run that produces the eventual submission CSV.
