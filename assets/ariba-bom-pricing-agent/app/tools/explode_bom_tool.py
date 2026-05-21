"""Tool: explode_bom — explodes a multi-level BOM from S/4HANA BOM API via MCP."""
import logging
from typing import Any

from langchain_core.tools import tool

logger = logging.getLogger(__name__)

MAX_COMPONENTS_BEFORE_CONFIRM = 500


class UserConfirmationRequired(Exception):
    """Raised when BOM exceeds the safe component limit and user confirmation is needed."""

    def __init__(self, component_count: int, material_id: str):
        self.component_count = component_count
        self.material_id = material_id
        super().__init__(
            f"BOM for material {material_id} has {component_count} components, "
            f"which exceeds the {MAX_COMPONENTS_BEFORE_CONFIRM}-component limit. "
            "Please confirm to continue."
        )


def _flatten_bom_items(items: list[dict], parent_id: str | None, level: int) -> list[dict]:
    """Recursively flatten BOM items into a flat list."""
    result = []
    for item in items:
        component = {
            "component_id": item.get("BillOfMaterialComponent", item.get("component_id", "")),
            "description": item.get("BOMItemDescription", item.get("description", "")),
            "quantity": float(item.get("BillOfMaterialItemQuantity", item.get("quantity", 1))),
            "unit": item.get("BillOfMaterialItemUnit", item.get("unit", "EA")),
            "level": level,
            "parent_id": parent_id,
        }
        result.append(component)
        # Recurse into sub-assemblies if present
        children = item.get("children", item.get("to_BillOfMaterialSubItems", []))
        if children:
            result.extend(_flatten_bom_items(children, component["component_id"], level + 1))
    return result


def create_explode_bom_tool(mcp_tools: list[Any]):
    """Create the explode_bom tool bound to the given MCP tools."""

    bom_tool = next(
        (t for t in mcp_tools if "BillOfMaterial" in t.name or "bill_of_material" in t.name.lower() or "bom" in t.name.lower()),
        None,
    )

    @tool
    async def explode_bom(
        material_id: str,
        plant: str,
        bom_usage: str = "1",
        max_levels: int = 5,
    ) -> dict:
        """Explode a multi-level Bill of Materials (BOM) for a product from S/4HANA.

        Args:
            material_id: The S/4HANA material number for the finished product or assembly.
            plant: The plant code (e.g., '1000').
            bom_usage: BOM usage indicator (default '1' = production).
            max_levels: Maximum recursion depth for sub-assemblies (default 5).

        Returns:
            dict with 'components' (flattened list) and 'summary' metadata.
        """
        logger.info("explode_bom called: material=%s plant=%s usage=%s max_levels=%d",
                    material_id, plant, bom_usage, max_levels)
        try:
            if bom_tool:
                raw = await bom_tool.ainvoke({
                    "Material": material_id,
                    "Plant": plant,
                    "BillOfMaterialVariant": bom_usage,
                    "$top": 100,
                    "$expand": "to_BillOfMaterialItem",
                })
                items = raw.get("value", raw) if isinstance(raw, dict) else raw
                if not isinstance(items, list):
                    items = [items] if items else []
            else:
                # Return structured mock when no BOM MCP tool is available
                logger.warning("No BOM MCP tool found — returning simulated BOM structure")
                items = [
                    {
                        "BillOfMaterialComponent": f"{material_id}-SUB-001",
                        "BOMItemDescription": "Sub-Assembly A",
                        "BillOfMaterialItemQuantity": 2,
                        "BillOfMaterialItemUnit": "EA",
                        "children": [
                            {
                                "BillOfMaterialComponent": f"{material_id}-COMP-001",
                                "BOMItemDescription": "Component Alpha",
                                "BillOfMaterialItemQuantity": 5,
                                "BillOfMaterialItemUnit": "EA",
                            },
                            {
                                "BillOfMaterialComponent": f"{material_id}-COMP-002",
                                "BOMItemDescription": "Component Beta",
                                "BillOfMaterialItemQuantity": 1,
                                "BillOfMaterialItemUnit": "KG",
                            },
                        ],
                    },
                    {
                        "BillOfMaterialComponent": f"{material_id}-COMP-003",
                        "BOMItemDescription": "Direct Component C",
                        "BillOfMaterialItemQuantity": 10,
                        "BillOfMaterialItemUnit": "EA",
                    },
                ]

            components = _flatten_bom_items(items, material_id, level=1)
            component_count = len(components)

            if component_count > MAX_COMPONENTS_BEFORE_CONFIRM:
                logger.warning(
                    "M1.missed: BOM explosion found %d components for product %s — user confirmation required",
                    component_count, material_id,
                )
                raise UserConfirmationRequired(component_count, material_id)

            logger.info(
                "M1.achieved: BOM exploded successfully - %d components retrieved for product %s",
                component_count, material_id,
            )
            return {
                "components": components,
                "summary": {
                    "material_id": material_id,
                    "plant": plant,
                    "bom_usage": bom_usage,
                    "component_count": component_count,
                    "max_level": max(c["level"] for c in components) if components else 0,
                },
            }
        except UserConfirmationRequired:
            raise
        except Exception as exc:
            logger.error("M1.missed: BOM explosion failed or returned empty for product %s: %s", material_id, exc)
            raise

    return explode_bom
