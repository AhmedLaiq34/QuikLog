-- Ledger completion (Phase 1, ADR 002): six more event kinds, nine more accounts, split tenders,
-- returns, counts, corrections, and the database checks that keep every kind honest.

-- Events: the new kinds and what each amount means for each kind.
ALTER TABLE public.ledger_events
    DROP CONSTRAINT ledger_events_kind_check,
    DROP CONSTRAINT ledger_events_check,          -- due = total - paid; check1 (a due amount needs a party) stays
    ADD CONSTRAINT ledger_events_kind_check CHECK (kind IN ('purchase','sale','customer_receipt',
        'supplier_payment','opening','expense','sales_return','purchase_return','stock_count','reversal')),
    ADD COLUMN credit_paisa bigint NOT NULL DEFAULT 0 CHECK (credit_paisa >= 0),
    ADD COLUMN original_event_id uuid,
    ADD COLUMN replaces_event_id uuid,
    ADD COLUMN reason text CHECK (btrim(reason) <> '' AND length(reason) <= 500),
    ADD COLUMN reference_date date,
    ADD FOREIGN KEY (shop_id, original_event_id) REFERENCES public.ledger_events(shop_id, id),
    ADD FOREIGN KEY (shop_id, replaces_event_id) REFERENCES public.ledger_events(shop_id, id),
    ADD CONSTRAINT ledger_events_amounts CHECK (CASE
        WHEN kind IN ('sale','purchase') THEN total_paisa = paid_paisa + due_paisa AND credit_paisa = 0
        WHEN kind IN ('customer_receipt','supplier_payment')
            THEN total_paisa = paid_paisa AND due_paisa = 0 AND credit_paisa = 0
        WHEN kind = 'opening' THEN paid_paisa = 0 AND credit_paisa = 0
            AND due_paisa = CASE WHEN party_id IS NULL THEN 0 ELSE total_paisa END
        WHEN kind = 'expense' THEN total_paisa = paid_paisa AND total_paisa > 0 AND due_paisa = 0
            AND credit_paisa = 0 AND party_id IS NULL
        WHEN kind IN ('sales_return','purchase_return')
            THEN total_paisa = paid_paisa + credit_paisa AND due_paisa = 0
        ELSE paid_paisa = 0 AND due_paisa = 0 AND credit_paisa = 0 END),
    ADD CONSTRAINT ledger_events_original CHECK (
        (kind IN ('sales_return','purchase_return','reversal')) = (original_event_id IS NOT NULL)),
    ADD CONSTRAINT ledger_events_reference CHECK (
        reference_date IS NULL OR (reference_date <= business_date AND reason IS NOT NULL));
-- An event is reversed once, and replaced once.
CREATE UNIQUE INDEX ledger_events_one_reversal
    ON public.ledger_events (shop_id, original_event_id) WHERE kind = 'reversal';
CREATE UNIQUE INDEX ledger_events_one_replacement ON public.ledger_events (shop_id, replaces_event_id);

ALTER TABLE public.ledger_lines
    ADD COLUMN original_line_no integer,
    ADD COLUMN condition text CHECK (condition IN ('resalable','damaged')),
    ADD COLUMN counted_quantity numeric(18,6),
    ADD COLUMN expected_quantity numeric(18,6);

-- Expense categories are the fixed list of decision D2. Owner-made categories need a later migration.
ALTER TABLE public.ledger_journal
    DROP CONSTRAINT ledger_journal_account_check,
    ADD COLUMN category text,
    ADD CONSTRAINT ledger_journal_account_check CHECK (account IN ('cash','bank','wallet','inventory',
        'receivable','payable','sales','cogs','opening_equity','sales_returns','operating_expense',
        'shrinkage','count_gain','damage','purchase_return_variance')),
    ADD CONSTRAINT ledger_journal_category CHECK ((account = 'operating_expense') = (category IS NOT NULL)
        AND (category IS NULL OR category IN ('rent','utilities','wages','transport','cleaning',
                                              'packaging','repairs','fees','other')));

-- A reversal copies an allocation with the opposite sign, so a negative amount is possible.
-- qwiklog_check_allocation decides where each sign may appear.
ALTER TABLE public.ledger_allocations
    DROP CONSTRAINT ledger_allocations_amount_paisa_check,
    ADD CONSTRAINT ledger_allocations_amount_paisa_check CHECK (amount_paisa <> 0);

