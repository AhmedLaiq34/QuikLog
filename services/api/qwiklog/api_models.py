"""Request bodies and payment response contracts exposed in the OpenAPI schema."""
from datetime import date
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]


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


class ReplacementRef(Body):
    draft_id: Annotated[UUID, Field(strict=False)]
    version: int = Field(ge=1)


class ConfirmInput(Body):
    version: int = Field(ge=1)
    key: str = Field(min_length=1, max_length=128)
    replacement: ReplacementRef | None = None  # a reversal is confirmed with the draft that replaces its entry


RecordID = Annotated[UUID, Field(strict=False)]
Day = Annotated[date, Field(strict=False)]
Tender = Literal["cash", "bank", "wallet"]
Paisa = Annotated[int, Field(ge=0, le=2**53 - 1)]
Quantity = Annotated[str, StringConstraints(max_length=20)]


class SettlementInput(Body):
    party_id: RecordID
    amount_paisa: int = Field(gt=0, le=2**53 - 1)
    invoice_id: RecordID | None = None
    tender: Tender = "cash"  # fallback: drafts saved before tenders existed, and callers that do not choose


class SettlementEdit(SettlementInput):
    version: int = Field(ge=1)


class AskInput(Body):
    """A question for the new Ask agent (Phase 4 plan, section 2.4). A typed clarification reply is simply the
    next question; a tapped option is `selection`, a ref label offered in the last answer."""
    question: str = Field(min_length=1, max_length=2000)
    selection: str | None = Field(default=None, pattern=r"^r[1-9][0-9]{0,3}$")
    continuation: str | None = Field(default=None, min_length=1, max_length=32768)
    transcription_id: UUID | None = None        # validated only; Phase 5 (5.10) uses it

    @model_validator(mode="after")
    def check_selection(self):
        if self.selection and not self.continuation:
            raise ValueError("Send the continuation supplied with the options.")
        return self


class QuestionInput(Body):
    question: str = Field(min_length=1, max_length=2000)
    selection: RecordID | None = None
    continuation: str | None = Field(default=None, min_length=1, max_length=32768)

    reply: str | None = Field(default=None, min_length=1, max_length=240)

    @model_validator(mode="after")
    def check_followup(self):
        if self.selection and not self.continuation:
            raise ValueError("Send the continuation supplied with the choices.")
        if self.reply and (not self.continuation or self.selection or not self.reply.strip()):
            raise ValueError("Send a reply with its continuation.")
        if self.continuation and not (self.selection or self.reply):
            raise ValueError("Choose one of the offered items.")
        return self


class SettlementAllocation(BaseModel):
    invoice_id: UUID
    business_date: date
    amount_paisa: int


class PaymentInput(Body):
    tender: Tender
    amount_paisa: Paisa  # zero and repeated tenders are issues on the card, not refusals


class EntryBase(Body):
    reason: Annotated[str, StringConstraints(min_length=1, max_length=500)] | None = None
    reference_date: Day | None = None


class OpeningStock(Body):
    product_id: RecordID
    quantity: Quantity
    cost_paisa: Paisa | None = None  # a line with no cost is an issue on the card


class OpeningInput(EntryBase):
    kind: Literal["opening"]
    stock: list[OpeningStock] = Field(default_factory=list, max_length=100)
    tenders: list[PaymentInput] = Field(default_factory=list, max_length=3)
    party_id: RecordID | None = None
    amount_paisa: Paisa | None = None


class ExpenseInput(EntryBase):
    kind: Literal["expense"]
    category: Literal["rent", "utilities", "wages", "transport", "cleaning", "packaging", "repairs",
                      "fees", "other"]
    amount_paisa: Paisa
    payments: list[PaymentInput] | None = Field(default=None, max_length=3)
    note: ShortText | None = None


class SalesReturnLine(Body):
    original_line_no: int = Field(ge=1)
    quantity: Quantity
    condition: Literal["resalable", "damaged"]


class SalesReturnInput(EntryBase):
    kind: Literal["sales_return"]
    original_event_id: RecordID
    lines: list[SalesReturnLine] = Field(max_length=100)
    payments: list[PaymentInput] | None = Field(default=None, max_length=3)


