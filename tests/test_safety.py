"""Content Safety guardrail: decision threshold, endpoint derivation, response parsing (no network)."""
import types

import safety


def test_decide_blocks_at_low_severity_and_above():
    assert safety.decide({"Hate": 0, "Sexual": 0, "Violence": 0, "SelfHarm": 0}) == (True, [])
    assert safety.decide({"Hate": 0, "Sexual": 2, "Violence": 0, "SelfHarm": 0}) == (False, ["Sexual"])
    assert safety.decide({"Hate": 4, "Sexual": 0, "Violence": 6, "SelfHarm": 0}) == (False, ["Hate", "Violence"])


def test_endpoint_derived_from_foundry_base_url(monkeypatch):
    monkeypatch.delenv("CONTENT_SAFETY_ENDPOINT", raising=False)
    monkeypatch.setenv("AZURE_OPENAI_BASE_URL", "https://demo-resource.services.ai.azure.com/openai/v1/")
    assert safety._endpoint() == "https://demo-resource.cognitiveservices.azure.com"


def test_check_text_parses_service_response(monkeypatch):
    monkeypatch.setenv("CONTENT_SAFETY_ENDPOINT", "https://example.cognitiveservices.azure.com/")
    monkeypatch.setenv("CONTENT_SAFETY_KEY", "test-key")
    seen = {}

    def fake_post(url, headers, json, timeout):
        seen["url"], seen["key"] = url, headers["Ocp-Apim-Subscription-Key"]
        body = {"categoriesAnalysis": [{"category": c, "severity": 4 if c == "SelfHarm" else 0}
                                       for c in safety.CATEGORIES]}
        return types.SimpleNamespace(raise_for_status=lambda: None, json=lambda: body)

    monkeypatch.setattr(safety.requests, "post", fake_post)
    result = safety.check_text("test text")
    assert result == {"allowed": False, "flagged": ["SelfHarm"],
                      "severities": {"Hate": 0, "Sexual": 0, "Violence": 0, "SelfHarm": 4}}
    assert seen["url"].endswith("/contentsafety/text:analyze?api-version=2024-09-01")
    assert seen["key"] == "test-key"
