# Specification: ariba-bom-pricing-agent

> **Guidelines**: Read [guidelines.md](../guidelines.md) and [guidelines-agent.md](../guidelines-agent.md) before executing ANY tasks below. Follow all constraints described there throughout execution.

## Basic Setup

- [x] Read `product-requirements-document.md` and `intent.md` for full context before starting
- [x] Bootstrap agent code in `assets/ariba-bom-pricing-agent/` using skill `sap-agent-bootstrap` (invoke from inside `assets/ariba-bom-pricing-agent/`, use copy commands — do NOT create files manually)
- [x] Install dependencies, validate the agent starts and responds at `/.well-known/agent.json`

## MCP Server Generation

- [x] Invoke `mcp-translation-file` skill for the following API spec files in `specification/ariba-bom-pricing-agent/api-specs/`:
  - `bills-of-material-comparison.json` — S/4HANA BOM Comparison OData API (`sap.s4:apiResource:API_BILLOFMATERIAL_COMPARISON_SRV:v1`); relevant endpoints: `GET /ComparisonResultSet`, `POST /BOMComparison`
  - `ariba-pricing-product-sourcing.json` — SAP Ariba Pricing API for Product Sourcing; relevant endpoint: `GET /objects` (retrieve price data per component/material)
  - `ariba-cost-breakdown.json` — SAP Ariba Cost Breakdown Data Extraction API; relevant endpoints: `GET /rfxCostgroups`, `GET /costgroupDocuments/{costgroupDocumentId}`
  - `operational-reporting-sourcing-sync.json` — SAP Ariba Operational Reporting for Sourcing (Sync); relevant endpoints: `GET /views/{viewTemplateName}`, `GET /views/{viewTemplateName}/count`
  - **Note**: S/4HANA Bills of Material API (`sap.s4:apiResource:API_BILL_OF_MATERIAL_SRV_0002:v2`) spec download failed (403); generate an MCP translation stub targeting the well-known S/4HANA BOM OData endpoints: `GET /BillOfMaterialItem`, `GET /BillOfMaterialHeader` with filtering by `Material` and `BillOfMaterialVariant`
- [ ] Invoke `setup-solution` skill to create and register MCP server assets for each translation file generated above
- [ ] Record the generated MCP server ORD IDs for use in `asset.yaml` `requires` section

## Agent Implementation — Tools

Implement each tool as a separate file in `assets/ariba-bom-pricing-agent/app/tools/`. All SAP API interactions MUST use MCP tools via `get_mcp_tools()` — never direct HTTP.

### Tool: explode_bom

- [ ] Create `assets/ariba-bom-pricing-agent/app/tools/explode_bom_tool.py`
- [ ] Tool accepts: `material_id: str`, `plant: str`, `bom_usage: str = "1"`, `max_levels: int = 5`
- [ ] Calls S/4HANA BOM API MCP tool to retrieve BOM header and item data
- [ ] Recursively traverses child assemblies up to `max_levels` to build a fully flattened component list
- [ ] Returns: list of dicts with `component_id`, `description`, `quantity`, `unit`, `level`, `parent_id`
- [ ] If BOM has more than 500 components, raise a `UserConfirmationRequired` exception with component count so the agent can prompt the user before continuing
- [ ] Milestone M1 log on achievement: `M1.achieved: BOM exploded successfully - {component_count} components retrieved for product {product_id}`
- [ ] Milestone M1 log on miss: `M1.missed: BOM explosion failed or returned empty for product {product_id}`

### Tool: get_component_pricing_history

