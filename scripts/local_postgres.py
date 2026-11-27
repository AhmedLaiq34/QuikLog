"""Start or stop the checkout's private PostgreSQL 16 instance on Linux x86-64."""
import argparse
import fcntl
import os
import platform
import shlex
import subprocess
import tempfile
from pathlib import Path

import psycopg


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["start", "stop"])
    args = parser.parse_args()
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        raise SystemExit("Use the Docker Compose database on this platform.")
    root = Path(__file__).resolve().parents[1]
    storage = root / ".local"
    data = storage / "pgdata"
    package = root / "scripts" / "postgres-linux"
    binaries = package / "node_modules/@embedded-postgres/linux-x64/native/bin"
    storage.mkdir(exist_ok=True, mode=0o700)
    with (storage / "postgres.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if args.action == "stop" and not (data / "postmaster.pid").exists():
            print("Local database is stopped.")
            return
        if not (binaries / "pg_ctl").is_file():
            subprocess.run(["npm", "ci", "--no-audit", "--no-fund"], cwd=package, check=True)
        control = [binaries / "pg_ctl", "-D", data]
        if args.action == "stop":
            subprocess.run(control + ["stop", "-m", "fast"], check=True)
            return
        password = os.environ["POSTGRES_PASSWORD"]
        port = int(os.environ.get("QWIKLOG_DB_PORT", "55432"))
        if not 1 <= port <= 65535:
            raise SystemExit("QWIKLOG_DB_PORT must be a TCP port.")
        if not (data / "PG_VERSION").exists():
            with tempfile.NamedTemporaryFile(mode="w", dir=storage) as secret:
                secret.write(password + "\n")
                secret.flush()
                subprocess.run([binaries / "initdb", "-D", data, "-U", "postgres",
                                "--pwfile", secret.name, "--auth=scram-sha-256",
                                "--no-locale", "-E", "UTF8"], check=True)
        if subprocess.run(control + ["status"], capture_output=True).returncode != 0:
            options = shlex.join(["-h", "127.0.0.1", "-p", str(port), "-c", "unix_socket_directories="])
            subprocess.run(control + ["-l", storage / "postgres.log", "-o", options, "start"], check=True)
        with psycopg.connect(host="127.0.0.1", port=port, user="postgres", password=password,
                             dbname="postgres", autocommit=True) as conn:
            if Path(conn.execute("SHOW data_directory").fetchone()[0]).resolve() != data.resolve():
                raise SystemExit("Configured port is serving a different database cluster.")
            if not conn.execute("SELECT 1 FROM pg_database WHERE datname='qwiklog'").fetchone():
                conn.execute("CREATE DATABASE qwiklog")
        print(f"PostgreSQL is ready on 127.0.0.1:{port}. Data lives in {data}.")


if __name__ == "__main__":
    main()