-- A replacement draft names the event it replaces when it is created, and never changes it
-- (the writer's UPDATE grant on drafts is only version and status).
ALTER TABLE public.ledger_drafts
    ADD COLUMN replaces_event_id uuid,
    ADD FOREIGN KEY (shop_id, replaces_event_id) REFERENCES public.ledger_events(shop_id, id);

-- Net sales and quantity sold subtract returns and reversals (decision D1), or Ask would disagree
-- with the profit report. The cast keeps the column type that the old view had.
CREATE OR REPLACE VIEW public.report_sale_lines WITH (security_invoker = true) AS
SELECT e.shop_id, e.id AS event_id, e.business_date, l.product_id,
       (CASE WHEN e.kind = 'sale' OR o.kind = 'sales_return' THEN l.quantity
             ELSE -l.quantity END)::numeric(18,6) AS quantity,
       CASE WHEN e.kind = 'sale' OR o.kind = 'sales_return' THEN l.net_paisa ELSE -l.net_paisa END AS net_paisa
FROM public.ledger_events e
JOIN public.ledger_lines l ON (l.shop_id, l.event_id) = (e.shop_id, e.id)
LEFT JOIN public.ledger_events o ON e.kind = 'reversal' AND (o.shop_id, o.id) = (e.shop_id, e.original_event_id)
WHERE e.kind = 'sale'
   OR (e.kind = 'sales_return' AND l.stock_delta > 0)                 -- not the damaged write-off
   OR (e.kind = 'reversal' AND (o.kind = 'sale' OR (o.kind = 'sales_return' AND l.stock_delta < 0)));
GRANT SELECT (original_event_id) ON public.ledger_events TO qwiklog_reader;

-- Opening balances. The migration below uses this for existing shops, and seeding for a new one.
-- payload_hash is the marker 'migration-009': confirm() hashes the text of Python's JSON, which SQL
-- cannot reproduce. The caller supplies the approving actor. p_seq NULL takes the next sequence
-- number; a number places the event before everything (the migration passes 0).
CREATE FUNCTION public.qwiklog_post_opening_cash(p_shop uuid, p_actor uuid, p_paisa bigint, p_date date, p_seq bigint)
RETURNS uuid LANGUAGE plpgsql SET search_path = pg_catalog, pg_temp AS $$
DECLARE
    d uuid := gen_random_uuid();
    e uuid := gen_random_uuid();
    payload jsonb := jsonb_build_object('draft_type', 'opening', 'input', jsonb_build_object(
        'kind', 'opening', 'stock', '[]'::jsonb,
        'tenders', jsonb_build_array(jsonb_build_object('tender', 'cash', 'amount_paisa', p_paisa))));
BEGIN
    INSERT INTO public.ledger_drafts (shop_id, id, text, actor_id) VALUES (p_shop, d, 'Opening cash', p_actor);
    INSERT INTO public.ledger_revisions (shop_id, draft_id, version, payload, actor_id)
        VALUES (p_shop, d, 1, payload, p_actor);
    IF p_seq IS NULL THEN                                             -- seeding a new shop
        INSERT INTO public.ledger_events (shop_id, id, draft_id, draft_version, idempotency_key, payload_hash,
            actor_id, kind, total_paisa, due_paisa, paid_paisa, business_date)
        VALUES (p_shop, e, d, 1, 'opening-cash', 'migration-009', p_actor, 'opening', p_paisa, 0, 0, p_date);
    ELSE                                                              -- an existing shop: before everything
        INSERT INTO public.ledger_events (shop_id, id, draft_id, draft_version, idempotency_key, payload_hash,
            actor_id, kind, total_paisa, due_paisa, paid_paisa, business_date, posting_seq)
        OVERRIDING SYSTEM VALUE
        VALUES (p_shop, e, d, 1, 'opening-cash', 'migration-009', p_actor, 'opening', p_paisa, 0, 0, p_date, p_seq);
    END IF;
    INSERT INTO public.ledger_journal (shop_id, event_id, line_no, account, delta_paisa)
        VALUES (p_shop, e, 1, 'cash', p_paisa), (p_shop, e, 2, 'opening_equity', -p_paisa);
    UPDATE public.ledger_drafts SET status = 'posted' WHERE (shop_id, id) = (p_shop, d);
    RETURN e;
END
$$;
REVOKE ALL ON FUNCTION public.qwiklog_post_opening_cash(uuid, uuid, bigint, date, bigint) FROM PUBLIC;

-- ---------------------------------------------------------------------------------------------
-- Helpers. The deferred checks below run as the writer, so the writer needs EXECUTE on whatever
-- they call. Nothing else is granted: the reader and PUBLIC cannot call any of these.
-- ---------------------------------------------------------------------------------------------

-- A standing event is posted, is not itself a reversal, and has not been reversed.
CREATE FUNCTION public.qwiklog_is_standing(p_shop uuid, p_event uuid) RETURNS boolean
LANGUAGE sql STABLE SET search_path = pg_catalog, pg_temp AS $$
    SELECT e.kind <> 'reversal'
       AND EXISTS (SELECT 1 FROM public.ledger_drafts d
                   WHERE (d.shop_id, d.id, d.version) = (e.shop_id, e.draft_id, e.draft_version)
                     AND d.status = 'posted')
       AND NOT EXISTS (SELECT 1 FROM public.ledger_events r
                       JOIN public.ledger_drafts rd ON (rd.shop_id, rd.id, rd.version) = (r.shop_id, r.draft_id, r.draft_version)
                       WHERE r.kind = 'reversal' AND (r.shop_id, r.original_event_id) = (e.shop_id, e.id)
                         AND rd.status = 'posted')
    FROM public.ledger_events e WHERE (e.shop_id, e.id) = (p_shop, p_event)
$$;

-- The later standing events that stop an event being reversed: they moved a product that it moved,
-- or allocated to, or returned against, the event itself, a document it allocated to, or its original.
-- Only events with a lower sequence number than p_before count (NULL: all), so that a validator
-- running for a reversal does not count the replacement that follows it.
CREATE FUNCTION public.qwiklog_dependents(p_shop uuid, p_event uuid, p_before bigint)
RETURNS TABLE (event_id uuid, kind text, business_date date, posting_seq bigint)
LANGUAGE sql STABLE SET search_path = pg_catalog, pg_temp AS $$
    WITH target AS (
        SELECT t.id, t.posting_seq, t.original_event_id FROM public.ledger_events t
        WHERE (t.shop_id, t.id) = (p_shop, p_event)
    ), documents AS (
        SELECT t.id AS doc FROM target t
        UNION SELECT a.invoice_id FROM public.ledger_allocations a WHERE (a.shop_id, a.event_id) = (p_shop, p_event)
        UNION SELECT t.original_event_id FROM target t WHERE t.original_event_id IS NOT NULL
    )
    SELECT e.id, e.kind, e.business_date, e.posting_seq
    FROM public.ledger_events e CROSS JOIN target t
    WHERE e.shop_id = p_shop AND e.posting_seq > t.posting_seq
      AND (p_before IS NULL OR e.posting_seq < p_before)
      AND public.qwiklog_is_standing(e.shop_id, e.id)
      AND (EXISTS (SELECT 1 FROM public.ledger_lines l
                   WHERE (l.shop_id, l.event_id) = (e.shop_id, e.id)
                     AND l.product_id IN (SELECT m.product_id FROM public.ledger_lines m
                                          WHERE (m.shop_id, m.event_id) = (p_shop, p_event)))
        OR EXISTS (SELECT 1 FROM public.ledger_allocations a
                   WHERE (a.shop_id, a.event_id) = (e.shop_id, e.id)
                     AND a.invoice_id IN (SELECT doc FROM documents))
        OR e.original_event_id IN (SELECT doc FROM documents))
    ORDER BY e.posting_seq
$$;

-- What every kind must satisfy: the draft is posted at the current version, the journal balances
-- with no zero entry, only the accounts the kind may use appear, a party appears only as the event's
-- party, there is at most one leg per tender (all of one sign, adding up to p_tender_total, when given),
-- and the inventory account equals the sum of the line values. Returns every account's total.
CREATE FUNCTION public.qwiklog_check_entry(p_shop uuid, p_event uuid, p_accounts text[],
                                           p_tender_sign integer, p_tender_total bigint)
RETURNS jsonb LANGUAGE plpgsql STABLE SET search_path = pg_catalog, pg_temp AS $$
DECLARE
    e public.ledger_events;
    j record;
    totals jsonb;
BEGIN
    SELECT * INTO e FROM public.ledger_events WHERE (shop_id, id) = (p_shop, p_event);
    IF NOT FOUND OR NOT EXISTS (
        SELECT 1 FROM public.ledger_drafts
        WHERE (shop_id, id, version) = (e.shop_id, e.draft_id, e.draft_version) AND status = 'posted'
    ) THEN
        RAISE EXCEPTION 'Event must consume the current draft' USING ERRCODE = '23514';
    END IF;
    SELECT coalesce(sum(delta_paisa), 0) AS balance,
           count(*) FILTER (WHERE delta_paisa = 0) AS zeros,
           count(*) FILTER (WHERE account <> ALL (p_accounts)) AS foreign_accounts,
           count(*) FILTER (WHERE party_id IS NOT NULL AND party_id IS DISTINCT FROM e.party_id) AS other_parties,
           count(*) FILTER (WHERE account IN ('cash','bank','wallet')) AS legs,
           count(DISTINCT account) FILTER (WHERE account IN ('cash','bank','wallet')) AS tenders,
           count(*) FILTER (WHERE account IN ('cash','bank','wallet')
                            AND (delta_paisa > 0) <> (p_tender_sign > 0)) AS wrong_sign,
           coalesce(sum(delta_paisa) FILTER (WHERE account IN ('cash','bank','wallet')), 0) AS tender_sum,
           coalesce(sum(delta_paisa) FILTER (WHERE account = 'inventory'), 0) AS inventory
      INTO j FROM public.ledger_journal WHERE (shop_id, event_id) = (e.shop_id, e.id);
    IF j.balance <> 0 OR j.zeros <> 0 OR j.foreign_accounts <> 0 OR j.other_parties <> 0
       OR j.legs <> j.tenders OR j.wrong_sign <> 0
       OR (p_tender_total IS NOT NULL AND j.tender_sum <> p_tender_total)
       OR j.inventory <> (SELECT coalesce(sum(stock_value_delta_paisa), 0) FROM public.ledger_lines
                          WHERE (shop_id, event_id) = (e.shop_id, e.id)) THEN
        RAISE EXCEPTION 'Journal disagrees with the event or stock movements' USING ERRCODE = '23514';
    END IF;
    SELECT jsonb_object_agg(a.account, coalesce(s.total, 0)) INTO totals
    FROM unnest(ARRAY['cash','bank','wallet','inventory','receivable','payable','opening_equity','sales',
                      'sales_returns','cogs','operating_expense','shrinkage','count_gain','damage',
                      'purchase_return_variance']) AS a(account)
    LEFT JOIN (SELECT account, sum(delta_paisa) AS total FROM public.ledger_journal
               WHERE (shop_id, event_id) = (e.shop_id, e.id) GROUP BY account) s USING (account);
    RETURN totals;
END
$$;

-- ---------------------------------------------------------------------------------------------
-- Posting: one lock for every kind
-- ---------------------------------------------------------------------------------------------

-- Raw inserts and API confirmations share the same shop lock. A transaction snapshot taken before
-- waiting could miss the preceding holder's allocations or tender movements, and any kind can now
-- move a tender, stock or a balance. PostgreSQL READ UNCOMMITTED also uses statement snapshots.
CREATE OR REPLACE FUNCTION public.qwiklog_lock_posting() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, pg_temp AS $$
BEGIN
    IF current_setting('transaction_isolation') NOT IN ('read committed', 'read uncommitted') THEN
        RAISE EXCEPTION 'Posting requires read committed isolation' USING ERRCODE = '25001';
    END IF;
    PERFORM pg_advisory_xact_lock(hashtextextended(NEW.shop_id::text, 0));
    RETURN NEW;
END
$$;

-- ---------------------------------------------------------------------------------------------
-- Allocations: the sources, targets and signs of ADR 002 (3.5)
-- ---------------------------------------------------------------------------------------------

-- An allocation is made by a posted-to-be event of a kind that may allocate, against a posted, earlier
-- document of the same party with an amount due, and keeps that document's outstanding amount between
-- zero and what was due. Positive except when a reversal copies an allocation of the event it reverses.
CREATE OR REPLACE FUNCTION public.qwiklog_check_allocation() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, pg_temp AS $$
DECLARE
    p public.ledger_events;
    i public.ledger_events;
    outstanding bigint;
    allowed boolean;
BEGIN
    SELECT * INTO p FROM public.ledger_events WHERE (shop_id, id) = (NEW.shop_id, NEW.event_id);
    SELECT i2.* INTO i FROM public.ledger_events i2
    JOIN public.ledger_drafts d ON (d.shop_id, d.id, d.version) = (i2.shop_id, i2.draft_id, i2.draft_version)
    WHERE (i2.shop_id, i2.id) = (NEW.shop_id, NEW.invoice_id) AND d.status = 'posted';
    IF p.id IS NULL OR i.id IS NULL OR i.due_paisa <= 0 OR i.party_id IS DISTINCT FROM p.party_id
       OR i.business_date > p.business_date OR i.posting_seq >= p.posting_seq THEN
        RAISE EXCEPTION 'Allocation requires an allowed event and a prior posted credit document for the same party'
            USING ERRCODE = '23514';
    END IF;
    allowed := CASE p.kind
        WHEN 'customer_receipt' THEN NEW.amount_paisa > 0 AND i.kind IN ('sale', 'opening')
        WHEN 'supplier_payment' THEN NEW.amount_paisa > 0 AND i.kind IN ('purchase', 'opening')
        WHEN 'sales_return' THEN NEW.amount_paisa > 0 AND i.kind = 'sale' AND i.id = p.original_event_id
        WHEN 'purchase_return' THEN NEW.amount_paisa > 0 AND i.kind = 'purchase' AND i.id = p.original_event_id
        WHEN 'reversal' THEN
            (NEW.amount_paisa > 0 AND i.id = p.original_event_id)           -- closes the reversed document
            OR (NEW.amount_paisa < 0 AND EXISTS (                          -- reopens what the original allocated
                SELECT 1 FROM public.ledger_allocations a
                WHERE (a.shop_id, a.event_id, a.invoice_id) = (p.shop_id, p.original_event_id, NEW.invoice_id)
                  AND a.amount_paisa = -NEW.amount_paisa))
        ELSE false END;
    IF NOT allowed THEN
        RAISE EXCEPTION 'Allocation requires an allowed event and a prior posted credit document for the same party'
            USING ERRCODE = '23514';
    END IF;
    SELECT i.due_paisa - coalesce(sum(amount_paisa), 0) - NEW.amount_paisa INTO outstanding
    FROM public.ledger_allocations WHERE (shop_id, invoice_id) = (NEW.shop_id, NEW.invoice_id);
    IF outstanding < 0 OR outstanding > i.due_paisa THEN
        RAISE EXCEPTION 'Allocations exceed the original document balance' USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END
$$;

-- ---------------------------------------------------------------------------------------------
-- Validators: one deferred constraint trigger per kind, run once the posting's rows are all present
-- ---------------------------------------------------------------------------------------------

-- Sale and purchase: tenders (cash, bank, wallet) instead of cash alone.
CREATE OR REPLACE FUNCTION public.qwiklog_check_posting() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, pg_temp AS $$
DECLARE
    is_sale boolean := NEW.kind = 'sale';
    sign integer := CASE WHEN NEW.kind = 'sale' THEN 1 ELSE -1 END;
    items record;
    totals jsonb;
BEGIN
    totals := public.qwiklog_check_entry(NEW.shop_id, NEW.id,
        CASE WHEN is_sale THEN ARRAY['cash','bank','wallet','receivable','sales','cogs','inventory']
             ELSE ARRAY['cash','bank','wallet','inventory','payable'] END,
        sign, sign * NEW.paid_paisa);
    SELECT count(*) AS n, sum(net_paisa) AS net, sum(stock_value_delta_paisa) AS value,
           bool_and((stock_delta < 0) = is_sale
                    AND (is_sale OR stock_value_delta_paisa = net_paisa)) AS valid
      INTO items FROM public.ledger_lines WHERE (shop_id,event_id) = (NEW.shop_id,NEW.id);
    IF items.n = 0 OR items.net <> NEW.total_paisa OR NOT items.valid THEN
        RAISE EXCEPTION 'Posted lines disagree with the event' USING ERRCODE = '23514';
    END IF;
    IF (totals->>'sales')::bigint <> (CASE WHEN is_sale THEN -NEW.total_paisa ELSE 0 END)
       OR (totals->>'cogs')::bigint <> (CASE WHEN is_sale THEN -items.value ELSE 0 END)
       OR (totals->>'receivable')::bigint <> (CASE WHEN is_sale THEN NEW.due_paisa ELSE 0 END)
       OR (totals->>'payable')::bigint <> (CASE WHEN is_sale THEN 0 ELSE -NEW.due_paisa END) THEN
        RAISE EXCEPTION 'Journal disagrees with the event or stock movements' USING ERRCODE = '23514';
    END IF;
    IF EXISTS (SELECT 1 FROM public.ledger_allocations WHERE (shop_id,event_id) = (NEW.shop_id,NEW.id)) THEN
        RAISE EXCEPTION 'A sale or purchase allocates nothing' USING ERRCODE = '23514';
    END IF;
    RETURN NULL;
END
$$;

-- Receipt and supplier payment: exactly one tender leg, and the party's role must match.
-- An opening debt is a document to settle like an invoice (qwiklog_check_allocation decides which).
CREATE OR REPLACE FUNCTION public.qwiklog_check_settlement() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, pg_temp AS $$
DECLARE
    receipt boolean := NEW.kind = 'customer_receipt';
    tender_delta bigint := CASE WHEN receipt THEN NEW.paid_paisa ELSE -NEW.paid_paisa END;
    credit_account text := CASE WHEN receipt THEN 'receivable' ELSE 'payable' END;
    journal record;
BEGIN
    PERFORM public.qwiklog_check_entry(NEW.shop_id, NEW.id,
        ARRAY['cash','bank','wallet', credit_account], CASE WHEN receipt THEN 1 ELSE -1 END, tender_delta);
    IF NEW.total_paisa <= 0 OR NEW.paid_paisa <> NEW.total_paisa OR NEW.due_paisa <> 0
       OR EXISTS (SELECT 1 FROM public.ledger_lines WHERE (shop_id,event_id) = (NEW.shop_id,NEW.id)) THEN
        RAISE EXCEPTION 'Settlement must be a positive amount with no product lines' USING ERRCODE = '23514';
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM public.parties WHERE (shop_id,id) = (NEW.shop_id,NEW.party_id)
          AND role = CASE WHEN receipt THEN 'customer' ELSE 'supplier' END
    ) THEN
        RAISE EXCEPTION 'Party role disagrees with the settlement direction' USING ERRCODE = '23514';
    END IF;
    SELECT count(*) AS entries,
           count(*) FILTER (WHERE account IN ('cash','bank','wallet') AND delta_paisa = tender_delta) AS tender,
           count(*) FILTER (WHERE account = credit_account AND party_id = NEW.party_id
                            AND delta_paisa = -tender_delta) AS credit
      INTO journal FROM public.ledger_journal WHERE (shop_id,event_id) = (NEW.shop_id,NEW.id);
    IF journal.entries <> 2 OR journal.tender <> 1 OR journal.credit <> 1 THEN
        RAISE EXCEPTION 'Settlement journal disagrees with the tender or party entry' USING ERRCODE = '23514';
    END IF;
    IF (SELECT coalesce(sum(amount_paisa),0) FROM public.ledger_allocations
        WHERE (shop_id,event_id) = (NEW.shop_id,NEW.id)) <> NEW.total_paisa THEN
        RAISE EXCEPTION 'Allocations must sum to the settlement amount' USING ERRCODE = '23514';
    END IF;
    RETURN NULL;
