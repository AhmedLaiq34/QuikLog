ALTER TABLE public.ledger_events
    DROP CONSTRAINT ledger_events_kind_check,
    ADD CONSTRAINT ledger_events_kind_check
        CHECK (kind IN ('purchase', 'sale', 'customer_receipt', 'supplier_payment'));

CREATE TABLE public.ledger_allocations (
    shop_id uuid NOT NULL,
    event_id uuid NOT NULL,
    invoice_id uuid NOT NULL,
    amount_paisa bigint NOT NULL CHECK (amount_paisa > 0),
    PRIMARY KEY (shop_id, event_id, invoice_id),
    FOREIGN KEY (shop_id, event_id) REFERENCES public.ledger_events(shop_id, id),
    FOREIGN KEY (shop_id, invoice_id) REFERENCES public.ledger_events(shop_id, id)
);
CREATE INDEX ledger_allocations_invoice_idx ON public.ledger_allocations (shop_id, invoice_id);

ALTER TABLE public.ledger_allocations ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.ledger_allocations FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_writer ON public.ledger_allocations TO qwiklog_writer
    USING (shop_id = (SELECT public.qwiklog_current_shop()))
    WITH CHECK (shop_id = (SELECT public.qwiklog_current_shop()));
GRANT SELECT, INSERT ON public.ledger_allocations TO qwiklog_writer;

-- Raw inserts and API confirmations share the same shop lock. A transaction
-- snapshot taken before waiting could miss the preceding holder's allocations
-- or cash movements. PostgreSQL READ UNCOMMITTED also uses statement snapshots.
CREATE FUNCTION public.qwiklog_lock_posting() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, pg_temp AS $$
BEGIN
    IF (NEW.kind IN ('customer_receipt', 'supplier_payment') OR
        (NEW.kind = 'purchase' AND NEW.paid_paisa > 0))
       AND current_setting('transaction_isolation') NOT IN ('read committed', 'read uncommitted') THEN
        RAISE EXCEPTION 'Posting a settlement or cash purchase requires read committed isolation'
            USING ERRCODE = '25001';
    END IF;
    PERFORM pg_advisory_xact_lock(hashtextextended(NEW.shop_id::text, 0));
    RETURN NEW;
END
$$;
CREATE TRIGGER ledger_events_lock_posting BEFORE INSERT ON public.ledger_events
    FOR EACH ROW EXECUTE FUNCTION public.qwiklog_lock_posting();

CREATE TRIGGER ledger_allocations_require_open_event BEFORE INSERT ON public.ledger_allocations
    FOR EACH ROW EXECUTE FUNCTION public.qwiklog_require_open_event();

-- Only a settlement under construction can allocate a posted original document.
CREATE FUNCTION public.qwiklog_check_allocation() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, pg_temp AS $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM public.ledger_events p
        JOIN public.ledger_events i ON (i.shop_id,i.id) = (p.shop_id,NEW.invoice_id)
        JOIN public.ledger_drafts d ON (d.shop_id,d.id,d.version) = (i.shop_id,i.draft_id,i.draft_version)
        WHERE (p.shop_id,p.id) = (NEW.shop_id,NEW.event_id)
          AND d.status = 'posted' AND i.due_paisa > 0 AND i.party_id = p.party_id
          AND i.business_date <= p.business_date AND i.posting_seq < p.posting_seq
          AND ((p.kind = 'customer_receipt' AND i.kind = 'sale')
            OR (p.kind = 'supplier_payment' AND i.kind = 'purchase'))
    ) THEN
        RAISE EXCEPTION 'Allocation requires a settlement and a prior posted credit document for the same party'
            USING ERRCODE = '23514';
    END IF;
    RETURN NEW;
END
$$;
CREATE TRIGGER ledger_allocations_check_document BEFORE INSERT ON public.ledger_allocations
    FOR EACH ROW EXECUTE FUNCTION public.qwiklog_check_allocation();

DROP TRIGGER ledger_event_balanced ON public.ledger_events;
CREATE CONSTRAINT TRIGGER ledger_event_balanced AFTER INSERT ON public.ledger_events
    DEFERRABLE INITIALLY DEFERRED FOR EACH ROW WHEN (NEW.kind IN ('sale', 'purchase'))
    EXECUTE FUNCTION public.qwiklog_check_posting();

