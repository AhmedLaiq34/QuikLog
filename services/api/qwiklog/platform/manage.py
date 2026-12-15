"""Provision the dedicated PostgreSQL roles, apply migrations, and create shops."""

import argparse
from hashlib import sha256
import os
from pathlib import Path
import re
import secrets
import sys
from uuid import UUID, uuid4, uuid5

import psycopg
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict

from qwiklog.errors import Problem


# Editable checkouts keep SQL at the repository root. Wheels carry a copy.
MIGRATIONS = Path(__file__).resolve().with_name("migrations")
if not MIGRATIONS.is_dir():
    MIGRATIONS = Path(__file__).resolve().parents[4] / "db" / "migrations"
SETUP_LOCK = 309545819499  # Shared transaction lock for setup commands in this database.
DEMO_SHOP_ID = UUID("10000000-0000-0000-0000-000000000001")
DEMO_ACTOR_ID = UUID("20000000-0000-0000-0000-000000000001")
ASK_OWNER = "qwiklog_ask_owner"    # owns the ask views (migration 010)
ASK_READER = "qwiklog_ask_reader"  # reads the ask views only


def required_env(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise ValueError(f"Set {name} before running this command")
    return value


def provision(conn: psycopg.Connection) -> None:
    database, administrator = conn.execute("SELECT current_database(), current_user").fetchone()
    for role in ("qwiklog_writer", "qwiklog_reader"):
        env_name = f"QWIKLOG_{role.split('_')[1].upper()}_DSN"
        try:
            params = conninfo_to_dict(required_env(env_name))
        except psycopg.ProgrammingError:
            raise ValueError(f"Invalid PostgreSQL connection string in {env_name}") from None
        if params.get("user") != role or not params.get("password"):
            raise ValueError(f"{env_name} must explicitly specify user {role} and its password")
        if params.get("dbname") != database:
            raise ValueError(f"{env_name} must explicitly specify the migrator's database")
        if administrator in ("qwiklog_writer", "qwiklog_reader"):
            raise ValueError("The migrator must use a separate administrator role")
        # The only membership allowed is the one provision makes: the reader in qwiklog_ask_reader.
        if conn.execute(
            "SELECT 1 FROM pg_auth_members m JOIN pg_roles r ON r.oid = m.member "
            "JOIN pg_roles g ON g.oid = m.roleid "
            "WHERE r.rolname = %s AND NOT (r.rolname = 'qwiklog_reader' AND g.rolname = %s) LIMIT 1",
            (role, ASK_READER),
        ).fetchone():
            raise ValueError(f"{role} belongs to other roles. Use a dedicated application role")
        exists = conn.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (role,)).fetchone()
        role_id = sql.Identifier(role)
        # Send only a salted SCRAM verifier in the role DDL.
        verifier = conn.pgconn.encrypt_password(
            params["password"].encode(conn.info.encoding), role.encode(), b"scram-sha-256",
        ).decode("ascii")
        conn.execute(
            sql.SQL("{} ROLE {} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE "
                    "NOINHERIT NOREPLICATION NOBYPASSRLS PASSWORD {}").format(
                sql.SQL("ALTER" if exists else "CREATE"), role_id, sql.Literal(verifier)
            )
        )
        db_id = sql.Identifier(database)
        conn.execute(sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(db_id, role_id))
        conn.execute(
            sql.SQL("ALTER ROLE {} IN DATABASE {} SET default_transaction_read_only = {}").format(
                role_id, db_id, sql.SQL("on" if role == "qwiklog_reader" else "off")
            )
        )
    _provision_ask_roles(conn)


def _provision_ask_roles(conn: psycopg.Connection) -> None:
    """Create the two NOLOGIN roles that migration 010's views need, and the reader's one membership.

    qwiklog_ask_owner owns the views and reads their base-table columns; qwiklog_ask_reader reads the views only.
    The API's reader connection may SET ROLE to qwiklog_ask_reader and inherits nothing from it."""
    for role in (ASK_OWNER, ASK_READER):
        exists = conn.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (role,)).fetchone()
        conn.execute(
            sql.SQL("{} ROLE {} NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE "
                    "NOINHERIT NOREPLICATION NOBYPASSRLS").format(
                sql.SQL("ALTER" if exists else "CREATE"), sql.Identifier(role)
            )
        )
    conn.execute(
        sql.SQL("GRANT {} TO qwiklog_reader WITH INHERIT FALSE, SET TRUE").format(sql.Identifier(ASK_READER))
    )

