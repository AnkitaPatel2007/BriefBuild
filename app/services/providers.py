import json
import re
from typing import Protocol
import httpx

from app.models import Evidence, Requirement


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
            "Extract project requirements from the source text. "
            "Every confirmed or unclear item must contain evidence with the exact quoted text and character start/end offsets. "
            "Use a zero-based half-open character span. Never infer facts absent from the source. "
            'Return JSON: {"confirmed":[{"title":"...","detail":"...","evidence":{"quote":"...","start":0,"end":1}}],'
            '"unclear":[...]}.'
        )
        try:
            response = httpx.post(
                f"{self.base_url}/chat/completions",
                headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
                json={
                    "model": self.model,
                    "temperature": 0.1,
                    "response_format": {"type": "json_object"},
                    "messages": [
                        {"role": "system", "content": prompt},
                        {"role": "user", "content": source},
                    ],
                },
                timeout=20,
            )
            response.raise_for_status()
            content = response.json()["choices"][0]["message"]["content"]
            payload = json.loads(content)
            confirmed = [Requirement.model_validate(item) for item in payload.get("confirmed", [])]
            unclear = [Requirement.model_validate(item) for item in payload.get("unclear", [])]
            return ProviderResult(confirmed, unclear, "openai")
        except Exception as exc:
            fallback = FixtureProvider(self.vague_terms).extract(source)
            fallback.fallback_reason = f"Provider unavailable; used deterministic offline extraction ({type(exc).__name__})."
            return fallback
