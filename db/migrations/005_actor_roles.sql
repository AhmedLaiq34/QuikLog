-- All existing actors could administer their shops before this migration.
CREATE TABLE public.shop_actors (
    shop_id uuid NOT NULL REFERENCES public.shops(id) ON DELETE CASCADE,
    actor_id uuid NOT NULL,
    role text NOT NULL CHECK (role IN ('owner', 'viewer')),
    PRIMARY KEY (shop_id, actor_id)
);
REVOKE ALL ON public.shop_actors FROM PUBLIC, qwiklog_reader, qwiklog_writer;
INSERT INTO public.shop_actors (shop_id, actor_id, role)
SELECT DISTINCT shop_id, actor_id, 'owner' FROM public.shop_credentials;

ALTER TABLE public.shop_credentials
    ADD FOREIGN KEY (shop_id, actor_id) REFERENCES public.shop_actors(shop_id, actor_id);

-- Credential provisioning is restricted to the migration administrator. A new
-- token for an existing viewer must preserve that actor's assigned role.
CREATE FUNCTION public.qwiklog_register_actor() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, pg_temp AS $$
BEGIN
    INSERT INTO public.shop_actors (shop_id, actor_id, role)
    VALUES (NEW.shop_id, NEW.actor_id, 'owner')
    ON CONFLICT (shop_id, actor_id) DO NOTHING;
    RETURN NEW;
END
$$;
REVOKE ALL ON FUNCTION public.qwiklog_register_actor() FROM PUBLIC;
CREATE TRIGGER register_actor BEFORE INSERT ON public.shop_credentials
    FOR EACH ROW EXECUTE FUNCTION public.qwiklog_register_actor();

DROP FUNCTION public.qwiklog_authenticate(text);
CREATE FUNCTION public.qwiklog_authenticate(token_digest text)
RETURNS TABLE (shop_id uuid, actor_id uuid, actor_role text)
LANGUAGE sql STABLE STRICT SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
    SELECT c.shop_id, c.actor_id, a.role
    FROM public.shop_credentials c JOIN public.shop_actors a USING (shop_id, actor_id)
    WHERE c.token_hash = token_digest
$$;
REVOKE ALL ON FUNCTION public.qwiklog_authenticate(text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.qwiklog_authenticate(text) TO qwiklog_writer, qwiklog_reader;

CREATE FUNCTION public.qwiklog_actor_can_write() RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
    SELECT EXISTS (
        SELECT 1 FROM public.qwiklog_authenticate(current_setting('app.token_hash', true)) AS a
        WHERE a.shop_id::text = current_setting('app.shop_id', true) AND a.actor_role = 'owner'
    )
$$;
REVOKE ALL ON FUNCTION public.qwiklog_actor_can_write() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.qwiklog_actor_can_write() TO qwiklog_writer;

DO $$
DECLARE rel text;
BEGIN
    FOREACH rel IN ARRAY ARRAY[
        'products', 'parties', 'ledger_drafts', 'ledger_revisions', 'ledger_events',
        'ledger_lines', 'ledger_journal', 'ledger_allocations'
    ] LOOP
        EXECUTE format('CREATE POLICY owner_insert ON public.%I AS RESTRICTIVE
            FOR INSERT TO qwiklog_writer WITH CHECK ((SELECT public.qwiklog_actor_can_write()))', rel);
    END LOOP;
END
$$;
CREATE POLICY owner_update ON public.ledger_drafts AS RESTRICTIVE FOR UPDATE TO qwiklog_writer
    USING ((SELECT public.qwiklog_actor_can_write())) WITH CHECK ((SELECT public.qwiklog_actor_can_write()));
