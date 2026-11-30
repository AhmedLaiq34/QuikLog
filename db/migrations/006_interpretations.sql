-- What each entry and question was asked, what the model replied and what the code made of it,
-- so a wrong draft or answer can be traced. A row is opened with the words before any model call
-- and completed once. The reporting reader has no access.
CREATE TABLE public.questions (
    shop_id uuid NOT NULL REFERENCES public.shops(id),
    id uuid NOT NULL,
    actor_id uuid NOT NULL,
    previous_id uuid,                        -- the turn whose continuation this one resumes
    text text NOT NULL,
    reply text,
    selection uuid,
    mode text NOT NULL,
    as_of date NOT NULL,
    disposition text NOT NULL DEFAULT 'pending'
        CHECK (disposition IN ('pending', 'answered', 'clarify', 'partial', 'unsupported', 'failed')),
    plan jsonb,
    answer text,
    sql_text text,
    params jsonb,
    evidence_ids jsonb,
    error text,
    created_at timestamptz NOT NULL DEFAULT statement_timestamp(),
    completed_at timestamptz,
    PRIMARY KEY (shop_id, id),
    FOREIGN KEY (shop_id, actor_id) REFERENCES public.shop_actors(shop_id, actor_id),
    FOREIGN KEY (shop_id, previous_id) REFERENCES public.questions(shop_id, id)
);

CREATE TABLE public.interpretations (
    shop_id uuid NOT NULL REFERENCES public.shops(id),
    id uuid NOT NULL,
    actor_id uuid NOT NULL,
    workflow text NOT NULL CHECK (workflow IN ('entry', 'question', 'reply')),
    draft_id uuid,
    question_id uuid,
    mode text NOT NULL,
    input_text text NOT NULL,
    model text,
    prompt_hash text,
    schema_hash text,
    code_version text NOT NULL,
    raw_output text,                         -- cleared after the retention period
    parsed jsonb,
    issues jsonb,
    status text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'ok', 'failed')),
    error text,
    created_at timestamptz NOT NULL DEFAULT statement_timestamp(),
    completed_at timestamptz,
    PRIMARY KEY (shop_id, id),
    FOREIGN KEY (shop_id, actor_id) REFERENCES public.shop_actors(shop_id, actor_id),
    FOREIGN KEY (shop_id, draft_id) REFERENCES public.ledger_drafts(shop_id, id),
    FOREIGN KEY (shop_id, question_id) REFERENCES public.questions(shop_id, id),
    CHECK ((workflow = 'entry') = (question_id IS NULL)),
    CHECK (workflow = 'entry' OR draft_id IS NULL)
);
CREATE INDEX interpretations_created ON public.interpretations (shop_id, created_at);
CREATE INDEX questions_created ON public.questions (shop_id, created_at);

CREATE FUNCTION public.qwiklog_audit_once() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, pg_temp AS $$
BEGIN
    IF OLD.completed_at IS NOT NULL AND current_user = 'qwiklog_writer' THEN
        RAISE EXCEPTION 'A completed audit record cannot be changed' USING ERRCODE = '55000';
    END IF;
    RETURN NEW;
END
$$;
REVOKE ALL ON FUNCTION public.qwiklog_audit_once() FROM PUBLIC;
CREATE TRIGGER audit_once BEFORE UPDATE ON public.questions
    FOR EACH ROW EXECUTE FUNCTION public.qwiklog_audit_once();
CREATE TRIGGER audit_once BEFORE UPDATE ON public.interpretations
    FOR EACH ROW EXECUTE FUNCTION public.qwiklog_audit_once();

DO $$
DECLARE rel text;
BEGIN
    FOREACH rel IN ARRAY ARRAY['questions', 'interpretations'] LOOP
        EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY', rel);
        EXECUTE format('ALTER TABLE public.%I FORCE ROW LEVEL SECURITY', rel);
        EXECUTE format('REVOKE ALL ON public.%I FROM PUBLIC, qwiklog_reader, qwiklog_writer', rel);
        EXECUTE format('CREATE POLICY audit_select ON public.%I FOR SELECT TO qwiklog_writer
            USING (shop_id = (SELECT public.qwiklog_current_shop()))', rel);
        EXECUTE format('CREATE POLICY audit_insert ON public.%I FOR INSERT TO qwiklog_writer
            WITH CHECK (shop_id = (SELECT public.qwiklog_current_shop()))', rel);
        EXECUTE format('CREATE POLICY audit_update ON public.%I FOR UPDATE TO qwiklog_writer
            USING (shop_id = (SELECT public.qwiklog_current_shop()))
            WITH CHECK (shop_id = (SELECT public.qwiklog_current_shop()))', rel);
        EXECUTE format('GRANT SELECT, INSERT ON public.%I TO qwiklog_writer', rel);
    END LOOP;
END
$$;
GRANT UPDATE (previous_id, disposition, plan, answer, sql_text, params, evidence_ids, error, completed_at)
    ON public.questions TO qwiklog_writer;
GRANT UPDATE (draft_id, model, prompt_hash, schema_hash, raw_output, parsed, issues, status, error, completed_at)
    ON public.interpretations TO qwiklog_writer;
