"""The help passages' index and the `search_help` hook (Phase 4 plan, step 17; task 4.8's code side).

The passages are data: one JSON file each in `qwiklog/ask/help/` (the knowledge-base plan, section 2). This module
builds the index file from them and loads it for `search_help`:

    python -m qwiklog.ask.help_index build --passages services/api/qwiklog/ask/help --out <index> [--embedder E]

`QWIKLOG_ASK_HELP_INDEX` names the index. Unset, Ask has no `search_help` tool and a help question is refused as
unsupported. Set but unreadable, or holding a passage with a digit, every question gets a clear 503: never a
silent empty index. A passage may hold no digit, so the reply model can never copy one into an answer.

Embedders: `bge-m3` (`BAAI/bge-m3` through sentence-transformers, about 2 GB, run by hand) and `stub` (hashed
words and character trigrams, no download, for CI). The index records the embedder and the knowledge-base version,
and a question is embedded by the same one.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import unicodedata
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Protocol

from qwiklog.errors import Problem

FORMAT = 1
STUB_DIMENSIONS = 512
EMBEDDERS = ("bge-m3", "stub")
UNREADABLE = "The help index cannot be read, so Ask is off until it is rebuilt. Ask your administrator."
_WORD = re.compile(r"\w+", re.UNICODE)


@dataclass(frozen=True)
class Passage:
    id: str
    title: str
    text: str
    version: int


class HelpIndex(Protocol):
    def search(self, words: str, k: int = 3) -> list[Passage]: ...


def has_digit(text: str) -> bool:
    return any(unicodedata.category(ch)[0] == "N" for ch in text)


# --- embedders --------------------------------------------------------------------------------------------------

def _stub(texts: list[str]) -> list[list[float]]:
    """Hashed words and character trigrams: deterministic, no model, good enough to test the plumbing."""
    vectors = []
    for text in texts:
        vector = [0.0] * STUB_DIMENSIONS
        for word in _WORD.findall(text.lower()):
            padded = f" {word} "
            for feature in [word, *(padded[i:i + 3] for i in range(len(padded) - 2))]:
                digest = hashlib.blake2b(feature.encode(), digest_size=4).digest()
                vector[int.from_bytes(digest, "big") % STUB_DIMENSIONS] += 1.0
        norm = math.sqrt(sum(x * x for x in vector)) or 1.0
        vectors.append([x / norm for x in vector])
    return vectors


@cache
def _bge():
    try:
        from sentence_transformers import SentenceTransformer
    except ImportError:
        raise RuntimeError("The bge-m3 embedder needs sentence-transformers: pip install sentence-transformers")
    return SentenceTransformer("BAAI/bge-m3")


def embed(embedder: str, texts: list[str]) -> list[list[float]]:
    if embedder == "stub":
        return _stub(texts)
    if embedder == "bge-m3":
        return [list(map(float, row)) for row in _bge().encode(texts, normalize_embeddings=True)]
    raise ValueError(f"unknown embedder {embedder!r}")


def _cosine(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b))


# --- passages, build and load -----------------------------------------------------------------------------------

def read_passages(folder: Path) -> list[dict]:
    """Every passage file in the folder, checked: the fields of section 2 and no digit in the title or text."""
    passages = []
    for path in sorted(Path(folder).glob("*.json")):
        item = json.loads(path.read_text(encoding="utf-8"))
        for key, kind in (("id", str), ("title", str), ("text", str), ("version", int), ("asks", list)):
            if not isinstance(item.get(key), kind):
                raise ValueError(f"{path.name}: {key} must be a {kind.__name__}")
        if has_digit(item["title"]) or has_digit(item["text"]):
            raise ValueError(f"{path.name}: a passage may hold no digit (write numbers as words)")
        passages.append(item)
    ids = [item["id"] for item in passages]
    if len(ids) != len(set(ids)):
        raise ValueError("two passages share an id")
    return passages


def kb_version(passages: list[dict]) -> str:
    """Changes whenever any passage's id or version changes."""
    text = "\n".join(f"{item['id']}:{item['version']}" for item in sorted(passages, key=lambda item: item["id"]))
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def build(folder: Path, out: Path, embedder: str = "bge-m3") -> dict:
    passages = read_passages(folder)
    if not passages:
        raise ValueError(f"no passages in {folder}")
    entries = []
    for item in passages:
        texts = [item["title"] + ". " + item["text"], *item["asks"]]
        entries.append({"id": item["id"], "title": item["title"], "text": item["text"], "version": item["version"],
                        "vectors": embed(embedder, texts)})
    index = {"format": FORMAT, "embedder": embedder, "kb_version": kb_version(passages), "passages": entries}
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    Path(out).write_text(json.dumps(index, ensure_ascii=False), encoding="utf-8")
    return index


class FileIndex:
    """An index file in memory. The best score of a passage is its closest text or phrasing."""

    def __init__(self, data: dict):
        self.embedder = data["embedder"]
        self.kb_version = data["kb_version"]
        self.passages = [(Passage(item["id"], item["title"], item["text"], int(item["version"])), item["vectors"])
                         for item in data["passages"]]

    def search(self, words: str, k: int = 3) -> list[Passage]:
        (query,) = embed(self.embedder, [words])
        scored = sorted(((max(_cosine(query, vector) for vector in vectors), passage.id, passage)
                         for passage, vectors in self.passages), key=lambda item: (-item[0], item[1]))
        return [passage for _, _, passage in scored[:k]]


def load_index(path: str | Path) -> FileIndex:
    """The index at path. Unreadable, malformed, or holding a passage with a digit: Problem 503."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        if data.get("format") != FORMAT or data.get("embedder") not in EMBEDDERS or not data.get("passages"):
            raise ValueError("not a help index")
        index = FileIndex(data)
    except (OSError, ValueError, KeyError, TypeError):
        raise Problem(503, UNREADABLE) from None
    if any(has_digit(passage.title) or has_digit(passage.text) for passage, _ in index.passages):
        raise Problem(503, UNREADABLE)
    return index


_loaded: dict[tuple[str, float], FileIndex] = {}


def current() -> FileIndex | None:
    """The index `QWIKLOG_ASK_HELP_INDEX` names, or None when it is unset. Reloaded when the file changes."""
    path = os.getenv("QWIKLOG_ASK_HELP_INDEX", "").strip()
    if not path:
        return None
    try:
        key = (path, os.stat(path).st_mtime)
    except OSError:
        raise Problem(503, UNREADABLE) from None
    if key not in _loaded:
        _loaded.clear()
        _loaded[key] = load_index(path)
    return _loaded[key]


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description="Build the help passages' index (Phase 4 step 17).")
    commands = parser.add_subparsers(dest="command", required=True)
    make = commands.add_parser("build")
    make.add_argument("--passages", type=Path, default=Path(__file__).resolve().parent / "help")
    make.add_argument("--out", type=Path, required=True)
    make.add_argument("--embedder", choices=EMBEDDERS, default="bge-m3")
    args = parser.parse_args(argv)
    try:
        index = build(args.passages, args.out, args.embedder)
    except (ValueError, RuntimeError) as err:
        raise SystemExit(f"Not built: {err}") from None
    print(f"{len(index['passages'])} passages, knowledge base {index['kb_version']}, embedder {index['embedder']},"
          f" written to {args.out}")


if __name__ == "__main__":
    main()
