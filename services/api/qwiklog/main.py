"""HTTP entry points for a shop's catalogue, draft review, posting and reporting."""
from contextlib import contextmanager
from datetime import date, datetime
from typing import Annotated
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

import psycopg
from fastapi import Depends, FastAPI, File, Header, HTTPException, Query, Request, Response, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from . import capture, continuation, ledger, readiness
from .ai import audit, gateway
from .ask import measures, questions
from .ask import service as ask_service
from .api_models import (
    ConfirmInput, CorrectionInput, CorrectionPreview, DraftInput, EditInput, EntryEdit, EntryInput, EntryPreview, PartyInput, PartyStatement,
    AskInput, ProductInput, QuestionInput, SettlementEdit, SettlementInput, SettlementPreview, Tender,
    AcceptInput, ChooseShopInput, LabelInput, LoginInput, LogoutInput, PasswordInput, RegisterInput, ResetInput,
    ShopInput,
)
from .errors import Problem
from .ledger import reports
from .platform import accounts, auth, csrf, members, ratelimit, tokens
from .platform import catalog as catalogue
from .platform.db import Credential, session
from .reporting import run_prepared
from .vocabulary import lookup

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


def credential(request: Request, authorization: Annotated[str | None, Header()] = None) -> Credential:
    """The request's credential: an Authorization: Bearer header wins (API clients); otherwise the session
    cookie, whose requests other than GET, HEAD and OPTIONS must pass the CSRF checks (ADR 003, D7)."""
    if authorization is not None:
        scheme, _, token = authorization.partition(" ")
        if scheme.lower() != "bearer" or not token or len(token) > 1024 or token.strip() != token:
            raise Problem(401, "Enter a valid shop token.")
        return Credential("bearer", token)
    secret = request.cookies.get(auth.COOKIE)
    if not secret or len(secret) > 256:
        raise Problem(401, "Sign in to continue.")
    if request.method not in csrf.SAFE:
        live = accounts.session_for(secret)
        if live is None:
            raise Problem(401, "Sign in again.")
        csrf.check(request, live["csrf_token"])
    return Credential("session", secret)


Cred = Annotated[Credential, Depends(credential)]


@contextmanager
def operation(role, shop, actor):
    with gateway.trace(shop, actor):
        gateway.audit("workflow.start", role=role)
        try:
            yield
        except Problem as exc:
            gateway.audit("workflow.failed", role=role, http_status=exc.status)
            raise


@app.post("/api/auth/register", status_code=202)
def register(body: RegisterInput, request: Request):
    csrf.check_origin(request)
    auth.register(body.identifier, body.password, body.display_name, ip=ratelimit.client_ip(request))
    return {"detail": auth.REGISTERED}


@app.post("/api/auth/login")
def login(body: LoginInput, request: Request, response: Response):
    csrf.check_origin(request)
    made = auth.login(body.identifier, body.password, ip=ratelimit.client_ip(request))
    auth.set_cookie(response, made)
    return auth.body(Credential("session", made.secret))


@app.post("/api/auth/reset", status_code=204)
def reset_password(body: ResetInput, request: Request):
    csrf.check_origin(request)
    auth.reset(body.code, body.new_password, ip=ratelimit.client_ip(request))
    return Response(status_code=204)


@app.post("/api/auth/logout", status_code=204)
def logout(body: LogoutInput, cred: Cred):
    if cred.kind != "session":
        raise Problem(400, "An API token is signed out by revoking it.")
    if body.all:
        accounts.revoke_all(cred.secret)
    else:
        accounts.logout(cred.secret)
    response = Response(status_code=204)
    auth.clear_cookie(response)
    return response


@app.get("/api/session")
def get_session(cred: Cred):
    return auth.body(cred)


@app.post("/api/account/password", status_code=204)
def change_password(body: PasswordInput, cred: Cred):
    if cred.kind != "session":
        raise Problem(403, "Sign in on the Qwiklog page to change your password.")
    accounts.change_password(cred.secret, body.current, body.new)
    return Response(status_code=204)


@app.post("/api/shops", status_code=201)
def create_shop(body: ShopInput, cred: Cred):
    if not body.name.strip():
        raise Problem(422, "Give the shop a name.")
    members.create_shop(cred, body.name)
    return auth.body(cred)


