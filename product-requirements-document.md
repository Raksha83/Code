# Product Requirements Document (PRD)

**Title:** Ariba BOM Pricing Analysis Agent  
**Date:** 2026-05-20  
**Owner:** Procurement / Strategic Sourcing  
**Solution Category:** AI Agent

---

## Product Purpose & Value Proposition

**Elevator Pitch:**  
Sourcing teams cannot see how individual component prices have changed over time when a BOM is exploded. This AI agent bridges that gap by integrating S/4HANA BOM explosion with SAP Ariba historical pricing data, delivering component-level cost intelligence and AI-generated sourcing recommendations.

**Expected Value:**  
- Accelerates strategic sourcing decisions by surfacing pricing trends at the component level without manual data extraction.
- Enables proactive cost reduction through scenario-based substitution analysis (e.g., nickel vs. gold band alternatives).
- Delivers visibility into multi-level BOM cost rollups with historical price variance — a gap not covered by any standard SAP product.

**Product Objectives (Prioritized):**
1. Provide complete BOM explosion with component-level historical pricing retrieval from SAP Ariba.
2. Compute pricing trend metrics (min, max, avg, variance, trend) and roll up total BOM cost impact.
3. Support side-by-side component substitution scenario analysis with quantified cost delta.
4. Synthesize LLM-generated sourcing recommendations based on historical evidence.
5. Instrument all business steps for observability and auditability.

---

## Requirements

### Must-Have Requirements

**R1: Multi-Level BOM Explosion**
- **User Story**: As a sourcing analyst, I need the agent to explode a product's BOM across all levels so that I can see every component that contributes to the final product cost.
- **Acceptance Criteria**:
  - Given a product/assembly ID, when the agent processes the BOM, then it returns a flattened list of all components with part numbers, descriptions, and quantities at each level.
- **Priority Rank**: 1

**R2: Historical Component Pricing Retrieval**
- **User Story**: As a sourcing analyst, I need the agent to retrieve historical pricing per component from SAP Ariba so that I can understand how prices have evolved over a configurable time window.
- **Acceptance Criteria**:
  - Given a component list from the exploded BOM, when the agent queries Ariba pricing APIs, then it returns time-stamped price records per component for the requested period.
- **Priority Rank**: 2

**R3: Pricing Trend Analysis and BOM Cost Rollup**
- **User Story**: As a procurement manager, I need per-component trend metrics and a total BOM cost summary so that I can assess the overall financial impact of price movements.
- **Acceptance Criteria**:
  - Given retrieved pricing history, the agent computes min, max, average, variance, and trend direction per component, then aggregates a total BOM cost rollup with price variance highlighted.
- **Priority Rank**: 3

**R4: Component Substitution Scenario Analysis**
- **User Story**: As a sourcing analyst, I need to compare alternative components (e.g., nickel vs. gold band) based on historical pricing so that I can make cost-optimal substitution decisions.
- **Acceptance Criteria**:
  - Given two or more alternative component identifiers, the agent retrieves and compares historical prices, computes cost delta, and presents a side-by-side comparison.
- **Priority Rank**: 4

**R5: AI-Generated Sourcing Recommendations**
- **User Story**: As a procurement manager, I need actionable sourcing recommendations backed by historical data so that I can make and justify strategic sourcing decisions.
- **Acceptance Criteria**:
  - Given pricing analysis results, the agent produces a structured recommendation identifying high-risk components, favorable substitution candidates, and suggested sourcing actions.
- **Priority Rank**: 5

---

## Solution Architecture

**Architecture Overview:**  
Python-based A2A AI agent deployed on SAP BTP. The agent exposes distinct tools for BOM retrieval, pricing history lookup, trend computation, and scenario comparison. An LLM (SAP Generative AI Hub) synthesizes final recommendations. All interactions are instrumented with OpenTelemetry.

**Key Components:**
- **BOM Explosion Tool**: Calls S/4HANA Bills of Material OData API (`API_BILL_OF_MATERIAL_SRV_0002:v2`) to retrieve and flatten multi-level BOM structures.
- **BOM Comparison Tool**: Calls S/4HANA BOM Comparison OData API (`API_BILLOFMATERIAL_COMPARISON_SRV:v1`) for structural BOM version diffs.
- **Pricing History Tool**: Calls SAP Ariba Pricing API for Product Sourcing and Operational Reporting for Sourcing APIs to retrieve time-series price data per component.
- **Cost Breakdown Tool**: Calls SAP Ariba Cost Breakdown Data Extraction API for detailed cost structure data.
- **Trend Analysis Tool**: In-agent computation of pricing statistics and BOM cost rollup logic.
- **Substitution Scenario Tool**: Compares historical pricing across alternative components and outputs cost delta.
- **LLM Reasoning Layer**: SAP Generative AI Hub (GPT-4o class model) for recommendation synthesis.
- **Observability**: OpenTelemetry instrumentation on all tools and milestone events.

