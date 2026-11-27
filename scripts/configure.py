"""Create local-only credentials shared by Compose and the setup commands."""
import os
import secrets
from pathlib import Path

root = Path(__file__).resolve().parents[1]
port = int(os.environ.get("QWIKLOG_DB_PORT", "55432"))
if not 1 <= port <= 65535:
    raise SystemExit("QWIKLOG_DB_PORT must be a TCP port.")
admin, writer, reader, shop = (secrets.token_hex(24) for _ in range(4))
values = {
    "POSTGRES_PASSWORD": admin,
    "QWIKLOG_DB_PORT": port,
    "QWIKLOG_MIGRATOR_DSN": f"postgresql://postgres:{admin}@127.0.0.1:{port}/qwiklog",
    "QWIKLOG_WRITER_DSN": f"postgresql://qwiklog_writer:{writer}@127.0.0.1:{port}/qwiklog",
    "QWIKLOG_READER_DSN": f"postgresql://qwiklog_reader:{reader}@127.0.0.1:{port}/qwiklog",
    "QWIKLOG_DEMO_TOKEN": shop,
}
try:
    handle = os.open(root / ".env", os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
except FileExistsError:
    print("Using the existing .env")
else:
    with os.fdopen(handle, "w") as file:
        for key, value in values.items():
            file.write(f"{key}={value}\n")
    print("Created .env with local PostgreSQL credentials and a shop token.")
