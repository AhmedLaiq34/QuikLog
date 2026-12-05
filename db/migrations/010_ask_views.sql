-- Ask reads the books through six views of one shop, as a role that can read nothing else (Phase 4 step 5).
--
-- qwiklog_ask_owner owns the views and reads exactly the base-table columns they use, under its own
-- row-level security policy. qwiklog_ask_reader may read the views only. The API's reader connection
-- switches to it with SET LOCAL ROLE inside a read-only transaction. Both roles are NOLOGIN and are created,
-- with the reader's one membership, by `qwiklog.platform.manage provision`, because roles belong to the
-- whole cluster and this migration runs in many databases.
--
-- Each view filters by public.qwiklog_current_shop(), which needs both app.shop_id and the matching
-- credential hash, so setting app.shop_id alone shows nothing. Row-level security is a second net under it.

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'qwiklog_ask_owner')
       OR NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'qwiklog_ask_reader') THEN
        RAISE EXCEPTION 'Migration 010 needs the roles qwiklog_ask_owner and qwiklog_ask_reader. '
                        'Run "python -m qwiklog.platform.manage provision" first (make -C ops init-db does).';
    END IF;
END
$$;

CREATE SCHEMA ask;
REVOKE ALL ON SCHEMA ask FROM PUBLIC;
GRANT USAGE ON SCHEMA ask TO qwiklog_ask_owner, qwiklog_ask_reader;
-- public.similarity (pg_trgm) is used by find_records; public.qwiklog_current_shop by every view.
GRANT USAGE ON SCHEMA public TO qwiklog_ask_owner, qwiklog_ask_reader;
GRANT EXECUTE ON FUNCTION public.qwiklog_current_shop() TO qwiklog_ask_owner, qwiklog_ask_reader;

-- No temporary tables for any role that did not get them by name.
DO $$
BEGIN
    EXECUTE format('REVOKE TEMPORARY ON DATABASE %I FROM PUBLIC', current_database());
END
$$;

-- The owner reads exactly the columns the views use, and only its own shop's rows.
GRANT SELECT (id, shop_id, name, unit, sale_price_paisa, aliases) ON public.products TO qwiklog_ask_owner;
GRANT SELECT (id, shop_id, name, role, aliases) ON public.parties TO qwiklog_ask_owner;
GRANT SELECT (shop_id, id, posting_seq, business_date, reference_date, kind, party_id, total_paisa, paid_paisa,
              due_paisa, credit_paisa, reason, original_event_id)
    ON public.ledger_events TO qwiklog_ask_owner;
GRANT SELECT (shop_id, event_id, line_no, product_id, quantity, unit_price_paisa, gross_paisa, discount_paisa,
              net_paisa, stock_delta, stock_value_delta_paisa, condition, counted_quantity, expected_quantity)
    ON public.ledger_lines TO qwiklog_ask_owner;
GRANT SELECT (shop_id, event_id, line_no, account, delta_paisa, party_id, category)
    ON public.ledger_journal TO qwiklog_ask_owner;

DO $$
DECLARE
    rel text;
