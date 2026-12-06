"""Accounts, sessions and the row policies with a session (ADR 003; Phase 2 step 2, migration 012)."""

import os
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from uuid import UUID, uuid4

import psycopg
import pytest
from psycopg.rows import dict_row

from qwiklog.errors import Problem
from qwiklog.platform import accounts
from qwiklog.platform.catalog import add_party, catalog
from qwiklog.platform.db import Credential, session

PASSWORD = "a long enough password"
NEW_TABLES = ("users", "user_sessions", "password_resets", "auth_events")


def migrator():
    return psycopg.connect(os.environ["QWIKLOG_MIGRATOR_DSN"], row_factory=dict_row)


def person(identifier=None):
    identifier = identifier or f"{uuid4().hex[:10]}@example.test"
    user_id = accounts.register(identifier, PASSWORD, "Test person")
    assert user_id is not None
    return str(user_id), identifier


def shop_with(user_id, role="owner"):
    shop = uuid4()
    with migrator() as conn:
        conn.execute("INSERT INTO shops (id, name) VALUES (%s, 'Accounts test')", (shop,))
        conn.execute("INSERT INTO shop_actors (shop_id, actor_id, role) VALUES (%s, %s, %s)", (shop, user_id, role))
    return str(shop)


def signed_in(user_id, shop_id=None):
    with accounts.writer() as conn:
        made = accounts.start_session(conn, user_id, shop_id)
    return made


def cred(made):
    return Credential("session", made.secret)


def test_a_taken_identifier_gives_none_and_changes_nothing(disposable_database):
    user_id, identifier = person()
    with migrator() as conn:
        before = conn.execute("SELECT password_hash FROM users WHERE id = %s", (user_id,)).fetchone()
    assert accounts.register(identifier.upper(), "another long password") is None     # same, normalised
    with migrator() as conn:
        assert conn.execute("SELECT password_hash FROM users WHERE id = %s", (user_id,)).fetchone() == before
        assert conn.execute("SELECT count(*) AS n FROM users WHERE identifier = %s", (identifier,)
                            ).fetchone()["n"] == 1


def test_identifiers_are_normalised_by_shape_only():
    assert accounts.normalise_identifier("  Aslam@Example.COM ") == ("email", "aslam@example.com")
    assert accounts.normalise_identifier("+92 300-123 4567") == ("phone", "923001234567")
    for bad in ("aslam", "a@b", "12345", "+1234567890123456", "", None, "two @signs@x.com"):
        with pytest.raises(Problem) as err:
            accounts.normalise_identifier(bad)
        assert err.value.status == 422


def test_sign_in_makes_a_session_and_a_wrong_password_does_not(disposable_database):
    user_id, identifier = person()
    with pytest.raises(Problem) as err:
        accounts.login(identifier, "not the password")
    assert err.value.status == 401
    with pytest.raises(Problem) as unknown:
        accounts.login("nobody@example.test", PASSWORD)
    assert unknown.value.message == err.value.message             # the same answer either way
    made = accounts.login(identifier, PASSWORD)
    found = accounts.session_for(made.secret)
    assert str(found["user_id"]) == user_id and found["shop_id"] is None and found["csrf_token"] == made.csrf_token
    with migrator() as conn:
        events = conn.execute("SELECT kind, ok FROM auth_events WHERE user_id = %s ORDER BY id", (user_id,)).fetchall()
        stored = conn.execute("SELECT token_hash FROM user_sessions WHERE user_id = %s", (user_id,)).fetchone()
    assert [(e["kind"], e["ok"]) for e in events] == [("register", True), ("sign_in", False), ("sign_in", True)]
    assert stored["token_hash"] == sha256(made.secret.encode()).hexdigest()         # only the digest


def test_a_session_is_refused_when_expired_revoked_disabled_or_removed(disposable_database):
    for spoil in ("expired", "revoked", "disabled", "removed"):
        user_id, _ = person()
        shop = shop_with(user_id)
        made = signed_in(user_id, shop)
        with session(cred(made), readonly=True) as (_, shop_id, actor):
            assert (shop_id, actor) == (shop, user_id)
        with migrator() as conn:
            if spoil == "expired":
                conn.execute("UPDATE user_sessions SET created_at = now() - interval '2 days', "
                             "expires_at = now() - interval '1 second' WHERE user_id = %s", (user_id,))
            elif spoil == "revoked":
                accounts.logout(made.secret)
            elif spoil == "disabled":
                conn.execute("UPDATE users SET disabled_at = now() WHERE id = %s", (user_id,))
            else:
                conn.execute("UPDATE shop_actors SET removed_at = now() WHERE actor_id = %s", (user_id,))
        with pytest.raises(Problem) as err, session(cred(made), readonly=True):
            pytest.fail(f"a {spoil} session was accepted")
        assert err.value.status == 401, spoil


