"""Read the ask views the way the product's Ask reader does (Phase 4 plan, step 6).

`as_ask_reader` is `qwiklog.ask.reader.ask_session`: the reader session of a shop's credential, inside a read-only
transaction, then SET LOCAL ROLE to qwiklog_ask_reader with a 3-second statement timeout."""

from datetime import datetime
from zoneinfo import ZoneInfo

from qwiklog.ask.reader import ASK_READER, ask_session

VIEWS = ("products", "parties", "entries", "entry_lines", "journal", "sale_lines")

__all__ = ["ASK_READER", "VIEWS", "as_ask_reader", "ask_rows", "shop_today"]


def as_ask_reader(cred, *, capability="shop.read"):
    return ask_session(cred, capability=capability)


def ask_rows(cred, query: str, params=()):
    with as_ask_reader(cred) as conn:
        return conn.execute(query, params).fetchall()


def shop_today():
    """Today as the shop sees it: Asia/Karachi, the zone of every business date (not the machine's zone)."""
    return datetime.now(ZoneInfo("Asia/Karachi")).date()