@app.post("/api/session/shop")
def choose_shop(body: ChooseShopInput, cred: Cred):
    members.choose_shop(cred, body.shop_id)
    return auth.body(cred)


@app.get("/api/members")
def list_members(cred: Cred):
    return members.members(cred)


@app.delete("/api/members/{actor_id}", status_code=204)
def remove_member(actor_id: UUID, cred: Cred):
    members.remove_member(cred, actor_id)
    return Response(status_code=204)


@app.post("/api/invitations", status_code=201)
def create_invitation(body: LabelInput, cred: Cred):
    return members.create_invitation(cred, body.label)


@app.get("/api/invitations")
def list_invitations(cred: Cred):
    return members.invitations(cred)


@app.delete("/api/invitations/{invitation_id}", status_code=204)
def revoke_invitation(invitation_id: UUID, cred: Cred):
    members.revoke_invitation(cred, invitation_id)
    return Response(status_code=204)


@app.post("/api/invitations/accept")
def accept_invitation(body: AcceptInput, cred: Cred, request: Request):
    members.accept_invitation(cred, body.code, ip=ratelimit.client_ip(request))
    return auth.body(cred)


@app.post("/api/tokens", status_code=201)
def create_token(body: LabelInput, cred: Cred):
    return tokens.issue(cred, body.label)


@app.get("/api/tokens")
def list_tokens(cred: Cred):
    return tokens.listed(cred)


@app.post("/api/tokens/{token_id}/rotate", status_code=201)
def rotate_token(token_id: UUID, cred: Cred):
    return tokens.rotate(cred, token_id)


@app.delete("/api/tokens/{token_id}", status_code=204)
def revoke_token(token_id: UUID, cred: Cred):
    tokens.revoke(cred, token_id)
    return Response(status_code=204)


@app.get("/api/health")
def health():
    """The process is up. See /api/ready for whether it can serve."""
    return {"status": "ok"}


@app.get("/api/ready")
def ready():
    failed = readiness.failures()
    if failed:
        raise Problem(503, "Not ready: " + ", ".join(failed) + ".")
    return {"status": "ready"}


@app.get("/api/catalog")
def catalog(cred: Cred):
    with session(cred, readonly=True) as (conn, shop, _):
        return catalogue.catalog(conn, shop)


@app.post("/api/products", status_code=201)
def add_product(body: ProductInput, cred: Cred):
    with session(cred, capability="catalogue.write") as (conn, shop, _):
        return catalogue.add_product(conn, shop, body.model_dump())


@app.post("/api/parties", status_code=201)
def add_party(body: PartyInput, cred: Cred):
    with session(cred, capability="catalogue.write") as (conn, shop, _):
        return catalogue.add_party(conn, shop, body.model_dump())


@app.get("/api/parties/{party_id}/statement", response_model=PartyStatement)
def party_statement(party_id: UUID, cred: Cred, through: date | None = None, before: int | None = Query(None, ge=0),
                    limit: int = Query(50, ge=1, le=100)):
    with session(cred, capability="shop.read") as (conn, shop, _):
        return ledger.party_statement(conn, shop, str(party_id), through=through, before=before, limit=limit)


@app.post("/api/settlements", status_code=201, response_model=SettlementPreview)
def create_settlement(body: SettlementInput, cred: Cred):
    with session(cred, capability="entry.draft") as (conn, shop, actor):
        return ledger.create_settlement(conn, shop, actor, body.model_dump(mode="json"))


@app.put("/api/settlements/{draft_id}", response_model=SettlementPreview)
def edit_settlement(draft_id: UUID, body: SettlementEdit, cred: Cred):
    with session(cred, capability="entry.draft") as (conn, shop, actor):
        return ledger.edit_settlement(
            conn, shop, actor, str(draft_id), body.version, body.model_dump(mode="json", exclude={"version"})
        )


@app.post("/api/entries", status_code=201, response_model=EntryPreview)
def create_entry(body: EntryInput, cred: Cred):
    with session(cred, capability="entry.draft") as (conn, shop, actor):
        return ledger.create_entry(conn, shop, actor, body.model_dump(mode="json", exclude_none=True))


@app.put("/api/entries/{draft_id}", response_model=EntryPreview)
def edit_entry(draft_id: UUID, body: EntryEdit, cred: Cred):
    with session(cred, capability="entry.draft") as (conn, shop, actor):
        return ledger.edit_entry(conn, shop, actor, str(draft_id), body.version,
                                 body.entry.model_dump(mode="json", exclude_none=True))


