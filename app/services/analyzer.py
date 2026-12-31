from app.config import Settings
from app.models import AnalyzeResponse
from app.services.evidence import verify_requirement
from app.services.gaps import analyze_gaps
from app.services.providers import FixtureProvider, OpenAICompatibleProvider
from app.services.vagueness import detect_vague_terms


def analyze_source(source: str, settings: Settings) -> AnalyzeResponse:
    if settings.provider == "openai" and settings.openai_api_key:
        provider = OpenAICompatibleProvider(
            settings.openai_api_key,
            settings.openai_base_url,
            settings.openai_model,
            settings.vague_terms,
        )
        result = provider.extract(source)
    else:
        provider = FixtureProvider(settings.vague_terms)
        result = provider.extract(source)
        if settings.provider == "openai" and not settings.openai_api_key:
            result.fallback_reason = (
                "OpenAI was selected, but OPENAI_API_KEY is not configured; "
                "using deterministic offline extraction."
            )
    verified_confirmed = []
    for candidate in result.confirmed:
        verified = verify_requirement(source, candidate)
        if verified:
            verified_confirmed.append(verified)

    verified_unclear = []
    for candidate in result.unclear:
        verified = verify_requirement(source, candidate)
        if verified:
            verified_unclear.append(verified)

    missing, questions = analyze_gaps(source)
    vagues = detect_vague_terms(source, settings.vague_terms)

    brief_lines = ["# Project brief", "", "## Confirmed"]
    brief_lines.extend(
        f"- {item.title}: {item.detail}" for item in verified_confirmed
    )
    if not verified_confirmed:
        brief_lines.append("- No verified confirmed requirements.")
    brief_lines.extend(["", "## Unclear"])
    brief_lines.extend(
        f"- {item.title}: {item.detail}" for item in verified_unclear
    )
    if not verified_unclear:
        brief_lines.append("- None identified.")
    brief_lines.extend(["", "## Missing"])
    brief_lines.extend(f"- {item.title}: {item.detail}" for item in missing)
    if not missing:
        brief_lines.append("- None identified.")
    brief_lines.extend(["", "## Clarification questions"])
    if questions:
        brief_lines.extend(f"- {item.question}" for item in sorted(questions, key=lambda q: (q.priority, q.question)))
    else:
        brief_lines.append("- Are there any requirements or constraints not described in the original request?")

    return AnalyzeResponse(
        source=source,
        confirmed=verified_confirmed,
        unclear=verified_unclear,
        missing=missing,
        vague_terms=vagues,
        questions=questions,
        brief="\n".join(brief_lines),
        provider_mode=result.provider_mode,
        fallback_reason=result.fallback_reason,
    )
