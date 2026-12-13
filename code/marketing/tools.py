"""Case-scoped evidence retrieval. No ranking or inference."""
from collections import defaultdict
from datetime import date
from hashlib import file_digest
from pathlib import Path

from . import models as m
from .loaders import TABLES, briefs, read_csv, read_table
from .media import inspect_asset


def visible(delivered, reported, cutoff, settles=None):
    if delivered is None or reported is None:
        return False
    if reported < delivered or (settles is not None and settles < reported):
        raise ValueError("conflicting report dates")
    return reported <= cutoff


def require(mapping, key):
    if key not in mapping:
        raise ValueError(f"unknown identifier {key!r}")
    return mapping[key]


class Tools:
    def __init__(self, root=Path(__file__).resolve().parents[2] / "dataset"):
        self.root = root = Path(root).resolve()
        self.media_hashes = {}
        self.scored = read_csv(root / "marketing_requests.csv")
        self.samples = read_csv(root / "sample_marketing_requests.csv")
        self.worked = read_csv(root / "sample_output.csv", m.WorkedPlan)
        if self.samples.keys() != self.worked.keys() or self.samples.keys() & self.scored.keys():
            raise ValueError("sample/scored case mismatch")
        self.requests = self.scored | self.samples
        self.briefs = briefs(root)
        self.tables = {t: read_table(root, t) for t in TABLES}
        self.index = defaultdict(lambda: defaultdict(list))
        self._validate_and_index()
        paths = {p for ad in self.tables["ads"].values() for p in ad.media_path.splitlines()}
        self.media = {p: inspect_asset(root, p) for p in sorted(paths)}
        self.unreferenced = {p.relative_to(root).as_posix() for p in (root / "media").rglob("*")
                             if p.is_file()} - paths

    def media_digest(self, source):
        if source not in self.media_hashes:
            path = (self.root / source).resolve()
            digest = None
            if path.is_relative_to(self.root / "media") and path.is_file():
                with path.open("rb") as stream:
                    digest = file_digest(stream, "sha256").hexdigest()
            self.media_hashes[source] = digest
        return self.media_hashes[source]

    def _validate_and_index(self):
        for request in self.requests.values():
            require(self.briefs, request.campaign_id)
        for ad in self.tables["ads"].values():
            require(self.briefs, ad.campaign_id)
            self.index["ads"][ad.campaign_id].append(ad)
        for market in self.tables["case_scopes"].values():
            if market.case_id:
                require(self.requests, market.case_id)
                self.index["case_scopes"][market.case_id].append(market)
        for case in self.requests:
            require(self.index["case_scopes"], case)
        for table in ("delivery_report", "ad_limits"):
            for row in self.tables[table].values():
                scope = require(self.tables["case_scopes"], row.scope_id)
                ad = require(self.tables["ads"], row.ad_id)
                if scope.case_id:
                    if self.requests[scope.case_id].campaign_id != ad.campaign_id:
                        raise ValueError(f"campaign mismatch {row}")
                    self.index[table][scope.case_id].append(row)
        for table, model in TABLES.items():
            if issubclass(model, m.Published):
                for key, row in self.tables[table].items():
                    delivery = require(self.tables["delivery_report"], row.delivery_id)
                    visible(delivery.delivery_date, row.reported_on, date.max,
                            getattr(row, "settles_on", None))
                    self.index[table][row.delivery_id].append((key, row))

    def _cutoff(self, case, as_of):
        request = require(self.requests, case)
        if as_of is None:
            return request.as_of
        day = date.fromisoformat(as_of) if isinstance(as_of, str) else as_of
        if type(day) is not date or day > request.as_of:
            raise ValueError(f"{case}: invalid cutoff {day}")
        return day

    def _evidence(self, table, key, row, case=None, delivery=None):
        campaign = self.requests[case].campaign_id if case else row.campaign_id
        anchor = delivery or row
        return m.Evidence(record=row, reference=m.EvidenceReference(
            source_database=table + ".sqlite" if table else row.path,
            source_table=table, source_id=key, campaign_id=campaign, case_id=case,
            ad_id=getattr(anchor, "ad_id", None), scope_id=getattr(anchor, "scope_id", None),
            delivery_id=getattr(anchor, "delivery_id", None),
            delivery_date=getattr(anchor, "delivery_date", None),
            reported_on=getattr(row, "reported_on", None),
        ))

    def get_client_brief(self, campaign_id):
        return self._evidence(None, campaign_id, require(self.briefs, campaign_id))

    def get_campaign_overview(self, campaign_id):
        return {"brief": self.get_client_brief(campaign_id),
                "catalog": [self._evidence("ads", a.ad_id, a)
                            for a in self.index["ads"][campaign_id]]}

    def get_case_scope(self, case_id):
        require(self.requests, case_id)
        return [self._evidence("case_scopes", s.scope_id, s, case_id)
                for s in self.index["case_scopes"][case_id]]

    def get_case_ad_limits(self, case_id, as_of=None):
        day = self._cutoff(case_id, as_of)
        return [self._evidence("ad_limits", r.limit_id, r, case_id)
                for r in self.index["ad_limits"][case_id]
                if r.effective_on <= day and r.reported_on <= day]

    def get_delivery_performance(self, case_id, as_of=None):
        day = self._cutoff(case_id, as_of)
        return [self._evidence("delivery_report", d.delivery_id, d, case_id)
                for d in self.index["delivery_report"][case_id] if d.delivery_date <= day]

    def _reports(self, table, case, as_of):
        day = self._cutoff(case, as_of)
        return [self._evidence(table, key, row, case, d.record)
                for d in self.get_delivery_performance(case, day)
                for key, row in self.index[table][d.record.delivery_id]
                if visible(d.record.delivery_date, row.reported_on, day,
                           getattr(row, "settles_on", None))]

    def get_outcome_reports(self, case_id, as_of=None):
        return self._reports("outcome_reports", case_id, as_of)

    def get_secondary_metric_reports(self, case_id, as_of=None):
        return self._reports("secondary_reports", case_id, as_of)

    def get_ab_comparisons(self, case_id, as_of=None):
        return self._reports("ab_tests", case_id, as_of)

    def get_video_segments(self, case_id, as_of=None):
        return self._reports("video_segment_metrics", case_id, as_of)

    def get_creative_details(self, case_id, as_of=None):
        ids = {d.record.ad_id for d in self.get_delivery_performance(case_id, as_of)}
        ids.update(r.record.ad_id for r in self.get_case_ad_limits(case_id, as_of))
        return [self._evidence("ads", key, self.tables["ads"][key], case_id)
                for key in sorted(ids)]

    def get_creative_variants(self, case_id, as_of=None):
        return [self._evidence("ads", a.record.ad_id,
                               m.CreativeVariant(**a.record.model_dump()), case_id)
                for a in self.get_creative_details(case_id, as_of)]

    def get_creative_media(self, case_id, as_of=None):
        return [m.Evidence(record=self.media[path], reference=a.reference)
                for a in self.get_creative_details(case_id, as_of)
                for path in a.record.media_path.splitlines()]

    def get_available_markets(self, case_id, as_of=None):
        self._cutoff(case_id, as_of)
        return [s for s in self.get_case_scope(case_id) if s.record.eligible == 1]

    def get_market_performance(self, case_id, as_of=None):
        groups = {s.record.scope_id: {"market": s, "deliveries": [], "outcomes": [], "secondary": []}
                  for s in self.get_case_scope(case_id)}
        for name, tool in (("deliveries", self.get_delivery_performance),
                           ("outcomes", self.get_outcome_reports),
                           ("secondary", self.get_secondary_metric_reports)):
            for item in tool(case_id, as_of):
                groups[item.reference.scope_id][name].append(item)
        return groups

    def get_peer_evidence(self, case_id, as_of=None):
        """Use case as query context only. Peer scopes have no assigned case."""
        day = self._cutoff(case_id, as_of)
        campaign = self.requests[case_id].campaign_id
        results = []
        for d in self.tables["delivery_report"].values():
            ad = self.tables["ads"][d.ad_id]
            scope = self.tables["case_scopes"][d.scope_id]
            if (scope.case_id is not None or ad.ad_source != "peer"
                    or ad.campaign_id != campaign or d.delivery_date > day):
                continue
            group = {
                "ad": self._evidence("ads", ad.ad_id, ad, case_id),
                "market": self._evidence("case_scopes", scope.scope_id, scope, case_id),
                "delivery": self._evidence("delivery_report", d.delivery_id, d, case_id),
                "media": [self._evidence("ads", ad.ad_id, ad, case_id).model_copy(
                    update={"record": self.media[path]}) for path in ad.media_path.splitlines()],
            }
            for table in ("outcome_reports", "secondary_reports", "video_segment_metrics"):
                group[table] = [
                    self._evidence(table, key, row, case_id, d)
                    for key, row in self.index[table][d.delivery_id]
                    if visible(d.delivery_date, row.reported_on, day,
                               getattr(row, "settles_on", None))
                ]
            results.append(group)
        return results
