"""Fill a shop with structured entries, and fingerprint its reports, through the HTTP API (standard library only).

    python3 ops/fingerprint.py populate --base https://localhost:8443 --token T --events 300
    python3 ops/fingerprint.py print    --base https://localhost:8443 --token T
    python3 ops/fingerprint.py entry    --base https://localhost:8443 --token T

`populate` posts only entries that need no model (opening balances and expenses) and approves each, with a
fixed seed. `print` writes one line per report, "<sha256>  <path>", from the canonical JSON (sorted keys) of
each answer with generated timestamps removed. Two stacks holding the same books print the same lines, which is
how the restore rehearsal (ops/rehearse_restore.sh) checks a restore. The token is read from --token or
QWIKLOG_TOKEN and never printed. --insecure accepts the proxy's local certificate authority (tls internal).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import ssl
import sys
import urllib.error
import urllib.request
import uuid

# Keys whose values name the moment of the request, not the books.
VOLATILE = frozenset({"generated_at", "now", "requested_at", "served_at"})
TENDERS = ("cash", "bank", "wallet")
CATEGORIES = ("rent", "utilities", "wages", "transport", "cleaning", "packaging", "repairs", "fees", "other")


def canonical(value) -> str:
    """Sorted keys, no whitespace, volatile keys dropped at every depth."""
    def strip(item):
        if isinstance(item, dict):
            return {key: strip(val) for key, val in item.items() if key not in VOLATILE}
        if isinstance(item, list):
            return [strip(val) for val in item]
        return item
    return json.dumps(strip(value), sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def digest(value) -> str:
    return hashlib.sha256(canonical(value).encode("utf-8")).hexdigest()


class Client:
    def __init__(self, base: str, token: str, insecure: bool = False):
        self.base = base.rstrip("/")
        self.token = token
        self.context = ssl._create_unverified_context() if insecure else None

    def call(self, method: str, path: str, body: dict | None = None):
        data = None if body is None else json.dumps(body).encode("utf-8")
        request = urllib.request.Request(self.base + path, data=data, method=method, headers={
            "Authorization": "Bearer " + self.token, "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=60, context=self.context) as response:
                return json.loads(response.read() or b"null")
        except urllib.error.HTTPError as err:
            detail = err.read().decode("utf-8", "replace")[:500]
            raise SystemExit(f"{method} {path} answered {err.code}: {detail}") from None


def post_entry(client: Client, entry: dict) -> str:
    preview = client.call("POST", "/api/entries", entry)
    if preview.get("issues"):
        raise SystemExit(f"The {entry['kind']} entry has issues: {preview['issues']}")
    receipt = client.call("POST", f"/api/drafts/{preview['id']}/confirm",
                          {"version": preview["version"], "key": uuid.uuid4().hex})
    return receipt["event_id"]


def populate(client: Client, events: int, seed: int) -> int:
    """Opening stock, bank and wallet balances (cash is opened by seed-demo), then expenses. Returns the count."""
    rng = random.Random(seed)
    catalog = client.call("GET", "/api/catalog")
    posted = 0
    stock = [{"product_id": p["id"], "quantity": "500", "cost_paisa": 5_000_000} for p in catalog["products"]]
    post_entry(client, {"kind": "opening", "stock": stock,
                        "tenders": [{"tender": "bank", "amount_paisa": 50_000_000},
                                    {"tender": "wallet", "amount_paisa": 5_000_000}]})
    posted += 1
    for party in catalog["parties"]:
        post_entry(client, {"kind": "opening", "party_id": party["id"], "amount_paisa": rng.randrange(10_000, 90_000)})
        posted += 1
    while posted < events:
        amount = rng.randrange(100, 2_000)
        tender = TENDERS[rng.randrange(1, 3)]  # bank and wallet: they were opened above with room to spare
        post_entry(client, {"kind": "expense", "category": rng.choice(CATEGORIES), "amount_paisa": amount,
                            "note": "Rehearsal expense", "payments": [{"tender": tender, "amount_paisa": amount}]})
        posted += 1
    return posted


def one_entry(client: Client) -> str:
    """A one-rupee cash expense, approved and read back (the smoke test's write path)."""
    event_id = post_entry(client, {"kind": "expense", "category": "other", "amount_paisa": 100,
                                   "note": "Smoke test", "payments": [{"tender": "cash", "amount_paisa": 100}]})
    detail = client.call("GET", f"/api/events/{event_id}")
    if detail.get("kind") != "expense":
        raise SystemExit(f"The posted entry {event_id} did not read back as an expense.")
    return event_id


def report_paths(client: Client) -> list[str]:
    paths = ["/api/summary", "/api/reports/profit", "/api/reports/stock", "/api/reports/trial-balance",
             *(f"/api/reports/tenders/{tender}?limit=100" for tender in TENDERS), "/api/events?limit=100"]
    catalog = client.call("GET", "/api/catalog")
    paths += [f"/api/parties/{party['id']}/statement" for party in sorted(catalog["parties"], key=lambda p: p["id"])]
    return paths


def fingerprint(client: Client) -> list[str]:
    return [f"{digest(client.call('GET', path))}  {path}" for path in report_paths(client)]


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("populate", "print", "entry"))
    parser.add_argument("--base", default="https://localhost:8443")
    parser.add_argument("--token", default=os.environ.get("QWIKLOG_TOKEN", ""))
    parser.add_argument("--insecure", action="store_true", help="accept the proxy's local certificate authority")
    parser.add_argument("--events", type=int, default=300)
    parser.add_argument("--seed", type=int, default=6)
    args = parser.parse_args(argv)
    if not args.token:
        parser.error("give --token or set QWIKLOG_TOKEN")
    client = Client(args.base, args.token, args.insecure)
    if args.command == "populate":
        print(f"Posted {populate(client, args.events, args.seed)} entries.")
    elif args.command == "entry":
        print(f"Posted and read back entry {one_entry(client)}.")
    else:
        print("\n".join(fingerprint(client)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
