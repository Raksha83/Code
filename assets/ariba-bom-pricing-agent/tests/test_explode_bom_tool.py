"""Unit tests for explode_bom_tool."""
import pytest
from unittest.mock import AsyncMock, MagicMock

from tools.explode_bom_tool import (
    UserConfirmationRequired,
    _flatten_bom_items,
    create_explode_bom_tool,
)


# ---------------------------------------------------------------------------
# _flatten_bom_items helpers
# ---------------------------------------------------------------------------

def test_flatten_single_level():
    items = [
        {"BillOfMaterialComponent": "C001", "BOMItemDescription": "Cap", "BillOfMaterialItemQuantity": 2, "BillOfMaterialItemUnit": "EA"},
        {"BillOfMaterialComponent": "C002", "BOMItemDescription": "Res", "BillOfMaterialItemQuantity": 5, "BillOfMaterialItemUnit": "EA"},
    ]
    result = _flatten_bom_items(items, parent_id="ROOT", level=1)
    assert len(result) == 2
    assert result[0]["component_id"] == "C001"
    assert result[0]["level"] == 1
    assert result[0]["parent_id"] == "ROOT"


def test_flatten_multi_level():
    items = [
        {
            "BillOfMaterialComponent": "ASM-001",
            "BOMItemDescription": "Sub-assembly",
            "BillOfMaterialItemQuantity": 1,
            "BillOfMaterialItemUnit": "EA",
            "children": [
                {"BillOfMaterialComponent": "C003", "BOMItemDescription": "Child", "BillOfMaterialItemQuantity": 3, "BillOfMaterialItemUnit": "EA"},
            ],
        }
    ]
    result = _flatten_bom_items(items, parent_id="ROOT", level=1)
    assert len(result) == 2
    assert result[0]["level"] == 1
    assert result[1]["level"] == 2
    assert result[1]["parent_id"] == "ASM-001"


def test_flatten_empty_returns_empty():
    assert _flatten_bom_items([], parent_id=None, level=1) == []


# ---------------------------------------------------------------------------
# explode_bom tool — no MCP tool (simulated fallback)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_explode_bom_no_mcp_returns_components():
    tool = create_explode_bom_tool(mcp_tools=[])
    result = await tool.ainvoke({"material_id": "FG-1001", "plant": "1000"})
    assert "components" in result
    assert len(result["components"]) >= 1
    assert result["summary"]["material_id"] == "FG-1001"
    assert result["summary"]["component_count"] > 0


@pytest.mark.asyncio
async def test_explode_bom_with_mcp_tool():
    mock_bom_tool = MagicMock()
    mock_bom_tool.name = "GET_BillOfMaterialHeader"
    mock_bom_tool.ainvoke = AsyncMock(return_value={
        "value": [
            {"BillOfMaterialComponent": "X001", "BOMItemDescription": "X Part", "BillOfMaterialItemQuantity": 2, "BillOfMaterialItemUnit": "EA"},
        ]
    })
    tool = create_explode_bom_tool(mcp_tools=[mock_bom_tool])
    result = await tool.ainvoke({"material_id": "FG-2000", "plant": "2000"})
    assert result["summary"]["component_count"] == 1
    assert result["components"][0]["component_id"] == "X001"


@pytest.mark.asyncio
async def test_explode_bom_500_component_guard():
    """Verify UserConfirmationRequired is raised when BOM exceeds 500 components."""
    items = [
        {"BillOfMaterialComponent": f"C{i:04d}", "BOMItemDescription": f"Part {i}",
         "BillOfMaterialItemQuantity": 1, "BillOfMaterialItemUnit": "EA"}
        for i in range(501)
    ]
    mock_bom_tool = MagicMock()
    mock_bom_tool.name = "GET_BillOfMaterialHeader"
    mock_bom_tool.ainvoke = AsyncMock(return_value={"value": items})
    tool = create_explode_bom_tool(mcp_tools=[mock_bom_tool])
    with pytest.raises(UserConfirmationRequired) as exc_info:
        await tool.ainvoke({"material_id": "BIG-BOM", "plant": "1000"})
    assert exc_info.value.component_count == 501


@pytest.mark.asyncio
async def test_explode_bom_milestone_m1_logged(caplog):
    import logging
    tool = create_explode_bom_tool(mcp_tools=[])
    with caplog.at_level(logging.INFO, logger="tools.explode_bom_tool"):
        await tool.ainvoke({"material_id": "FG-1001", "plant": "1000"})
    assert any("M1.achieved" in r.message for r in caplog.records)