END
$$;

-- Opening: stock and tenders, or one old debt of a customer or supplier.
CREATE FUNCTION public.qwiklog_check_opening() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, pg_temp AS $$
DECLARE
    items record;
    totals jsonb;
    role text;
    tender_total bigint;
BEGIN
    IF EXISTS (SELECT 1 FROM public.ledger_allocations WHERE (shop_id,event_id) = (NEW.shop_id,NEW.id)) THEN
        RAISE EXCEPTION 'An opening entry allocates nothing' USING ERRCODE = '23514';
    END IF;
    SELECT count(*) AS n, coalesce(sum(net_paisa), 0) AS net,
           coalesce(bool_and(stock_delta > 0 AND gross_paisa = net_paisa AND discount_paisa = 0
                             AND stock_value_delta_paisa = net_paisa), true) AS valid
      INTO items FROM public.ledger_lines WHERE (shop_id,event_id) = (NEW.shop_id,NEW.id);
    IF NEW.party_id IS NULL THEN
        totals := public.qwiklog_check_entry(NEW.shop_id, NEW.id,
            ARRAY['cash','bank','wallet','inventory','opening_equity'], 1, NULL);
        tender_total := (totals->>'cash')::bigint + (totals->>'bank')::bigint + (totals->>'wallet')::bigint;
        IF NOT items.valid OR items.n + tender_total = 0 OR NEW.total_paisa <> items.net + tender_total
           OR (totals->>'opening_equity')::bigint <> -NEW.total_paisa THEN
            RAISE EXCEPTION 'Opening stock and tenders disagree with the event' USING ERRCODE = '23514';
        END IF;
        -- D8: opening stock would count goods twice if the product already moved,
        -- and an opening amount would count a tender twice if it already has one.
        IF EXISTS (
            SELECT 1 FROM public.ledger_lines l
            JOIN public.ledger_events e ON (e.shop_id, e.id) = (l.shop_id, l.event_id)
            WHERE l.shop_id = NEW.shop_id AND e.id <> NEW.id AND e.posting_seq < NEW.posting_seq
              AND public.qwiklog_is_standing(e.shop_id, e.id)
              AND l.product_id IN (SELECT m.product_id FROM public.ledger_lines m
                                   WHERE (m.shop_id, m.event_id) = (NEW.shop_id, NEW.id))
        ) THEN
            RAISE EXCEPTION 'A product that already moved cannot have opening stock. Post a count or a correction'
                USING ERRCODE = '23514';
        END IF;
        IF EXISTS (
            SELECT 1 FROM public.ledger_events e
            JOIN public.ledger_journal j ON (j.shop_id, j.event_id) = (e.shop_id, e.id)
            WHERE e.shop_id = NEW.shop_id AND e.id <> NEW.id AND e.kind = 'opening' AND e.party_id IS NULL
              AND public.qwiklog_is_standing(e.shop_id, e.id)
              AND j.account IN (SELECT t.account FROM public.ledger_journal t
                                WHERE (t.shop_id, t.event_id) = (NEW.shop_id, NEW.id)
                                  AND t.account IN ('cash','bank','wallet'))
        ) THEN
            RAISE EXCEPTION 'That tender already has an opening amount. Post a count or a correction'
                USING ERRCODE = '23514';
        END IF;
    ELSE
        SELECT p.role INTO role FROM public.parties p WHERE (p.shop_id, p.id) = (NEW.shop_id, NEW.party_id);
        totals := public.qwiklog_check_entry(NEW.shop_id, NEW.id,
            ARRAY['receivable','payable','opening_equity'], 1, NULL);
        IF role IS NULL OR items.n <> 0 OR NEW.total_paisa <= 0
           OR (totals->>'opening_equity')::bigint <> (CASE WHEN role = 'customer' THEN -NEW.total_paisa ELSE NEW.total_paisa END)
           OR (totals->>'receivable')::bigint <> (CASE WHEN role = 'customer' THEN NEW.total_paisa ELSE 0 END)
           OR (totals->>'payable')::bigint <> (CASE WHEN role = 'customer' THEN 0 ELSE -NEW.total_paisa END) THEN
            RAISE EXCEPTION 'An opening debt has no lines and uses the receivable or payable account of the party''s role'
                USING ERRCODE = '23514';
        END IF;
    END IF;
    RETURN NULL;
