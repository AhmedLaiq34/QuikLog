"""Run the whole entry graph with every model call stubbed at the gateway."""
import json

from evals.run import agree, exact_search
from qwiklog import capture
from qwiklog.ai import gateway
from tests.groq_stub import role_of


def fact(value, source, written=None):
    """A number as the read step reports it. By default "words" only when the quote has no digits."""
    return {"value": value, "source": source,
            "written": written or ("digits" if any(c.isdigit() for c in source) else "words")}


def line(product, quantity=None, unit=None, price=None, terms=()):
    return {"product": product, "terms": list(terms), "quantity": quantity, "unit": unit, "unit_price_paisa": price}


def reading(lines, *, kind=("sale", "becha"), party=None, party_terms=(), paid=None, discount=None, issues=()):
    return {"kind": kind and {"value": kind[0], "source": kind[1]}, "lines": lines, "party": party,
            "party_terms": list(party_terms), "paid_paisa": paid, "discount_paisa": discount, "issues": list(issues)}


def reviewing(lines=(), **changes):
    """A review that agrees except where told: `lines` is {line number: fields}, other fields as given."""
    def rupees(fields):
        """Tests state amounts in paisa; the review replies in rupee digits."""
        out = dict(fields)
        for name in ("unit_price", "paid", "discount"):
            if name + "_paisa" in out:
                value = out.pop(name + "_paisa")
                out[name + "_rupees"] = None if value is None else f"{value / 100:g}"
        if "paisa" in out:
            out["rupees"] = f"{out.pop('paisa') / 100:g}"
        return out

    def review(sent):
        reply = agree(sent)
        for n, fields in dict(lines).items():
            reply["lines"][n - 1].update(rupees(fields))
        extra = rupees(changes)
        if "missed" in extra:
            extra["missed"] = [rupees(item) for item in extra["missed"]]
        return {**reply, **extra}

    return review


def run(monkeypatch, text, read, catalog, *, numbers=(), review=agree, search=None, steps=None, calls=None):
    """The draft for `text`. `read` is the read step's reply, `numbers` maps a phrase to the number
    reader's answer (a phrase not listed fails the test), `review` is a reply or a function of what
    the review was sent. `calls` collects (role, message) of each model call."""
    numbers = dict(numbers)

    def completion(role, instruction, sent, response_format, output_tokens, check=None):
        name = role_of({"response_format": response_format})
        if calls is not None:
            calls.append((name, sent))
        if name == "entry":
            return read, {}
        if name == "amounts":
            phrases = [entry.split(": ", 1)[1] for entry in sent.splitlines()]
            return {"amounts": [{"n": n, "rupees": numbers[phrase]} for n, phrase in enumerate(phrases, 1)]}, {}
        return (review(sent) if callable(review) else review), {}

    monkeypatch.setattr(gateway, "completion", completion)
    return capture.extract(text, catalog, search=search or exact_search(catalog), steps=steps)


def sent_to(calls, name):
    """What the one call of this name was sent."""
    found, = [sent for role, sent in calls if role == name]
    return json.loads(found) if name == "review" else found
