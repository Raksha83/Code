"""Unit tests for compute_pricing_trends_tool."""
import pytest
from tools.compute_pricing_trends_tool import create_compute_pricing_trends_tool, _linear_trend


# ---------------------------------------------------------------------------
# _linear_trend helper
# ---------------------------------------------------------------------------

def test_linear_trend_stable():
    assert _linear_trend([10.0, 10.0, 10.0]) == "stable"


def test_linear_trend_up():
    assert _linear_trend([10.0, 11.0, 12.0, 13.0]) == "up"


def test_linear_trend_down():
    assert _linear_trend([13.0, 12.0, 11.0, 10.0]) == "down"


def test_linear_trend_single_point():
    assert _linear_trend([42.0]) == "stable"


# ---------------------------------------------------------------------------
# compute_pricing_trends tool
# ---------------------------------------------------------------------------

@pytest.fixture
def tool():
    return create_compute_pricing_trends_tool()


def _make_history(comp_id, prices):
    return [{"price": p, "date": f"2024-0{i+1}-01", "currency": "USD"} for i, p in enumerate(prices)]


def test_basic_metrics(tool):
    pricing_history = {"C001": _make_history("C001", [10.0, 12.0, 11.0, 14.0])}
    result = tool.invoke({"pricing_history": pricing_history, "component_quantities": {"C001": 5}})
    t = result["component_trends"]["C001"]
    assert t["min_price"] == 10.0
    assert t["max_price"] == 14.0
    assert t["avg_price"] == pytest.approx(11.75)
    assert t["data_points"] == 4


def test_bom_cost_rollup(tool):
    pricing_history = {
        "C001": _make_history("C001", [10.0, 10.0]),
        "C002": _make_history("C002", [20.0, 20.0]),
    }
    quantities = {"C001": 2, "C002": 3}
    result = tool.invoke({"pricing_history": pricing_history, "component_quantities": quantities})
    summary = result["bom_summary"]
    # avg = C001(10*2) + C002(20*3) = 20 + 60 = 80
    assert summary["total_bom_cost_avg"] == pytest.approx(80.0)
    assert summary["analysis_status"] == "complete"


def test_high_volatility_flag(tool):
    # Create highly volatile prices: large std dev relative to mean
    prices = [10.0, 50.0, 10.0, 50.0, 10.0, 50.0]
    pricing_history = {"C_VOLATILE": _make_history("C_VOLATILE", prices)}
    result = tool.invoke({"pricing_history": pricing_history, "component_quantities": {"C_VOLATILE": 1}})
    assert result["component_trends"]["C_VOLATILE"]["high_volatility"] is True
    assert "C_VOLATILE" in result["bom_summary"]["high_volatility_components"]


def test_stable_price_no_volatility(tool):
    prices = [10.0, 10.0, 10.0, 10.0]
    pricing_history = {"C_STABLE": _make_history("C_STABLE", prices)}
    result = tool.invoke({"pricing_history": pricing_history, "component_quantities": {"C_STABLE": 1}})
    assert result["component_trends"]["C_STABLE"]["high_volatility"] is False


def test_missing_price_data_handled(tool):
    pricing_history = {"C_EMPTY": []}
    result = tool.invoke({"pricing_history": pricing_history, "component_quantities": {"C_EMPTY": 1}})
    trend = result["component_trends"]["C_EMPTY"]
    assert trend["avg_price"] is None
    assert "C_EMPTY" in result["bom_summary"]["components_missing_prices"]


def test_milestone_m3_logged(tool, caplog):
    import logging
    pricing_history = {"C001": _make_history("C001", [10.0, 12.0])}
    with caplog.at_level(logging.INFO, logger="tools.compute_pricing_trends_tool"):
        tool.invoke({"pricing_history": pricing_history, "component_quantities": {"C001": 1}})
    assert any("M3.achieved" in r.message for r in caplog.records)