END
$$;

-- Expense: one operating_expense row (its category is limited by ledger_journal_category), paid by tenders.
CREATE FUNCTION public.qwiklog_check_expense() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, pg_temp AS $$
DECLARE
    totals jsonb;
BEGIN
    totals := public.qwiklog_check_entry(NEW.shop_id, NEW.id,
        ARRAY['cash','bank','wallet','operating_expense'], -1, -NEW.paid_paisa);
    IF (totals->>'operating_expense')::bigint <> NEW.total_paisa
       OR (SELECT count(*) FROM public.ledger_journal
           WHERE (shop_id,event_id) = (NEW.shop_id,NEW.id) AND account = 'operating_expense') <> 1
       OR EXISTS (SELECT 1 FROM public.ledger_lines WHERE (shop_id,event_id) = (NEW.shop_id,NEW.id))
       OR EXISTS (SELECT 1 FROM public.ledger_allocations WHERE (shop_id,event_id) = (NEW.shop_id,NEW.id)) THEN
        RAISE EXCEPTION 'An expense is one expense entry paid by tenders, with no lines or allocations'
            USING ERRCODE = '23514';
    END IF;
    RETURN NULL;
END
$$;

-- Sales return and purchase return share their checks on the original, its lines, the entitlement and
-- the credit; they differ in the journal and in what a line carries. Separate functions, one per kind.
CREATE FUNCTION public.qwiklog_check_sales_return() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, pg_temp AS $$
DECLARE
    original public.ledger_events;
    totals jsonb;
    items record;
    outstanding bigint;
    credit bigint;
