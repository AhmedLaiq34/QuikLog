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


class ConfirmInput(Body):
    version: int = Field(ge=1)
    key: str = Field(min_length=1, max_length=128)


RecordID = Annotated[UUID, Field(strict=False)]


class SettlementInput(Body):
    party_id: RecordID
    amount_paisa: int = Field(gt=0, le=2**53 - 1)
    invoice_id: RecordID | None = None


class SettlementEdit(SettlementInput):
    version: int = Field(ge=1)


class QuestionInput(Body):
    question: str = Field(min_length=1, max_length=2000)
    arm: Literal["plain", "value", "graph"] | None = None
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
        if self.arm and (self.selection or self.continuation):
            raise ValueError("Follow-up choices belong to the interactive question workflow.")
        return self


class SettlementAllocation(BaseModel):
    invoice_id: UUID
    business_date: date
    amount_paisa: int


class SettlementPreview(BaseModel):
    id: UUID
    version: int
    kind: Literal["customer_receipt", "supplier_payment"]
    party_id: UUID
    amount_paisa: int
    invoice_id: UUID | None
    balance_before_paisa: int
    balance_after_paisa: int
    allocations: list[SettlementAllocation]
    issues: list[str]
    status: Literal["draft"]


class StatementEntry(BaseModel):
    event_id: UUID
    kind: Literal["sale", "purchase", "customer_receipt", "supplier_payment"]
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