@app.post("/api/transcribe")
def transcribe(cred: Cred, audio: Annotated[UploadFile, File()]):
    with session(cred, readonly=True, capability="entry.draft") as (_, shop, actor):
        pass
    data = audio.file.read(MAX_AUDIO + 1)
    if len(data) > MAX_AUDIO:
        raise Problem(413, "Audio must be 10 MiB or smaller.")
    with operation("transcription", shop, actor):
        return {"text": capture.transcribe(data, audio.content_type or "")}


@app.post("/api/drafts", status_code=201)
def create_draft(body: DraftInput, cred: Cred):
    with session(cred, readonly=True, capability="entry.draft") as (conn, shop, actor):
        inventory = catalogue.catalog(conn, shop)
    with operation("entry", shop, actor):
        with audit.interpretation(cred, "entry", body.text) as outcome:
            def search(requests):
                # A short read-only transaction of its own: none is open while a model is called.
                with session(cred, readonly=True, capability="entry.draft") as (conn, shop, _):
                    return lookup.find(conn, shop, requests)

            steps = outcome["steps"] = []  # before reading, so a failed entry keeps its steps
            payload = capture.extract(body.text, inventory, search=search, steps=steps)
            outcome["parsed"] = payload
            with session(cred, capability="entry.draft") as (conn, shop, actor):
                draft = ledger.create_draft(conn, shop, actor, body.text, payload,
                                            original_transcript=body.original_transcript)
                gateway.audit("entry.review", draft_id=draft["id"], revision=draft["version"], count=len(draft["issues"]))
            outcome.update(draft_id=draft["id"], issues=draft["issues"])
        return draft


@app.put("/api/drafts/{draft_id}")
def edit_draft(draft_id: UUID, body: EditInput, cred: Cred):
    with session(cred, capability="entry.draft") as (conn, shop, actor):
        with operation("entry_edit", shop, actor):
            revised = ledger.edit_draft(conn, shop, actor, str(draft_id), body.version, body.payload)
            gateway.audit("entry.revision", draft_id=str(draft_id), revision=revised["version"], count=len(revised["issues"]))
            return revised


@app.post("/api/drafts/{draft_id}/confirm")
def confirm(draft_id: UUID, body: ConfirmInput, cred: Cred):
    with session(cred, capability="ledger.post") as (conn, shop, actor):
        with operation("approval", shop, actor):
            replacement = body.replacement and {"draft_id": str(body.replacement.draft_id),
                                                "version": body.replacement.version}
            receipt = ledger.confirm(conn, shop, actor, str(draft_id), body.version, body.key, replacement)
            gateway.audit("approval.validated", event_id=receipt["event_id"], draft_id=str(draft_id), revision=body.version)
            return receipt


@app.post("/api/events/{event_id}/correction", status_code=201, response_model=CorrectionPreview)
def correct_event(event_id: UUID, body: CorrectionInput, cred: Cred):
    with session(cred, capability="entry.draft") as (conn, shop, actor):
        return ledger.create_correction(conn, shop, actor, str(event_id), body.reason, body.replace)


@app.get("/api/events/{event_id}")
def event_detail(event_id: UUID, cred: Cred):
    with session(cred, capability="shop.read") as (conn, shop, _):
        return ledger.receipt_detail(conn, shop, str(event_id))


@app.get("/api/events")
def list_events(cred: Cred, kind: str | None = None, account: str | None = None, category: str | None = None,
                product_id: UUID | None = None, party_id: UUID | None = None, start: date | None = None,
                end: date | None = None, limit: int = Query(50, ge=1, le=100), before: int | None = Query(None, ge=0)):
    with session(cred, capability="shop.read") as (conn, shop, _):
        return reports.events(conn, shop, kind=kind, account=account, category=category,
                              product_id=product_id and str(product_id), party_id=party_id and str(party_id),
                              start=start, end=end, limit=limit, before=before)


@app.get("/api/reports/profit")
def profit_report(cred: Cred, start: date | None = None, end: date | None = None):
    with session(cred, capability="shop.read") as (conn, shop, _):
        return reports.profit(conn, shop, start, end)


