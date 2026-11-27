REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO qwiklog_writer, qwiklog_reader;

CREATE TABLE public.shops (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    name text NOT NULL CHECK (btrim(name) <> ''),
    opening_cash_paisa bigint NOT NULL DEFAULT 0 CHECK (opening_cash_paisa >= 0)
);

CREATE TABLE public.products (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    shop_id uuid NOT NULL REFERENCES public.shops (id),
    name text NOT NULL CHECK (btrim(name) <> ''),
    unit text NOT NULL CHECK (btrim(unit) <> ''),
    sale_price_paisa bigint NOT NULL CHECK (sale_price_paisa >= 0),
    aliases text[] NOT NULL DEFAULT '{}',
    UNIQUE (shop_id, id)
);
CREATE UNIQUE INDEX products_shop_name_idx
    ON public.products (shop_id, lower(btrim(name)));

CREATE TABLE public.parties (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    shop_id uuid NOT NULL REFERENCES public.shops (id),
    name text NOT NULL CHECK (btrim(name) <> ''),
    role text NOT NULL CHECK (role IN ('customer', 'supplier')),
    aliases text[] NOT NULL DEFAULT '{}',
    UNIQUE (shop_id, id)
);
CREATE UNIQUE INDEX parties_shop_role_name_idx
    ON public.parties (shop_id, role, lower(btrim(name)));

CREATE TABLE public.shop_credentials (
    token_hash text PRIMARY KEY CHECK (token_hash ~ '^[0-9a-f]{64}$'),
    shop_id uuid NOT NULL REFERENCES public.shops (id),
    actor_id uuid NOT NULL
);
REVOKE ALL ON TABLE public.shop_credentials FROM PUBLIC, qwiklog_writer, qwiklog_reader;

CREATE FUNCTION public.qwiklog_authenticate(token_digest text)
RETURNS TABLE (shop_id uuid, actor_id uuid)
LANGUAGE sql STABLE STRICT SECURITY DEFINER
SET search_path = pg_catalog, pg_temp
AS $$
    SELECT c.shop_id, c.actor_id
    FROM public.shop_credentials AS c
    WHERE c.token_hash = token_digest
$$;

-- Custom settings are writable by the session. A tenant setting alone
-- therefore cannot authorize a read or write.
CREATE FUNCTION public.qwiklog_current_shop()
RETURNS uuid
LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = pg_catalog, pg_temp
AS $$
    SELECT c.shop_id
    FROM public.shop_credentials AS c
    WHERE c.token_hash = current_setting('app.token_hash', true)
      AND c.shop_id::text = current_setting('app.shop_id', true)
$$;

REVOKE ALL ON FUNCTION public.qwiklog_authenticate(text), public.qwiklog_current_shop() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.qwiklog_authenticate(text), public.qwiklog_current_shop()
    TO qwiklog_writer, qwiklog_reader;

ALTER TABLE public.shops ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.shops FORCE ROW LEVEL SECURITY;
CREATE POLICY shops_select ON public.shops FOR SELECT TO qwiklog_writer, qwiklog_reader
    USING (id = (SELECT public.qwiklog_current_shop()));

ALTER TABLE public.products ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.products FORCE ROW LEVEL SECURITY;
CREATE POLICY products_select ON public.products FOR SELECT TO qwiklog_writer, qwiklog_reader
    USING (shop_id = (SELECT public.qwiklog_current_shop()));
CREATE POLICY products_insert ON public.products FOR INSERT TO qwiklog_writer
    WITH CHECK (shop_id = (SELECT public.qwiklog_current_shop()));

ALTER TABLE public.parties ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.parties FORCE ROW LEVEL SECURITY;
CREATE POLICY parties_select ON public.parties FOR SELECT TO qwiklog_writer, qwiklog_reader
    USING (shop_id = (SELECT public.qwiklog_current_shop()));
CREATE POLICY parties_insert ON public.parties FOR INSERT TO qwiklog_writer
    WITH CHECK (shop_id = (SELECT public.qwiklog_current_shop()));

GRANT SELECT ON public.shops, public.products, public.parties TO qwiklog_writer, qwiklog_reader;
GRANT INSERT ON public.products, public.parties TO qwiklog_writer;

CREATE VIEW public.report_product_terms (shop_id, entity_id, term)
WITH (security_invoker = true) AS
    SELECT DISTINCT p.shop_id, p.id, t.term
    FROM public.products AS p
    CROSS JOIN LATERAL unnest(array_prepend(p.name, p.aliases)) AS t(term)
    WHERE btrim(t.term) <> '';

CREATE VIEW public.report_customer_terms (shop_id, entity_id, term)
WITH (security_invoker = true) AS
    SELECT DISTINCT p.shop_id, p.id, t.term
    FROM public.parties AS p
    CROSS JOIN LATERAL unnest(array_prepend(p.name, p.aliases)) AS t(term)
    WHERE p.role = 'customer' AND btrim(t.term) <> '';

GRANT SELECT ON public.report_product_terms, public.report_customer_terms TO qwiklog_reader;
