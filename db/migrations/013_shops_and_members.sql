-- Shops a person makes, members, invitations and API tokens (ADR 003; Phase 2 steps 4 to 6, M2).
-- Every change goes through a definer function that takes the caller's session digest and checks it again
-- inside: the caller must hold a live session whose chosen shop they own (members.manage), except for making
-- a shop, choosing one and accepting an invitation, which any signed-in person may do. Errors carry
-- SQLSTATE QW403, QW404 or QW409, which the API turns into those HTTP statuses.

ALTER TABLE public.shop_actors ADD COLUMN added_at timestamptz NOT NULL DEFAULT statement_timestamp();

CREATE TABLE public.invitations (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    shop_id uuid NOT NULL REFERENCES public.shops (id),
    code_hash text NOT NULL UNIQUE CHECK (code_hash ~ '^[0-9a-f]{64}$'),
    role text NOT NULL DEFAULT 'viewer' CHECK (role = 'viewer'),
    label text CHECK (label IS NULL OR length(label) BETWEEN 1 AND 80),
    created_by uuid NOT NULL,
    created_at timestamptz NOT NULL DEFAULT statement_timestamp(),
    expires_at timestamptz NOT NULL,
    revoked_at timestamptz,
    used_at timestamptz,
    used_by uuid,
    CHECK (expires_at > created_at),
    CHECK ((used_at IS NULL) = (used_by IS NULL))
);
REVOKE ALL ON public.invitations FROM PUBLIC, qwiklog_writer, qwiklog_reader;

-- The live session's user and chosen shop, if the user owns it; otherwise QW403.
CREATE FUNCTION public.qwiklog_session_owner(session_digest text, OUT user_id uuid, OUT shop_id uuid)
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
BEGIN
    SELECT s.user_id, s.shop_id INTO user_id, shop_id
    FROM public.qwiklog_authenticate_session(session_digest) s
    WHERE s.shop_id IS NOT NULL AND s.actor_role = 'owner';
    IF user_id IS NULL THEN
        RAISE EXCEPTION 'only an owner of the chosen shop may do this' USING ERRCODE = 'QW403';
    END IF;
END
$$;

-- The live session's user, with or without a chosen shop; otherwise QW403.
CREATE FUNCTION public.qwiklog_session_person(session_digest text) RETURNS uuid
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
DECLARE person uuid;
BEGIN
    SELECT u.id INTO person
    FROM public.user_sessions s JOIN public.users u ON u.id = s.user_id
    WHERE s.token_hash = session_digest AND s.revoked_at IS NULL AND s.expires_at > statement_timestamp()
      AND u.disabled_at IS NULL;
    IF person IS NULL THEN
        RAISE EXCEPTION 'sign in again' USING ERRCODE = 'QW403';
    END IF;
    RETURN person;
END
$$;

CREATE FUNCTION public.qwiklog_create_shop(session_digest text, shop_name text) RETURNS uuid
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
DECLARE person uuid := public.qwiklog_session_person(session_digest);
DECLARE made uuid;
BEGIN
    INSERT INTO public.shops (name) VALUES (btrim(shop_name)) RETURNING id INTO made;
    INSERT INTO public.shop_actors (shop_id, actor_id, role) VALUES (made, person, 'owner');
    UPDATE public.user_sessions SET shop_id = made WHERE token_hash = session_digest;
    RETURN made;
END
$$;

CREATE FUNCTION public.qwiklog_choose_shop(session_digest text, target_shop uuid) RETURNS void
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
DECLARE person uuid := public.qwiklog_session_person(session_digest);
BEGIN
    IF NOT EXISTS (SELECT 1 FROM public.shop_actors
                   WHERE shop_id = target_shop AND actor_id = person AND removed_at IS NULL) THEN
        RAISE EXCEPTION 'not a member of that shop' USING ERRCODE = 'QW403';
    END IF;
    UPDATE public.user_sessions SET shop_id = target_shop WHERE token_hash = session_digest;
END
$$;

