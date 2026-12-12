# Using the Phase 1 archive

From the checkout root in PowerShell with Python 3.12 installed:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r code/requirements.txt
python -m pytest -v
$env:PYTHONPATH = "code"
python -c "from marketing.tools import Tools; t=Tools(); print(t.get_case_scope('case_01')[0].model_dump_json())"
```

Pass a dataset directory to Tools when running outside the checkout. Construct once per run. loaders.py reads UTF-8 CSV with the standard library to preserve strings and blanks, parses worked JSON arrays and indexes briefs by their embedded ID. It checks headers, duplicate keys and sample coverage. SQLite connections use mode=ro and query_only, run integrity_check and close after loading. Pydantic models reject extra fields. The archive is small enough to index typed rows in memory. No pandas or inference dependency is required.

Use t.requests[case_id].interpretation_input() for the future local llama3.2:latest interpreter. It preserves the question and structured fields, with dates and exact decimal values as strings, missing values as null. Keep worked answers separate from scored inputs. No default prices. For case_36 interpret signed unit contributions and deductions, for case_54 identify indivisible booking terms, and for case_01 separate rollout from a proposed opening test. Repeated prose cannot identify a case.

## Tools

Each leaf pairs a typed record with a reference. The reference contains the file, nullable table, source ID, campaign and applicable case, ad, scope, delivery and date fields. Static records have no reporting date. Media cite their catalog row and carry their own relative path. Use model_dump(mode="json") on leaves. Unknown IDs and invalid cutoffs raise ValueError. Empty lists indicate no matching evidence.

| Method | Result |
|---|---|
| get_client_brief, get_campaign_overview | Campaign ID to Markdown evidence or brief and catalog including peer labels |
| get_case_scope, get_case_ad_limits | All assigned scope rows including exclusions, or published and effective cap rows |
| get_delivery_performance | Direct delivery observations |
| get_outcome_reports, get_secondary_metric_reports | Visible snapshots including pending states |
| get_ab_comparisons, get_video_segments | Arm memberships or original millisecond windows |
| get_creative_details, get_creative_variants | Ads linked by visible deliveries or limits, with ad_variant_id property on variants |
| get_creative_media | Ordered media per ad, preserving repeated use |
| get_available_markets | Eligible static scopes, without implying spend capacity |
| get_market_performance | All case scopes keyed by ID, each with separate deliveries, outcomes and secondary rows |
| get_peer_evidence | Campaign-matched peer groups with null source case. Reference case is query context only. Check comparability before benchmarking. |

Case tools except get_case_scope accept an optional earlier as_of. See [date rules](TEMPORAL_VALIDATION.md). Raw tables include future records and are for validation, never direct model context.

## Media checks

Split media_path by lines under dataset/. All 88 referenced files resolved, with no orphan files. Pillow decoded 60 JPEGs and measured dimensions. The 28 MP4s passed box boundary and ftyp/moov/mdat checks, including empty free boxes. This verifies structure only. Errors are attached to MediaAsset.error. Check Tools.unreferenced separately. FFprobe and Tesseract were absent from PATH. Durations remain null without FFprobe. With it, the loader requests format duration. OCR is deferred. Future OpenCV and FFmpeg inspection should preserve original frame times and review OCR against pixels. Filenames supply no visual evidence.
