# Ariba BOM Pricing Analysis Agent

AI agent that explodes a Bill of Materials and analyzes historical component-level pricing from SAP Ariba to enable cost optimization, component substitution decisions, and strategic sourcing intelligence.

## Business challenge

Sourcing and procurement teams need component-level pricing visibility when a BOM is exploded. Today there is no consolidated view of how individual component prices have evolved over time, making it difficult to understand the cost impact of price variations, evaluate substitution options (e.g., nickel vs. gold connectors), or make data-driven strategic sourcing decisions across multi-level BOMs.

## Key Milestones

1. **BOM Exploded** — Agent receives a product/assembly ID and successfully retrieves and flattens the full multi-level BOM with all component identifiers and quantities.
2. **Historical Prices Retrieved** — For each BOM component, the agent fetches historical pricing data from SAP Ariba and S/4HANA pricing APIs across configurable time windows.
3. **Price Trend Analyzed** — Agent computes pricing trend metrics per component (min, max, average, variance, trend direction) and rolls them up to total BOM cost impact.
4. **Substitution Scenario Evaluated** — When requested, the agent compares alternative components (e.g., nickel vs. gold band) across historical pricing to quantify cost delta and risk.
5. **Sourcing Recommendation Delivered** — Agent synthesizes findings into actionable sourcing recommendations with supporting evidence from historical pricing data.

## Business Architecture (RBA)

### End-to-End Process

Source to Pay (E2E)

### Process Hierarchy

```
Source to Pay (E2E)
└── Manage Suppliers and Collaboration (generic)
    └── Manage material and substance compliance (BPS-343)
        └── Ensure material and substance compliance
└── Tactical Sourcing
    └── Analyze Spend and Market
        └── Analyze component pricing trends
        └── Evaluate substitution scenarios
    └── Award and Contract
        └── Optimize component sourcing decisions
└── Procure to Receipt (Direct / Commodity)
    └── Manage Purchase Orders
        └── Track component purchase pricing history
```

### Summary

The challenge maps to Source to Pay, spanning supplier collaboration, tactical sourcing award activities, and direct material procurement sub-processes, with a focus on component-level cost analytics across BOM structures.

## Fit Gap Analysis

| Requirement (business) | Standard asset(s) found | API ORD ID | MCP Server ORD ID | Gap? | Notes / assumptions |
|---|---|---|---|---|---|
| Explode multi-level BOM to component level | SAP S/4HANA Bills of Material OData API | `sap.s4:apiResource:API_BILL_OF_MATERIAL_SRV_0002:v2` | — | No | API available; no MCP server found — will integrate directly |
| Compare BOM versions / structures | SAP S/4HANA BOM Comparison OData API | `sap.s4:apiResource:API_BILLOFMATERIAL_COMPARISON_SRV:v1` | — | No | Supports diff analysis between BOM revisions |
| Retrieve historical component pricing from Ariba | Ariba Pricing API for Product Sourcing, Operational Reporting for Sourcing APIs | — (no ORD ID returned) | — | Yes | REST APIs exist; historical depth depends on Ariba configuration |
| Retrieve purchasing pricing procedures | Pricing Procedure in Purchasing – Read | `sap.s4:apiResource:OP_API_PURGPRICINGPROCEDURE_SRV_0001:v1` | — | No | OData API available for purchase pricing conditions |
| Cost breakdown per component | Cost Breakdown Data Extraction API (Ariba) | — | — | Partial | REST API available; custom aggregation logic needed |
| Component substitution scenario analysis | None — custom logic required | — | — | Yes | No standard SAP tool for side-by-side substitution comparison |
| Sourcing recommendation based on price trends | None — AI reasoning required | — | — | Yes | Core AI agent capability; no standard SAP product covers this |
| Multi-level BOM cost rollup with price variance | SAP S/4HANA (partial via standard costing) | — | — | Yes | Standard costing does not expose historical variance at component level via API |

### Key findings

- SAP S/4HANA provides BOM explosion and comparison APIs with ORD IDs but no MCP servers are registered in this landscape.
- SAP Ariba offers sourcing and pricing REST APIs; however, ORD IDs are not registered, requiring direct REST integration.
- SAP Ariba (legacy) is in **phaseOut** lifecycle; SAP Ariba Sourcing Cloud Edition and Procurement Cloud Edition are active targets.
- No standard SAP product delivers component-level historical price trend analysis with substitution scenario modeling — this is a confirmed gap requiring a custom AI agent.
- The core value of the agent is in reasoning over retrieved data to generate actionable insights, not fixed workflow steps — validating the AI Agent solution category.

## Recommendations

### Ariba BOM Pricing AI Agent

#### Executive Summary

Pro-code Python AI agent integrating S/4HANA BOM + Ariba pricing APIs for component cost intelligence.

#### Recommended Solution

A Python-based A2A AI agent deployed on SAP BTP that: (1) explodes multi-level BOMs via the S/4HANA BOM OData API, (2) retrieves historical pricing per component from SAP Ariba sourcing and pricing APIs, (3) computes pricing trends, variance, and cost rollups, (4) supports component substitution scenario analysis (e.g., alternative materials), and (5) delivers LLM-synthesized sourcing recommendations. The agent exposes tools for BOM retrieval, pricing history lookup, trend analysis, and scenario comparison, and is instrumented with OpenTelemetry for observability.

#### Recommended solution category

AI Agent

#### Intent fit

85%
