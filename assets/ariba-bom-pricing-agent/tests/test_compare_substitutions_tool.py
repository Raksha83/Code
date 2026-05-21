"""Unit tests for compare_substitutions_tool."""
import pytest
from unittest.mock import AsyncMock, MagicMock

from tools.compare_substitutions_tool import create_compare_substitutions_tool


@pytest.mark.asyncio
async def test_substitution_computes_cost_delta():
    """Basic scenario: alternative is cheaper, should show positive savings."""
    tool = create_compare_substitutions_tool(mcp_tools=[])
    result = await tool.ainvoke({
        "scenarios": [{"original_component_id": "NI-001", "alternative_component_id": "AU-001", "quantity": 100}],
        "start_date": "2023-01-01",
        "end_date": "2024-12-31",
    })
    assert len(result) == 1
    assert result[0]["status"] == "complete"
    assert isinstance(result[0]["cost_delta_avg"], float)
    assert isinstance(result[0]["total_savings_at_quantity"], float)


@pytest.mark.asyncio
async def test_substitution_sorted_by_savings_descending():
    """Results should be sorted by total_savings_at_quantity descending."""
    tool = create_compare_substitutions_tool(mcp_tools=[])
    scenarios = [
        {"original_component_id": f"ORIG-{i}", "alternative_component_id": f"ALT-{i}", "quantity": 10 * (i + 1)}
        for i in range(3)
    ]
    result = await tool.ainvoke({"scenarios": scenarios, "start_date": "2023-01-01", "end_date": "2024-12-31"})
    savings = [r["total_savings_at_quantity"] for r in result]
    assert savings == sorted(savings, reverse=True)


@pytest.mark.asyncio
async def test_substitution_risk_score_present():
    tool = create_compare_substitutions_tool(mcp_tools=[])
    result = await tool.ainvoke({
        "scenarios": [{"original_component_id": "C1", "alternative_component_id": "C2", "quantity": 50}],
        "start_date": "2023-01-01",
        "end_date": "2024-12-31",
    })
    assert "risk_score" in result[0]
    assert 0.0 <= result[0]["risk_score"] <= 1.0


@pytest.mark.asyncio
async def test_substitution_with_pricing_mcp_tool():
    mock_pricing = MagicMock()
    mock_pricing.name = "ariba_pricing_tool"
    mock_pricing.ainvoke = AsyncMock(return_value={
        "value": [
            {"unitPrice": 10.0, "currency": "USD", "awardDate": "2024-01-01"},
            {"unitPrice": 8.0, "currency": "USD", "awardDate": "2024-06-01"},
        ]
    })
    tool = create_compare_substitutions_tool(mcp_tools=[mock_pricing])
    result = await tool.ainvoke({
        "scenarios": [{"original_component_id": "ORIG", "alternative_component_id": "ALT", "quantity": 10}],
        "start_date": "2023-01-01",
        "end_date": "2024-12-31",
    })
    assert result[0]["status"] == "complete"
    assert result[0]["original_avg_price"] == pytest.approx(9.0)
    assert result[0]["alternative_avg_price"] == pytest.approx(9.0)


@pytest.mark.asyncio
async def test_substitution_milestone_m4_logged(caplog):
    import logging
    tool = create_compare_substitutions_tool(mcp_tools=[])
    with caplog.at_level(logging.INFO, logger="tools.compare_substitutions_tool"):
        await tool.ainvoke({
            "scenarios": [{"original_component_id": "C1", "alternative_component_id": "C2", "quantity": 1}],
        })
    assert any("M4.achieved" in r.message or "M4.missed" in r.message for r in caplog.records)
