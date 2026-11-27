CREATE TABLE public.ledger_drafts (
    shop_id uuid NOT NULL REFERENCES public.shops(id),
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    text text NOT NULL,
    version integer NOT NULL DEFAULT 1 CHECK (version > 0),
    status text NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'posted')),
    actor_id uuid NOT NULL,
    created_at timestamptz NOT NULL DEFAULT statement_timestamp(),
    PRIMARY KEY (shop_id, id)
);

CREATE TABLE public.ledger_revisions (
    shop_id uuid NOT NULL,
    draft_id uuid NOT NULL,
    version integer NOT NULL CHECK (version > 0),
    payload jsonb NOT NULL CHECK (jsonb_typeof(payload) = 'object'),
    actor_id uuid NOT NULL,
    created_at timestamptz NOT NULL DEFAULT statement_timestamp(),
    PRIMARY KEY (shop_id, draft_id, version),
    FOREIGN KEY (shop_id, draft_id) REFERENCES public.ledger_drafts(shop_id, id)
);

ALTER TABLE public.ledger_drafts ADD FOREIGN KEY (shop_id, id, version)
    REFERENCES public.ledger_revisions(shop_id, draft_id, version)
    DEFERRABLE INITIALLY DEFERRED;

CREATE TABLE public.ledger_events (
    shop_id uuid NOT NULL,
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    draft_id uuid NOT NULL,
    draft_version integer NOT NULL,
    idempotency_key text NOT NULL CHECK (
        length(idempotency_key) BETWEEN 1 AND 200 AND btrim(idempotency_key) <> ''
    ),
    payload_hash text NOT NULL,
    actor_id uuid NOT NULL,
    kind text NOT NULL CHECK (kind IN ('purchase', 'sale')),
    total_paisa bigint NOT NULL CHECK (total_paisa >= 0),
    due_paisa bigint NOT NULL CHECK (due_paisa >= 0),
    paid_paisa bigint NOT NULL CHECK (paid_paisa >= 0),
    party_id uuid,
    business_date date NOT NULL DEFAULT (statement_timestamp() AT TIME ZONE 'Asia/Karachi')::date,
    posting_seq bigint GENERATED ALWAYS AS IDENTITY,
    recorded_at timestamptz NOT NULL DEFAULT statement_timestamp(),
    PRIMARY KEY (shop_id, id),
    UNIQUE (shop_id, draft_id),
    UNIQUE (shop_id, idempotency_key),
    UNIQUE (shop_id, posting_seq),
    FOREIGN KEY (shop_id, draft_id, draft_version)
        REFERENCES public.ledger_revisions(shop_id, draft_id, version),
    FOREIGN KEY (shop_id, party_id) REFERENCES public.parties(shop_id, id),
    CHECK (due_paisa = total_paisa - paid_paisa),
    CHECK (due_paisa = 0 OR party_id IS NOT NULL)
);

CREATE TABLE public.ledger_lines (
    shop_id uuid NOT NULL,
    event_id uuid NOT NULL,
    line_no integer NOT NULL,
    product_id uuid NOT NULL,
    quantity numeric(18,6) NOT NULL CHECK (quantity > 0 AND quantity <> 'NaN'::numeric),
    unit_price_paisa bigint NOT NULL CHECK (unit_price_paisa >= 0),
    gross_paisa bigint NOT NULL CHECK (gross_paisa >= 0),
    discount_paisa bigint NOT NULL CHECK (discount_paisa >= 0),
    net_paisa bigint NOT NULL CHECK (net_paisa >= 0 AND net_paisa = gross_paisa - discount_paisa),
    stock_delta numeric(18,6) NOT NULL CHECK (abs(stock_delta) = quantity),
    stock_value_delta_paisa bigint NOT NULL,
    PRIMARY KEY (shop_id, event_id, line_no),
    FOREIGN KEY (shop_id, event_id) REFERENCES public.ledger_events(shop_id, id),
    FOREIGN KEY (shop_id, product_id) REFERENCES public.products(shop_id, id),
    CHECK (stock_value_delta_paisa = 0 OR (stock_value_delta_paisa > 0) = (stock_delta > 0))
);

CREATE INDEX ledger_lines_shop_product_idx ON public.ledger_lines (shop_id, product_id);

