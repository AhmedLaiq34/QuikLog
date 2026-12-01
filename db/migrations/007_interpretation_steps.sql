-- One row per step of an entry's reading, so a wrong draft can be traced to the step that made it.
-- Isolated like migration 006. The application only inserts, so a step is written once.
CREATE TABLE public.interpretation_steps (
    shop_id uuid NOT NULL REFERENCES public.shops(id),
    interpretation_id uuid NOT NULL,
    step_no integer NOT NULL CHECK (step_no > 0),
    node text NOT NULL CHECK (node IN ('read', 'lookup', 'numbers', 'review', 'guard')),
    input text,                              -- cleared after the retention period
    model text,
    prompt_hash text,
    schema_hash text,
    raw_output text,                         -- cleared after the retention period
    parsed jsonb,
    tokens integer,
    latency_ms integer,
    status text NOT NULL CHECK (status IN ('ok', 'failed')),
    error text,
    created_at timestamptz NOT NULL DEFAULT statement_timestamp(),
    PRIMARY KEY (shop_id, interpretation_id, step_no),
    FOREIGN KEY (shop_id, interpretation_id) REFERENCES public.interpretations(shop_id, id)
);

ALTER TABLE public.interpretation_steps ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.interpretation_steps FORCE ROW LEVEL SECURITY;
REVOKE ALL ON public.interpretation_steps FROM PUBLIC, qwiklog_reader, qwiklog_writer;
CREATE POLICY audit_select ON public.interpretation_steps FOR SELECT TO qwiklog_writer
    USING (shop_id = (SELECT public.qwiklog_current_shop()));
CREATE POLICY audit_insert ON public.interpretation_steps FOR INSERT TO qwiklog_writer
    WITH CHECK (shop_id = (SELECT public.qwiklog_current_shop()));
GRANT SELECT, INSERT ON public.interpretation_steps TO qwiklog_writer;
