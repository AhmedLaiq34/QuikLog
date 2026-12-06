-- People, their sessions and the sign-in record (ADR 003; Phase 2 step 2, M1).
-- None of the new tables is readable by the application roles: every read and write goes through a
-- SECURITY DEFINER function with a pinned search_path, as qwiklog_authenticate does. A session's actor is
-- the user: its membership is the shop_actors row (shop_id, actor_id = users.id).

CREATE TABLE public.users (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    kind text NOT NULL CHECK (kind IN ('email', 'phone')),
    identifier text NOT NULL UNIQUE CHECK (btrim(identifier) <> '' AND length(identifier) <= 254),
    display_name text CHECK (display_name IS NULL OR length(display_name) BETWEEN 1 AND 80),
    password_hash text NOT NULL CHECK (password_hash LIKE '$argon2id$%'),
    created_at timestamptz NOT NULL DEFAULT statement_timestamp(),
    disabled_at timestamptz
);

CREATE TABLE public.user_sessions (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES public.users (id),
    shop_id uuid REFERENCES public.shops (id),
    token_hash text NOT NULL UNIQUE CHECK (token_hash ~ '^[0-9a-f]{64}$'),
    csrf_token text NOT NULL CHECK (length(csrf_token) >= 32),
    created_at timestamptz NOT NULL DEFAULT statement_timestamp(),
    expires_at timestamptz NOT NULL,
    revoked_at timestamptz,
    CHECK (expires_at > created_at)
);
CREATE INDEX user_sessions_user_idx ON public.user_sessions (user_id) WHERE revoked_at IS NULL;

CREATE TABLE public.password_resets (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES public.users (id),
    code_hash text NOT NULL UNIQUE CHECK (code_hash ~ '^[0-9a-f]{64}$'),
    created_at timestamptz NOT NULL DEFAULT statement_timestamp(),
    expires_at timestamptz NOT NULL,
    used_at timestamptz,
    CHECK (expires_at > created_at)
);

CREATE TABLE public.auth_events (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    at timestamptz NOT NULL DEFAULT statement_timestamp(),
    kind text NOT NULL CHECK (kind IN ('register', 'sign_in', 'sign_out', 'password_change', 'password_reset',
                                       'invitation_accept', 'member_removed', 'token_issued', 'token_revoked')),
    ok boolean NOT NULL,
    user_id uuid,
    identifier_hash text CHECK (identifier_hash IS NULL OR identifier_hash ~ '^[0-9a-f]{64}$'),
    ip_hash text CHECK (ip_hash IS NULL OR ip_hash ~ '^[0-9a-f]{64}$')
);
CREATE INDEX auth_events_identifier_idx ON public.auth_events (identifier_hash, at) WHERE NOT ok;
CREATE INDEX auth_events_ip_idx ON public.auth_events (ip_hash, at) WHERE NOT ok;

REVOKE ALL ON public.users, public.user_sessions, public.password_resets, public.auth_events
    FROM PUBLIC, qwiklog_writer, qwiklog_reader;

-- Bearer tokens become revocable and traceable; members become removable. Trailing columns with defaults, so
-- a positional insert of the first three columns still works.
ALTER TABLE public.shop_credentials
    ADD COLUMN id uuid NOT NULL DEFAULT gen_random_uuid() UNIQUE,
    ADD COLUMN label text CHECK (label IS NULL OR length(label) BETWEEN 1 AND 80),
    ADD COLUMN created_by uuid,
    ADD COLUMN created_at timestamptz NOT NULL DEFAULT statement_timestamp(),
    ADD COLUMN revoked_at timestamptz;
ALTER TABLE public.shop_actors ADD COLUMN removed_at timestamptz;

-- Bearer: the token is not revoked and its actor is still a member.
CREATE OR REPLACE FUNCTION public.qwiklog_authenticate(token_digest text)
RETURNS TABLE (shop_id uuid, actor_id uuid, actor_role text)
LANGUAGE sql STABLE STRICT SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
    SELECT c.shop_id, c.actor_id, a.role
    FROM public.shop_credentials c JOIN public.shop_actors a USING (shop_id, actor_id)
    WHERE c.token_hash = token_digest AND c.revoked_at IS NULL AND a.removed_at IS NULL
$$;

-- Session: not revoked, not expired, the user not disabled, and when a shop is chosen the user is still a
-- member of it. actor_role is null while no shop is chosen.
CREATE FUNCTION public.qwiklog_authenticate_session(session_digest text)
RETURNS TABLE (user_id uuid, shop_id uuid, actor_id uuid, actor_role text, csrf_token text,
               expires_at timestamptz)
LANGUAGE sql STABLE STRICT SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
    SELECT s.user_id, s.shop_id, s.user_id, a.role, s.csrf_token, s.expires_at
    FROM public.user_sessions s
    JOIN public.users u ON u.id = s.user_id
    LEFT JOIN public.shop_actors a
        ON a.shop_id = s.shop_id AND a.actor_id = s.user_id AND a.removed_at IS NULL
    WHERE s.token_hash = session_digest AND s.revoked_at IS NULL AND s.expires_at > statement_timestamp()
      AND u.disabled_at IS NULL AND (s.shop_id IS NULL OR a.actor_id IS NOT NULL)