CREATE TABLE public.ledger_journal (
    shop_id uuid NOT NULL,
    event_id uuid NOT NULL,
    line_no integer NOT NULL,
    account text NOT NULL CHECK (account IN ('cash','inventory','receivable','payable','sales','cogs')),
    delta_paisa bigint NOT NULL,
    party_id uuid,
    PRIMARY KEY (shop_id, event_id, line_no),
    FOREIGN KEY (shop_id, event_id) REFERENCES public.ledger_events(shop_id, id),
    FOREIGN KEY (shop_id, party_id) REFERENCES public.parties(shop_id, id),
    CHECK ((account IN ('receivable', 'payable')) = (party_id IS NOT NULL))
);

CREATE INDEX ledger_journal_shop_account_idx ON public.ledger_journal (shop_id, account, party_id);

-- Drafts and revisions contain source text that the question reader does not need.
DO $$
DECLARE
    rel text;
BEGIN
    FOREACH rel IN ARRAY ARRAY['ledger_drafts','ledger_revisions','ledger_events','ledger_lines','ledger_journal']
    LOOP
        EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY', rel);
        EXECUTE format('ALTER TABLE public.%I FORCE ROW LEVEL SECURITY', rel);
        EXECUTE format('CREATE POLICY tenant_writer ON public.%I TO qwiklog_writer
                         USING (shop_id = (SELECT public.qwiklog_current_shop()))
                         WITH CHECK (shop_id = (SELECT public.qwiklog_current_shop()))', rel);
        IF rel IN ('ledger_events','ledger_lines','ledger_journal') THEN
            EXECUTE format('CREATE POLICY tenant_reader ON public.%I FOR SELECT TO qwiklog_reader
                             USING (shop_id = (SELECT public.qwiklog_current_shop()))', rel);
        END IF;
    END LOOP;
END
$$;

-- A committed event seals its draft. Subsequent statements cannot append an
-- extra item or journal entry to historical receipts using INSERT privileges.
CREATE FUNCTION public.qwiklog_require_open_event() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, pg_temp AS $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM public.ledger_events e
        JOIN public.ledger_drafts d ON (d.shop_id,d.id) = (e.shop_id,e.draft_id)
        WHERE (e.shop_id,e.id) = (NEW.shop_id,NEW.event_id)
          AND d.status = 'draft' AND d.version = e.draft_version
    ) THEN
        RAISE EXCEPTION 'Posting requires an open, current draft' USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END
$$;

CREATE TRIGGER ledger_lines_require_open_event BEFORE INSERT ON public.ledger_lines
    FOR EACH ROW EXECUTE FUNCTION public.qwiklog_require_open_event();
CREATE TRIGGER ledger_journal_require_open_event BEFORE INSERT ON public.ledger_journal
    FOR EACH ROW EXECUTE FUNCTION public.qwiklog_require_open_event();

CREATE FUNCTION public.qwiklog_check_draft_transition() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, pg_temp AS $$
BEGIN
    IF TG_OP = 'INSERT' THEN
        IF NEW.status = 'draft' AND NEW.version = 1 THEN RETURN NEW; END IF;
    ELSIF OLD.status = 'draft' THEN
        IF NEW.status = 'draft' AND NEW.version = OLD.version + 1 THEN RETURN NEW; END IF;
        IF NEW.status = 'posted' AND NEW.version = OLD.version AND EXISTS (
            SELECT 1 FROM public.ledger_events
            WHERE (shop_id,draft_id,draft_version) = (NEW.shop_id,NEW.id,NEW.version)
        ) THEN RETURN NEW; END IF;
    END IF;
    RAISE EXCEPTION 'Invalid draft version or status transition' USING ERRCODE = '23514';
END
$$;

CREATE TRIGGER ledger_drafts_transition BEFORE INSERT OR UPDATE ON public.ledger_drafts
    FOR EACH ROW EXECUTE FUNCTION public.qwiklog_check_draft_transition();

-- Validate the completed posting once, after all of its rows are present.
CREATE FUNCTION public.qwiklog_check_posting() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, pg_temp AS $$
DECLARE
    items record;
    journal record;
    is_sale boolean := NEW.kind = 'sale';
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM public.ledger_drafts
        WHERE (shop_id,id,version) = (NEW.shop_id,NEW.draft_id,NEW.draft_version) AND status = 'posted'
    ) THEN
        RAISE EXCEPTION 'Event must consume the current draft' USING ERRCODE = '23514';
    END IF;
    SELECT count(*) AS n, sum(net_paisa) AS net, sum(stock_value_delta_paisa) AS value,
           bool_and((stock_delta < 0) = is_sale
                    AND (is_sale OR stock_value_delta_paisa = net_paisa)) AS valid
      INTO items FROM public.ledger_lines WHERE (shop_id,event_id) = (NEW.shop_id,NEW.id);
    IF items.n = 0 OR items.net <> NEW.total_paisa OR NOT items.valid THEN
        RAISE EXCEPTION 'Posted lines disagree with the event' USING ERRCODE = '23514';
    END IF;
    SELECT coalesce(sum(delta_paisa),0) AS balance,
           coalesce(sum(delta_paisa) FILTER (WHERE account = 'cash'),0) AS cash,
           coalesce(sum(delta_paisa) FILTER (WHERE account = 'inventory'),0) AS inventory,
           coalesce(sum(delta_paisa) FILTER (WHERE account = 'sales'),0) AS sales,
           coalesce(sum(delta_paisa) FILTER (WHERE account = 'cogs'),0) AS cogs,
           coalesce(sum(delta_paisa) FILTER (WHERE account = 'receivable'),0) AS receivable,
           coalesce(sum(delta_paisa) FILTER (WHERE account = 'payable'),0) AS payable,
           count(*) FILTER (WHERE party_id IS NOT NULL AND party_id IS DISTINCT FROM NEW.party_id) AS other_parties
      INTO journal FROM public.ledger_journal WHERE (shop_id,event_id) = (NEW.shop_id,NEW.id);
    IF journal.balance <> 0 OR journal.inventory <> items.value OR journal.other_parties <> 0
       OR journal.cash <> (CASE WHEN is_sale THEN NEW.paid_paisa ELSE -NEW.paid_paisa END)
       OR journal.sales <> (CASE WHEN is_sale THEN -NEW.total_paisa ELSE 0 END)
       OR journal.cogs <> (CASE WHEN is_sale THEN -items.value ELSE 0 END)
       OR journal.receivable <> (CASE WHEN is_sale THEN NEW.due_paisa ELSE 0 END)
       OR journal.payable <> (CASE WHEN is_sale THEN 0 ELSE -NEW.due_paisa END) THEN
        RAISE EXCEPTION 'Journal disagrees with the event or stock movements' USING ERRCODE = '23514';
    END IF;
    RETURN NULL;
