from app.models import Evidence, Requirement


def verify_evidence(source: str, quote: str, start: int, end: int) -> Evidence | None:
    """Verify an independently supplied quote and character span against the source."""
    if not isinstance(quote, str) or not isinstance(start, int) or not isinstance(end, int):
        return None
    if isinstance(start, bool) or isinstance(end, bool) or start < 0 or end < 0 or end <= start:
        return None
    if end > len(source):
        return None
    if source[start:end] != quote:
        return None
    if not quote:
        return None
    return Evidence(quote=quote, start=start, end=end)


def verify_requirement(source: str, candidate: Requirement) -> Requirement | None:
    if candidate.evidence is None:
        return None
    evidence = verify_evidence(
        source,
        candidate.evidence.quote,
        candidate.evidence.start,
        candidate.evidence.end,
    )
    if evidence is None:
        return None
    return candidate.model_copy(update={"evidence": evidence})