-- Each function checks the owner in a statement of its own: as one side of a join, the check could be skipped
-- when the other side is empty.
CREATE FUNCTION public.qwiklog_members(session_digest text)
RETURNS TABLE (actor_id uuid, identifier text, role text, since timestamptz)
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
DECLARE me record := public.qwiklog_session_owner(session_digest);
BEGIN
    RETURN QUERY
    SELECT a.actor_id, u.identifier, a.role, a.added_at
    FROM public.shop_actors a LEFT JOIN public.users u ON u.id = a.actor_id
    WHERE a.shop_id = me.shop_id AND a.removed_at IS NULL
    ORDER BY a.added_at, a.actor_id;
END
$$;

-- Removing a member ends their sessions in that shop and, through qwiklog_authenticate, their tokens.
CREATE FUNCTION public.qwiklog_remove_member(session_digest text, target_actor uuid) RETURNS void
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
DECLARE me record := public.qwiklog_session_owner(session_digest);
DECLARE target_role text;
BEGIN
    IF target_actor = me.user_id THEN
        RAISE EXCEPTION 'an owner cannot remove their own membership' USING ERRCODE = 'QW409';
    END IF;
    SELECT role INTO target_role FROM public.shop_actors
    WHERE shop_id = me.shop_id AND actor_id = target_actor AND removed_at IS NULL
    FOR UPDATE;
    IF target_role IS NULL THEN
        RAISE EXCEPTION 'no such member' USING ERRCODE = 'QW404';
    END IF;
    IF target_role = 'owner' AND (SELECT count(*) FROM public.shop_actors
                                  WHERE shop_id = me.shop_id AND role = 'owner' AND removed_at IS NULL) <= 1 THEN
        RAISE EXCEPTION 'the shop needs an owner' USING ERRCODE = 'QW409';
    END IF;
    UPDATE public.shop_actors SET removed_at = statement_timestamp()
    WHERE shop_id = me.shop_id AND actor_id = target_actor;
    UPDATE public.user_sessions SET revoked_at = statement_timestamp()
    WHERE user_id = target_actor AND shop_id = me.shop_id AND revoked_at IS NULL;
END
$$;

CREATE FUNCTION public.qwiklog_create_invitation(session_digest text, invite_digest text, invite_label text,
                                                 invite_expires timestamptz) RETURNS uuid
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
DECLARE me record := public.qwiklog_session_owner(session_digest);
DECLARE made uuid;
BEGIN
    INSERT INTO public.invitations (shop_id, code_hash, label, created_by, expires_at)
    VALUES (me.shop_id, invite_digest, invite_label, me.user_id, invite_expires)
    RETURNING id INTO made;
    RETURN made;
END
$$;

CREATE FUNCTION public.qwiklog_invitations(session_digest text)
RETURNS TABLE (id uuid, label text, created_at timestamptz, expires_at timestamptz, revoked_at timestamptz,
               used_at timestamptz)
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
DECLARE me record := public.qwiklog_session_owner(session_digest);
BEGIN
    RETURN QUERY
    SELECT i.id, i.label, i.created_at, i.expires_at, i.revoked_at, i.used_at
    FROM public.invitations i WHERE i.shop_id = me.shop_id
    ORDER BY i.created_at DESC, i.id;
END
$$;

CREATE FUNCTION public.qwiklog_revoke_invitation(session_digest text, target uuid) RETURNS void
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
DECLARE me record := public.qwiklog_session_owner(session_digest);
BEGIN
    UPDATE public.invitations SET revoked_at = coalesce(revoked_at, statement_timestamp())
    WHERE id = target AND shop_id = me.shop_id;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'no such invitation' USING ERRCODE = 'QW404';
    END IF;
END
$$;

