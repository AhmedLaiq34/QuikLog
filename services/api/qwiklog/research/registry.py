"""Reporting vocabulary shared by generation, retrieval and validation."""

REGISTRY_VERSION = "posted-facts-v1"

METRICS = {
    "stock": {
        "view": "report_stock_moves", "column": "quantity", "entity_column": "product_id",
        "entity_type": "product", "unit": "quantity", "role": "inventory product",
        "grain": "one signed stock movement", "date_basis": "business_date",
        "period": "closing", "dimensions": ["product"],
        "description": "Sum signed movements through the cutoff for one SKU, in its base unit.",
    },
    "sold_quantity": {
        "view": "report_sale_lines", "column": "quantity", "entity_column": "product_id",
        "entity_type": "product", "unit": "quantity", "role": "sold product",
        "grain": "one posted sale line", "date_basis": "business_date",
        "period": "flow", "dimensions": ["product"],
        "description": "Sum base quantity of posted sale lines for one SKU in the interval.",
    },
    "net_sales": {
        "view": "report_sale_lines", "column": "net_paisa", "entity_column": "product_id",
        "entity_type": "product", "unit": "paisa", "role": "sold product",
        "grain": "one posted sale line", "date_basis": "business_date",
        "period": "flow", "dimensions": ["product", "whole shop"],
        "description": "Sum posted sale-line amounts after allocated discounts in the interval.",
    },
    "receivable": {
        "view": "report_customer_entries", "column": "delta_paisa", "entity_column": "party_id",
        "entity_type": "customer", "unit": "paisa", "role": "receivable customer",
        "grain": "one signed customer receivable entry", "date_basis": "business_date",
        "period": "closing", "dimensions": ["customer"],
        "description": "Sum signed entries for one customer's account from inception through the cutoff.",
    },
}

# The reporting views already carry the dimension key. No fact-to-fact join is
# required. A to-many traversal would multiply the facts passed to SUM.
DIMENSION_EDGES = (
    ("report_stock_moves", "products", "product_id", "product", "inventory product", "many-to-one"),
    ("report_sale_lines", "products", "product_id", "product", "sold product", "many-to-one"),
    ("report_customer_entries", "parties", "party_id", "customer", "receivable customer", "many-to-one"),
)


def paths_for(metric, candidates):
    """Find the shortest approved path (one edge in this reporting schema)."""
    measure = METRICS[metric]
    paths = []
    for candidate in candidates:
        for source, target, key, entity_type, role, cardinality in DIMENSION_EDGES:
            if (source, entity_type, role, cardinality) != (
                measure["view"], candidate["entity_type"], measure["role"], "many-to-one"
            ):
                continue
            paths.append({
                "metric": metric, "candidate_id": candidate["id"], "source": source,
                "role": role, "grain": measure["grain"], "unit": measure["unit"],
                "base_unit": candidate.get("unit") if measure["unit"] == "quantity" else None,
                "steps": [{
                    "from": source, "to": target, "direction": "fact to dimension",
                    "keys": [["shop_id", "shop_id"], [key, "id"]], "cardinality": cardinality,
                    "role": role, "source_grain": measure["grain"],
                    "target_grain": f"one catalog {entity_type} per shop-qualified id",
                }],
            })
    return paths
