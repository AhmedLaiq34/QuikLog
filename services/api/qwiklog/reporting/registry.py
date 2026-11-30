"""The measures the product can report, and the view each one reads."""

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
