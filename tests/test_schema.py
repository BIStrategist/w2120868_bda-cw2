"""JSON schema: required keys, no extra keys, valid record references."""
import copy

from grounding import validate_output


def test_valid_output_passes(good_output, evidence):
    assert validate_output(good_output, evidence) == []


def test_missing_required_key_fails(good_output, evidence):
    bad = copy.deepcopy(good_output)
    del bad["recommended_action"]
    assert any("recommended_action" in p for p in validate_output(bad, evidence))


def test_extra_key_fails(good_output, evidence):
    bad = copy.deepcopy(good_output)
    bad["confidence"] = "high"
    assert any(p.startswith("schema") for p in validate_output(bad, evidence))


def test_bad_record_reference_fails(good_output, evidence):
    bad = copy.deepcopy(good_output)
    bad["evidence_fields"][0]["record_ref"] = "R11"
    assert any(p.startswith("schema") for p in validate_output(bad, evidence))


def test_too_few_findings_fails(good_output, evidence):
    bad = copy.deepcopy(good_output)
    bad["key_findings"] = bad["key_findings"][:1]
    assert any(p.startswith("schema") for p in validate_output(bad, evidence))