def test_a_session_with_no_shop_reads_nothing_shop_scoped(disposable_database):
    user_id, _ = person()
    made = signed_in(user_id)
    with pytest.raises(Problem) as err, session(cred(made), readonly=True):
        pytest.fail("a session with no shop opened a shop session")
    assert err.value.status == 403


def test_a_session_cannot_be_made_for_a_shop_the_user_is_not_in(disposable_database):
    user_id, _ = person()
    stranger, _ = person()
    shop = shop_with(stranger)
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        signed_in(user_id, shop)


def test_a_removed_members_bearer_token_stops_working(disposable_database):
    token, shop, actor = uuid4().hex, uuid4(), uuid4()
    with migrator() as conn:
        conn.execute("INSERT INTO shops (id, name) VALUES (%s, 'Bearer')", (shop,))
        conn.execute("INSERT INTO shop_credentials (token_hash, shop_id, actor_id) VALUES (%s, %s, %s)",
                     (sha256(token.encode()).hexdigest(), shop, actor))
    with session(token, readonly=True):
        pass
    with migrator() as conn:
        conn.execute("UPDATE shop_actors SET removed_at = now() WHERE actor_id = %s", (actor,))
    with pytest.raises(Problem) as err, session(token, readonly=True):
        pytest.fail("a removed member's token still works")
    assert err.value.status == 401
    with migrator() as conn:
        conn.execute("UPDATE shop_actors SET removed_at = NULL WHERE actor_id = %s", (actor,))
        conn.execute("UPDATE shop_credentials SET revoked_at = now() WHERE actor_id = %s", (actor,))
    with pytest.raises(Problem), session(token, readonly=True):
        pytest.fail("a revoked token still works")


def test_an_owner_session_reads_and_writes_its_shop_only(disposable_database):
    owner, _ = person()
    other, _ = person()
    mine, theirs = shop_with(owner), shop_with(other)
    for user_id, shop, name in ((owner, mine, "Aslam"), (other, theirs, "Other shop's Aslam")):
        with session(cred(signed_in(user_id, shop)), capability="catalogue.write") as (conn, shop_id, _):
            add_party(conn, shop_id, {"name": name, "role": "customer"})
    made = signed_in(owner, mine)
    with session(cred(made), readonly=True) as (conn, shop_id, _):
        assert [p["name"] for p in catalog(conn, shop_id)["parties"]] == ["Aslam"]
        assert conn.execute("SELECT id FROM parties WHERE shop_id = %s", (theirs,)).fetchall() == []
    # A session setting the other shop's ID proves nothing there.
    with pytest.raises(psycopg.Error):
        with psycopg.connect(os.environ["QWIKLOG_WRITER_DSN"]) as conn:
            conn.execute("SELECT set_config('app.shop_id', %s, true), set_config('app.session_hash', %s, true)",
                         (theirs, sha256(made.secret.encode()).hexdigest()))
            conn.execute("INSERT INTO parties (shop_id, name, role) VALUES (%s, 'Intruder', 'customer')", (theirs,))


def test_a_viewer_session_cannot_insert(disposable_database):
    viewer, _ = person()
    shop = shop_with(viewer, "viewer")
    made = signed_in(viewer, shop)
    with session(cred(made), readonly=True):
        pass
    with pytest.raises(Problem) as err, session(cred(made), capability="catalogue.write"):
        pytest.fail("a viewer session was allowed to write")
    assert err.value.status == 403
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        with psycopg.connect(os.environ["QWIKLOG_WRITER_DSN"]) as conn:
            conn.execute("SELECT set_config('app.shop_id', %s, true), set_config('app.session_hash', %s, true)",
                         (shop, sha256(made.secret.encode()).hexdigest()))
            conn.execute("INSERT INTO parties (shop_id, name, role) VALUES (%s, 'Viewer write', 'customer')",
                         (shop,))