$$;

-- Custom settings are writable by the session, so a tenant setting alone authorises nothing: the shop is
-- the one a live bearer token or a live session proves. Same signature, so existing grants (and those of
-- migration 010 to the Ask roles) survive.
CREATE OR REPLACE FUNCTION public.qwiklog_current_shop()
RETURNS uuid
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
    SELECT shop_id FROM (
        SELECT a.shop_id FROM public.qwiklog_authenticate(current_setting('app.token_hash', true)) a
        UNION ALL
        SELECT s.shop_id FROM public.qwiklog_authenticate_session(current_setting('app.session_hash', true)) s
    ) proved
    WHERE shop_id::text = current_setting('app.shop_id', true)
    LIMIT 1
$$;

CREATE OR REPLACE FUNCTION public.qwiklog_actor_can_write() RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
    SELECT EXISTS (
        SELECT 1 FROM public.qwiklog_authenticate(current_setting('app.token_hash', true)) a
        WHERE a.shop_id::text = current_setting('app.shop_id', true) AND a.actor_role = 'owner'
    ) OR EXISTS (
        SELECT 1 FROM public.qwiklog_authenticate_session(current_setting('app.session_hash', true)) s
        WHERE s.shop_id::text = current_setting('app.shop_id', true) AND s.actor_role = 'owner'
    )
$$;

-- Accounts. The register function answers null for a taken identifier; Python answers the same either way.
CREATE FUNCTION public.qwiklog_register_user(user_kind text, user_identifier text, user_password_hash text,
                                             user_display_name text) RETURNS uuid
LANGUAGE sql VOLATILE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
    INSERT INTO public.users (kind, identifier, password_hash, display_name)
    VALUES (user_kind, user_identifier, user_password_hash, user_display_name)
    ON CONFLICT (identifier) DO NOTHING
    RETURNING id
$$;

CREATE FUNCTION public.qwiklog_login_record(user_identifier text)
RETURNS TABLE (user_id uuid, password_hash text)
LANGUAGE sql STABLE STRICT SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
    SELECT u.id, u.password_hash FROM public.users u
    WHERE u.identifier = user_identifier AND u.disabled_at IS NULL
$$;

-- A rehash at sign-in replaces the hash only if it is still the one that was verified.
CREATE FUNCTION public.qwiklog_rehash_password(target_user uuid, old_hash text, new_hash text) RETURNS boolean
LANGUAGE sql VOLATILE STRICT SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
    WITH changed AS (
        UPDATE public.users SET password_hash = new_hash
        WHERE id = target_user AND password_hash = old_hash RETURNING 1
    )
    SELECT EXISTS (SELECT 1 FROM changed)
$$;

CREATE FUNCTION public.qwiklog_create_session(target_user uuid, session_digest text, session_csrf text,
                                              session_expires timestamptz, session_shop uuid) RETURNS uuid
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
DECLARE made uuid;
BEGIN
    IF session_shop IS NOT NULL AND NOT EXISTS (
        SELECT 1 FROM public.shop_actors
        WHERE shop_id = session_shop AND actor_id = target_user AND removed_at IS NULL
    ) THEN
        RAISE EXCEPTION 'not a member of that shop' USING ERRCODE = '42501';
    END IF;
    INSERT INTO public.user_sessions (user_id, shop_id, token_hash, csrf_token, expires_at)
    SELECT target_user, session_shop, session_digest, session_csrf, session_expires
    FROM public.users WHERE id = target_user AND disabled_at IS NULL
    RETURNING id INTO made;
    IF made IS NULL THEN
        RAISE EXCEPTION 'no such user' USING ERRCODE = '42501';
    END IF;
    RETURN made;
END
$$;

CREATE FUNCTION public.qwiklog_revoke_session(session_digest text) RETURNS void
LANGUAGE sql VOLATILE STRICT SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
    UPDATE public.user_sessions SET revoked_at = statement_timestamp()
    WHERE token_hash = session_digest AND revoked_at IS NULL
$$;

-- Every other session of the user (a password change keeps the session it was made in).
CREATE FUNCTION public.qwiklog_revoke_user_sessions(target_user uuid, except_digest text) RETURNS integer
LANGUAGE sql VOLATILE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
    WITH revoked AS (
        UPDATE public.user_sessions SET revoked_at = statement_timestamp()
        WHERE user_id = target_user AND revoked_at IS NULL AND token_hash IS DISTINCT FROM except_digest
        RETURNING 1
    )
    SELECT count(*)::integer FROM revoked
$$;

-- A reset code is issued by the operator (manage.py reset-password, as the migrator) and redeemed once.
CREATE FUNCTION public.qwiklog_issue_reset(user_identifier text, reset_digest text, reset_expires timestamptz)
RETURNS uuid
LANGUAGE sql VOLATILE STRICT SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
    INSERT INTO public.password_resets (user_id, code_hash, expires_at)
    SELECT id, reset_digest, reset_expires FROM public.users WHERE identifier = user_identifier
    RETURNING user_id
