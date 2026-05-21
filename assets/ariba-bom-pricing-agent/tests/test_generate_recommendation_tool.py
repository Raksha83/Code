"""Unit tests for generate_recommendation_tool."""
import pytest
from tools.generate_recommendation_tool import create_generate_recommendation_tool


@pytest.fixture
def tool():
    return create_generate_recommendation_tool()


def _make_trend(comp_id, avg_price=10.0, trend="stable", volatile=False, qty=1):
    return {
        "component_id": comp_id,
        "avg_price": avg_price,
        "min_price": avg_price * 0.9,
        "max_price": avg_price * 1.1,
        "price_variance": (avg_price * 0.25) ** 2 if volatile else 0.1,
        "trend_direction": trend,
        "latest_price": avg_price,
        "high_volatility": volatile,
        "quantity": qty,
    }


def _make_bom_summary(missing=None):
    return {
        "total_bom_cost_min": 90.0,
        "total_bom_cost_max": 110.0,
        "total_bom_cost_avg": 100.0,
        "high_volatility_components": [],
        "components_missing_prices": missing or [],
        "analysis_status": "complete",
    }


def test_basic_recommendation_returns_expected_keys(tool):
    result = tool.invoke({
        "bom_summary": _make_bom_summary(),
        "component_trends": {"C001": _make_trend("C001")},
    })
    assert "high_priority_actions" in result
    assert "substitution_candidates" in result
    assert "risk_components" in result
    assert "market_trend_summary" in result
    assert "confidence_notes" in result


def test_volatile_components_flagged_in_risk(tool):
    trends = {
        "C_VOL": _make_trend("C_VOL", avg_price=50.0, volatile=True),
        "C_OK": _make_trend("C_OK", avg_price=10.0, volatile=False),
    }
    result = tool.invoke({"bom_summary": _make_bom_summary(), "component_trends": trends})
    risk_ids = [r["component_id"] for r in result["risk_components"]]
    assert "C_VOL" in risk_ids
    assert "C_OK" not in risk_ids


def test_trending_up_triggers_lock_in_action(tool):
    trends = {"C_UP": _make_trend("C_UP", trend="up")}
    result = tool.invoke({"bom_summary": _make_bom_summary(), "component_trends": trends})
    actions = [a["action"] for a in result["high_priority_actions"]]
    assert "lock_in_pricing" in actions


def test_substitution_candidates_included(tool):
    sub_results = [
        {
            "original_component_id": "ORIG",
            "alternative_component_id": "ALT",
            "total_savings_at_quantity": 500.0,
            "cost_delta_pct": 10.0,
            "risk_score": 0.1,
            "status": "complete",
        }
    ]
    result = tool.invoke({
        "bom_summary": _make_bom_summary(),
        "component_trends": {"ORIG": _make_trend("ORIG")},
        "substitution_results": sub_results,
    })
    assert len(result["substitution_candidates"]) == 1
    assert result["substitution_candidates"][0]["total_savings_at_quantity"] == 500.0


def test_missing_prices_appear_in_confidence_notes(tool):
    summary = _make_bom_summary(missing=["C_MISSING"])
    result = tool.invoke({"bom_summary": summary, "component_trends": {}})
    assert any("C_MISSING" in note for note in result["confidence_notes"])


def test_market_trend_summary_present(tool):
    trends = {
        "C1": _make_trend("C1", trend="up"),
        "C2": _make_trend("C2", trend="down"),
        "C3": _make_trend("C3", trend="stable"),
    }
    result = tool.invoke({"bom_summary": _make_bom_summary(), "component_trends": trends})
    summary = result["market_trend_summary"]
    assert "dominant_trend" in summary
    assert "trend_breakdown" in summary
    assert summary["total_bom_cost_avg"] == 100.0


def test_milestone_m5_logged(tool, caplog):
    import logging
    trends = {"C1": _make_trend("C1", trend="up")}
    with caplog.at_level(logging.INFO, logger="tools.generate_recommendation_tool"):
        tool.invoke({"bom_summary": _make_bom_summary(), "component_trends": trends})
    assert any("M5.achieved" in r.message or "M5.missed" in r.message for r in caplog.records)