class PurchaseReturnLine(Body):
    original_line_no: int = Field(ge=1)
    quantity: Quantity
    credit_paisa: Paisa


class PurchaseReturnInput(EntryBase):
    kind: Literal["purchase_return"]
    original_event_id: RecordID
    lines: list[PurchaseReturnLine] = Field(max_length=100)
    payments: list[PaymentInput] | None = Field(default=None, max_length=3)


class StockCountLine(Body):
    product_id: RecordID
    counted_quantity: Quantity
    value_paisa: Paisa | None = None  # the value of a surplus


class StockCountInput(EntryBase):
    kind: Literal["stock_count"]
    reason: Annotated[str, StringConstraints(min_length=1, max_length=500)]
    lines: list[StockCountLine] = Field(max_length=100)


EntryInput = Annotated[
    OpeningInput | ExpenseInput | SalesReturnInput | PurchaseReturnInput | StockCountInput,
    Field(discriminator="kind"),
]


class EntryEdit(Body):
    version: int = Field(ge=1)
    entry: EntryInput


class StockEffect(BaseModel):
    product_id: UUID
    name: str
    unit: str
    before: str
    change: str
    after: str
    average_value_paisa: int | None = None  # a count's surplus line: the moving-average value, never filled in


class TenderEffect(BaseModel):
    tender: Tender
    before: int
    change: int
    after: int


class PartyEffect(BaseModel):
    id: UUID
    name: str
    before: int
    change: int
    after: int


class Dependent(BaseModel):
    event_id: UUID
    kind: str
    business_date: date


class EntryEffects(BaseModel):
    stock: list[StockEffect]
    tenders: list[TenderEffect]
    party: PartyEffect | None
    credit_paisa: int
    refund_paisa: int
    dependents: list[Dependent]


class EntryPreview(BaseModel):
    id: UUID
    version: int
    kind: Literal["opening", "expense", "sales_return", "purchase_return", "stock_count", "reversal"]
    status: Literal["draft"]
    input: dict[str, Any]
    issues: list[str]
    total_paisa: int | None
    effects: EntryEffects


class SettlementPreview(BaseModel):
    id: UUID
    version: int
    kind: Literal["customer_receipt", "supplier_payment"]
    party_id: UUID
    amount_paisa: int
    invoice_id: UUID | None
    tender: Tender
    balance_before_paisa: int
    balance_after_paisa: int
    allocations: list[SettlementAllocation]
    issues: list[str]
    status: Literal["draft"]


class StatementEntry(BaseModel):
    event_id: UUID
    kind: Literal["sale", "purchase", "customer_receipt", "supplier_payment", "opening",
                  "sales_return", "purchase_return", "reversal"]
    business_date: date
    delta_paisa: int
    balance_paisa: int
    outstanding_paisa: int | None


class PartyStatement(BaseModel):
    party_id: UUID
    name: str
    role: Literal["customer", "supplier"]
    balance_paisa: int
    entries: list[StatementEntry]
    next: int | None  # pass as `before` for the entries before these


class CorrectionInput(Body):
    reason: Annotated[str, StringConstraints(min_length=1, max_length=500)]
    replace: bool


class CorrectionPreview(BaseModel):
    reversal: EntryPreview
    replacement: dict[str, Any] | None  # the replacement draft as its own kind of card shows it


# Accounts (Phase 2 step 3). Password length is checked by platform.passwords, so the message is one place.
Secret = Annotated[str, StringConstraints(min_length=1, max_length=128)]


class RegisterInput(Body):
    identifier: Annotated[str, StringConstraints(min_length=1, max_length=254)]
    password: Secret
    display_name: Annotated[str, StringConstraints(max_length=80)] | None = None


class LoginInput(Body):
    identifier: Annotated[str, StringConstraints(min_length=1, max_length=254)]
    password: Secret


class ResetInput(Body):
    code: Annotated[str, StringConstraints(min_length=1, max_length=200)]
    new_password: Secret


class LogoutInput(Body):
    all: bool = False


class PasswordInput(Body):
    current: Secret
    new: Secret
