import json

from fastapi.testclient import TestClient
import httpx

from app.main import app
from app.config import get_settings
from app.services.analyzer import analyze_source
from app.services.providers import OpenAICompatibleProvider


client = TestClient(app)


def test_home_page_serves():
    response = client.get("/")
    assert response.status_code == 200
    assert "BriefReady" in response.text


def test_empty_input_returns_validation_error():
    response = client.post("/api/analyze", json={"text": ""})
    assert response.status_code == 422


def test_blank_input_returns_validation_error():
    response = client.post("/api/analyze", json={"text": "   "})
    assert response.status_code == 422


def test_fixture_analysis_schema_for_documented_text_payload():
    response = client.post(
        "/api/analyze",
        json={"text": "Build a modern website quickly. We need all the necessary features. Please include a contact page."},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["provider_mode"] == "offline"
    assert data["source"] == "Build a modern website quickly. We need all the necessary features. Please include a contact page."
    assert any("Website deliverable" in item["title"] for item in data["confirmed"])
    assert isinstance(data["confirmed"], list)
    assert isinstance(data["unclear"], list)
    assert isinstance(data["missing"], list)
    assert isinstance(data["questions"], list)
    assert data["brief"].startswith("# Project brief")
    for item in data["confirmed"] + data["unclear"]:
        evidence = item["evidence"]
        assert evidence is None or evidence["quote"] == data["source"][evidence["start"]:evidence["end"]]


def test_source_alias_remains_compatible():
    response = client.post("/api/analyze", json={"source": "Build a website."})
    assert response.status_code == 200
    assert response.json()["source"] == "Build a website."


def test_arbitrary_recipe_request_is_extracted_and_gaps_are_input_specific():
    text = "Create a recipe site with user reviews. Launch in Q2."
    response = client.post("/api/analyze", json={"text": text})

    assert response.status_code == 200
    data = response.json()
    assert data["source"] == text
    assert data["provider_mode"] == "offline"
    assert [item["title"] for item in data["confirmed"]] == [
        "Create a recipe site with user reviews",
        "Launch in Q2",
    ]
    for item in data["confirmed"]:
        evidence = item["evidence"]
        assert evidence["quote"] == text[evidence["start"]:evidence["end"]]
    missing_fields = {item["field"] for item in data["missing"]}
    assert "deadline" not in missing_fields
    assert "features" not in missing_fields
    assert "review_moderation" in missing_fields
    questions = [item["question"] for item in data["questions"]]
    assert "How will user reviews be submitted, moderated, and managed?" in questions
    assert "What is the required delivery date?" not in questions
    assert len(questions) == len(set(questions))


def test_openai_requested_without_key_is_explicitly_offline(monkeypatch):
    from app.config import Settings

    result = analyze_source(
        "Create a recipe site.",
        Settings(provider="openai", openai_api_key=None),
    )
    assert result.provider_mode == "offline"
    assert "OPENAI_API_KEY is not configured" in result.fallback_reason


def test_openai_key_selects_live_provider_by_default(monkeypatch):
    monkeypatch.delenv("BRIEFREADY_PROVIDER", raising=False)
    monkeypatch.setenv("OPENAI_API_KEY", "test-key-not-a-real-secret")
    get_settings.cache_clear()
    try:
        settings = get_settings()
        assert settings.provider == "openai"
        assert settings.openai_api_key == "test-key-not-a-real-secret"
    finally:
        get_settings.cache_clear()


def test_fixture_setting_keeps_offline_mode_when_key_exists(monkeypatch):
    monkeypatch.setenv("BRIEFREADY_PROVIDER", "fixture")
    monkeypatch.setenv("OPENAI_API_KEY", "test-key-not-a-real-secret")
    get_settings.cache_clear()
    try:
        assert get_settings().provider == "fixture"
    finally:
        get_settings.cache_clear()


def test_live_llm_extraction_is_structured_and_evidence_verified(monkeypatch):
    from app.config import Settings

    source = "Build a recipe app with user reviews."
    quote = "Build a recipe app"
    payload = {
        "confirmed": [{
            "title": "Recipe app",
            "detail": "The request asks to build a recipe app.",
            "evidence": {"quote": quote, "start": 0, "end": len(quote)},
        }],
        "unclear": [{
            "title": "User reviews",
            "detail": "Review handling is not specified.",
            "evidence": {
                "quote": "user reviews",
                "start": source.index("user reviews"),
                "end": source.index("user reviews") + len("user reviews"),
            },
        }],
    }
    request_data = {}

    def fake_post(url, **kwargs):
        request_data.update(kwargs["json"])
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": json.dumps(payload)}}]},
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr(httpx, "post", fake_post)
    result = analyze_source(
        source,
        Settings(
            provider="openai",
            openai_api_key="test-key-not-a-real-secret",
        ),
    )

    assert result.provider_mode == "live"
    assert result.fallback_reason is None
    assert result.confirmed[0].evidence.quote == quote
    assert source[result.confirmed[0].evidence.start:result.confirmed[0].evidence.end] == quote
    assert result.unclear[0].evidence.quote == "user reviews"
    assert request_data["temperature"] == 0.1
    assert request_data["response_format"]["type"] == "json_schema"
    assert request_data["messages"][1]["content"] == source


def test_analyze_endpoint_reports_live_only_after_llm_response(monkeypatch):
    from app.config import Settings

    source = "Build a recipe app."
    payload = {
        "confirmed": [{
            "title": "Recipe app",
            "detail": "The request asks to build a recipe app.",
            "evidence": {"quote": source, "start": 0, "end": len(source)},
        }],
        "unclear": [],
    }

    def fake_post(url, **kwargs):
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": json.dumps(payload)}}]},
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr("app.main.get_settings", lambda: Settings(
        provider="openai",
        openai_api_key="test-key-not-a-real-secret",
    ))
    monkeypatch.setattr(httpx, "post", fake_post)
    response = client.post("/api/analyze", json={"text": source})

    assert response.status_code == 200
    data = response.json()
    assert data["provider_mode"] == "live"
    assert data["confirmed"][0]["evidence"]["quote"] == source
    assert "test-key-not-a-real-secret" not in response.text


def test_unverifiable_llm_candidate_is_never_confirmed(monkeypatch):
    from app.config import Settings

    source = "The unicorn glows."
    payload = {
        "confirmed": [{
            "title": "Payments",
            "detail": "A made-up feature.",
            "evidence": {"quote": "accept payments", "start": 0, "end": 16},
        }],
        "unclear": [],
    }

    def fake_post(url, **kwargs):
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": json.dumps(payload)}}]},
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr(httpx, "post", fake_post)
    result = analyze_source(
        source,
        Settings(provider="openai", openai_api_key="test-key-not-a-real-secret"),
    )
    assert result.provider_mode == "live"
    assert result.confirmed == []
    assert result.unclear == []


def test_malformed_llm_response_falls_back_and_is_not_labeled_live(monkeypatch):
    from app.config import Settings

    def fake_post(url, **kwargs):
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": "not-json"}}]},
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr(httpx, "post", fake_post)
    result = analyze_source(
        "The unicorn glows.",
        Settings(provider="openai", openai_api_key="test-key-not-a-real-secret"),
    )
    assert result.provider_mode == "offline"
    assert result.fallback_reason is not None
    assert "OpenAI provider response" in result.fallback_reason


def test_provider_failure_falls_back_to_fixture(monkeypatch):
    def fail(*args, **kwargs):
        raise httpx.ConnectError("offline")

    monkeypatch.setattr(httpx, "post", fail)
    provider = OpenAICompatibleProvider("test-key", "https://example.invalid/v1", "test-model")
    result = provider.extract("Build a modern website.")
    assert result.provider_mode == "offline"
    assert result.fallback_reason is not None


def test_http_status_failure_reports_only_status_and_generic_guidance(monkeypatch):
    response_body = "sensitive upstream response details"
    secret_header = "Bearer sensitive-token"

    def reject_request(url, **kwargs):
        return httpx.Response(
            401,
            text=response_body,
            headers={"WWW-Authenticate": secret_header},
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr(httpx, "post", reject_request)
    provider = OpenAICompatibleProvider(
        "test-key-not-a-real-secret",
        "https://example.invalid/v1",
        "test-model",
    )
    result = provider.extract("Build a website.")

    assert result.provider_mode == "offline"
    assert "HTTP 401" in result.fallback_reason
    assert "check the API configuration and account access" in result.fallback_reason
    assert response_body not in result.fallback_reason
    assert secret_header not in result.fallback_reason
    assert "test-key-not-a-real-secret" not in result.fallback_reason
    assert result.confirmed


def test_analyze_endpoint_exposes_sanitized_http_failure(monkeypatch):
    from app.config import Settings

    response_body = "sensitive upstream response details"
    secret_header = "Bearer sensitive-token"

    def reject_request(url, **kwargs):
        return httpx.Response(
            403,
            text=response_body,
            headers={"WWW-Authenticate": secret_header},
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr("app.main.get_settings", lambda: Settings(
        provider="openai",
        openai_api_key="test-key-not-a-real-secret",
    ))
    monkeypatch.setattr(httpx, "post", reject_request)
    response = client.post("/api/analyze", json={"text": "Build a website."})

    assert response.status_code == 200
    data = response.json()
    assert data["provider_mode"] == "offline"
    assert "HTTP 403" in data["fallback_reason"]
    assert response_body not in response.text
    assert secret_header not in response.text
    assert "test-key-not-a-real-secret" not in response.text