BEGIN
    SELECT * INTO original FROM public.ledger_events
    WHERE (shop_id, id) = (NEW.shop_id, NEW.original_event_id);
    IF original.id IS NULL OR original.kind <> 'sale' OR original.posting_seq >= NEW.posting_seq
       OR original.party_id IS DISTINCT FROM NEW.party_id
       OR NOT public.qwiklog_is_standing(original.shop_id, original.id) THEN
        RAISE EXCEPTION 'A sales return needs an earlier posted sale of the same party that has not been reversed'
            USING ERRCODE = '23514';
    END IF;
    totals := public.qwiklog_check_entry(NEW.shop_id, NEW.id,
        ARRAY['cash','bank','wallet','receivable','sales_returns','cogs','inventory','damage'], -1, -NEW.paid_paisa);
    SELECT count(*) AS n,
           coalesce(sum(net_paisa) FILTER (WHERE stock_delta > 0), 0) AS net,
           coalesce(sum(stock_value_delta_paisa) FILTER (WHERE stock_delta > 0), 0) AS restored,
           coalesce(-sum(stock_value_delta_paisa) FILTER (WHERE stock_delta < 0), 0) AS written_off
      INTO items FROM public.ledger_lines WHERE (shop_id,event_id) = (NEW.shop_id,NEW.id);
    IF items.n = 0 OR items.net <> NEW.total_paisa
       OR (totals->>'sales_returns')::bigint <> NEW.total_paisa
       OR (totals->>'cogs')::bigint <> -items.restored
       OR (totals->>'damage')::bigint <> items.written_off
       OR (totals->>'receivable')::bigint <> -NEW.credit_paisa THEN
        RAISE EXCEPTION 'Return lines disagree with the event or its journal' USING ERRCODE = '23514';
    END IF;
    -- Returned lines: each names a line of the original with the same product and price, has its
    -- condition, and is valued at its own price. A write-off is the line after a damaged returned
    -- line, with the same product, quantity and original line, at no price and minus the same cost.
    IF EXISTS (
        SELECT 1 FROM public.ledger_lines l
        LEFT JOIN public.ledger_lines o ON (o.shop_id, o.event_id, o.line_no)
                                          = (l.shop_id, NEW.original_event_id, l.original_line_no)
        WHERE (l.shop_id, l.event_id) = (NEW.shop_id, NEW.id) AND l.stock_delta > 0
          AND (l.condition IS NULL OR l.original_line_no IS NULL OR l.gross_paisa <> l.net_paisa
               OR l.discount_paisa <> 0 OR o.line_no IS NULL OR o.product_id <> l.product_id
               OR o.unit_price_paisa <> l.unit_price_paisa)
    ) OR EXISTS (
        SELECT 1 FROM public.ledger_lines w
        WHERE (w.shop_id, w.event_id) = (NEW.shop_id, NEW.id) AND w.stock_delta < 0
          AND (w.condition IS DISTINCT FROM 'damaged' OR w.unit_price_paisa <> 0 OR w.gross_paisa <> 0
               OR w.net_paisa <> 0 OR w.discount_paisa <> 0
               OR NOT EXISTS (SELECT 1 FROM public.ledger_lines r
                              WHERE (r.shop_id, r.event_id, r.line_no) = (w.shop_id, w.event_id, w.line_no - 1)
                                AND r.stock_delta > 0 AND r.condition = 'damaged'
                                AND (r.product_id, r.quantity, r.original_line_no)
                                  = (w.product_id, w.quantity, w.original_line_no)
                                AND r.stock_value_delta_paisa = -w.stock_value_delta_paisa))
    ) OR EXISTS (
        SELECT 1 FROM public.ledger_lines r
        WHERE (r.shop_id, r.event_id) = (NEW.shop_id, NEW.id) AND r.stock_delta > 0 AND r.condition = 'damaged'
          AND NOT EXISTS (SELECT 1 FROM public.ledger_lines w
                          WHERE (w.shop_id, w.event_id, w.line_no) = (r.shop_id, r.event_id, r.line_no + 1)
                            AND w.stock_delta < 0)
    ) THEN
        RAISE EXCEPTION 'A returned line must match its original line, and a damaged one needs its write-off'
            USING ERRCODE = '23514';
    END IF;
    -- Standing returns never exceed an original line's quantity, net or issued cost,
    -- and recover all of them exactly once the whole quantity is back.
    IF EXISTS (
        SELECT 1 FROM public.ledger_lines o
        CROSS JOIN LATERAL (
            SELECT coalesce(sum(r.quantity), 0) AS quantity, coalesce(sum(r.net_paisa), 0) AS net,
                   coalesce(sum(r.stock_value_delta_paisa), 0) AS cost
            FROM public.ledger_lines r
            JOIN public.ledger_events re ON (re.shop_id, re.id) = (r.shop_id, r.event_id)
            WHERE r.shop_id = o.shop_id AND re.kind = 'sales_return' AND re.original_event_id = o.event_id
              AND r.original_line_no = o.line_no AND r.stock_delta > 0
              AND public.qwiklog_is_standing(re.shop_id, re.id)
        ) returned
        WHERE (o.shop_id, o.event_id) = (NEW.shop_id, NEW.original_event_id)
          AND o.line_no IN (SELECT n.original_line_no FROM public.ledger_lines n
                            WHERE (n.shop_id, n.event_id) = (NEW.shop_id, NEW.id))
          AND (returned.quantity > o.quantity OR returned.net > o.net_paisa
               OR returned.cost > -o.stock_value_delta_paisa
               OR (returned.quantity = o.quantity
                   AND (returned.net <> o.net_paisa OR returned.cost <> -o.stock_value_delta_paisa)))
    ) THEN
        RAISE EXCEPTION 'Returns exceed what the original line allows, or leave a remainder after the last unit'
            USING ERRCODE = '23514';
    END IF;
    -- The return reduces what the customer still owes first, and only the rest is refunded.
    SELECT original.due_paisa - coalesce(sum(amount_paisa), 0) INTO outstanding
    FROM public.ledger_allocations
    WHERE (shop_id, invoice_id) = (NEW.shop_id, original.id) AND event_id <> NEW.id;
    credit := least(NEW.total_paisa, outstanding);
    IF NEW.credit_paisa <> credit OR (SELECT coalesce(sum(amount_paisa), 0) FROM public.ledger_allocations
        WHERE (shop_id, event_id) = (NEW.shop_id, NEW.id)) <> credit
       OR (SELECT count(*) FROM public.ledger_allocations WHERE (shop_id, event_id) = (NEW.shop_id, NEW.id))
          <> (CASE WHEN credit > 0 THEN 1 ELSE 0 END) THEN
        RAISE EXCEPTION 'The return must first reduce what the customer owes on the sale' USING ERRCODE = '23514';
    END IF;
    RETURN NULL;
END
$$;

CREATE FUNCTION public.qwiklog_check_purchase_return() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, pg_temp AS $$
DECLARE
    original public.ledger_events;
    totals jsonb;
    items record;
    outstanding bigint;
    credit bigint;
