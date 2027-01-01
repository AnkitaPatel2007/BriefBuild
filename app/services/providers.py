import re
from typing import Protocol

import httpx

from app.models import Evidence, ExtractionResponse, Requirement


DEFAULT_VAGUE_TERMS = (
    "modern",
    "quickly",
    "simple",
    "user-friendly",
    "asap",
    "all the necessary features",
)


class ProviderResult:
    def __init__(
        self,
        confirmed: list[Requirement],
        unclear: list[Requirement],
        provider_mode: str,
        fallback_reason: str | None = None,
    ) -> None:
        self.confirmed = confirmed
        self.unclear = unclear
        self.provider_mode = provider_mode
        self.fallback_reason = fallback_reason


class ExtractionProvider(Protocol):
    def extract(self, source: str) -> ProviderResult:
        ...


class FixtureProvider:
    def __init__(self, vague_terms: tuple[str, ...] = DEFAULT_VAGUE_TERMS) -> None:
        self.vague_terms = vague_terms

    def extract(self, source: str) -> ProviderResult:
        confirmed: list[Requirement] = []
        unclear: list[Requirement] = []
        action_or_deliverable = re.compile(
            r"\b(create|build|design|develop|make|include|add|provide|support|"
            r"allow|enable|implement|launch|need|needs|want|wants|should|must|"
            r"require|requires|offer|offers|site|website|app|application|platform|"
            r"portal|tool|dashboard|store|marketplace|service)\b",
            re.IGNORECASE,
        )

        for match in re.finditer(r"[^.!?\r\n]+[.!?]*", source):
            start, end = match.span()
            while start < end and source[start].isspace():
                start += 1
            while end > start and source[end - 1].isspace():
                end -= 1
            quote = source[start:end]
            if not quote or not action_or_deliverable.search(quote):
                continue

            evidence = Evidence(quote=quote, start=start, end=end)
            vague_match = next(
                (
                    term
                    for term in sorted(self.vague_terms, key=len, reverse=True)
                    if term.casefold() in quote.casefold()
                ),
                None,
            )
            if vague_match:
                unclear.append(Requirement(
                    title=quote.rstrip(".!?"),
                    detail="This request contains subjective or imprecise language and needs clarification before its scope is precise.",
                    evidence=evidence,
                ))
                deliverable_pattern = re.compile(
                    r"\b(web\s+app|website|application|platform|portal|dashboard|"
                    r"marketplace|service|store|app|site|tool)\b",
                    re.IGNORECASE,
                )
                for deliverable in deliverable_pattern.finditer(quote):
                    item_start = start + deliverable.start()
                    item_end = start + deliverable.end()
                    title = deliverable.group(0)
                    confirmed.append(Requirement(
                        title=f"{title[:1].upper()}{title[1:]} deliverable",
                        detail="The request explicitly names this deliverable.",
                        evidence=Evidence(
                            quote=source[item_start:item_end],
                            start=item_start,
                            end=item_end,
                        ),
                    ))
            else:
                confirmed.append(Requirement(
                    title=quote.rstrip(".!?"),
                    detail="Explicitly stated in the source request.",
                    evidence=evidence,
                ))

        return ProviderResult(
            confirmed=confirmed,
            unclear=unclear,
            provider_mode="offline",
        )


class OpenAICompatibleProvider:
    def __init__(
        self,
        api_key: str,
        base_url: str,
        model: str,
        vague_terms: tuple[str, ...] = DEFAULT_VAGUE_TERMS,
    ) -> None:
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.vague_terms = vague_terms

    def extract(self, source: str) -> ProviderResult:
        prompt = (
            "Extract only the user's explicitly stated project requirements from the source. "
            "Never invent, infer, normalize, or add facts. Put explicit, sufficiently specific "
            "items in confirmed and mentioned but vague or underspecified items in unclear. "
            "Every item must cite a verbatim, contiguous source quote. Evidence offsets are "
            "zero-based, half-open Python Unicode character indices into the exact source "
            "string. If you cannot determine an exact quote and span, omit that candidate."
        )
        try:
            response = httpx.post(
                f"{self.base_url}/chat/completions",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": self.model,
                    "temperature": 0.1,
                    "response_format": {
                        "type": "json_schema",
                        "json_schema": {
                            "name": "briefready_extraction",
                            "strict": True,
                            "schema": {
                                "type": "object",
                                "properties": {
                                    "confirmed": {
                                        "type": "array",
                                        "items": _candidate_schema(),
                                    },
                                    "unclear": {
                                        "type": "array",
                                        "items": _candidate_schema(),
                                    },
                                },
                                "required": ["confirmed", "unclear"],
                                "additionalProperties": False,
                            },
                        },
                    },
                    "messages": [
                        {"role": "system", "content": prompt},
                        {"role": "user", "content": source},
                    ],
                },
                timeout=30,
            )
            response.raise_for_status()
            content = response.json()["choices"][0]["message"]["content"]
            extraction = ExtractionResponse.model_validate_json(content)
            confirmed = [
                Requirement.model_validate(item.model_dump())
                for item in extraction.confirmed
            ]
            unclear = [
                Requirement.model_validate(item.model_dump())
                for item in extraction.unclear
            ]
            return ProviderResult(confirmed, unclear, "live")
        except httpx.HTTPStatusError as exc:
            status_code = exc.response.status_code
            if status_code in (401, 403):
                advice = "Check that OPENAI_API_KEY is valid and enabled for API use."
            elif status_code == 429:
                advice = "Check the OpenAI project rate limit and available API billing or credits."
            elif status_code == 400:
                advice = "Check that the configured model supports structured JSON output."
            else:
                advice = "Check the OpenAI project and endpoint configuration."
            fallback = FixtureProvider(self.vague_terms).extract(source)
            fallback.fallback_reason = (
                f"OpenAI returned HTTP {status_code}. {advice} "
                "Showing deterministic offline extraction instead."
            )
            return fallback
        except Exception as exc:
            fallback = FixtureProvider(self.vague_terms).extract(source)
            fallback.fallback_reason = (
                "The OpenAI provider request/response could not be used; deterministic "
                f"offline extraction is shown instead ({type(exc).__name__})."
            )
            return fallback


def _candidate_schema() -> dict:
    return {
        "type": "object",
        "properties": {
            "title": {"type": "string"},
            "detail": {"type": "string"},
            "evidence": {
                "type": "object",
                "properties": {
                    "quote": {"type": "string"},
                    "start": {"type": "integer"},
                    "end": {"type": "integer"},
                },
                "required": ["quote", "start", "end"],
                "additionalProperties": False,
            },
        },
        "required": ["title", "detail", "evidence"],
        "additionalProperties": False,
    }
