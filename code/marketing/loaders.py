import csv
import json
import re
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path

from . import models as m

TABLES = {
    "case_scopes": m.Market,
    "ads": m.Advertisement,
    "delivery_report": m.DeliveryRecord,
    "ad_limits": m.AdLimit,
    "outcome_reports": m.OutcomeReport,
    "secondary_reports": m.SecondaryMetricReport,
    "ab_tests": m.ABComparison,
    "video_segment_metrics": m.Segment,
}


@contextmanager
def readonly(path: Path):
    if not path.is_file():
        raise FileNotFoundError(path)
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA query_only=ON")
        yield db


def read_table(root, table):
    model = TABLES[table]
    path = root / (table + ".sqlite")
    with readonly(path) as db:
        if [r[0] for r in db.execute("PRAGMA integrity_check")] != ["ok"]:
            raise ValueError(f"{path}: integrity failure")
        keys = sorted((r["pk"], r["name"]) for r in db.execute(f"PRAGMA table_info({table})") if r["pk"])
        if not keys:
            raise ValueError(f"{path}: missing table or primary key")
        rows = {}
        for row in db.execute(f"SELECT * FROM {table}"):
            key = "/".join(row[k] for _, k in keys)
            if key in rows:
                raise ValueError(f"{path}: duplicate {key}")
            try:
                rows[key] = model.model_validate(dict(row))
            except ValueError as exc:
                raise ValueError(f"{path} {key}: {exc}") from exc
        return rows


def read_csv(path, model=m.MarketingRequest):
    rows = {}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        fields = reader.fieldnames or []
        if set(fields) != set(model.model_fields) or len(fields) != len(set(fields)):
            raise ValueError(f"{path}: unexpected headers {fields}")
        for row in reader:
            try:
                if None in row or None in row.values():
                    raise ValueError("malformed row")
                values = {k: json.loads(v) if k.endswith("_json") else v or None
                          for k, v in row.items()}
                record = model.model_validate(values)
                if record.case_id in rows:
                    raise ValueError(f"duplicate {record.case_id}")
                rows[record.case_id] = record
            except ValueError as exc:
                raise ValueError(f"{path} line {reader.line_num}: {exc}") from exc
    return rows


def briefs(root):
    result = {}
    for path in (root / "campaign_briefs").glob("*.md"):
        text = path.read_text(encoding="utf-8")
        ids = re.findall(r"`(campaign_\d+)`", text)
        if len(ids) != 1 or ids[0] in result:
            raise ValueError(f"{path}: ambiguous campaign {ids}")
        result[ids[0]] = m.CampaignBrief(
            campaign_id=ids[0], path=path.relative_to(root).as_posix(), text=text
        )
    return result
