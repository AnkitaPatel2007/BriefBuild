from fastapi.testclient import TestClient
import httpx

from app.main import app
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
    from app.services.analyzer import analyze_source

    result = analyze_source(
        "Create a recipe site.",
        Settings(provider="openai", openai_api_key=None),
    )
    assert result.provider_mode == "offline"
    assert "OPENAI_API_KEY is not configured" in result.fallback_reason


def test_provider_failure_falls_back_to_fixture(monkeypatch):
    def fail(*args, **kwargs):
        raise httpx.ConnectError("offline")

    monkeypatch.setattr(httpx, "post", fail)
    provider = OpenAICompatibleProvider("test-key", "https://example.invalid/v1", "test-model")
    result = provider.extract("Build a modern website.")
    assert result.provider_mode == "offline"
    assert result.fallback_reason is not None
