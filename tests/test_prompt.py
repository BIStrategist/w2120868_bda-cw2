"""Prompt script: message construction, retry-on-violation flow and the offline dry run."""
import json
import types

import llm_inference as li


class FakeClient:
    """Stands in for the OpenAI client; returns the queued outputs in order."""

    def __init__(self, outputs):
        self.outputs, self.calls = list(outputs), []
        self.chat = types.SimpleNamespace(completions=types.SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.calls.append(kwargs)
        content = self.outputs.pop(0)
        return types.SimpleNamespace(
            usage=types.SimpleNamespace(total_tokens=100),
            choices=[types.SimpleNamespace(message=types.SimpleNamespace(content=content))],
        )


def test_messages_contain_rules_and_evidence(evidence):
    system, user = li.build_messages(evidence)
    assert system["role"] == "system" and "Never invent" in system["content"]
    assert "recommended_action" in system["content"]
    assert json.loads(user["content"].split("Evidence:\n", 1)[1])["group"] == "warehouse W2"


def test_request_uses_json_mode_and_temperature_zero(evidence, good_output):
    client = FakeClient([json.dumps(good_output)])
    output, problems, tokens = li.summarise(evidence, client, "gpt-4.1-mini")
    assert problems == [] and output == good_output and tokens == 100
    call = client.calls[0]
    assert call["response_format"] == {"type": "json_object"} and call["temperature"] == 0


def test_retry_after_grounding_violation(evidence, good_output):
    bad = dict(good_output, key_findings=["Humidity hit 99.9 percent today.", good_output["key_findings"][1]])
    client = FakeClient([json.dumps(bad), json.dumps(good_output)])
    _, problems, _ = li.summarise(evidence, client, "m")
    assert problems == [] and len(client.calls) == 2
    assert "broke these rules" in client.calls[1]["messages"][-1]["content"]


def test_gives_up_after_two_invalid_answers(evidence):
    client = FakeClient(["not json", "still not json"])
    output, problems, _ = li.summarise(evidence, client, "m")
    assert output is None and problems and problems[0].startswith("invalid JSON")


def test_dry_run_makes_no_api_call(tmp_path, native_df, capsys):
    csv = tmp_path / "native.csv"
    native_df.to_csv(csv, index=False)
    assert li.main(["--warehouse", "W2", "--data", str(csv), "--dry-run"]) == 0
    assert "--- system ---" in capsys.readouterr().out
