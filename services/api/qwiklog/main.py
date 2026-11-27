"""HTTP entry points for a shop's catalogue, draft review, posting and reporting."""
from datetime import datetime
from typing import Annotated, Any, Literal
from uuid import UUID
from zoneinfo import ZoneInfo

import psycopg
from fastapi import Depends, FastAPI, File, Header, HTTPException, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from . import capture, ledger, research
from .errors import Problem
from .platform import catalog as catalogue
from .platform.db import session

app = FastAPI(title="Qwiklog", version="0.1.0")
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
MAX_AUDIO = 10 * 1024 * 1024
SHOP_ZONE = ZoneInfo("Asia/Karachi")


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


    @model_validator(mode="before")
    @classmethod
    def check_text(cls, data):
        pending = [data]
        while pending:
            value = pending.pop()
            if isinstance(value, str):
                if "\x00" in value:
                    raise ValueError("Text cannot contain a null character.")
                try:
                    value.encode("utf-8")
                except UnicodeEncodeError as exc:
                    raise ValueError("Enter valid Unicode text.") from exc
            elif isinstance(value, dict):
                pending.extend(value.keys())
                pending.extend(value.values())
            elif isinstance(value, list):
                pending.extend(value)
        return data


class ProductInput(Body):
    name: ShortText
    unit: ShortText
    sale_price_paisa: int = Field(ge=0, le=2**53 - 1)
    aliases: list[ShortText] = Field(default_factory=list, max_length=32)


class PartyInput(Body):
    name: ShortText
    role: Literal["customer", "supplier"]
    aliases: list[ShortText] = Field(default_factory=list, max_length=32)


class DraftInput(Body):
    text: str = Field(min_length=1, max_length=4000)
    original_transcript: str | None = Field(default=None, min_length=1, max_length=4000)


class EditInput(Body):
    version: int = Field(ge=1)
    payload: dict[str, Any]


class ConfirmInput(Body):
    version: int = Field(ge=1)
    key: str = Field(min_length=1, max_length=128)


class QuestionInput(Body):
    question: str = Field(min_length=1, max_length=2000)
    arm: Literal["plain", "value", "graph"] = "graph"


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


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/catalog")
def catalog(token: Token):
    with session(token, readonly=True) as (conn, shop, _):
        return catalogue.catalog(conn, shop)


@app.post("/api/products", status_code=201)
def add_product(body: ProductInput, token: Token):
    with session(token) as (conn, shop, _):
        return catalogue.add_product(conn, shop, body.model_dump())


@app.post("/api/parties", status_code=201)
def add_party(body: PartyInput, token: Token):
    with session(token) as (conn, shop, _):
        return catalogue.add_party(conn, shop, body.model_dump())


@app.post("/api/transcribe")
def transcribe(token: Token, audio: Annotated[UploadFile, File()]):
    with session(token, readonly=True):
        pass
    data = audio.file.read(MAX_AUDIO + 1)
    if len(data) > MAX_AUDIO:
        raise Problem(413, "Audio must be 10 MiB or smaller.")
    return {"text": capture.transcribe(data, audio.content_type or "")}


@app.post("/api/drafts", status_code=201)
def create_draft(body: DraftInput, token: Token):
    with session(token, readonly=True) as (conn, shop, _):
        inventory = catalogue.catalog(conn, shop)
    payload = capture.extract(body.text, inventory)
    with session(token) as (conn, shop, actor):
        return ledger.create_draft(conn, shop, actor, body.text, payload, original_transcript=body.original_transcript)


@app.put("/api/drafts/{draft_id}")
def edit_draft(draft_id: UUID, body: EditInput, token: Token):
    with session(token) as (conn, shop, actor):
        return ledger.edit_draft(conn, shop, actor, str(draft_id), body.version, body.payload)


@app.post("/api/drafts/{draft_id}/confirm")
def confirm(draft_id: UUID, body: ConfirmInput, token: Token):
    with session(token) as (conn, shop, actor):
        return ledger.confirm(conn, shop, actor, str(draft_id), body.version, body.key)


@app.get("/api/events/{event_id}")
def event_detail(event_id: UUID, token: Token):
    with session(token) as (conn, shop, _):
        return ledger.receipt_detail(conn, shop, str(event_id))


@app.get("/api/summary")
def get_summary(token: Token):
    with session(token) as (conn, shop, _):
        return ledger.summary(conn, shop)


@app.post("/api/ask")
def ask(body: QuestionInput, token: Token):
    as_of = datetime.now(SHOP_ZONE).date()
    with session(token, readonly=True) as (conn, shop, _):
        return research.ask(conn, shop, body.question, catalogue.catalog(conn, shop), as_of, arm=body.arm)