- [ ] Create `assets/ariba-bom-pricing-agent/app/tools/get_pricing_history_tool.py`
- [ ] Tool accepts: `component_ids: list[str]`, `start_date: str` (YYYY-MM-DD), `end_date: str` (YYYY-MM-DD)
- [ ] Calls Ariba Pricing API for Product Sourcing MCP tool (`GET /objects`) to retrieve time-stamped price records per component
- [ ] Falls back to Ariba Operational Reporting Sourcing Sync MCP tool (`GET /views/{viewTemplateName}`) for historical award pricing if direct pricing API returns no data
- [ ] Returns: dict keyed by `component_id` → list of `{date, price, currency, supplier_id, source}`
- [ ] Components with no pricing data are returned with an empty list and logged as a warning
- [ ] Milestone M2 log on achievement: `M2.achieved: Historical pricing retrieved for {priced_count}/{total_count} components over {time_window}`
- [ ] Milestone M2 log on miss: `M2.missed: Pricing retrieval incomplete - {failed_count} components returned no data`

### Tool: compute_pricing_trends

- [ ] Create `assets/ariba-bom-pricing-agent/app/tools/compute_pricing_trends_tool.py`
- [ ] Tool accepts: `pricing_history: dict`, `component_quantities: dict` (component_id → quantity from BOM)
- [ ] Pure in-agent computation — no external API calls
- [ ] Per-component: compute `min_price`, `max_price`, `avg_price`, `price_variance`, `trend_direction` (up/down/stable based on linear regression slope), `latest_price`
- [ ] BOM rollup: compute `total_bom_cost_min`, `total_bom_cost_max`, `total_bom_cost_avg` using quantity × price per component
- [ ] Flag components where price variance exceeds 20% of average as `high_volatility: true`
- [ ] Returns: dict with `component_trends` (per-component metrics) and `bom_summary` (rollup totals + high-volatility flags)
- [ ] Milestone M3 log on achievement: `M3.achieved: Trend analysis complete - total BOM cost range {min_cost} to {max_cost}`
- [ ] Milestone M3 log on miss: `M3.missed: Trend analysis failed due to insufficient pricing data`

### Tool: compare_component_substitutions

- [ ] Create `assets/ariba-bom-pricing-agent/app/tools/compare_substitutions_tool.py`
- [ ] Tool accepts: `scenarios: list[dict]` where each scenario has `original_component_id: str`, `alternative_component_id: str`, `quantity: float`
- [ ] For each scenario: retrieves pricing history for both components using Ariba Pricing MCP tool
- [ ] Retrieves cost breakdown data using Ariba Cost Breakdown MCP tool (`GET /rfxCostgroups`) for additional cost context
- [ ] Computes: `cost_delta_avg`, `cost_delta_pct`, `savings_per_unit`, `total_savings_at_quantity`, `risk_score` (based on price volatility of alternative)
- [ ] Returns: list of scenario results sorted by `total_savings_at_quantity` descending
- [ ] Milestone M4 log on achievement: `M4.achieved: Substitution analysis complete for {scenario_count} scenarios - best saving {max_saving}`
- [ ] Milestone M4 log on miss: `M4.missed: Substitution analysis skipped or incomplete - required component data unavailable`

### Tool: generate_sourcing_recommendation

- [ ] Create `assets/ariba-bom-pricing-agent/app/tools/generate_recommendation_tool.py`
- [ ] Tool accepts: `bom_summary: dict`, `component_trends: dict`, `substitution_results: list` (optional)
- [ ] Prepares a structured context payload from inputs — does NOT call external APIs
- [ ] Returns structured dict: `high_priority_actions`, `substitution_candidates` (top 3 by savings), `risk_components` (high-volatility flagged), `market_trend_summary`, `confidence_notes`
- [ ] The LLM in `agent.py` synthesizes final natural-language recommendation from this structured output
- [ ] Milestone M5 log on achievement: `M5.achieved: Sourcing recommendation generated with {recommendation_count} actionable items`
- [ ] Milestone M5 log on miss: `M5.missed: Recommendation generation failed - LLM inference error or insufficient input data`

## Agent Core — agent.py

- [ ] System prompt must include:
  - Agent purpose: BOM pricing analysis and strategic sourcing intelligence
  - Instruction to never hallucinate component data — always use tool results
  - Instruction to set `top` or page-size to maximum 100 on all paginated MCP tool calls
  - Agent will inform user when the 500-component BOM limit is hit and ask for confirmation
  - Guidance on multi-step reasoning: explode BOM → fetch pricing → analyze trends → optional substitution → recommendation