@app.get("/api/reports/tenders/{tender}")
def tender_report(tender: Tender, cred: Cred, start: date | None = None, end: date | None = None,
                  limit: int = Query(50, ge=1, le=100), before: int | None = Query(None, ge=0)):
    with session(cred, capability="shop.read") as (conn, shop, _):
        return reports.tender_book(conn, shop, tender, start=start, end=end, limit=limit, before=before)


@app.get("/api/reports/stock")
def stock_report(cred: Cred):
    with session(cred, capability="shop.read") as (conn, shop, _):
        return reports.stock(conn, shop)


@app.get("/api/reports/measure")
def measure_report(cred: Cred, name: str, start: date | None = None, end: date | None = None,
                   as_of: date | None = None, product_id: UUID | None = None, party_id: UUID | None = None,
                   category: str | None = Query(None, max_length=40), measure: str = "amount",
                   tender: str | None = None):
    """One dashboard measure from the same function as Ask's tool (Phase 4 step 18), as Ask's figure cards."""
    return measures.measure(cred, name, today=datetime.now(SHOP_ZONE).date(), start=start, end=end, as_of=as_of,
                            product_id=str(product_id) if product_id else None,
                            party_id=str(party_id) if party_id else None, category=category, measure=measure,
                            tender=tender)


@app.get("/api/reports/trial-balance")
def trial_balance_report(cred: Cred, through: date | None = None):
    with session(cred, capability="shop.read") as (conn, shop, _):
        return reports.trial_balance(conn, shop, through)


@app.get("/api/summary")
def get_summary(cred: Cred):
    with session(cred, capability="shop.read") as (conn, shop, _):
        return ledger.summary(conn, shop)


def ask_agent(body: AskInput, cred: Credential) -> dict:
    """The new Ask (Phase 4 steps 13 and 14): the body of section 2.4. Not routed until step 21."""
    today = datetime.now(SHOP_ZONE).date()
    answer, _ = ask_service.answer(cred, body.question, today=today, selection=body.selection,
                                   continuation_token=body.continuation)
    return answer


@app.post("/api/ask")
def ask(body: QuestionInput, cred: Cred):
    as_of = datetime.now(SHOP_ZONE).date()
    with session(cred, readonly=True, capability="model.use") as (conn, shop, actor):
        inventory = catalogue.catalog(conn, shop)

    selected = str(body.selection) if body.selection else None
    record_id = uuid4()
    with operation("question", shop, actor):
        with audit.question(cred, record_id, text=body.question, as_of=as_of,
                            reply=body.reply, selection=selected) as turn:
            state = None
            if body.continuation:
                state = continuation.read(body.continuation, shop, actor, body.question, as_of, selected)
                turn["previous_id"] = state.get("record")
            if state and not body.reply:  # a chosen record: no model call
                prepared = questions.resume_product(body.question, inventory, as_of, state, selected)
            else:
                with audit.interpretation(cred, "reply" if body.reply else "question", body.reply or body.question,
                                          question_id=record_id) as outcome:
                    if body.reply:
                        prepared = questions.reply_product(body.question, inventory, as_of, state, body.reply)
                    else:
                        prepared = questions.prepare_product(body.question, inventory, as_of, selection=selected)
                    outcome["parsed"] = prepared["plan"]
            with session(cred, readonly=True, capability="model.use") as (conn, shop, actor):
                answer = run_prepared(conn, shop, prepared)
            answer.pop("trace", None)
            choices = prepared.get("choices", [])
            if choices or prepared.get("followup_prompt"):
                answer["choices"] = choices
                if prepared.get("followup_prompt"):
                    answer["followup_prompt"] = prepared["followup_prompt"]
                prepared["continuation_state"]["record"] = str(record_id)
                answer["continuation"] = continuation.issue(shop, actor, body.question, as_of, prepared)
            spec = prepared["spec"]
            entity = spec.get("entity")
            turn.update(
                disposition=answer["status"], answer=answer["answer"], evidence=answer["evidence"],
                sql=prepared["sql"], params=prepared["params"],
                plan={"model": prepared["plan"], "metric": spec.get("metric"),
                      "entity_id": str(entity["id"]) if entity else None,
                      "start": spec.get("start"), "end": spec.get("end")})
            gateway.audit("question.result", status=answer["status"], mode=audit.MODE, metric=spec.get("metric"),
                          entity_id=answer.get("entity_id"), evidence_ids=answer["evidence"],
                          candidate_count=len(choices))
        return answer
