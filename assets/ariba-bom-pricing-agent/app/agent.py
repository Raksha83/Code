import logging
from dataclasses import dataclass
from typing import AsyncGenerator, Literal

from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode
from opentelemetry import trace
from sap_cloud_sdk.agent_decorators import agent_config, agent_model, prompt_section

from mcp_tools import get_mcp_tools
from tools.compare_substitutions_tool import create_compare_substitutions_tool
from tools.compute_pricing_trends_tool import create_compute_pricing_trends_tool
from tools.explode_bom_tool import create_explode_bom_tool
from tools.generate_recommendation_tool import create_generate_recommendation_tool
from tools.get_pricing_history_tool import create_get_pricing_history_tool

logger = logging.getLogger(__name__)
tracer = trace.get_tracer(__name__)


@agent_model(
    key="config.model",
    label="LLM Model",
    description="The language model powering this agent",
)
def get_model_name() -> str:
    return "sap/anthropic--claude-4.5-sonnet"


@agent_config(
    key="config.temperature",
    label="LLM Temperature",
    description="Controls randomness of responses (0.0 = deterministic, 1.0 = creative)",
)
def get_temperature() -> float:
    return 0.0


@prompt_section(
    key="prompts.system",
    label="System Prompt",
    description="The full system prompt defining the agent's role and behavior",
    validation={"format": "markdown", "max_length": 5000},
)
def get_system_prompt() -> str:
    return (
        "You are an AI agent that analyzes Bills of Materials (BOM) and historical component "
        "pricing from SAP Ariba to support strategic sourcing decisions. "
        "Always use tools to retrieve real data — never hallucinate component IDs, prices, or quantities. "
        "When calling paginated tools, always set the page-size or top parameter to a maximum of 100 "
        "to prevent context overflow. "
        "If a BOM contains more than 500 components, inform the user and request confirmation before proceeding. "
        "Follow this reasoning sequence: "
        "(1) explode the BOM to retrieve all components, "
        "(2) fetch historical pricing per component from Ariba, "
        "(3) compute pricing trends and cost rollups, "
        "(4) optionally compare substitution scenarios, "
        "(5) generate sourcing recommendations. "
        "If pricing data is missing for some components, continue the analysis with available data "
        "and clearly flag the gaps in your response."
    )


@dataclass
class AgentResponse:
    status: Literal["input_required", "completed", "error"]
    message: str


class BomPricingAgent:
    SUPPORTED_CONTENT_TYPES = ["text", "text/plain"]

    def __init__(self):
        from langchain_litellm import ChatLiteLLM
        self.llm = ChatLiteLLM(model=get_model_name(), temperature=get_temperature())
        self._graph = None

    def _build_graph(self, tools):
        llm_with_tools = self.llm.bind_tools(tools)
        tool_node = ToolNode(tools)

        def should_continue(state: MessagesState) -> Literal["tools", "__end__"]:
            last = state["messages"][-1]
            if hasattr(last, "tool_calls") and last.tool_calls:
                return "tools"
            return "__end__"

        async def call_model(state: MessagesState):
            response = await llm_with_tools.ainvoke(state["messages"])
            return {"messages": [response]}

        builder = StateGraph(MessagesState)
        builder.add_node("model", call_model)
        builder.add_node("tools", tool_node)
        builder.add_edge(START, "model")
        builder.add_conditional_edges("model", should_continue, {"tools": "tools", "__end__": END})
        builder.add_edge("tools", "model")
        return builder.compile()

    async def _get_graph(self):
        if self._graph is None:
            mcp_tools = await get_mcp_tools()
            logger.info("MCP tools loaded: %d tool(s): %s", len(mcp_tools), [t.name for t in mcp_tools])

            agent_tools = [
                create_explode_bom_tool(mcp_tools),
                create_get_pricing_history_tool(mcp_tools),
                create_compute_pricing_trends_tool(),
                create_compare_substitutions_tool(mcp_tools),
                create_generate_recommendation_tool(),
            ]
            self._graph = self._build_graph(agent_tools)
        return self._graph

    async def _run_agent(self, query: str, context_id: str) -> str:
        """Core agent logic — instrumented with OpenTelemetry spans."""
        with tracer.start_as_current_span("bom_pricing_agent.run") as span:
            span.set_attribute("agent.query_length", len(query))
            span.set_attribute("agent.context_id", context_id)
            messages = [
                SystemMessage(content=get_system_prompt()),
                HumanMessage(content=query),
            ]
            graph = await self._get_graph()
            result = await graph.ainvoke({"messages": messages})
            response = result["messages"][-1].content
            span.set_attribute("agent.response_length", len(response))
            return response

    async def stream(self, query: str, context_id: str) -> AsyncGenerator[dict, None]:
        yield {
            "is_task_complete": False,
            "require_user_input": False,
            "content": "Analyzing BOM pricing data...",
        }
        try:
            response = await self._run_agent(query, context_id)
            yield {
                "is_task_complete": True,
                "require_user_input": False,
                "content": response,
            }
        except Exception:
            logger.error("stream() failed", exc_info=True)
            raise

    async def invoke(self, query: str, context_id: str) -> AgentResponse:
        try:
            response = await self._run_agent(query, context_id)
            return AgentResponse(status="completed", message=response)
        except Exception:
            logger.error("invoke() failed", exc_info=True)
            raise
