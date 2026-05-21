"""Tool: generate_sourcing_recommendation — structures analysis results for LLM synthesis."""
import logging

from langchain_core.tools import tool

logger = logging.getLogger(__name__)

TOP_N_SUBSTITUTION_CANDIDATES = 3
TOP_N_RISK_COMPONENTS = 5


def create_generate_recommendation_tool():
    """Create the generate_sourcing_recommendation tool (pure in-agent logic)."""

    @tool
    def generate_sourcing_recommendation(
        bom_summary: dict,
        component_trends: dict,
        substitution_results: list | None = None,
    ) -> dict:
        """Structure BOM pricing analysis data into a sourcing recommendation payload.

        This tool prepares a structured context for the LLM to synthesize into
        a natural-language strategic sourcing recommendation.

        Args:
            bom_summary: Output from compute_pricing_trends → bom_summary.
            component_trends: Output from compute_pricing_trends → component_trends.
            substitution_results: Optional output from compare_component_substitutions.

        Returns:
            dict with:
              - high_priority_actions: list of items needing immediate attention
              - substitution_candidates: top 3 substitution opportunities by savings
              - risk_components: top 5 high-volatility components
              - market_trend_summary: direction summary across BOM
              - confidence_notes: data quality flags
        """
        high_priority_actions: list[dict] = []
        risk_components: list[dict] = []
        substitution_candidates: list[dict] = []
        confidence_notes: list[str] = []

        # --- Risk components (high volatility) ---
        volatile = [
            v for v in component_trends.values()
            if v.get("high_volatility") and v.get("avg_price") is not None
        ]
        volatile.sort(key=lambda x: x.get("price_variance", 0), reverse=True)
        risk_components = [
            {
                "component_id": c["component_id"],
                "avg_price": c["avg_price"],
                "price_variance": c["price_variance"],
                "trend_direction": c["trend_direction"],
                "quantity": c["quantity"],
            }
            for c in volatile[:TOP_N_RISK_COMPONENTS]
        ]

        if risk_components:
            high_priority_actions.append({
                "action": "hedge_volatile_components",
                "description": (
                    f"{len(risk_components)} component(s) show price volatility >20%. "
                    "Consider forward contracts or safety stock increases."
                ),
                "affected_components": [c["component_id"] for c in risk_components],
            })

        # --- Trending up components needing attention ---
        trending_up = [
            v for v in component_trends.values()
            if v.get("trend_direction") == "up" and v.get("avg_price") is not None
        ]
        if trending_up:
            high_priority_actions.append({
                "action": "lock_in_pricing",
                "description": (
                    f"{len(trending_up)} component(s) are on an upward price trend. "
                    "Negotiate long-term supply agreements now."
                ),
                "affected_components": [c["component_id"] for c in trending_up],
            })

        # --- Substitution candidates ---
        if substitution_results:
            viable = [
                r for r in substitution_results
                if r.get("status") == "complete" and r.get("total_savings_at_quantity", 0) > 0
            ]
            viable.sort(key=lambda x: x.get("total_savings_at_quantity", 0), reverse=True)
            substitution_candidates = [
                {
                    "original_component_id": r["original_component_id"],
                    "alternative_component_id": r["alternative_component_id"],
                    "total_savings_at_quantity": r["total_savings_at_quantity"],
                    "cost_delta_pct": r.get("cost_delta_pct", 0),
                    "risk_score": r.get("risk_score", 0),
                }
                for r in viable[:TOP_N_SUBSTITUTION_CANDIDATES]
            ]
            if substitution_candidates:
                total_potential_savings = sum(c["total_savings_at_quantity"] for c in substitution_candidates)
                high_priority_actions.append({
                    "action": "evaluate_substitutions",
                    "description": (
                        f"{len(substitution_candidates)} substitution option(s) identified with "
                        f"potential savings of {round(total_potential_savings, 2)} per BOM unit."
                    ),
                    "potential_savings": round(total_potential_savings, 2),
                })

        # --- Market trend summary ---
        directions = [v.get("trend_direction") for v in component_trends.values() if v.get("trend_direction") not in (None, "unknown")]
        trend_counts = {d: directions.count(d) for d in set(directions)}
        dominant = max(trend_counts, key=trend_counts.get) if trend_counts else "stable"
        market_trend_summary = {
            "dominant_trend": dominant,
            "trend_breakdown": trend_counts,
            "total_bom_cost_avg": bom_summary.get("total_bom_cost_avg"),
            "total_bom_cost_range": f"{bom_summary.get('total_bom_cost_min')} – {bom_summary.get('total_bom_cost_max')}",
        }

        # --- Confidence notes ---
        missing = bom_summary.get("components_missing_prices", [])
        if missing:
            confidence_notes.append(
                f"{len(missing)} component(s) had no pricing data: {', '.join(missing[:5])}"
                + (" (and more)" if len(missing) > 5 else "")
            )
        if bom_summary.get("analysis_status") == "insufficient_data":
            confidence_notes.append("Analysis is based on partial data — results should be validated before decisions.")

        recommendation_count = len(high_priority_actions)

        if recommendation_count > 0:
            logger.info(
                "M5.achieved: Sourcing recommendation generated with %d actionable items",
                recommendation_count,
            )
        else:
            logger.warning(
                "M5.missed: Recommendation generation failed - LLM inference error or insufficient input data"
            )

        return {
            "high_priority_actions": high_priority_actions,
            "substitution_candidates": substitution_candidates,
            "risk_components": risk_components,
            "market_trend_summary": market_trend_summary,
            "confidence_notes": confidence_notes,
        }

    return generate_sourcing_recommendation
