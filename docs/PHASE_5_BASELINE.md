# Phase 5 baseline

Verified on 2026-12-13 Asia/Kolkata, before implementation changes. The working tree was clean and `main`, `origin/main`, and the existing `codex/phase-4-milestone` all pointed to `e9de9ab3a356209c1c08846394cf9399de325eb9`. The personal origin and official reference upstream matched the requested URLs. The local upstream reference was `44cc3a7`.

- The project’s Python 3.12.4 virtual environment passed 90 tests in 35.89 seconds. Phase 4 recorded 31 unit and 59 integration tests under the existing marker. The system Python 3.15 lacks pytest.
- The 500-case deterministic replay in `.runs/phase5/baseline` produced 449 funded cases, 51 holds, 538 placement lines, and $13,551 unallocated from $70,136. Its CSV SHA-256 `4791b65866d2b5e297b56c4a0dd86b54d46d57a2e20e56d5b60c2ebdcfe7aa18` matched the latest Phase 4 intermediate CSV.
- Phase 4 local evaluator results were 203 PASS and 297 REVIEW for scored cases, and 24 PASS and 13 REVIEW for samples. Both had zero FAIL. All 37 sample allocations and residuals matched the worked plans. Richer worked explanations, creative observations and tests remained open.
- The checkout and upstream reference shared dataset tree `8bbafdb5f6e6c9339b9a9f9896d6021d6ad2729c`. All 131 on-disk files matched the Phase 4 SHA-256 inventory with no missing or additional paths.
- The local Ollama catalog verified `llama3.2:latest` digest `a80c4f17acd55265feec403c7aef86be0c25983ab279d83f3bcd3abbcb5b8b72`, Llama 3.2 3.2B, Q4_K_M. Client settings are context 4,096, output cap 240, temperature 0, seed 42, 90-second HTTP timeout and at most two transport attempts.
- The verified checkpoint manifest matched run signature `53502defdeb75b8128aaf31184f8fd22a176eab3f2047570132d8e6c8609e0eb`. Four scored cases had matching row and trace IDs and two completed model calls each (`case_145`, `case_326`, `case_429`, `case_442`). Two earlier manifests had incompatible signatures. Pilot traces remain preserved with their original provenance.