def test_a_reset_code_works_once_expires_and_ends_every_session(disposable_database):
    user_id, identifier = person()
    first, second = signed_in(user_id), signed_in(user_id)
    code, stale = uuid4().hex + uuid4().hex, uuid4().hex + uuid4().hex
    with migrator() as conn:
        later = datetime.now(timezone.utc) + timedelta(hours=1)
        conn.execute("SELECT qwiklog_issue_reset(%s, %s, %s)", (identifier, accounts.digest(code), later))
        conn.execute("SELECT qwiklog_issue_reset(%s, %s, %s)", (identifier, accounts.digest(stale), later))
        conn.execute("UPDATE password_resets SET created_at = now() - interval '2 hours', "
                     "expires_at = now() - interval '1 hour' WHERE code_hash = %s", (accounts.digest(stale),))
    with pytest.raises(Problem) as expired:
        accounts.redeem_reset(stale, "the new long password")
    assert expired.value.status == 404
    assert accounts.redeem_reset(code, "the new long password") == user_id
    assert accounts.session_for(first.secret) is None and accounts.session_for(second.secret) is None
    with pytest.raises(Problem) as again:
        accounts.redeem_reset(code, "a third long password")
    assert again.value.message == expired.value.message
    with pytest.raises(Problem):
        accounts.login(identifier, PASSWORD)
    assert accounts.login(identifier, "the new long password").user_id == user_id


def test_the_application_roles_have_no_grant_on_the_new_tables(disposable_database):
    with migrator() as conn:
        for role in ("qwiklog_writer", "qwiklog_reader"):
            for table in NEW_TABLES:
                for privilege in ("SELECT", "INSERT", "UPDATE", "DELETE"):
                    assert not conn.execute("SELECT has_table_privilege(%s, %s, %s) AS ok",
                                            (role, f"public.{table}", privilege)).fetchone()["ok"], (role, table)
        assert not conn.execute("SELECT has_function_privilege('qwiklog_writer', "
                                "'public.qwiklog_issue_reset(text, text, timestamptz)', 'EXECUTE') AS ok"
                                ).fetchone()["ok"]


def test_sign_in_rehashes_old_parameters(disposable_database):
    from argon2 import PasswordHasher
    user_id, identifier = person()
    old = PasswordHasher(time_cost=1, memory_cost=8192, parallelism=1).hash(PASSWORD)
    with migrator() as conn:
        conn.execute("UPDATE users SET password_hash = %s WHERE id = %s", (old, user_id))
    accounts.login(identifier, PASSWORD)
    with migrator() as conn:
        stored = conn.execute("SELECT password_hash FROM users WHERE id = %s", (user_id,)).fetchone()["password_hash"]
    assert stored != old and stored.startswith("$argon2id$")


def test_a_session_reads_the_names_of_its_own_shops_only(disposable_database):
    user_id, _ = person()
    stranger, _ = person()
    first, second, theirs = shop_with(user_id), shop_with(user_id, "viewer"), shop_with(stranger)
    made = signed_in(user_id)
    with psycopg.connect(os.environ["QWIKLOG_READER_DSN"], row_factory=dict_row) as conn:
        conn.execute("SELECT set_config('app.session_hash', %s, true)", (accounts.digest(made.secret),))
        seen = {str(row["id"]) for row in conn.execute("SELECT id FROM shops").fetchall()}
        roles = {str(row["shop_id"]): row["role"] for row in conn.execute(
            "SELECT * FROM qwiklog_session_memberships(%s)", (accounts.digest(made.secret),)).fetchall()}
    assert seen == {first, second} and theirs not in seen
    assert roles == {first: "owner", second: "viewer"}
    accounts.logout(made.secret)
    with psycopg.connect(os.environ["QWIKLOG_READER_DSN"], row_factory=dict_row) as conn:
        conn.execute("SELECT set_config('app.session_hash', %s, true)", (accounts.digest(made.secret),))
        assert conn.execute("SELECT id FROM shops").fetchall() == []