BEGIN
    SELECT * INTO original FROM public.ledger_events
    WHERE (shop_id, id) = (NEW.shop_id, NEW.original_event_id);
    IF original.id IS NULL OR original.kind <> 'purchase' OR original.posting_seq >= NEW.posting_seq
       OR original.party_id IS DISTINCT FROM NEW.party_id
       OR NOT public.qwiklog_is_standing(original.shop_id, original.id) THEN
        RAISE EXCEPTION 'A supplier return needs an earlier posted purchase from the same supplier that has not been reversed'
            USING ERRCODE = '23514';
    END IF;
    totals := public.qwiklog_check_entry(NEW.shop_id, NEW.id,
        ARRAY['cash','bank','wallet','payable','inventory','purchase_return_variance'], 1, NEW.paid_paisa);
    SELECT count(*) AS n, coalesce(sum(net_paisa), 0) AS net,
           coalesce(-sum(stock_value_delta_paisa), 0) AS carrying,
           coalesce(bool_and(stock_delta < 0 AND gross_paisa = net_paisa AND discount_paisa = 0), false) AS valid
      INTO items FROM public.ledger_lines WHERE (shop_id,event_id) = (NEW.shop_id,NEW.id);
    IF items.n = 0 OR NOT items.valid OR items.net <> NEW.total_paisa
       OR (totals->>'payable')::bigint <> NEW.credit_paisa
       OR (totals->>'purchase_return_variance')::bigint <> items.carrying - NEW.total_paisa THEN
        RAISE EXCEPTION 'Return lines disagree with the event or its journal' USING ERRCODE = '23514';
    END IF;
    IF EXISTS (
        SELECT 1 FROM public.ledger_lines l
        LEFT JOIN public.ledger_lines o ON (o.shop_id, o.event_id, o.line_no)
                                          = (l.shop_id, NEW.original_event_id, l.original_line_no)
        WHERE (l.shop_id, l.event_id) = (NEW.shop_id, NEW.id)
          AND (l.original_line_no IS NULL OR o.line_no IS NULL OR o.product_id <> l.product_id
               OR o.unit_price_paisa <> l.unit_price_paisa)
    ) THEN
        RAISE EXCEPTION 'A returned line must match its original line' USING ERRCODE = '23514';
    END IF;
    -- Standing returns never exceed an original line's quantity, and the credit for a line is
    -- at most that line's net cost (decision D7).
    IF EXISTS (
        SELECT 1 FROM public.ledger_lines o
        CROSS JOIN LATERAL (
            SELECT coalesce(sum(r.quantity), 0) AS quantity, coalesce(sum(r.net_paisa), 0) AS net
            FROM public.ledger_lines r
            JOIN public.ledger_events re ON (re.shop_id, re.id) = (r.shop_id, r.event_id)
            WHERE r.shop_id = o.shop_id AND re.kind = 'purchase_return' AND re.original_event_id = o.event_id
              AND r.original_line_no = o.line_no AND public.qwiklog_is_standing(re.shop_id, re.id)
        ) returned
        WHERE (o.shop_id, o.event_id) = (NEW.shop_id, NEW.original_event_id)
          AND o.line_no IN (SELECT n.original_line_no FROM public.ledger_lines n
                            WHERE (n.shop_id, n.event_id) = (NEW.shop_id, NEW.id))
          AND (returned.quantity > o.quantity OR returned.net > o.net_paisa)
    ) THEN
        RAISE EXCEPTION 'Returns exceed the quantity or cost of the original line' USING ERRCODE = '23514';
    END IF;
    SELECT original.due_paisa - coalesce(sum(amount_paisa), 0) INTO outstanding
    FROM public.ledger_allocations
    WHERE (shop_id, invoice_id) = (NEW.shop_id, original.id) AND event_id <> NEW.id;
    credit := least(NEW.total_paisa, outstanding);
    IF NEW.credit_paisa <> credit OR (SELECT coalesce(sum(amount_paisa), 0) FROM public.ledger_allocations
        WHERE (shop_id, event_id) = (NEW.shop_id, NEW.id)) <> credit
       OR (SELECT count(*) FROM public.ledger_allocations WHERE (shop_id, event_id) = (NEW.shop_id, NEW.id))
          <> (CASE WHEN credit > 0 THEN 1 ELSE 0 END) THEN
        RAISE EXCEPTION 'The credit must first reduce what is owed on the purchase' USING ERRCODE = '23514';
    END IF;
    RETURN NULL;
END
$$;

-- Stock count: one line per product that differs, with what was expected before this event.
CREATE FUNCTION public.qwiklog_check_stock_count() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, pg_temp AS $$
DECLARE
    totals jsonb;
    items record;
BEGIN
    totals := public.qwiklog_check_entry(NEW.shop_id, NEW.id,
        ARRAY['inventory','shrinkage','count_gain'], NULL, NULL);
    SELECT count(*) AS n, count(DISTINCT product_id) AS products,
           coalesce(sum(abs(stock_value_delta_paisa)), 0) AS changed,
           coalesce(sum(-stock_value_delta_paisa) FILTER (WHERE stock_delta < 0), 0) AS lost,
           coalesce(sum(stock_value_delta_paisa) FILTER (WHERE stock_delta > 0), 0) AS found,
           coalesce(bool_and(unit_price_paisa = 0 AND gross_paisa = 0 AND discount_paisa = 0 AND net_paisa = 0
                             AND counted_quantity IS NOT NULL AND expected_quantity IS NOT NULL
                             AND counted_quantity - expected_quantity = stock_delta), false) AS valid
      INTO items FROM public.ledger_lines WHERE (shop_id,event_id) = (NEW.shop_id,NEW.id);
    IF NEW.reason IS NULL OR NEW.party_id IS NOT NULL OR items.n = 0 OR items.n <> items.products
       OR NOT items.valid OR items.changed <> NEW.total_paisa
       OR (totals->>'shrinkage')::bigint <> items.lost OR (totals->>'count_gain')::bigint <> -items.found
       OR EXISTS (SELECT 1 FROM public.ledger_allocations WHERE (shop_id,event_id) = (NEW.shop_id,NEW.id)) THEN
        RAISE EXCEPTION 'A count needs a reason, one line per differing product and a matching journal'
            USING ERRCODE = '23514';
    END IF;
    IF EXISTS (
        SELECT 1 FROM public.ledger_lines l
        WHERE (l.shop_id, l.event_id) = (NEW.shop_id, NEW.id)
          AND l.expected_quantity <> (
              SELECT coalesce(sum(x.stock_delta), 0) FROM public.ledger_lines x
              JOIN public.ledger_events xe ON (xe.shop_id, xe.id) = (x.shop_id, x.event_id)
              JOIN public.ledger_drafts xd ON (xd.shop_id, xd.id, xd.version) = (xe.shop_id, xe.draft_id, xe.draft_version)
              WHERE x.shop_id = l.shop_id AND x.product_id = l.product_id AND xd.status = 'posted'
                AND xe.posting_seq < NEW.posting_seq)
    ) THEN
        RAISE EXCEPTION 'The expected quantity is not what the shelf held before this count' USING ERRCODE = '23514';
    END IF;
    RETURN NULL;
END
$$;

-- Reversal: the exact inverse of a standing event's journal, lines and allocations, and nothing
-- that came after it still depends on that event.
CREATE FUNCTION public.qwiklog_check_reversal() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, pg_temp AS $$
DECLARE
    original public.ledger_events;