CREATE FUNCTION public.qwiklog_check_settlement() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, pg_temp AS $$
DECLARE
    receipt boolean := NEW.kind = 'customer_receipt';
    cash_delta bigint := CASE WHEN receipt THEN NEW.paid_paisa ELSE -NEW.paid_paisa END;
    credit_account text := CASE WHEN receipt THEN 'receivable' ELSE 'payable' END;
    journal record;
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM public.ledger_drafts
        WHERE (shop_id,id,version) = (NEW.shop_id,NEW.draft_id,NEW.draft_version)
          AND status = 'posted'
    ) THEN
        RAISE EXCEPTION 'Settlement must consume the current draft' USING ERRCODE = '23514';
    END IF;
    IF NEW.total_paisa <= 0 OR NEW.paid_paisa <> NEW.total_paisa OR NEW.due_paisa <> 0
       OR EXISTS (SELECT 1 FROM public.ledger_lines WHERE (shop_id,event_id) = (NEW.shop_id,NEW.id)) THEN
        RAISE EXCEPTION 'Settlement must be a positive cash amount with no product lines' USING ERRCODE = '23514';
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM public.parties WHERE (shop_id,id) = (NEW.shop_id,NEW.party_id)
          AND role = CASE WHEN receipt THEN 'customer' ELSE 'supplier' END
    ) THEN
        RAISE EXCEPTION 'Party role disagrees with the settlement direction' USING ERRCODE = '23514';
    END IF;
    SELECT count(*) AS entries,
           count(*) FILTER (WHERE account = 'cash' AND delta_paisa = cash_delta) AS cash,
           count(*) FILTER (WHERE account = credit_account AND party_id = NEW.party_id
                            AND delta_paisa = -cash_delta) AS credit
      INTO journal FROM public.ledger_journal WHERE (shop_id,event_id) = (NEW.shop_id,NEW.id);
    IF journal.entries <> 2 OR journal.cash <> 1 OR journal.credit <> 1 THEN
        RAISE EXCEPTION 'Settlement journal disagrees with cash or party entry' USING ERRCODE = '23514';
    END IF;

    IF (SELECT coalesce(sum(amount_paisa),0) FROM public.ledger_allocations
        WHERE (shop_id,event_id) = (NEW.shop_id,NEW.id)) <> NEW.total_paisa THEN
        RAISE EXCEPTION 'Allocations must sum to the settlement amount' USING ERRCODE = '23514';
    END IF;
    IF EXISTS (
        SELECT 1 FROM public.ledger_allocations a
        JOIN public.ledger_events i ON (i.shop_id,i.id) = (a.shop_id,a.invoice_id)
        WHERE (a.shop_id,a.event_id) = (NEW.shop_id,NEW.id)
          AND i.due_paisa < (SELECT sum(prior.amount_paisa) FROM public.ledger_allocations prior
                             WHERE (prior.shop_id,prior.invoice_id) = (a.shop_id,a.invoice_id))
    ) THEN
        RAISE EXCEPTION 'Allocations exceed the original document balance' USING ERRCODE = '23514';
    END IF;
    RETURN NULL;
END
$$;
CREATE CONSTRAINT TRIGGER ledger_settlement_balanced AFTER INSERT ON public.ledger_events
    DEFERRABLE INITIALLY DEFERRED FOR EACH ROW WHEN (NEW.kind IN ('customer_receipt', 'supplier_payment'))
    EXECUTE FUNCTION public.qwiklog_check_settlement();

-- Both kinds of cash spending must respect the balance, including when a
-- direct purchase insert follows a competing supplier payment. Count only
-- sealed journals: SET CONSTRAINTS can run this check while another draft
-- still has provisional cash entries in the same transaction. An identity
-- value can be allocated before the shop lock is acquired, so an out-of-order
-- posting must also preserve balances at already sealed higher sequences.
CREATE FUNCTION public.qwiklog_check_cash_balance() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, pg_temp AS $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM public.shops s
        JOIN public.ledger_drafts d ON (d.shop_id,d.id,d.version) = (s.id,NEW.draft_id,NEW.draft_version)
        WHERE s.id = NEW.shop_id AND d.status = 'posted'
          AND NOT EXISTS (
              SELECT 1 FROM (
                  SELECT e.posting_seq, sum(sum(j.delta_paisa)) OVER (ORDER BY e.posting_seq) AS cash_change
                  FROM public.ledger_journal j
                  JOIN public.ledger_events e ON (e.shop_id,e.id) = (j.shop_id,j.event_id)
                  JOIN public.ledger_drafts posted ON (posted.shop_id,posted.id) = (e.shop_id,e.draft_id)
                  WHERE j.shop_id = s.id AND j.account = 'cash' AND posted.status = 'posted'
                  GROUP BY e.posting_seq
              ) balances
              WHERE balances.posting_seq >= NEW.posting_seq
                AND s.opening_cash_paisa + balances.cash_change < 0
          )
    ) THEN
        RAISE EXCEPTION 'Posting exceeds available shop cash' USING ERRCODE = '23514';
    END IF;
    RETURN NULL;
END
$$;
CREATE CONSTRAINT TRIGGER ledger_cash_available AFTER INSERT ON public.ledger_events
    DEFERRABLE INITIALLY DEFERRED FOR EACH ROW
    WHEN (NEW.kind IN ('supplier_payment', 'purchase') AND NEW.paid_paisa > 0)
    EXECUTE FUNCTION public.qwiklog_check_cash_balance();

REVOKE ALL ON FUNCTION public.qwiklog_lock_posting(), public.qwiklog_check_allocation(),
    public.qwiklog_check_settlement(), public.qwiklog_check_cash_balance() FROM PUBLIC;
