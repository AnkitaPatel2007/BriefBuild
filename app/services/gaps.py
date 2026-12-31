import re
from app.models import MissingField, Question


FIELD_RULES = (
    ("deadline", "Delivery deadline", "What is the required delivery date?", re.compile(r"\b(deadline|due(?: date)?|by \w+day|delivery date|q[1-4]|quarter|within \d+ (?:days?|weeks?|months?)|in \d+ (?:days?|weeks?|months?)|\d{4}-\d{2}-\d{2}|(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\s+\d{1,2})\b", re.I), 1),
    ("pages", "Required page count", "How many pages are required, and what should each contain?", re.compile(r"\b(page count|\d+\s+pages?|homepage plus)\b", re.I), 2),
    ("features", "Complete feature list", "Which specific features are required beyond the confirmed items?", re.compile(r"\b(booking|payment|login|dashboard|search|form|review[s]?|feature[s]? (?:for|that|like|include)|specific features)\b", re.I), 2),
    ("content", "Content and image ownership", "Who will provide the written content and images?", re.compile(r"\b(?:client|customer|we|i|team|you)\s+(?:will\s+|['’]ll\s+)?(?:provide|supply|write|create|maintain|own)\b|\b(?:provided|supplied|written|created)\s+by\b", re.I), 3),
    ("acceptance", "Acceptance criteria", "What measurable criteria will determine whether the project is complete?", re.compile(r"\b(acceptance (?:criteria|test)|success criteria|definition of done|approved by)\b", re.I), 2),
)


def analyze_gaps(source: str) -> tuple[list[MissingField], list[Question]]:
    missing: list[MissingField] = []
    questions: list[Question] = []
    seen = set()
    for field, title, question, pattern, priority in FIELD_RULES:
        if pattern.search(source):
            continue
        if field == "content" and re.search(r"\b(recipe|recipes)\b", source, re.I):
            question = "Who will provide and maintain the recipes and related images?"
        missing.append(MissingField(
            field=field,
            title=title,
            detail=(
                "The request mentions recipes but does not say who will provide them."
                if field == "content" and re.search(r"\b(recipe|recipes)\b", source, re.I)
                else "No information was provided in the source request."
            ),
        ))
        normalized = question.strip().lower()
        if normalized not in seen:
            seen.add(normalized)
            questions.append(Question(priority=priority, question=question))
    if re.search(r"\buser reviews?\b", source, re.I) and not re.search(
        r"\b(moderat(?:e|ion|ed|ing)|review rules|review approval)\b", source, re.I
    ):
        question = "How will user reviews be submitted, moderated, and managed?"
        if question.casefold() not in seen:
            missing.append(MissingField(
                field="review_moderation",
                title="Review moderation",
                detail="The request includes user reviews but does not specify review controls.",
            ))
            questions.append(Question(priority=2, question=question))
    questions.sort(key=lambda item: (item.priority, item.question.lower()))
    return missing, questions