BEGIN
    SELECT o.* INTO original FROM public.ledger_events o
    JOIN public.ledger_drafts d ON (d.shop_id, d.id, d.version) = (o.shop_id, o.draft_id, o.draft_version)
    WHERE (o.shop_id, o.id) = (NEW.shop_id, NEW.original_event_id) AND d.status = 'posted';
    IF original.id IS NULL OR original.kind = 'reversal' OR original.posting_seq >= NEW.posting_seq
       OR NEW.reason IS NULL OR NEW.total_paisa <> original.total_paisa
       OR NEW.party_id IS DISTINCT FROM original.party_id THEN
        RAISE EXCEPTION 'A reversal needs a reason and an earlier posted entry that is not a reversal'
            USING ERRCODE = '23514';
    END IF;
    PERFORM public.qwiklog_check_entry(NEW.shop_id, NEW.id,
        ARRAY['cash','bank','wallet','inventory','receivable','payable','opening_equity','sales',
              'sales_returns','cogs','operating_expense','shrinkage','count_gain','damage',
              'purchase_return_variance'], NULL, NULL);
    -- Journal: every entry of the original, with the opposite sign, same party and category.
    IF EXISTS (
        (SELECT o.account, -o.delta_paisa, o.party_id, o.category FROM public.ledger_journal o
         WHERE (o.shop_id, o.event_id) = (original.shop_id, original.id)
         EXCEPT ALL
         SELECT r.account, r.delta_paisa, r.party_id, r.category FROM public.ledger_journal r
         WHERE (r.shop_id, r.event_id) = (NEW.shop_id, NEW.id))
        UNION ALL
        (SELECT r.account, r.delta_paisa, r.party_id, r.category FROM public.ledger_journal r
         WHERE (r.shop_id, r.event_id) = (NEW.shop_id, NEW.id)
         EXCEPT ALL
         SELECT o.account, -o.delta_paisa, o.party_id, o.category FROM public.ledger_journal o
         WHERE (o.shop_id, o.event_id) = (original.shop_id, original.id))
    ) THEN
        RAISE EXCEPTION 'The reversal journal is not the exact inverse of the original' USING ERRCODE = '23514';
    END IF;
    -- Lines: a copy of each original line with stock and value negated, naming its line number.
    IF (SELECT count(*) FROM public.ledger_lines WHERE (shop_id, event_id) = (NEW.shop_id, NEW.id))
       <> (SELECT count(*) FROM public.ledger_lines WHERE (shop_id, event_id) = (original.shop_id, original.id))
       OR EXISTS (
        SELECT 1
        FROM (SELECT * FROM public.ledger_lines WHERE (shop_id, event_id) = (original.shop_id, original.id)) o
        FULL JOIN (SELECT * FROM public.ledger_lines WHERE (shop_id, event_id) = (NEW.shop_id, NEW.id)) r
               ON r.original_line_no = o.line_no
        WHERE o.line_no IS NULL OR r.line_no IS NULL
           OR (r.product_id, r.quantity, r.unit_price_paisa, r.gross_paisa, r.discount_paisa, r.net_paisa,
               r.stock_delta, r.stock_value_delta_paisa)
              IS DISTINCT FROM
              (o.product_id, o.quantity, o.unit_price_paisa, o.gross_paisa, o.discount_paisa, o.net_paisa,
               -o.stock_delta, -o.stock_value_delta_paisa)
    ) THEN
        RAISE EXCEPTION 'The reversal lines are not the exact inverse of the original' USING ERRCODE = '23514';
    END IF;
    -- Allocations: a document is closed by its full due amount; whatever the original allocated is reopened.
    IF EXISTS (
        (SELECT a.invoice_id, -a.amount_paisa FROM public.ledger_allocations a
         WHERE (a.shop_id, a.event_id) = (original.shop_id, original.id)
         UNION ALL
         SELECT original.id, original.due_paisa WHERE original.due_paisa > 0
         EXCEPT ALL
         SELECT r.invoice_id, r.amount_paisa FROM public.ledger_allocations r
         WHERE (r.shop_id, r.event_id) = (NEW.shop_id, NEW.id))
        UNION ALL
        (SELECT r.invoice_id, r.amount_paisa FROM public.ledger_allocations r
         WHERE (r.shop_id, r.event_id) = (NEW.shop_id, NEW.id)
         EXCEPT ALL
         (SELECT a.invoice_id, -a.amount_paisa FROM public.ledger_allocations a
          WHERE (a.shop_id, a.event_id) = (original.shop_id, original.id)
          UNION ALL
          SELECT original.id, original.due_paisa WHERE original.due_paisa > 0))
    ) THEN
        RAISE EXCEPTION 'The reversal allocations are not the exact inverse of the original' USING ERRCODE = '23514';
    END IF;
    IF EXISTS (SELECT 1 FROM public.qwiklog_dependents(NEW.shop_id, original.id, NEW.posting_seq)) THEN
        RAISE EXCEPTION 'Later entries depend on this entry. Correct them first' USING ERRCODE = '23514';
    END IF;
    RETURN NULL;
END
$$;

-- A replacement follows a reversal of the entry it replaces, and is of the same kind.
CREATE FUNCTION public.qwiklog_check_replacement() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, pg_temp AS $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM public.ledger_events r
        JOIN public.ledger_events o ON (o.shop_id, o.id) = (r.shop_id, r.original_event_id)
        JOIN public.ledger_drafts rd ON (rd.shop_id, rd.id, rd.version) = (r.shop_id, r.draft_id, r.draft_version)
        WHERE r.shop_id = NEW.shop_id AND r.kind = 'reversal' AND r.original_event_id = NEW.replaces_event_id
          AND r.posting_seq < NEW.posting_seq AND rd.status = 'posted' AND o.kind = NEW.kind
    ) THEN
        RAISE EXCEPTION 'A replacement needs an earlier reversal of an entry of the same kind' USING ERRCODE = '23514';
    END IF;
    RETURN NULL;
END
$$;

-- ---------------------------------------------------------------------------------------------
-- Guards: no tender and no product may go below zero at any sequence number from the event onwards
-- ---------------------------------------------------------------------------------------------

-- Every kind that can lower a tender must respect the balance, including when a direct purchase
-- insert follows a competing supplier payment. Count only sealed journals: SET CONSTRAINTS can run
-- this check while another draft still has provisional entries in the same transaction, and an
-- unsealed draft of this event is refused (its entries would not be counted). An identity value
-- can be allocated before the shop lock is acquired, so an out-of-order posting must also preserve
-- balances at already sealed higher sequences. Replaces qwiklog_check_cash_balance, which also
-- read shops.opening_cash_paisa: the opening balance is now an event like any other.
CREATE FUNCTION public.qwiklog_check_tender_balance() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, pg_temp AS $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM public.ledger_drafts d
        WHERE (d.shop_id,d.id,d.version) = (NEW.shop_id,NEW.draft_id,NEW.draft_version) AND d.status = 'posted'
          AND NOT EXISTS (
              SELECT 1 FROM (
                  SELECT j.account, e.posting_seq,
                         sum(sum(j.delta_paisa)) OVER (PARTITION BY j.account ORDER BY e.posting_seq) AS balance
                  FROM public.ledger_journal j
                  JOIN public.ledger_events e ON (e.shop_id,e.id) = (j.shop_id,j.event_id)
                  JOIN public.ledger_drafts posted ON (posted.shop_id,posted.id) = (e.shop_id,e.draft_id)
                  WHERE j.shop_id = NEW.shop_id AND j.account IN ('cash','bank','wallet')
                    AND posted.status = 'posted'
                    AND j.account IN (SELECT t.account FROM public.ledger_journal t
                                      WHERE (t.shop_id,t.event_id) = (NEW.shop_id,NEW.id))
                  GROUP BY j.account, e.posting_seq
              ) balances
              WHERE balances.posting_seq >= NEW.posting_seq AND balances.balance < 0
          )
    ) THEN
        RAISE EXCEPTION 'Posting exceeds the available balance of a tender' USING ERRCODE = '23514';
    END IF;
    RETURN NULL;
