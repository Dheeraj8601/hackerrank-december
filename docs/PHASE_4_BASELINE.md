# Phase 4 baseline

Measured against commit `d0c14a7589b10639a05332b3fdf442ce552acefa` on `main`, before edits. The Python 3.12 environment passed 79 tests in 28.27 seconds (28 unit and 51 integration by the repository's marker). Deterministic CLI runs processed the original scored and sample datasets with the real media inspector. The baseline CSVs and traces are preserved locally under `.runs/phase4/baseline/`.

| Objective | Cases | Funded | Full holds | Placement lines | Budget | Allocated | Unallocated |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Cost per outcome | 418 | 371 | 47 | 452 | $58,916 | $46,726 | $12,190 |
| Maximum confirmed outcomes | 30 | 28 | 2 | 32 | $3,910 | $3,278 | $632 |
| Net value | 52 | 47 | 5 | 51 | $7,310 | $6,191 | $1,119 |
| Total | 500 | 446 | 54 | 535 | $70,136 | $56,195 | $13,941 |

The generated CSV passed the published eight-column schema and had 500 unique scored IDs, five JSON arrays of objects per record, and no budget reconciliation errors. Trace statuses were 446 accepted and 54 insufficient. Zero processing fallbacks and zero validator rejections were recorded. The sample run returned 35 funded plans and two holds. All 37 allocation maps and numeric unallocated balances agreed with the worked outputs.

A separately instrumented pass over the same 500-case `process` entry point took 22.60 seconds including 1.20 seconds for source loading and excluding CSV serialization. Mean case processing was 42.8 ms. The slowest case was `case_71` at 6.88 seconds. Source-media inspection took 19.46 seconds over 763 asset lookups, including 698 cache hits across 65 decoded assets (91.5% hit rate). These measurements describe one local run with a cold application cache.

Historical cost, qualifying counts and net values refer to different events and observation windows. Summing those figures across clients would obscure their meaning. Budget coverage is directly comparable across runs. Rollout yield is a planning assumption. This baseline used zero model calls and gives no evidence of live model behavior or official scoring.