def migrate(conn: psycopg.Connection) -> list[str]:
    files = {}
    for path in MIGRATIONS.glob("*.sql"):
        match = re.fullmatch(r"(\d+)_([A-Za-z0-9_]+)\.sql", path.name)
        if not match:
            raise ValueError(f"Expected a numbered migration file, found {path.name}")
        version = int(match[1])
        if version in files:
            raise ValueError(f"Multiple migration files for version {version}")
        files[version] = path
    if not files:
        raise ValueError(f"No migrations in {MIGRATIONS}")
    conn.execute("""
        CREATE TABLE IF NOT EXISTS public.qwiklog_migrations (
            version integer PRIMARY KEY,
            filename text NOT NULL,
            sha256 text NOT NULL,
            applied_at timestamptz NOT NULL DEFAULT now()
        )
    """)
    applied = conn.execute(
        "SELECT version, filename, sha256 FROM public.qwiklog_migrations ORDER BY version"
    ).fetchall()
    versions = sorted(files)
    if [row[0] for row in applied] != versions[:len(applied)]:
        raise ValueError("Migration history diverged. Restore the applied files in order")
    changes = []
    for index, version in enumerate(versions):
        path = files[version]
        source = path.read_bytes()
        digest = sha256(source).hexdigest()
        if index < len(applied):
            if applied[index][1:] != (path.name, digest):
                raise ValueError(f"Applied migration {version} changed. Restore its original file")
            continue
        conn.execute(source.decode("utf-8"))
        conn.execute(
            "INSERT INTO public.qwiklog_migrations (version, filename, sha256) VALUES (%s, %s, %s)",
            (version, path.name, digest),
        )
        changes.append(path.name)
    return changes


def create_shop(conn: psycopg.Connection, shop_name: str) -> tuple[UUID, str]:
    """An empty shop and its owner's token. Only the token's digest is stored."""
    if not shop_name.strip():
        raise ValueError("Give the shop a name")
    shop_id, actor_id, token = uuid4(), uuid4(), secrets.token_hex(24)
    conn.execute("SELECT set_config('app.shop_id', %s, true)", (str(shop_id),))
    conn.execute("INSERT INTO public.shops (id, name) VALUES (%s, %s)", (shop_id, shop_name.strip()))
    conn.execute("INSERT INTO public.shop_credentials (token_hash, shop_id, actor_id) VALUES (%s, %s, %s)",
                 (sha256(token.encode("utf-8")).hexdigest(), shop_id, actor_id))
    return shop_id, token


def seed(conn: psycopg.Connection, shop_id: UUID, actor_id: UUID, shop_name: str) -> None:
    """The fictional demo shop, opened with the token in QWIKLOG_DEMO_TOKEN."""
    token = os.environ.get("QWIKLOG_DEMO_TOKEN", "")
    if not token.strip() or token != token.strip():
        raise ValueError("Set QWIKLOG_DEMO_TOKEN to a nonblank token without surrounding whitespace")
    digest = sha256(token.encode("utf-8")).hexdigest()
    conn.execute("SELECT set_config('app.shop_id', %s, true)", (str(shop_id),))
    created = conn.execute(
        "INSERT INTO public.shops (id, name) VALUES (%s, %s) ON CONFLICT (id) DO NOTHING", (shop_id, shop_name),
    ).rowcount == 1
    conn.execute(
        "INSERT INTO public.shop_credentials (token_hash, shop_id, actor_id) VALUES (%s, %s, %s) "
        "ON CONFLICT (token_hash) DO NOTHING", (digest, shop_id, actor_id),
    )
    scope = conn.execute(
        "SELECT shop_id, actor_id FROM public.shop_credentials WHERE token_hash = %s", (digest,),
    ).fetchone()
    if scope != (shop_id, actor_id):
        raise ValueError("This token already belongs to another shop or actor")
    if created:
        # Only the shop's first seeding opens it with PKR 1,000 in cash. A rerun must not post it again.
        conn.execute(
            "SELECT public.qwiklog_post_opening_cash(%s::uuid, %s::uuid, 100000::bigint, "
            "(statement_timestamp() AT TIME ZONE 'Asia/Karachi')::date, NULL::bigint)",
            (shop_id, actor_id),
        )
    conn.execute(
        "INSERT INTO public.products (id, shop_id, name, unit, sale_price_paisa, aliases) "
        "VALUES (%s, %s, 'Full Cream Milk 1 L', 'bottle', 15000, %s) ON CONFLICT DO NOTHING",
        (uuid5(shop_id, "milk"), shop_id, ["doodh", "milk", "full cream doodh", "دودھ"]),
    )
    for name, role, aliases in [
        ("Aslam", "customer", ["Aslam bhai", "اسلم"]),
        ("Noor", "supplier", ["Noor supplier", "نور"]),
    ]:
        conn.execute(
            "INSERT INTO public.parties (id, shop_id, name, role, aliases) "
            "VALUES (%s, %s, %s, %s, %s) ON CONFLICT DO NOTHING",
            (uuid5(shop_id, role + ":" + name), shop_id, name, role, aliases),
        )


def purge_audit(conn: psycopg.Connection, days: int) -> int:
    """Clear raw replies, and the steps' inputs, older than the retention period. Counts the records."""
    if days < 0:
        raise ValueError("Keep raw replies for zero or more days")
    conn.execute(
        "UPDATE public.interpretation_steps SET raw_output = NULL, input = NULL "
        "WHERE (raw_output IS NOT NULL OR input IS NOT NULL) "
        "AND created_at < statement_timestamp() - make_interval(days => %s)",
        (days,),
    )
    cleared = conn.execute(
        "UPDATE public.interpretations SET raw_output = NULL "
        "WHERE raw_output IS NOT NULL AND created_at < statement_timestamp() - make_interval(days => %s)",
        (days,),
    ).rowcount
    # Sign-in records (ADR 003, D13) are kept for the same days, then deleted.
    conn.execute("DELETE FROM public.auth_events WHERE at < statement_timestamp() - make_interval(days => %s)",
                 (days,))
    return cleared


