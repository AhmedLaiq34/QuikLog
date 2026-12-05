-- Prototype of migration 010 for the Ask lab database only (qwiklog_asklab). Not a product migration.
-- The agent's tools and its guarded SQL read only the schema `ask`, as the role qwiklog_asklab_reader, which can
-- select these views and nothing else. Each view keeps only the current shop's rows (app.shop_id, set by code
-- from the sign-in, never by the model) and leaves out shop_id. In the product these would be security_invoker
-- views over the row-level-security tables; here they run as their owner and filter by the setting.
-- Remove with: DROP SCHEMA ask CASCADE; DROP ROLE qwiklog_asklab_reader;  (the role is cluster-wide)

DROP SCHEMA IF EXISTS ask CASCADE;
CREATE SCHEMA ask;

DO $$ BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'qwiklog_asklab_reader') THEN
        CREATE ROLE qwiklog_asklab_reader NOLOGIN;
    END IF;
END $$;

CREATE VIEW ask.products AS
SELECT id AS product_id, name, unit, sale_price_paisa, aliases FROM public.products
WHERE shop_id = current_setting('app.shop_id')::uuid;

CREATE VIEW ask.parties AS
SELECT id AS party_id, name, role, aliases FROM public.parties
WHERE shop_id = current_setting('app.shop_id')::uuid;

-- One row per posted entry.
CREATE VIEW ask.entries AS
SELECT e.id AS event_id, e.business_date, e.kind, e.party_id, p.name AS party_name, e.total_paisa, e.paid_paisa,
       e.due_paisa, e.credit_paisa, e.original_event_id, e.reason, e.posting_seq
FROM public.ledger_events e LEFT JOIN public.parties p ON p.id = e.party_id
WHERE e.shop_id = current_setting('app.shop_id')::uuid;

-- One row per item line of an entry (sales, purchases, returns, counts, opening stock, reversals).
CREATE VIEW ask.entry_lines AS
SELECT l.event_id, e.business_date, e.kind, l.line_no, l.product_id, pr.name AS product_name, pr.unit,
       l.quantity, l.unit_price_paisa, l.net_paisa, l.stock_delta, l.condition
FROM public.ledger_lines l JOIN public.ledger_events e ON e.shop_id = l.shop_id AND e.id = l.event_id
JOIN public.products pr ON pr.id = l.product_id
WHERE l.shop_id = current_setting('app.shop_id')::uuid;

-- Every money movement, debit positive. Accounts: cash, bank, wallet, receivable, payable, inventory, sales,
-- sales_returns, cogs, operating_expense (with category), shrinkage, damage, purchase_return_variance,
-- opening_equity, count_gain.
CREATE VIEW ask.journal AS
SELECT j.event_id, e.business_date, e.kind, j.account, j.delta_paisa, j.party_id, j.category
FROM public.ledger_journal j JOIN public.ledger_events e ON e.shop_id = j.shop_id AND e.id = j.event_id
WHERE j.shop_id = current_setting('app.shop_id')::uuid;

-- Product sales net of returns and reversals: the same rule as public.report_sale_lines (migration 009,
-- decision D1), written over the base tables because that view checks the caller's own rights.
CREATE VIEW ask.sale_lines AS
SELECT e.id AS event_id, e.business_date, l.product_id, pr.name AS product_name, pr.unit,
       (CASE WHEN e.kind = 'sale' OR o.kind = 'sales_return' THEN l.quantity ELSE -l.quantity END) AS quantity,
       CASE WHEN e.kind = 'sale' OR o.kind = 'sales_return' THEN l.net_paisa ELSE -l.net_paisa END AS net_paisa
FROM public.ledger_events e
JOIN public.ledger_lines l ON (l.shop_id, l.event_id) = (e.shop_id, e.id)
JOIN public.products pr ON pr.id = l.product_id
LEFT JOIN public.ledger_events o ON e.kind = 'reversal' AND (o.shop_id, o.id) = (e.shop_id, e.original_event_id)
WHERE e.shop_id = current_setting('app.shop_id')::uuid
  AND (e.kind = 'sale'
       OR (e.kind = 'sales_return' AND l.stock_delta > 0)
       OR (e.kind = 'reversal' AND (o.kind = 'sale' OR (o.kind = 'sales_return' AND l.stock_delta < 0))));

REVOKE ALL ON SCHEMA ask FROM PUBLIC;
GRANT USAGE ON SCHEMA ask TO qwiklog_asklab_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA ask TO qwiklog_asklab_reader;
GRANT USAGE ON SCHEMA public TO qwiklog_asklab_reader;