**Integration Points:**
- **SAP S/4HANA**: Bills of Material OData API and BOM Comparison OData API — read-only, on-demand.
- **SAP Ariba Sourcing Cloud Edition**: Pricing API for Product Sourcing, Operational Reporting for Sourcing (Sync + Job APIs), Cost Breakdown Extraction API — read-only.
- **SAP Generative AI Hub**: LLM inference for recommendation generation.

### Agent Extensibility & Instrumentation

**Agent Extensibility:**
- The agent is built with declared extension points allowing additional tools to be registered post-deployment (e.g., commodity index feeds, supplier risk scores, contract pricing overlays).
- Each tool is independently callable, enabling third parties to extend the agent with supplementary data sources without modifying core reasoning logic.

**Business Step Instrumentation:**
- Every milestone defined below emits structured OpenTelemetry log events.
- Log pattern: `[MILESTONE_ID].[achieved|missed]: [description]`
- Enables production monitoring, SLA tracking per business step, and debugging of reasoning failures.

### Automation & Agent Behaviour

**Automation Level:** Autonomous agent with human-in-the-loop for final sourcing decisions.

**Actions the system performs without human approval:**
- Explode BOM and retrieve component list.
- Fetch historical pricing data from Ariba and S/4HANA APIs.
- Compute trend metrics, cost rollups, and substitution cost deltas.
- Generate sourcing recommendations.

**Actions that require human review or approval:**
- Execution of sourcing decisions or contract actions based on recommendations.

**Model or engine used:** SAP Generative AI Hub (GPT-4o class) for recommendation synthesis.

**Knowledge & data sources accessed:**
- SAP S/4HANA: BOM master data (read-only)
- SAP Ariba Sourcing Cloud Edition: Historical pricing records, cost breakdowns (read-only)

**Tools or connectors invoked:**
- `explode_bom`: Retrieves flattened multi-level BOM — read-only.
- `get_component_pricing_history`: Fetches time-series price data from Ariba — read-only.
- `compute_pricing_trends`: Calculates trend metrics and BOM cost rollup — in-agent computation.
- `compare_component_substitutions`: Side-by-side pricing comparison for alternative components — read-only + computation.
- `generate_sourcing_recommendation`: LLM synthesis of findings into structured recommendation — read-only output.

**Guardrails & fail-safes:**
- Agent never modifies SAP data; all API calls are strictly read-only.
- If pricing data is unavailable for a component, the agent flags it explicitly rather than silently omitting it.
- If BOM explosion returns more than 500 components, the agent prompts for scope confirmation before proceeding.
- LLM recommendations are labelled as advisory; the agent does not autonomously initiate sourcing events.

---

## Milestones

### M1: BOM Exploded

- **Description**: Agent successfully retrieves and flattens the full multi-level BOM.
- **Achieved when**: All BOM levels are traversed and a complete component list with quantities is returned.
- **Log on achievement**: `M1.achieved: BOM exploded successfully - {component_count} components retrieved for product {product_id}`
- **Log on miss**: `M1.missed: BOM explosion failed or returned empty for product {product_id}`

### M2: Historical Prices Retrieved

- **Description**: Pricing history fetched from Ariba for all BOM components.
- **Achieved when**: Time-series price records are returned for all components within the requested time window.
- **Log on achievement**: `M2.achieved: Historical pricing retrieved for {priced_count}/{total_count} components over {time_window}`
- **Log on miss**: `M2.missed: Pricing retrieval incomplete - {failed_count} components returned no data`

### M3: Price Trend Analyzed

- **Description**: Per-component trend metrics computed and BOM cost rollup generated.
- **Achieved when**: Min, max, average, variance, and trend direction are computed for each component and a total BOM cost summary is produced.
- **Log on achievement**: `M3.achieved: Trend analysis complete - total BOM cost range {min_cost} to {max_cost}`
- **Log on miss**: `M3.missed: Trend analysis failed due to insufficient pricing data`

### M4: Substitution Scenario Evaluated

- **Description**: Side-by-side cost comparison for alternative components completed.
- **Achieved when**: Agent returns a structured comparison with cost delta for all requested substitution pairs.
- **Log on achievement**: `M4.achieved: Substitution analysis complete for {scenario_count} scenarios - best saving {max_saving}`
- **Log on miss**: `M4.missed: Substitution analysis skipped or incomplete - required component data unavailable`

### M5: Sourcing Recommendation Delivered

- **Description**: LLM-generated sourcing recommendation synthesized from analysis results.
- **Achieved when**: A structured recommendation with supporting evidence is returned to the user.
- **Log on achievement**: `M5.achieved: Sourcing recommendation generated with {recommendation_count} actionable items`
- **Log on miss**: `M5.missed: Recommendation generation failed - LLM inference error or insufficient input data`
