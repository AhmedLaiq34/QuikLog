"""HTTP entry points for a shop's catalogue, draft review, posting and reporting."""
from contextlib import contextmanager
from datetime import datetime
import os
from typing import Annotated
from uuid import UUID
from zoneinfo import ZoneInfo

import psycopg
from fastapi import Depends, FastAPI, File, Header, HTTPException, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from . import capture, continuation, gateway, ledger, research
from .research import product
from .api_models import (
    ConfirmInput, DraftInput, EditInput, PartyInput, PartyStatement, ProductInput,
    QuestionInput, SettlementEdit, SettlementInput, SettlementPreview,
)
from .errors import Problem
from .platform import catalog as catalogue
from .platform.db import session

app = FastAPI(title="Qwiklog", version="0.1.0")
MAX_AUDIO = 10 * 1024 * 1024
SHOP_ZONE = ZoneInfo("Asia/Karachi")


class RequestBounds:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        limit = MAX_AUDIO + 65536 if scope["path"] == "/api/transcribe" else 128 * 1024
        size = 0

        async def read():
            nonlocal size
            message = await receive()
            size += len(message.get("body", b""))
            if size > limit:
                raise HTTPException(413, "Request exceeds the size limit.")
            return message

        async def respond(message):
            if message["type"] == "http.response.start":
                message.setdefault("headers", []).append((b"cache-control", b"no-store"))
            await send(message)

        await self.app(scope, read, respond)


app.add_middleware(RequestBounds)


@app.exception_handler(RequestValidationError)
async def invalid_request(_, exc: RequestValidationError):
    # Validation errors can contain a copy of private shop input.
    return JSONResponse({"detail": [
        {"loc": error["loc"], "msg": error["msg"]} for error in exc.errors()
    ]}, status_code=422)


@app.exception_handler(Problem)
async def domain_failure(_, exc: Problem):
    headers = {"WWW-Authenticate": "Bearer"} if exc.status == 401 else None
    if getattr(exc, "retry_after", None):
        headers = {"Retry-After": str(exc.retry_after)}
    return JSONResponse({"detail": exc.message}, status_code=exc.status, headers=headers)


@app.exception_handler(psycopg.OperationalError)
async def unavailable(_, exc: psycopg.OperationalError):
    return JSONResponse({"detail": "The shop database is unavailable. Try again."}, status_code=503)


def bearer(authorization: Annotated[str | None, Header()] = None) -> str:
    scheme, _, token = (authorization or "").partition(" ")
    if scheme.lower() != "bearer" or not token or len(token) > 1024 or token.strip() != token:
        raise Problem(401, "Enter a valid shop token.")
    return token


Token = Annotated[str, Depends(bearer)]


@contextmanager
def operation(role, shop, actor):
    with gateway.trace(shop, actor):
        gateway.audit("workflow.start", role=role)
        try:
            yield
        except Problem as exc:
            gateway.audit("workflow.failed", role=role, http_status=exc.status)
            raise


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/catalog")
def catalog(token: Token):
    with session(token, readonly=True) as (conn, shop, _):
        return catalogue.catalog(conn, shop)


@app.post("/api/products", status_code=201)
def add_product(body: ProductInput, token: Token):
    with session(token, capability="catalogue.write") as (conn, shop, _):
        return catalogue.add_product(conn, shop, body.model_dump())


@app.post("/api/parties", status_code=201)
def add_party(body: PartyInput, token: Token):
    with session(token, capability="catalogue.write") as (conn, shop, _):
        return catalogue.add_party(conn, shop, body.model_dump())


@app.get("/api/parties/{party_id}/statement", response_model=PartyStatement)
def party_statement(party_id: UUID, token: Token):
    with session(token, capability="shop.read") as (conn, shop, _):
        return ledger.party_statement(conn, shop, str(party_id))


@app.post("/api/settlements", status_code=201, response_model=SettlementPreview)
def create_settlement(body: SettlementInput, token: Token):
    with session(token, capability="entry.draft") as (conn, shop, actor):
        return ledger.create_settlement(conn, shop, actor, body.model_dump(mode="json"))


@app.put("/api/settlements/{draft_id}", response_model=SettlementPreview)
def edit_settlement(draft_id: UUID, body: SettlementEdit, token: Token):
    with session(token, capability="entry.draft") as (conn, shop, actor):
        return ledger.edit_settlement(
            conn, shop, actor, str(draft_id), body.version, body.model_dump(mode="json", exclude={"version"})
        )