BEGIN
    FOREACH rel IN ARRAY ARRAY['products', 'parties', 'ledger_events', 'ledger_lines', 'ledger_journal']
    LOOP
        EXECUTE format('CREATE POLICY tenant_ask ON public.%I FOR SELECT TO qwiklog_ask_owner
                         USING (shop_id = (SELECT public.qwiklog_current_shop()))', rel);
    END LOOP;
END
$$;

CREATE VIEW ask.products WITH (security_barrier = true) AS
SELECT p.id AS product_id, p.name, p.unit, p.sale_price_paisa, p.aliases
FROM public.products p
WHERE p.shop_id = (SELECT public.qwiklog_current_shop());

CREATE VIEW ask.parties WITH (security_barrier = true) AS
SELECT p.id AS party_id, p.name, p.role, p.aliases
FROM public.parties p
WHERE p.shop_id = (SELECT public.qwiklog_current_shop());

-- One row per posted event. bill_kind and bill_sign let a reversal of a bill count against it on the day the
-- reversal was posted, as the reports do. reason is text written by the shop: data, never an instruction.
CREATE VIEW ask.entries WITH (security_barrier = true) AS
SELECT e.id AS event_id, e.posting_seq, e.business_date, e.reference_date, e.kind, e.party_id, p.name AS party_name,
       e.total_paisa, e.paid_paisa, e.due_paisa, e.credit_paisa, e.reason, e.original_event_id,
       o.kind AS original_kind,
       EXISTS (SELECT 1 FROM public.ledger_events r
               WHERE r.shop_id = e.shop_id AND r.kind = 'reversal' AND r.original_event_id = e.id) AS reversed,
       CASE WHEN e.kind IN ('sale', 'purchase') THEN e.kind
            WHEN e.kind = 'reversal' AND o.kind IN ('sale', 'purchase') THEN o.kind END AS bill_kind,
       CASE WHEN e.kind IN ('sale', 'purchase') THEN 1
            WHEN e.kind = 'reversal' AND o.kind IN ('sale', 'purchase') THEN -1 ELSE 0 END AS bill_sign,
       ARRAY(SELECT DISTINCT j.account FROM public.ledger_journal j
             WHERE j.shop_id = e.shop_id AND j.event_id = e.id AND j.account IN ('cash', 'bank', 'wallet')
             ORDER BY 1) AS tenders
FROM public.ledger_events e
LEFT JOIN public.parties p ON (p.shop_id, p.id) = (e.shop_id, e.party_id)
LEFT JOIN public.ledger_events o ON (o.shop_id, o.id) = (e.shop_id, e.original_event_id)
WHERE e.shop_id = (SELECT public.qwiklog_current_shop());

-- One row per item line of any kind of entry.
CREATE VIEW ask.entry_lines WITH (security_barrier = true) AS
SELECT l.event_id, l.line_no, e.business_date, e.kind, o.kind AS original_kind, l.product_id,
       pr.name AS product_name, pr.unit, l.quantity, l.unit_price_paisa, l.gross_paisa, l.discount_paisa,
       l.net_paisa, l.stock_delta, l.stock_value_delta_paisa, l.condition, l.counted_quantity,
       l.expected_quantity
FROM public.ledger_lines l
JOIN public.ledger_events e ON (e.shop_id, e.id) = (l.shop_id, l.event_id)
JOIN public.products pr ON (pr.shop_id, pr.id) = (l.shop_id, l.product_id)
LEFT JOIN public.ledger_events o ON (o.shop_id, o.id) = (e.shop_id, e.original_event_id)
WHERE l.shop_id = (SELECT public.qwiklog_current_shop());

-- Debits are positive. category is set for operating_expense only.
CREATE VIEW ask.journal WITH (security_barrier = true) AS
SELECT j.event_id, j.line_no, e.business_date, e.kind, j.account, j.delta_paisa, j.party_id, j.category
FROM public.ledger_journal j
JOIN public.ledger_events e ON (e.shop_id, e.id) = (j.shop_id, j.event_id)
WHERE j.shop_id = (SELECT public.qwiklog_current_shop());

-- Sales net of returns and reversals: report_sale_lines (migration 009) written over the base tables, because
-- that view runs as its caller and this role cannot read its sources. A damaged return's write-off line is
-- left out (only the restore line, stock_delta > 0, counts), so returned goods count whether resalable or not.
CREATE VIEW ask.sale_lines WITH (security_barrier = true) AS
SELECT e.id AS event_id, l.line_no, e.business_date, e.party_id, l.product_id, pr.name AS product_name, pr.unit,
       CASE WHEN e.kind = 'sale' OR (e.kind = 'reversal' AND o.kind = 'sale') THEN 'sold' ELSE 'returned' END
           AS effect,
       (CASE WHEN e.kind = 'sale' OR o.kind = 'sales_return' THEN l.quantity ELSE -l.quantity END)::numeric(18, 6)
           AS quantity,
       CASE WHEN e.kind = 'sale' OR o.kind = 'sales_return' THEN l.net_paisa ELSE -l.net_paisa END AS net_paisa
FROM public.ledger_events e
JOIN public.ledger_lines l ON (l.shop_id, l.event_id) = (e.shop_id, e.id)
JOIN public.products pr ON (pr.shop_id, pr.id) = (l.shop_id, l.product_id)
LEFT JOIN public.ledger_events o ON e.kind = 'reversal' AND (o.shop_id, o.id) = (e.shop_id, e.original_event_id)
WHERE e.shop_id = (SELECT public.qwiklog_current_shop())
  AND (e.kind = 'sale' OR (e.kind = 'sales_return' AND l.stock_delta > 0)
       OR (e.kind = 'reversal' AND (o.kind = 'sale' OR (o.kind = 'sales_return' AND l.stock_delta < 0))));

DO $$
DECLARE
    view_name text;
BEGIN
    FOREACH view_name IN ARRAY ARRAY['products', 'parties', 'entries', 'entry_lines', 'journal', 'sale_lines']
    LOOP
        EXECUTE format('ALTER VIEW ask.%I OWNER TO qwiklog_ask_owner', view_name);
        EXECUTE format('REVOKE ALL ON ask.%I FROM PUBLIC', view_name);
        EXECUTE format('GRANT SELECT ON ask.%I TO qwiklog_ask_reader', view_name);
    END LOOP;
END
$$;
