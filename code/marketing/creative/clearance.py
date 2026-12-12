"""Narrow clearance checks based on the catalog's actual copy."""


COPY_REQUIREMENTS = {
    "scheduled-post preview wording with checklist": (
        ("open on the scheduled post preview", "scheduling checklist"), ()),
    "calendar-first text proof with no checklist": (
        ("open on the calendar",), ("checklist", "preview")),
    "first sandbox publish walkthrough copy": (
        ("sandbox exercise", "from draft to published"), ()),
}


def copy_clearance(requirement, ad):
    """Return the supporting copy when the signed requirement is verifiable from text."""
    copy = ad.ad_copy or ""
    normalized = " ".join(copy.casefold().split())
    if requirement not in COPY_REQUIREMENTS:
        return None
    required, forbidden = COPY_REQUIREMENTS[requirement]
    if all(part in normalized for part in required) and not any(part in normalized for part in forbidden):
        return copy
    return None