@app.post("/api/transcribe")
def transcribe(token: Token, audio: Annotated[UploadFile, File()]):
    with session(token, readonly=True, capability="entry.draft") as (_, shop, actor):
        pass
    data = audio.file.read(MAX_AUDIO + 1)
    if len(data) > MAX_AUDIO:
        raise Problem(413, "Audio must be 10 MiB or smaller.")
    with operation("transcription", shop, actor):
        return {"text": capture.transcribe(data, audio.content_type or "")}


@app.post("/api/drafts", status_code=201)
def create_draft(body: DraftInput, token: Token):
    with session(token, readonly=True, capability="entry.draft") as (conn, shop, actor):
        inventory = catalogue.catalog(conn, shop)
    with operation("entry", shop, actor):
        payload = capture.extract(body.text, inventory)
        with session(token, capability="entry.draft") as (conn, shop, actor):
            draft = ledger.create_draft(conn, shop, actor, body.text, payload, original_transcript=body.original_transcript)
            gateway.audit("entry.review", draft_id=draft["id"], revision=draft["version"], count=len(draft["issues"]))
        return draft


@app.put("/api/drafts/{draft_id}")
def edit_draft(draft_id: UUID, body: EditInput, token: Token):
    with session(token, capability="entry.draft") as (conn, shop, actor):
        with operation("entry_edit", shop, actor):
            revised = ledger.edit_draft(conn, shop, actor, str(draft_id), body.version, body.payload)
            gateway.audit("entry.revision", draft_id=str(draft_id), revision=revised["version"], count=len(revised["issues"]))
            return revised


@app.post("/api/drafts/{draft_id}/confirm")
def confirm(draft_id: UUID, body: ConfirmInput, token: Token):
    with session(token, capability="ledger.post") as (conn, shop, actor):
        with operation("approval", shop, actor):
            receipt = ledger.confirm(conn, shop, actor, str(draft_id), body.version, body.key)
            gateway.audit("approval.validated", event_id=receipt["event_id"], draft_id=str(draft_id), revision=body.version)
            return receipt


@app.get("/api/events/{event_id}")
def event_detail(event_id: UUID, token: Token):
    with session(token, capability="shop.read") as (conn, shop, _):
        return ledger.receipt_detail(conn, shop, str(event_id))


@app.get("/api/summary")
def get_summary(token: Token):
    with session(token, capability="shop.read") as (conn, shop, _):
        return ledger.summary(conn, shop)


@app.post("/api/ask")
def ask(body: QuestionInput, token: Token):
    as_of = datetime.now(SHOP_ZONE).date()
    with session(token, readonly=True) as (conn, shop, actor):
        inventory = catalogue.catalog(conn, shop)
        if body.arm:
            with operation("research", shop, actor):
                return research.ask(conn, shop, body.question, inventory, as_of, arm=body.arm)

    mode = os.getenv("QWIKLOG_QUERY_MODE", "offline")
    if mode == "model":
        mode = "groq"
    selected = str(body.selection) if body.selection else None
    with operation("question", shop, actor):
        if body.continuation:
            state = continuation.read(body.continuation, shop, actor, body.question, as_of, mode, selected)
            if body.reply:
                prepared = product.reply_product(body.question, inventory, as_of, state, body.reply, mode=mode)
            else:
                prepared = product.resume_product(body.question, inventory, as_of, state, selected, mode=mode)
        else:
            prepared = product.prepare_product(body.question, inventory, as_of, mode=mode, selection=selected)
        with session(token, readonly=True) as (conn, shop, actor):
            answer = research.run_prepared(conn, shop, prepared)
        answer.pop("trace", None)
        choices = prepared.get("choices", [])
        if choices or prepared.get("followup_prompt"):
            answer["choices"] = choices
            if prepared.get("followup_prompt"):
                answer["followup_prompt"] = prepared["followup_prompt"]
            answer["continuation"] = continuation.issue(shop, actor, body.question, as_of, mode, prepared)
        gateway.audit("question.result", status=answer["status"], mode=mode, metric=prepared["spec"].get("metric"),
                      entity_id=answer.get("entity_id"), evidence_ids=answer["evidence"], candidate_count=len(choices))
        return answer
