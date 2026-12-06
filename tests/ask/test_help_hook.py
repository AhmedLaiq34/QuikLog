"""The help hook: `search_help`, the index and its build command (Phase 4 plan, step 17).

CI uses the stub embedder and the four fixture passages in `help_fixture/`; the real model runs by hand."""

import json
import shutil
from datetime import date
from pathlib import Path

import pytest

from qwiklog.ask import help_index
from qwiklog.ask.labels import Session
from qwiklog.ask.reader import AskReader
from qwiklog.ask.schemas import tool_specs
from qwiklog.ask.service import answer
from qwiklog.ask.tools import Tools
from qwiklog.errors import Problem
from helpers import shop_today
from scripted import call, say, script

FIXTURE = Path(__file__).resolve().parent / "help_fixture"
TODAY = date(2026, 12, 3)


@pytest.fixture
def index_file(tmp_path, monkeypatch):
    path = tmp_path / "help-index.json"
    help_index.build(FIXTURE, path, "stub")
    monkeypatch.setenv("QWIKLOG_ASK_HELP_INDEX", str(path))
    return path


def tools(help=None):
    return Tools(AskReader("unused"), TODAY, Session(TODAY), sql=False, help=help)


def test_search_help_is_absent_without_an_index(monkeypatch):
    monkeypatch.delenv("QWIKLOG_ASK_HELP_INDEX", raising=False)
    assert "search_help" not in tools().names
    assert "search_help" not in [spec["function"]["name"] for spec in tool_specs(sql=False)]
    names = [spec["function"]["name"] for spec in tool_specs(sql=False, help=True)]
    assert names[-2:] == ["search_help", "finish"]


def test_a_stub_index_returns_three_labelled_passages(index_file):
    toolset = tools()
    assert "search_help" in toolset.names
    text = toolset.run("search_help", {"words": "how is profit calculated"})
    assert text.startswith("h1: How profit is worked out\n")
    assert [line[:3] for line in text.split("\n\n")] == ["h1:", "h2:", "h3:"]
    assert toolset.session.passages["h1"].id == "profit"
    again = toolset.run("search_help", {"words": "munafa kaise nikalta hai"})
    assert again.startswith("h1: How profit is worked out")          # the same passage keeps its label


def test_roman_urdu_finds_its_passage_through_the_asks(index_file):
    found = help_index.load_index(index_file).search("galat entry kaise theek karun", k=3)
    assert found[0].id == "undo"


def test_a_help_answer_cites_a_passage_and_needs_no_figure(monkeypatch, shop, index_file):
    requests = script(monkeypatch, [call("search_help", {"words": "fix a wrong entry"}),
                                    call("finish", {"status": "answered", "passages": ["h1"]}),
                                    say("Entry delete nahin hoti: usay ulta karein aur sahi entry dobara karein.")])
    body, result = answer(shop.token, "galat entry kaise theek karun?", today=shop_today())
    assert body["status"] == "answered" and body["figures"] == []
    assert body["passages"] == [{"id": "h1", "title": "Correcting a wrong entry"}]
    assert body["reply"].startswith("Entry delete nahin hoti") and body["reply_error"] is None
    reply_request = requests[-1]["messages"][1]["content"]
    assert "Help passage (explain from it, in the question's language): Correcting a wrong entry." in reply_request


def test_finish_checks_its_passages(index_file):
    toolset = tools()
    assert "unknown passage" in toolset.run("finish", {"status": "answered", "passages": ["h1"]})
    toolset.run("search_help", {"words": "profit"})
    assert "name it in passages" in toolset.run("finish", {"status": "answered", "figures": ["h1"]})
    assert toolset.run("finish", {"status": "answered", "passages": ["h1"]}) == "Finished."


def test_an_unreadable_index_is_a_503(tmp_path, monkeypatch):
    for content in (None, "not json", json.dumps({"format": 1, "embedder": "stub", "passages": []})):
        path = tmp_path / "broken.json"
        if content is None:
            path.unlink(missing_ok=True)
        else:
            path.write_text(content, encoding="utf-8")
        monkeypatch.setenv("QWIKLOG_ASK_HELP_INDEX", str(path))
        with pytest.raises(Problem) as err:
            tools()
        assert err.value.status == 503, content


def test_a_passage_with_a_digit_is_refused_when_loading(index_file):
    data = json.loads(index_file.read_text(encoding="utf-8"))
    data["passages"][0]["text"] += " It takes 2 minutes."
    index_file.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(Problem) as err:
        help_index.load_index(index_file)
    assert err.value.status == 503
    data["passages"][0]["text"] = data["passages"][0]["text"].replace("2", "٢")    # any number character
    index_file.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(Problem):
        help_index.load_index(index_file)


def test_the_build_command_writes_a_loadable_index(tmp_path, capsys):
    out = tmp_path / "built" / "index.json"
    help_index.main(["build", "--passages", str(FIXTURE), "--out", str(out), "--embedder", "stub"])
    assert "4 passages" in capsys.readouterr().out
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["embedder"] == "stub" and len(data["kb_version"]) == 16
    assert help_index.load_index(out).kb_version == data["kb_version"]
    bad = tmp_path / "bad"
    shutil.copytree(FIXTURE, bad)
    item = json.loads((bad / "voice.json").read_text(encoding="utf-8"))
    (bad / "voice.json").write_text(json.dumps({**item, "title": "Speaking an entry in 3 steps"}), encoding="utf-8")
    with pytest.raises(SystemExit) as err:
        help_index.main(["build", "--passages", str(bad), "--out", str(tmp_path / "no.json"), "--embedder", "stub"])
    assert "digit" in str(err.value) and not (tmp_path / "no.json").exists()


def test_the_knowledge_base_version_follows_the_passages():
    passages = help_index.read_passages(FIXTURE)
    before = help_index.kb_version(passages)
    passages[0] = {**passages[0], "version": passages[0]["version"] + 1}
    assert help_index.kb_version(passages) != before
