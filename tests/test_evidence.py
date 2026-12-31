import pytest

from app.services.evidence import verify_evidence
from app.services.gaps import analyze_gaps
from app.services.vagueness import detect_vague_terms


def test_valid_quote_and_offset():
    source = "Build a modern website."
    evidence = verify_evidence(source, "website", 15, 22)
    assert evidence is not None
    assert evidence.start == 15
    assert evidence.end == 22


def test_mismatched_quote_is_rejected():
    assert verify_evidence("Build a website.", "app", 8, 11) is None


def test_repeated_quote_requires_correct_offset():
    source = "site, site"
    assert verify_evidence(source, "site", 0, 4) is not None
    assert verify_evidence(source, "site", 6, 10) is not None


@pytest.mark.parametrize(
    ("quote", "start", "end"),
    [
        ("x", -1, 0),
        ("x", 0, 0),
        ("x", 2, 1),
        ("x", 0, 20),
        ("", 0, 0),
    ],
)
def test_invalid_offsets_are_rejected(quote, start, end):
    assert verify_evidence("abc", quote, start, end) is None


def test_unicode_quote_and_offset_are_character_based():
    source = "Créé a café app."
    evidence = verify_evidence(source, "café", 7, 11)
    assert evidence is not None
    assert source[evidence.start:evidence.end] == "café"


def test_vagueness_detection_is_configurable_and_repeatable():
    source = "A modern and modern landing page, delivered quickly."
    terms = detect_vague_terms(source, ("modern", "quickly"))
    assert [item.term for item in terms].count("modern") == 2
    assert any(item.term == "quickly" for item in terms)


def test_missing_deadline_and_questions_are_deduplicated_and_prioritized():
    missing, questions = analyze_gaps("Build a website.")
    assert any(item.field == "deadline" for item in missing)
    assert len(questions) == len({item.question for item in questions})
    assert questions == sorted(questions, key=lambda item: (item.priority, item.question.lower()))