def _person(conn: psycopg.Connection, identifier: str):
    from qwiklog.platform.accounts import normalise_identifier

    _, value = normalise_identifier(identifier)
    row = conn.execute("SELECT id FROM public.users WHERE identifier = %s", (value,)).fetchone()
    if row is None:
        raise ValueError("No person has that identifier")
    return row[0], value


def adopt_shop(conn: psycopg.Connection, shop_id: UUID, identifier: str) -> str:
    """Make a registered person an owner of a shop made before Phase 2 (ADR 003, D12)."""
    user_id, value = _person(conn, identifier)
    if conn.execute("SELECT 1 FROM public.shop_actors WHERE shop_id = %s LIMIT 1", (shop_id,)).fetchone() is None:
        raise ValueError("No shop has that ID")
    conn.execute(
        "INSERT INTO public.shop_actors (shop_id, actor_id, role) VALUES (%s, %s, 'owner') "
        "ON CONFLICT (shop_id, actor_id) DO UPDATE SET role = 'owner', removed_at = NULL",
        (shop_id, user_id),
    )
    return f"{value} is now an owner of shop {shop_id}."


def reset_hours() -> int:
    try:
        hours = int(os.getenv("QWIKLOG_RESET_HOURS", "24"))
    except ValueError:
        raise ValueError("Set QWIKLOG_RESET_HOURS to a whole number of hours") from None
    if not 1 <= hours <= 24 * 7:
        raise ValueError("Set QWIKLOG_RESET_HOURS between 1 and 168")
    return hours


def reset_password(conn: psycopg.Connection, identifier: str) -> tuple[str, int]:
    """A one-time reset code (192 bits) for the person, redeemed at POST /api/auth/reset (ADR 003, D6)."""
    _, value = _person(conn, identifier)
    code, hours = secrets.token_urlsafe(24), reset_hours()
    conn.execute(
        "SELECT public.qwiklog_issue_reset(%s, %s, statement_timestamp() + make_interval(hours => %s))",
        (value, sha256(code.encode("utf-8")).hexdigest(), hours),
    )
    return code, hours


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("provision", help="Create or configure dedicated application roles")
    commands.add_parser("migrate", help="Verify migration history and apply pending files")
    new = commands.add_parser("create-shop", help="Create an empty shop and print its owner token once")
    new.add_argument("--shop-name", required=True)
    demo = commands.add_parser("seed-demo", help="Add fictional shop records for QWIKLOG_DEMO_TOKEN")
    demo.add_argument("--shop-id", type=UUID, default=DEMO_SHOP_ID)
    demo.add_argument("--actor-id", type=UUID, default=DEMO_ACTOR_ID)
    demo.add_argument("--shop-name", default="Enterlogue Demo")
    purge = commands.add_parser("purge-audit", help="Clear raw model replies and step inputs older than the retention period")
    purge.add_argument("--days", type=int, default=180)
    adopt = commands.add_parser("adopt-shop", help="Make a registered person an owner of an existing shop")
    adopt.add_argument("--shop-id", type=UUID, required=True)
    adopt.add_argument("--identifier", required=True)
    reset = commands.add_parser("reset-password", help="Print a one-time password reset code for a person")
    reset.add_argument("--identifier", required=True)
    args = parser.parse_args()
    try:
        with psycopg.connect(required_env("QWIKLOG_MIGRATOR_DSN")) as conn:
            conn.execute("SELECT pg_advisory_xact_lock(%s)", (SETUP_LOCK,))
            if args.command == "provision":
                provision(conn)
                message = "Application roles provisioned."
            elif args.command == "migrate":
                changes = migrate(conn)
                message = "Applied " + ", ".join(changes) if changes else "Migrations up to date."
            elif args.command == "purge-audit":
                message = f"Cleared raw replies from {purge_audit(conn, args.days)} records."
            elif args.command == "adopt-shop":
                message = adopt_shop(conn, args.shop_id, args.identifier)
            elif args.command == "reset-password":
                code, hours = reset_password(conn, args.identifier)
                message = (f"Reset code for {args.identifier}, shown once, valid {hours} hours. "
                           f"Hand it over privately:\n{code}")
            elif args.command == "create-shop":
                shop_id, token = create_shop(conn, args.shop_name)
                message = f"Created shop {shop_id}. Owner token, shown once, keep it private:\n{token}"
            else:
                seed(conn, args.shop_id, args.actor_id, args.shop_name)
                message = f"Seeded demo shop {args.shop_id}."
    except (ValueError, psycopg.Error, OSError, Problem) as exc:
        print(f"Setup failed: {exc}", file=sys.stderr)
        return 1
    print(message)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