def test_auth_counts_by_kind_identifier_and_ip(disposable_database):
    with accounts.writer() as conn:
        for kind, ok in (("sign_in", False), ("sign_in", False), ("sign_in", True), ("register", True)):
            accounts.record_event(conn, kind, ok, identifier="a@b.test", ip="10.0.0.1")
        accounts.record_event(conn, "sign_in", False, identifier="c@d.test", ip="10.0.0.1")
        since = conn.execute("SELECT now() - interval '1 minute' AS t").fetchone()["t"]
        counts = conn.execute("SELECT * FROM qwiklog_auth_counts('sign_in', true, %s, %s, %s)",
                              (accounts.digest("a@b.test"), accounts.digest("10.0.0.1"), since)).fetchone()
        registers = conn.execute("SELECT * FROM qwiklog_auth_counts('register', false, NULL, %s, %s)",
                                 (accounts.digest("10.0.0.1"), since)).fetchone()
    assert (counts["by_identifier"], counts["by_ip"]) == (2, 3)
    assert registers["by_ip"] == 1


# Migration 013: shops, members, invitations and tokens through definer functions only.

def writer():
    return psycopg.connect(os.environ["QWIKLOG_WRITER_DSN"], row_factory=dict_row)


def test_the_application_roles_cannot_read_invitations_or_insert_members(disposable_database):
    for dsn in ("QWIKLOG_WRITER_DSN", "QWIKLOG_READER_DSN"):
        with psycopg.connect(os.environ[dsn]) as conn:
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                conn.execute("SELECT 1 FROM public.invitations LIMIT 0")
        with psycopg.connect(os.environ[dsn]) as conn:
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                conn.execute("INSERT INTO public.shop_actors (shop_id, actor_id, role) "
                             "VALUES (gen_random_uuid(), gen_random_uuid(), 'owner')")
    with psycopg.connect(os.environ["QWIKLOG_READER_DSN"]) as conn:
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            conn.execute("SELECT public.qwiklog_create_shop('', 'Reader shop')")


def test_the_owner_functions_refuse_a_viewer_a_stranger_and_a_dead_session(disposable_database):
    owner_id, _ = person()
    shop = shop_with(owner_id)
    viewer_id, _ = person()
    with migrator() as conn:
        conn.execute("INSERT INTO shop_actors (shop_id, actor_id, role) VALUES (%s, %s, 'viewer')", (shop, viewer_id))
    viewer = signed_in(viewer_id, shop)
    stranger = signed_in(person()[0])
    calls = ("SELECT * FROM public.qwiklog_members(%s)", "SELECT * FROM public.qwiklog_tokens(%s)",
             "SELECT * FROM public.qwiklog_invitations(%s)",
             "SELECT public.qwiklog_issue_token(%s, 'x', repeat('e', 64))",
             "SELECT public.qwiklog_create_invitation(%s, repeat('f', 64), NULL, now() + interval '1 day')")
    for digest in (cred(viewer).digest, cred(stranger).digest, "0" * 64):
        for call in calls:
            with writer() as conn:
                with pytest.raises(psycopg.Error) as err:
                    conn.execute(call, (digest,))
            assert err.value.sqlstate == "QW403", call


def test_create_shop_makes_the_person_its_only_owner_and_chooses_it(disposable_database):
    user_id, _ = person()
    made = signed_in(user_id)
    with writer() as conn:
        shop = conn.execute("SELECT public.qwiklog_create_shop(%s, '  Corner Shop ') AS id",
                            (cred(made).digest,)).fetchone()["id"]
    with migrator() as conn:
        assert conn.execute("SELECT name FROM shops WHERE id = %s", (shop,)).fetchone()["name"] == "Corner Shop"
        assert conn.execute("SELECT actor_id, role FROM shop_actors WHERE shop_id = %s", (shop,)).fetchall() == [
            {"actor_id": UUID(user_id), "role": "owner"}]
    assert accounts.session_for(made.secret)["shop_id"] == shop
    with writer() as conn:
        with pytest.raises(psycopg.errors.CheckViolation):
            conn.execute("SELECT public.qwiklog_create_shop(%s, '   ')", (cred(made).digest,))


def test_an_accepted_invitation_cannot_promote_an_existing_owner(disposable_database):
    owner_id, _ = person()
    shop = shop_with(owner_id)
    me = signed_in(owner_id, shop)
    code_hash = "a" * 64
    with writer() as conn:
        conn.execute("SELECT public.qwiklog_create_invitation(%s, %s, NULL, now() + interval '1 day')",
                     (cred(me).digest, code_hash))
        conn.execute("SELECT public.qwiklog_accept_invitation(%s, %s)", (cred(me).digest, code_hash))
    with migrator() as conn:
        assert conn.execute("SELECT role FROM shop_actors WHERE shop_id = %s AND actor_id = %s",
                            (shop, owner_id)).fetchone()["role"] == "owner"
