from pydantic import AliasChoices, BaseModel, ConfigDict, Field, field_validator


class AnalyzeRequest(BaseModel):
    text: str = Field(
        min_length=1,
        max_length=10000,
        validation_alias=AliasChoices("text", "source"),
    )

    @field_validator("text")
    @classmethod
    def text_must_not_be_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("text must not be blank")
        return value


class Evidence(BaseModel):
    quote: str
    start: int = Field(ge=0)
    end: int = Field(ge=0)


class Requirement(BaseModel):
    title: str
    detail: str
    evidence: Evidence | None = None


class VagueTerm(BaseModel):
    term: str
    evidence: Evidence


class MissingField(BaseModel):
    field: str
    title: str
    detail: str


class Question(BaseModel):
    priority: int = Field(ge=1)
    question: str


class AnalyzeResponse(BaseModel):
    source: str
    confirmed: list[Requirement]
    unclear: list[Requirement]
    missing: list[MissingField]
    vague_terms: list[VagueTerm]
    questions: list[Question]
    brief: str
    provider_mode: str
    fallback_reason: str | None = None


class ExtractionCandidate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str
    detail: str
    evidence: Evidence


class ExtractionResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    confirmed: list[ExtractionCandidate]
    unclear: list[ExtractionCandidate]
