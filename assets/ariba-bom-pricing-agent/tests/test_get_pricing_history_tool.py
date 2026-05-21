"""Unit tests for get_pricing_history_tool."""
import pytest
from unittest.mock import AsyncMock, MagicMock

from tools.get_pricing_history_tool import create_get_pricing_history_tool


@pytest.mark.asyncio
async def test_pricing_history_no_mcp_returns_simulated():
    tool = create_get_pricing_history_tool(mcp_tools=[])
    result = await tool.ainvoke({
        "component_ids": ["COMP-001"],
        "start_date": "2023-01-01",
        "end_date": "2024-01-01",
    })
    assert "pricing_history" in result
    assert "COMP-001" in result["pricing_history"]
    records = result["pricing_history"]["COMP-001"]
    assert len(records) >= 1
    assert all("price" in r for r in records)


@pytest.mark.asyncio
async def test_pricing_history_with_mcp_tool():
    mock_tool = MagicMock()
    mock_tool.name = "ariba_pricing_get_details"  # matches "pricing" detection
    mock_tool.ainvoke = AsyncMock(return_value={
        "value": [
            {"awardDate": "2024-01-15", "unitPrice": 4.75, "currency": "USD", "supplierId": "S001"},
            {"awardDate": "2023-06-10", "unitPrice": 4.20, "currency": "USD", "supplierId": "S001"},
        ]
    })
    tool = create_get_pricing_history_tool(mcp_tools=[mock_tool])
    result = await tool.ainvoke({
        "component_ids": ["COMP-NI-001"],
        "start_date": "2023-01-01",
        "end_date": "2024-12-31",
    })
    hist = result["pricing_history"]["COMP-NI-001"]
    assert len(hist) == 2
    assert hist[0]["price"] == 4.75
    assert hist[0]["source"] == "ariba_pricing"


@pytest.mark.asyncio
async def test_pricing_history_fallback_to_operational_reporting():
    """Primary returns empty → fallback to operational reporting tool."""
    primary = MagicMock()
    primary.name = "GetDetails"
    primary.ainvoke = AsyncMock(return_value={"value": []})

    fallback = MagicMock()
    fallback.name = "GET_views_viewTemplateName"
    fallback.ainvoke = AsyncMock(return_value={
        "value": [
            {"date": "2024-02-01", "price": 5.10, "currency": "USD", "supplierId": "S002"}
        ]
    })

    tool = create_get_pricing_history_tool(mcp_tools=[primary, fallback])
    result = await tool.ainvoke({
        "component_ids": ["COMP-002"],
        "start_date": "2023-01-01",
        "end_date": "2024-12-31",
    })
    hist = result["pricing_history"]["COMP-002"]
    assert len(hist) == 1
    assert hist[0]["source"] == "ariba_operational_reporting"


@pytest.mark.asyncio
async def test_pricing_history_empty_data_flagged():
    """Components with no pricing data appear in unpriced_components."""
    mock_tool = MagicMock()
    mock_tool.name = "ariba_pricing_get_details"  # matches "pricing" detection
    mock_tool.ainvoke = AsyncMock(return_value={"value": []})
    tool = create_get_pricing_history_tool(mcp_tools=[mock_tool])
    result = await tool.ainvoke({
        "component_ids": ["C-EMPTY"],
        "start_date": "2023-01-01",
        "end_date": "2024-01-01",
    })
    assert result["pricing_history"]["C-EMPTY"] == []
    assert "C-EMPTY" in result["meta"]["unpriced_components"]


@pytest.mark.asyncio
async def test_pricing_history_multiple_components():
    tool = create_get_pricing_history_tool(mcp_tools=[])
    result = await tool.ainvoke({
        "component_ids": ["C1", "C2", "C3"],
        "start_date": "2023-01-01",
        "end_date": "2024-01-01",
    })
    assert result["meta"]["total_components"] == 3
    assert set(result["pricing_history"].keys()) == {"C1", "C2", "C3"}


@pytest.mark.asyncio
async def test_pricing_history_milestone_m2_logged(caplog):
    import logging
    tool = create_get_pricing_history_tool(mcp_tools=[])
    with caplog.at_level(logging.INFO, logger="tools.get_pricing_history_tool"):
        await tool.ainvoke({
            "component_ids": ["COMP-001"],
            "start_date": "2023-01-01",
            "end_date": "2024-01-01",
        })
    assert any("M2.achieved" in r.message for r in caplog.records)