END
$$;

CREATE CONSTRAINT TRIGGER ledger_event_balanced AFTER INSERT ON public.ledger_events
    DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION public.qwiklog_check_posting();

REVOKE ALL ON FUNCTION public.qwiklog_require_open_event(),
    public.qwiklog_check_draft_transition(), public.qwiklog_check_posting() FROM PUBLIC;

CREATE VIEW public.report_stock_moves WITH (security_invoker = true) AS
SELECT e.shop_id, e.id AS event_id, e.business_date, l.product_id, l.stock_delta AS quantity
FROM public.ledger_events e
JOIN public.ledger_lines l ON (l.shop_id,l.event_id) = (e.shop_id,e.id);

CREATE VIEW public.report_sale_lines WITH (security_invoker = true) AS
SELECT e.shop_id, e.id AS event_id, e.business_date, l.product_id, l.quantity, l.net_paisa
FROM public.ledger_events e
JOIN public.ledger_lines l ON (l.shop_id,l.event_id) = (e.shop_id,e.id)
WHERE e.kind = 'sale';

CREATE VIEW public.report_customer_entries WITH (security_invoker = true) AS
SELECT e.shop_id, e.id AS event_id, e.business_date, j.party_id, j.delta_paisa
FROM public.ledger_events e
JOIN public.ledger_journal j ON (j.shop_id,j.event_id) = (e.shop_id,e.id)
WHERE j.account = 'receivable';

GRANT SELECT, INSERT ON public.ledger_drafts, public.ledger_revisions, public.ledger_events,
    public.ledger_lines, public.ledger_journal TO qwiklog_writer;
GRANT UPDATE (version, status) ON public.ledger_drafts TO qwiklog_writer;

GRANT SELECT (shop_id, id, business_date, kind) ON public.ledger_events TO qwiklog_reader;
GRANT SELECT (shop_id, event_id, product_id, stock_delta, quantity, net_paisa)
    ON public.ledger_lines TO qwiklog_reader;
GRANT SELECT (shop_id, event_id, party_id, account, delta_paisa)
    ON public.ledger_journal TO qwiklog_reader;
GRANT SELECT ON public.report_stock_moves, public.report_sale_lines, public.report_customer_entries
    TO qwiklog_reader, qwiklog_writer;
