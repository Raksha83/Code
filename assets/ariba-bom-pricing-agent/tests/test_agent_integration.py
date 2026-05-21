"""Integration test: end-to-end agent flow with mocked LLM and MCP tools."""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from agent import BomPricingAgent


@pytest.fixture
def mock_llm():
    """Mock ChatLiteLLM to return a canned response without real AI Core calls."""
    from langchain_core.messages import AIMessage
    mock = MagicMock()
    mock.bind_tools = MagicMock(return_value=mock)
    mock.ainvoke = AsyncMock(return_value=AIMessage(
        content=(
            "Based on the BOM analysis for material FG-1001, I found 3 components. "
            "Nickel Band Connector (COMP-NI-001) shows an upward price trend with 15% "
            "variance over the last 12 months. Recommendation: consider locking in a "
            "long-term supply agreement and evaluate the gold band alternative (COMP-AU-001) "
            "which could save approximately $250 per BOM unit at current quantities."
        ),
        tool_calls=[],
    ))
    return mock


@pytest.fixture
def mock_mcp_tools():
    """Return a list of mock MCP tools that simulate the 5 registered servers."""
    tools = []
    tool_configs = [
        ("GET_BillOfMaterialHeader", {"value": [
            {"BillOfMaterialComponent": "COMP-NI-001", "BOMItemDescription": "Nickel Band Connector",
             "BillOfMaterialItemQuantity": 5, "BillOfMaterialItemUnit": "EA"},
        ]}),
        ("GET_BillOfMaterialItem", {"value": []}),
        ("ariba_pricing_get_details", {"value": [
            {"awardDate": "2024-01-15", "unitPrice": 4.75, "currency": "USD", "supplierId": "S001"},
            {"awardDate": "2023-06-10", "unitPrice": 4.20, "currency": "USD", "supplierId": "S001"},
        ]}),
        ("extractCostGroupDataForExternalAppsUsingGET", {"rfxCostgroups": []}),
        ("GET_views_viewTemplateName", {"Records": []}),
    ]
    for name, return_val in tool_configs:
        m = MagicMock()
        m.name = name
        m.ainvoke = AsyncMock(return_value=return_val)
        tools.append(m)
    return tools


@pytest.mark.asyncio
@pytest.mark.integration
async def test_agent_invoke_returns_completed_response(mock_llm, mock_mcp_tools):
    """Full invoke() path with mocked LLM and MCP tools."""
    with patch("agent.get_mcp_tools", AsyncMock(return_value=mock_mcp_tools)), \
         patch("langchain_litellm.ChatLiteLLM", return_value=mock_llm):
        agent = BomPricingAgent()
        response = await agent.invoke(
            "Explode BOM for FG-1001 and analyze historical pricing over the last 12 months",
            context_id="ctx-test-001",
        )
    assert response.status == "completed"
    assert len(response.message) > 0


@pytest.mark.asyncio
@pytest.mark.integration
async def test_agent_stream_yields_chunks(mock_llm, mock_mcp_tools):
    """stream() should yield at least 2 chunks: working → complete."""
    with patch("agent.get_mcp_tools", AsyncMock(return_value=mock_mcp_tools)), \
         patch("langchain_litellm.ChatLiteLLM", return_value=mock_llm):
        agent = BomPricingAgent()
        chunks = []
        async for chunk in agent.stream(
            "Show me component pricing for FG-1001",
            context_id="ctx-test-002",
        ):
            chunks.append(chunk)
    assert len(chunks) >= 2
    assert chunks[0]["is_task_complete"] is False
    assert chunks[-1]["is_task_complete"] is True


@pytest.mark.asyncio
@pytest.mark.integration
async def test_agent_substitution_query(mock_llm, mock_mcp_tools):
    """Agent handles substitution analysis query."""
    with patch("agent.get_mcp_tools", AsyncMock(return_value=mock_mcp_tools)), \
         patch("langchain_litellm.ChatLiteLLM", return_value=mock_llm):
        agent = BomPricingAgent()
        response = await agent.invoke(
            "Compare nickel band vs gold band connector pricing for BOM FG-1001 at quantity 500",
            context_id="ctx-test-003",
        )
    assert response.status == "completed"
    assert response.message != ""