-- Any signed-in person may accept a code. A used, expired, revoked or unknown code is the same QW404. The
-- person joins as a viewer (an existing active membership keeps its role) and the session moves to the shop.
CREATE FUNCTION public.qwiklog_accept_invitation(session_digest text, invite_digest text) RETURNS uuid
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
DECLARE person uuid := public.qwiklog_session_person(session_digest);
DECLARE target uuid;
BEGIN
    UPDATE public.invitations SET used_at = statement_timestamp(), used_by = person
    WHERE code_hash = invite_digest AND used_at IS NULL AND revoked_at IS NULL
      AND expires_at > statement_timestamp()
    RETURNING shop_id INTO target;
    IF target IS NULL THEN
        RAISE EXCEPTION 'invalid invitation' USING ERRCODE = 'QW404';
    END IF;
    INSERT INTO public.shop_actors (shop_id, actor_id, role) VALUES (target, person, 'viewer')
    ON CONFLICT (shop_id, actor_id) DO UPDATE
        SET role = CASE WHEN public.shop_actors.removed_at IS NULL THEN public.shop_actors.role ELSE 'viewer' END,
            removed_at = NULL,
            added_at = CASE WHEN public.shop_actors.removed_at IS NULL THEN public.shop_actors.added_at
                            ELSE statement_timestamp() END;
    UPDATE public.user_sessions SET shop_id = target WHERE token_hash = session_digest;
    RETURN target;
END
$$;

-- API tokens: the actor is the owner who made it, so removing that person stops the token too.
CREATE FUNCTION public.qwiklog_issue_token(session_digest text, token_label text, new_token_hash text) RETURNS uuid
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
DECLARE me record := public.qwiklog_session_owner(session_digest);
DECLARE made uuid;
BEGIN
    INSERT INTO public.shop_credentials (token_hash, shop_id, actor_id, label, created_by)
    VALUES (new_token_hash, me.shop_id, me.user_id, token_label, me.user_id)
    RETURNING id INTO made;
    RETURN made;
END
$$;

CREATE FUNCTION public.qwiklog_tokens(session_digest text)
RETURNS TABLE (id uuid, label text, created_by uuid, created_at timestamptz, revoked_at timestamptz)
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
DECLARE me record := public.qwiklog_session_owner(session_digest);
BEGIN
    RETURN QUERY
    SELECT c.id, c.label, c.created_by, c.created_at, c.revoked_at
    FROM public.shop_credentials c WHERE c.shop_id = me.shop_id AND c.created_by IS NOT NULL
    ORDER BY c.created_at DESC, c.id;
END
$$;

CREATE FUNCTION public.qwiklog_revoke_token(session_digest text, target uuid) RETURNS text
LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
DECLARE me record := public.qwiklog_session_owner(session_digest);
DECLARE named text;
BEGIN
    UPDATE public.shop_credentials SET revoked_at = coalesce(revoked_at, statement_timestamp())
    WHERE id = target AND shop_id = me.shop_id AND created_by IS NOT NULL
    RETURNING label INTO named;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'no such token' USING ERRCODE = 'QW404';
    END IF;
    RETURN named;
END
$$;

REVOKE ALL ON FUNCTION
    public.qwiklog_session_owner(text), public.qwiklog_session_person(text),
    public.qwiklog_create_shop(text, text), public.qwiklog_choose_shop(text, uuid), public.qwiklog_members(text),
    public.qwiklog_remove_member(text, uuid),
    public.qwiklog_create_invitation(text, text, text, timestamptz), public.qwiklog_invitations(text),
    public.qwiklog_revoke_invitation(text, uuid), public.qwiklog_accept_invitation(text, text),
    public.qwiklog_issue_token(text, text, text), public.qwiklog_tokens(text), public.qwiklog_revoke_token(text, uuid)
FROM PUBLIC;
GRANT EXECUTE ON FUNCTION
    public.qwiklog_create_shop(text, text), public.qwiklog_choose_shop(text, uuid), public.qwiklog_members(text),
    public.qwiklog_remove_member(text, uuid),
    public.qwiklog_create_invitation(text, text, text, timestamptz), public.qwiklog_invitations(text),
    public.qwiklog_revoke_invitation(text, uuid), public.qwiklog_accept_invitation(text, text),
    public.qwiklog_issue_token(text, text, text), public.qwiklog_tokens(text), public.qwiklog_revoke_token(text, uuid)
TO qwiklog_writer;
