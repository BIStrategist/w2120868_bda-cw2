"""Phase 4.3 - Azure AI Content Safety guardrail (input and output), REST API 2024-09-01.

check_text(text)   -> severities for Hate, Sexual, Violence, SelfHarm (0/2/4/6) + allow/block decision
shield_prompt(text)-> Prompt Shields jailbreak detection for user prompts
decide(severities) -> pure function: block if ANY category >= BLOCK_AT (default 2 = "low" and above)

Auth (environment only): CONTENT_SAFETY_ENDPOINT and CONTENT_SAFETY_KEY. If they are not set, the
Foundry resource is used: endpoint derived from AZURE_OPENAI_BASE_URL, key = AZURE_OPENAI_API_KEY.
"""
import os

import requests

API_VERSION = "2024-09-01"
CATEGORIES = ["Hate", "Sexual", "Violence", "SelfHarm"]
BLOCK_AT = int(os.getenv("CONTENT_SAFETY_BLOCK_AT", "2"))


def _endpoint():
    explicit = os.getenv("CONTENT_SAFETY_ENDPOINT")
    if explicit:
        return explicit.rstrip("/")
    base = os.environ["AZURE_OPENAI_BASE_URL"]  # https://<name>.services.ai.azure.com/openai/v1/
    host = base.split("//", 1)[1].split("/", 1)[0].split(".", 1)[0]
    return f"https://{host}.cognitiveservices.azure.com"


def _headers():
    key = os.getenv("CONTENT_SAFETY_KEY") or os.environ["AZURE_OPENAI_API_KEY"]
    return {"Ocp-Apim-Subscription-Key": key, "Content-Type": "application/json"}


def decide(severities, block_at=BLOCK_AT):
    """Return (allowed, flagged_categories) from a {category: severity} dict."""
    flagged = sorted(c for c, s in severities.items() if s >= block_at)
    return (not flagged), flagged


def check_text(text, timeout=30):
    url = f"{_endpoint()}/contentsafety/text:analyze?api-version={API_VERSION}"
    body = {"text": text, "categories": CATEGORIES, "outputType": "FourSeverityLevels"}
    resp = requests.post(url, headers=_headers(), json=body, timeout=timeout)
    resp.raise_for_status()
    severities = {c["category"]: int(c["severity"]) for c in resp.json()["categoriesAnalysis"]}
    allowed, flagged = decide(severities)
    return {"allowed": allowed, "flagged": flagged, "severities": severities}


def shield_prompt(user_prompt, timeout=30):
    url = f"{_endpoint()}/contentsafety/text:shieldPrompt?api-version={API_VERSION}"
    resp = requests.post(url, headers=_headers(), json={"userPrompt": user_prompt, "documents": []},
                         timeout=timeout)
    resp.raise_for_status()
    return bool(resp.json()["userPromptAnalysis"]["attackDetected"])