END
$$;

-- The same reasoning for stock: for each product in the event, the quantity and value on hand never
-- fall below zero from this event's sequence number onwards, and no value remains once no unit does.
CREATE FUNCTION public.qwiklog_check_stock_balance() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, pg_temp AS $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM public.ledger_drafts d
        WHERE (d.shop_id,d.id,d.version) = (NEW.shop_id,NEW.draft_id,NEW.draft_version) AND d.status = 'posted'
          AND NOT EXISTS (
              SELECT 1 FROM (
                  SELECT l.product_id, e.posting_seq,
                         sum(sum(l.stock_delta)) OVER (PARTITION BY l.product_id ORDER BY e.posting_seq) AS quantity,
                         sum(sum(l.stock_value_delta_paisa))
                             OVER (PARTITION BY l.product_id ORDER BY e.posting_seq) AS value
                  FROM public.ledger_lines l
                  JOIN public.ledger_events e ON (e.shop_id,e.id) = (l.shop_id,l.event_id)
                  JOIN public.ledger_drafts posted ON (posted.shop_id,posted.id) = (e.shop_id,e.draft_id)
                  WHERE l.shop_id = NEW.shop_id AND posted.status = 'posted'
                    AND l.product_id IN (SELECT m.product_id FROM public.ledger_lines m
                                         WHERE (m.shop_id,m.event_id) = (NEW.shop_id,NEW.id))
                  GROUP BY l.product_id, e.posting_seq
              ) balances
              WHERE balances.posting_seq >= NEW.posting_seq
                AND (balances.quantity < 0 OR balances.value < 0 OR (balances.quantity = 0 AND balances.value <> 0))
          )
    ) THEN
        RAISE EXCEPTION 'Posting exceeds the stock on hand' USING ERRCODE = '23514';
    END IF;
    RETURN NULL;
END
$$;

-- ---------------------------------------------------------------------------------------------
-- Triggers
-- ---------------------------------------------------------------------------------------------

DROP TRIGGER ledger_cash_available ON public.ledger_events;
DROP FUNCTION public.qwiklog_check_cash_balance();

CREATE CONSTRAINT TRIGGER ledger_opening_balanced AFTER INSERT ON public.ledger_events
    DEFERRABLE INITIALLY DEFERRED FOR EACH ROW WHEN (NEW.kind = 'opening')
    EXECUTE FUNCTION public.qwiklog_check_opening();
CREATE CONSTRAINT TRIGGER ledger_expense_balanced AFTER INSERT ON public.ledger_events
    DEFERRABLE INITIALLY DEFERRED FOR EACH ROW WHEN (NEW.kind = 'expense')
    EXECUTE FUNCTION public.qwiklog_check_expense();
CREATE CONSTRAINT TRIGGER ledger_sales_return_balanced AFTER INSERT ON public.ledger_events
    DEFERRABLE INITIALLY DEFERRED FOR EACH ROW WHEN (NEW.kind = 'sales_return')
    EXECUTE FUNCTION public.qwiklog_check_sales_return();
CREATE CONSTRAINT TRIGGER ledger_purchase_return_balanced AFTER INSERT ON public.ledger_events
    DEFERRABLE INITIALLY DEFERRED FOR EACH ROW WHEN (NEW.kind = 'purchase_return')
    EXECUTE FUNCTION public.qwiklog_check_purchase_return();
CREATE CONSTRAINT TRIGGER ledger_stock_count_balanced AFTER INSERT ON public.ledger_events
    DEFERRABLE INITIALLY DEFERRED FOR EACH ROW WHEN (NEW.kind = 'stock_count')
    EXECUTE FUNCTION public.qwiklog_check_stock_count();
CREATE CONSTRAINT TRIGGER ledger_reversal_balanced AFTER INSERT ON public.ledger_events
    DEFERRABLE INITIALLY DEFERRED FOR EACH ROW WHEN (NEW.kind = 'reversal')
    EXECUTE FUNCTION public.qwiklog_check_reversal();
CREATE CONSTRAINT TRIGGER ledger_replacement_checked AFTER INSERT ON public.ledger_events
    DEFERRABLE INITIALLY DEFERRED FOR EACH ROW WHEN (NEW.replaces_event_id IS NOT NULL)
    EXECUTE FUNCTION public.qwiklog_check_replacement();

-- Only kinds that can lower a tender or stock need the guards. They run for new events only: the
-- opening events inserted below are checked, existing events are not run again.
CREATE CONSTRAINT TRIGGER ledger_tender_available AFTER INSERT ON public.ledger_events
    DEFERRABLE INITIALLY DEFERRED FOR EACH ROW
    WHEN (NEW.kind IN ('purchase','supplier_payment','expense','sales_return','reversal'))
    EXECUTE FUNCTION public.qwiklog_check_tender_balance();
CREATE CONSTRAINT TRIGGER ledger_stock_available AFTER INSERT ON public.ledger_events
    DEFERRABLE INITIALLY DEFERRED FOR EACH ROW
    WHEN (NEW.kind IN ('sale','purchase_return','stock_count','reversal'))
    EXECUTE FUNCTION public.qwiklog_check_stock_balance();

-- Trigger functions run as the invoking writer. Only the functions that they call need EXECUTE.
REVOKE ALL ON FUNCTION public.qwiklog_is_standing(uuid, uuid), public.qwiklog_dependents(uuid, uuid, bigint),
    public.qwiklog_check_entry(uuid, uuid, text[], integer, bigint),
    public.qwiklog_check_opening(), public.qwiklog_check_expense(), public.qwiklog_check_sales_return(),
    public.qwiklog_check_purchase_return(), public.qwiklog_check_stock_count(),
    public.qwiklog_check_reversal(), public.qwiklog_check_replacement(),
    public.qwiklog_check_tender_balance(), public.qwiklog_check_stock_balance() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.qwiklog_is_standing(uuid, uuid), public.qwiklog_dependents(uuid, uuid, bigint),
    public.qwiklog_check_entry(uuid, uuid, text[], integer, bigint) TO qwiklog_writer;

-- ---------------------------------------------------------------------------------------------
-- Data: each shop's opening cash becomes an opening event, then the column goes (decision D4).
-- ---------------------------------------------------------------------------------------------

-- Nobody approved these (decision D5), so they carry the all-zero actor. Sequence 0 puts the event
-- before everything the shop has posted; its business date is the shop's earliest, or today.
-- The opening validator accepts it (nothing is earlier) and the tender guard does not run for
-- existing events.
DO $$
DECLARE s record;
BEGIN
    FOR s IN SELECT sh.id, sh.opening_cash_paisa AS paisa,
                    (SELECT min(business_date) FROM public.ledger_events e WHERE e.shop_id = sh.id) AS first_day
             FROM public.shops sh WHERE sh.opening_cash_paisa > 0
    LOOP
        PERFORM public.qwiklog_post_opening_cash(s.id, '00000000-0000-0000-0000-000000000000', s.paisa,
            coalesce(s.first_day, (statement_timestamp() AT TIME ZONE 'Asia/Karachi')::date), 0);
    END LOOP;
END
$$;
SET CONSTRAINTS ALL IMMEDIATE;    -- checks the migrated events now; or the next line fails: pending trigger events
ALTER TABLE public.shops DROP COLUMN opening_cash_paisa;
SET CONSTRAINTS ALL DEFERRED;
