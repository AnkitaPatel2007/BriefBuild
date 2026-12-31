from app.models import Evidence, VagueTerm
from app.services.evidence import verify_evidence


def find_all(source: str, needle: str) -> list[int]:
    starts: list[int] = []
    folded_needle = needle.casefold()
    if not folded_needle:
        return starts
    needle_length = len(needle)
    for start in range(0, len(source) - needle_length + 1):
        if source[start:start + needle_length].casefold() == folded_needle:
            starts.append(start)
    return starts


def detect_vague_terms(source: str, terms: tuple[str, ...]) -> list[VagueTerm]:
    results: list[VagueTerm] = []
    seen: set[str] = set()
    for term in sorted(set(terms), key=len, reverse=True):
        normalized = term.casefold()
        if normalized in seen:
            continue
        for start in find_all(source, term):
            end = start + len(term)
            evidence = verify_evidence(source, source[start:end], start, end)
            if evidence:
                results.append(VagueTerm(term=term, evidence=evidence))
        if results and any(item.term.casefold() == normalized for item in results):
            seen.add(normalized)
    return results
