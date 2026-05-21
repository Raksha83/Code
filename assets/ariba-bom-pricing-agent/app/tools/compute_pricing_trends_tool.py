"""Tool: compute_pricing_trends — in-agent computation of pricing trends and BOM cost rollup."""
import logging
import statistics

from langchain_core.tools import tool

logger = logging.getLogger(__name__)

VOLATILITY_THRESHOLD = 0.20  # 20% variance relative to average = high volatility


def _linear_trend(prices: list[float]) -> str:
    """Return 'up', 'down', or 'stable' based on linear regression slope."""
    n = len(prices)
    if n < 2:
        return "stable"
    x_mean = (n - 1) / 2
    y_mean = sum(prices) / n
    numerator = sum((i - x_mean) * (prices[i] - y_mean) for i in range(n))
    denominator = sum((i - x_mean) ** 2 for i in range(n))
    if denominator == 0:
        return "stable"
    slope = numerator / denominator
    relative_slope = abs(slope) / (y_mean or 1)
    if relative_slope < 0.01:
        return "stable"
    return "up" if slope > 0 else "down"


def create_compute_pricing_trends_tool():
    """Create the compute_pricing_trends tool (pure in-agent computation)."""

    @tool
    def compute_pricing_trends(
        pricing_history: dict,
        component_quantities: dict,
    ) -> dict:
        """Compute per-component pricing trend metrics and overall BOM cost rollup.

        Args:
            pricing_history: Dict keyed by component_id → list of
                {date, price, currency, supplier_id, source} records
                (output of get_component_pricing_history).
            component_quantities: Dict keyed by component_id → quantity in BOM
                (derived from explode_bom output).

        Returns:
            dict with:
              - component_trends: per-component metrics dict
              - bom_summary: total BOM cost rollup and high-volatility flags
        """
        component_trends: dict = {}
        high_volatility_components: list[str] = []

        total_min = 0.0
        total_max = 0.0
        total_avg = 0.0
        components_missing_prices: list[str] = []

        for comp_id, records in pricing_history.items():
            qty = float(component_quantities.get(comp_id, 1))
            prices = [r["price"] for r in records if r.get("price") is not None]

            if not prices:
                components_missing_prices.append(comp_id)
                component_trends[comp_id] = {
                    "component_id": comp_id,
                    "quantity": qty,
                    "min_price": None,
                    "max_price": None,
                    "avg_price": None,
                    "price_variance": None,
                    "trend_direction": "unknown",
                    "latest_price": None,
                    "high_volatility": False,
                    "data_points": 0,
                }
                continue

            min_price = min(prices)
            max_price = max(prices)
            avg_price = statistics.mean(prices)
            variance = statistics.variance(prices) if len(prices) > 1 else 0.0
            latest_price = prices[-1]
            trend = _linear_trend(prices)

            # High volatility: std dev > 20% of avg
            std_dev = variance ** 0.5
            is_volatile = (std_dev / avg_price) > VOLATILITY_THRESHOLD if avg_price else False
            if is_volatile:
                high_volatility_components.append(comp_id)

            component_trends[comp_id] = {
                "component_id": comp_id,
                "quantity": qty,
                "min_price": round(min_price, 4),
                "max_price": round(max_price, 4),
                "avg_price": round(avg_price, 4),
                "price_variance": round(variance, 4),
                "trend_direction": trend,
                "latest_price": round(latest_price, 4),
                "high_volatility": is_volatile,
                "data_points": len(prices),
            }

            total_min += min_price * qty
            total_max += max_price * qty
            total_avg += avg_price * qty

        if not component_trends or all(v["avg_price"] is None for v in component_trends.values()):
            logger.warning("M3.missed: Trend analysis failed due to insufficient pricing data")
            return {
                "component_trends": component_trends,
                "bom_summary": {
                    "total_bom_cost_min": None,
                    "total_bom_cost_max": None,
                    "total_bom_cost_avg": None,
                    "high_volatility_components": [],
                    "components_missing_prices": components_missing_prices,
                    "analysis_status": "insufficient_data",
                },
            }

        bom_summary = {
            "total_bom_cost_min": round(total_min, 2),
            "total_bom_cost_max": round(total_max, 2),
            "total_bom_cost_avg": round(total_avg, 2),
            "high_volatility_components": high_volatility_components,
            "components_missing_prices": components_missing_prices,
            "analysis_status": "complete",
        }

        logger.info(
            "M3.achieved: Trend analysis complete - total BOM cost range %s to %s",
            round(total_min, 2), round(total_max, 2),
        )
        return {"component_trends": component_trends, "bom_summary": bom_summary}

    return compute_pricing_trends
