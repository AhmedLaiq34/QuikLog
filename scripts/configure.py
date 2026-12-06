"""Create local-only credentials shared by Compose and the setup commands.

A new .env gets every value. An existing .env is never rewritten: only the packaged stack's two password
settings are appended when they are missing, taken from the DSNs already there.
"""
import os
import secrets
from pathlib import Path
from urllib.parse import urlsplit

root = Path(__file__).resolve().parents[1]
env_file = root / ".env"
STACK_KEYS = {"QWIKLOG_WRITER_PASSWORD": "QWIKLOG_WRITER_DSN", "QWIKLOG_READER_PASSWORD": "QWIKLOG_READER_DSN"}


def new_values() -> dict:
    port = int(os.environ.get("QWIKLOG_DB_PORT", "55432"))
    if not 1 <= port <= 65535:
        raise SystemExit("QWIKLOG_DB_PORT must be a TCP port.")
    admin, writer, reader, shop = (secrets.token_hex(24) for _ in range(4))
    return {
        "POSTGRES_PASSWORD": admin,
        "QWIKLOG_DB_PORT": port,
        "QWIKLOG_MIGRATOR_DSN": f"postgresql://postgres:{admin}@127.0.0.1:{port}/qwiklog",
        "QWIKLOG_WRITER_DSN": f"postgresql://qwiklog_writer:{writer}@127.0.0.1:{port}/qwiklog",
        "QWIKLOG_READER_DSN": f"postgresql://qwiklog_reader:{reader}@127.0.0.1:{port}/qwiklog",
        # The packaged stack (compose.yaml) builds its DSNs from these, with the host db:5432.
        "QWIKLOG_WRITER_PASSWORD": writer,
        "QWIKLOG_READER_PASSWORD": reader,
        "QWIKLOG_DEMO_TOKEN": shop,
    }


def missing_stack_values(text: str) -> dict:
    """The stack's password settings that .env lacks, from its DSNs (or new ones if a DSN has none)."""
    present = {}
    for line in text.splitlines():
        key, sep, value = line.partition("=")
        if sep and not key.lstrip().startswith("#"):
            present[key.strip()] = value.strip()
    added = {}
    for key, dsn_key in STACK_KEYS.items():
        if key not in present:
            added[key] = urlsplit(present.get(dsn_key, "")).password or secrets.token_hex(24)
    return added


def main() -> None:
    try:
        handle = os.open(env_file, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        added = missing_stack_values(env_file.read_text(encoding="utf-8"))
        if added:
            with env_file.open("a", encoding="utf-8") as file:
                file.write("\n# The packaged stack (compose.yaml)\n")
                for key, value in added.items():
                    file.write(f"{key}={value}\n")
            print("Using the existing .env; added " + ", ".join(added) + " for the packaged stack.")
        else:
            print("Using the existing .env")
        return
    with os.fdopen(handle, "w") as file:
        for key, value in new_values().items():
            file.write(f"{key}={value}\n")
    print("Created .env with local PostgreSQL credentials and a shop token.")


if __name__ == "__main__":
    main()