- [ ] Wire all 5 tools via `get_mcp_tools()` pattern from `mcp_tools.py`
- [ ] Implement `_run_agent()` async helper (non-generator) for all business logic — do NOT put business logic directly in `stream()` (async generator)
- [ ] Instrument `_run_agent()` with OpenTelemetry spans using `@tracer.start_as_current_span` or context manager form
- [ ] Ensure `stream()` calls `_run_agent()` and yields results outside any span context
- [ ] Agent gracefully handles partial results: if pricing data is missing for some components, continues analysis with available data and flags gaps in output

## Business Step Instrumentation

- [ ] Implement structured log statements for all 5 milestones (M1–M5) as defined in `product-requirements-document.md`
- [ ] All log statements follow pattern: `[MILESTONE_ID].[achieved|missed]: [description with dynamic values]`
- [ ] Add OpenTelemetry custom spans for each milestone using decorator or context manager form on `_run_agent()` helper
- [ ] Verify `auto_instrument()` is called at top of `main.py` before any AI framework imports
- [ ] Verify instrumentation: `grep -r "M[0-9]\.achieved" assets/ariba-bom-pricing-agent/app/` must return results

## API Integration Wiring

- [ ] Verify `api-discovery-results.md` exists or create it referencing all 5 API ORD IDs
- [ ] Invoke `mcp-translation-file` skill (already listed above in MCP Server Generation)
- [ ] Invoke `setup-solution` skill to create MCP server assets (already listed above)
- [ ] Wire MCP tool loading in `agent.py` using `get_mcp_tools()` from `mcp_tools.py`
- [ ] Update `asset.yaml` `requires` section with all generated MCP server ORD IDs
- [ ] Invoke `mcp-mock-config` skill to generate `mcp-mock.json` for testing (must be done AFTER `mcp-translation-file` and `setup-solution` complete)

## Testing

- [ ] Verify `conftest.py` only sets `IBD_TESTING=true` — uses mocked MCP tools from `mcp-mock.json`
- [ ] Write unit test `tests/test_explode_bom_tool.py` — test BOM flattening, multi-level traversal, 500-component guard; run immediately after writing
- [ ] Write unit test `tests/test_get_pricing_history_tool.py` — test pricing retrieval, fallback logic, empty-data handling; run immediately
- [ ] Write unit test `tests/test_compute_pricing_trends_tool.py` — test trend computation, rollup math, volatility flagging; run immediately
- [ ] Write unit test `tests/test_compare_substitutions_tool.py` — test scenario comparison, cost delta calculation, sorting; run immediately
- [ ] Write unit test `tests/test_generate_recommendation_tool.py` — test structured output shape, confidence notes; run immediately
- [ ] Write integration test `tests/test_agent_integration.py` — end-to-end flow: BOM explosion → pricing → trends → recommendation; mock LLM (ChatLiteLLM) and all MCP tools
- [ ] Run `pytest` from `assets/ariba-bom-pricing-agent/` (no args) — coverage must be ≥ 70%
- [ ] Verify `grep -c "^@agent_model\|^@agent_config\|^@prompt_section" assets/ariba-bom-pricing-agent/app/agent.py` returns 3
- [ ] Run `pytest` again from `assets/ariba-bom-pricing-agent/` (no args) to generate final `test_report.json`
- [ ] Verify `test_report.json` exists at `assets/ariba-bom-pricing-agent/test_report.json`

## Agent Evaluation

- [ ] Invoke `sap-aeval-generate-tool-schema` skill from `assets/ariba-bom-pricing-agent/` to generate `tools.json`
- [ ] Invoke `sap-aeval-generate-testcase` skill from `assets/ariba-bom-pricing-agent/` with `product-requirements-document.md` and `tools.json`
- [ ] Review generated test cases in `aeval/testcases/` and replace all placeholder values with realistic BOM IDs, component numbers, and date ranges before running evaluations