$$;

CREATE FUNCTION public.qwiklog_redeem_reset(reset_digest text, new_hash text) RETURNS uuid
LANGUAGE plpgsql VOLATILE STRICT SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
DECLARE target uuid;
BEGIN
    UPDATE public.password_resets SET used_at = statement_timestamp()
    WHERE code_hash = reset_digest AND used_at IS NULL AND expires_at > statement_timestamp()
    RETURNING user_id INTO target;
    IF target IS NULL THEN
        RAISE EXCEPTION 'invalid reset code' USING ERRCODE = '42501';
    END IF;
    UPDATE public.users SET password_hash = new_hash WHERE id = target;
    UPDATE public.user_sessions SET revoked_at = statement_timestamp()
    WHERE user_id = target AND revoked_at IS NULL;
    RETURN target;
END
$$;

CREATE FUNCTION public.qwiklog_record_auth_event(event_kind text, event_ok boolean, event_user uuid,
                                                 event_identifier_hash text, event_ip_hash text) RETURNS void
LANGUAGE sql VOLATILE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
    INSERT INTO public.auth_events (kind, ok, user_id, identifier_hash, ip_hash)
    VALUES (event_kind, event_ok, event_user, event_identifier_hash, event_ip_hash)
$$;

-- Events in a window, by identifier and by IP: failures only for sign-in, reset and invitation codes, all of
-- them for registration (ADR 003, D8).
CREATE FUNCTION public.qwiklog_auth_counts(event_kind text, failures_only boolean, event_identifier_hash text,
                                           event_ip_hash text, since timestamptz)
RETURNS TABLE (by_identifier bigint, by_ip bigint)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
    SELECT count(*) FILTER (WHERE identifier_hash = event_identifier_hash),
           count(*) FILTER (WHERE ip_hash = event_ip_hash)
    FROM public.auth_events
    WHERE kind = event_kind AND (NOT failures_only OR NOT ok) AND at > since
      AND (identifier_hash = event_identifier_hash OR ip_hash = event_ip_hash)
$$;

-- Who a live session is, and the shops the person belongs to (for the session body and the shop switch).
CREATE FUNCTION public.qwiklog_session_user(session_digest text)
RETURNS TABLE (user_id uuid, kind text, identifier text, display_name text)
LANGUAGE sql STABLE STRICT SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
    SELECT u.id, u.kind, u.identifier, u.display_name
    FROM public.qwiklog_authenticate_session(session_digest) s JOIN public.users u ON u.id = s.user_id
$$;

CREATE FUNCTION public.qwiklog_session_memberships(session_digest text)
RETURNS TABLE (shop_id uuid, role text)
LANGUAGE sql STABLE STRICT SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
    SELECT a.shop_id, a.role
    FROM public.user_sessions s
    JOIN public.users u ON u.id = s.user_id
    JOIN public.shop_actors a ON a.actor_id = s.user_id AND a.removed_at IS NULL
    WHERE s.token_hash = session_digest AND s.revoked_at IS NULL AND s.expires_at > statement_timestamp()
      AND u.disabled_at IS NULL
$$;

-- A person may read the names of the shops they belong to, through their live session.
CREATE POLICY shops_member_select ON public.shops FOR SELECT TO qwiklog_writer, qwiklog_reader
    USING (id IN (SELECT m.shop_id FROM public.qwiklog_session_memberships(
        current_setting('app.session_hash', true)) m));

REVOKE ALL ON FUNCTION
    public.qwiklog_authenticate_session(text),
    public.qwiklog_register_user(text, text, text, text),
    public.qwiklog_login_record(text),
    public.qwiklog_rehash_password(uuid, text, text),
    public.qwiklog_create_session(uuid, text, text, timestamptz, uuid),
    public.qwiklog_revoke_session(text),
    public.qwiklog_revoke_user_sessions(uuid, text),
    public.qwiklog_issue_reset(text, text, timestamptz),
    public.qwiklog_redeem_reset(text, text),
    public.qwiklog_record_auth_event(text, boolean, uuid, text, text),
    public.qwiklog_auth_counts(text, boolean, text, text, timestamptz),
    public.qwiklog_session_user(text),
    public.qwiklog_session_memberships(text)
FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.qwiklog_authenticate_session(text), public.qwiklog_session_memberships(text)
    TO qwiklog_writer, qwiklog_reader;
GRANT EXECUTE ON FUNCTION
    public.qwiklog_register_user(text, text, text, text),
    public.qwiklog_login_record(text),
    public.qwiklog_rehash_password(uuid, text, text),
    public.qwiklog_create_session(uuid, text, text, timestamptz, uuid),
    public.qwiklog_revoke_session(text),
    public.qwiklog_revoke_user_sessions(uuid, text),
    public.qwiklog_redeem_reset(text, text),
    public.qwiklog_record_auth_event(text, boolean, uuid, text, text),
    public.qwiklog_auth_counts(text, boolean, text, text, timestamptz),
    public.qwiklog_session_user(text)
TO qwiklog_writer;
-- qwiklog_issue_reset has no grant: only the operator's command (the migrator) issues reset codes.
