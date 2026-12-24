"""Grounding rules G1-G3 and truthful evidence construction."""
import copy

from grounding import build_evidence, validate_output


def test_evidence_uses_ten_most_recent_records(evidence):
    assert evidence["aggregates"]["record_count"] == 10
    assert [r["record_ref"] for r in evidence["records"]] == [f"R{i}" for i in range(1, 11)]
    assert evidence["records"][-1]["timestamp"] == evidence["aggregates"]["time_to"]


def test_aggregates_are_computed_in_python(native_df, evidence):
    part = native_df[native_df.Warehouse_ID == "W2"].sort_values("Timestamp").tail(10)
    assert evidence["aggregates"]["at_risk_count"] == int(part.Target.sum())
    assert evidence["aggregates"]["min_stock_units"] == int(part.Current_Stock_Level.min())


def test_status_label_matches_native_target(evidence):
    for rec in evidence["records"]:
        expected = "at-risk" if rec["stock_units"] < rec["actual_demand_units"] else "normal"
        assert rec["status"] == expected


def test_product_group_selection(native_df):
    ev = build_evidence(native_df, product="P100")
    assert ev["group"] == "product P100" and ev["aggregates"]["record_count"] == 1


def test_g1_wrong_cited_value_fails(good_output, evidence):
    bad = copy.deepcopy(good_output)
    bad["evidence_fields"][1]["value"] = 99999
    assert any(p.startswith("G1 wrong value") for p in validate_output(bad, evidence))


def test_g1_unknown_field_fails(good_output, evidence):
    bad = copy.deepcopy(good_output)
    bad["evidence_fields"][0]["field"] = "vibration_level"
    assert any(p.startswith("G1 unknown") for p in validate_output(bad, evidence))


def test_g2_invented_sensor_number_fails(good_output, evidence):
    bad = copy.deepcopy(good_output)
    bad["key_findings"][0] = "Temperature peaked at 87.3 C in section A05."
    assert any("G2" in p and "87.3" in p for p in validate_output(bad, evidence))


def test_g3_invented_quotation_fails(good_output, evidence):
    bad = copy.deepcopy(good_output)
    bad["key_findings"][1] = 'A supervisor said "we are always short of stock" last week.'
    assert any(p.startswith("G3") for p in validate_output(bad, evidence))
