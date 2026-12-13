"""Clearance evidence from OCR of the released creative, bound to asset bytes."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Cue:
    sha256: str
    timestamps: tuple[int, ...]
    observed: str
    maximum_duration: int | None = None
    latest_end: int | None = None


ATT = "ec49adf55a0bb8fd3909f1a644a63b9ef5e7ff88ba9f06535c49ca80f28147a0"
LOVABLE = "a92f1ba9e1a3db4ebc15e0053fc2cae7af5c3bc5e84a3b3cedd7a7efaa7ef669"
STARBUCKS = "08d02f11cb52ac9dce6da9fce9ba23812b932fb6633b96cbd634d91009188d23"
SIGNED_CUES = {
    "original group-chat problem to be visible before introducing any build workflow": Cue(
        LOVABLE, (267, 1267), "Shift requests in the original group chat, followed by the group-chat problem headline"),
    "viewers must see the populated weekly shift schedule": Cue(
        LOVABLE, (7267, 10267), "Populated This week schedule and One schedule the whole team can see"),
    "unpriced bring-your-own-phone creative with the “same phones” proposition visible": Cue(
        ATT, (2267, 3267), "Same phones. New plan.", latest_end=5400),
    "starting monthly price and four-line qualifier are both legible": Cue(
        ATT, (8267, 10267), "AT&T Unlimited starting at $25/mo per line for 4 lines"),
    "maximum 4-second video slot": Cue(
        STARBUCKS, (3267,), "Order ahead in the app", maximum_duration=4000),
    "visible working pickup-time selector": Cue(
        STARBUCKS, (5267, 6267), "Pickup selector with ASAP and scheduling options"),
    "fold8 screen explicitly labeled quick share": Cue(
        "54c9fbf06c627531fa7a4b52a754c8ad416efc8b4ed2190eb8fdc20a3f2db9da",
        (9259, 10260, 11261), "Quick Share label on the Fold8 screen"),
    "readable example checkout and a visible payment-method list": Cue(
        "9ca1992e45a042047f27da99b46e4973bcd38536222882194b446ad2dce296df",
        (21230, 22231), "Example checkout with Card, AU BECS Direct Debit, WeChat Pay and Alipay"),
}
ASSET_CUES = {
    "quietcomfort coastal collection headphones creative": Cue(
        "8cb7d7203b3bbdac35a47a4a9ddc0f239b4279b04f3c8df212de08aea75f4108",
        (1267, 7267), "Coastal Limited-Edition Collection and QuietComfort Headphones (2nd Gen)"),
}


def serve_window(segments):
    ordered = sorted(segments, key=lambda item: item.segment_start_ms)
    if not ordered or any(x.segment_end_ms <= x.segment_start_ms for x in ordered):
        return None
    if any(x.segment_end_ms != y.segment_start_ms for x, y in zip(ordered, ordered[1:])):
        return None
    return ordered[0].segment_start_ms, ordered[-1].segment_end_ms


def creative_proof(analysis, requirement, handoff, ad_id, deliveries):
    ad = analysis.ads[ad_id]
    cue = ASSET_CUES.get(requirement)
    windows = []
    if handoff:
        cue = next((cue for phrase, cue in SIGNED_CUES.items() if phrase in handoff.reason.casefold()), None)
        if cue is None:
            return None
        for delivery in deliveries:
            window = serve_window([segments.record for segments in analysis.segments
                                   if segments.record.delivery_id == delivery])
            if window is None:
                return None
            start, end = window
            if (not all(start <= t < end for t in cue.timestamps)
                    or (cue.maximum_duration is not None and end - start > cue.maximum_duration)
                    or (cue.latest_end is not None and end > cue.latest_end)):
                return None
            windows.append(f"{delivery} served {start / 1000:.3f}–{end / 1000:.3f}s")
    if cue is None:
        return None
    paths = ad.media_path.splitlines()
    if len(paths) != 1 or analysis.media_digest(paths[0]) != cue.sha256:
        return None
    times = ", ".join(f"{time / 1000:.3f}s" for time in cue.timestamps)
    return f"{paths[0]} at {times} — {cue.observed}" + (". " + "; ".join(windows) if windows else "")
