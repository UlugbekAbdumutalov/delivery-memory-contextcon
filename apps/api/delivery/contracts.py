from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

class Strict(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)

def exact(value):
    if value is None: return value
    if not isinstance(value, str): raise ValueError('Quantities must be decimal strings')
    if len(value) > 32: raise ValueError('Quantity too long')
    try: number = Decimal(value)
    except InvalidOperation: raise ValueError('Invalid decimal')
    if not number.is_finite() or number < 0 or number > Decimal('1000000000000'):
        raise ValueError('Quantity must be finite, nonnegative and at most 10^12')
    if number.as_tuple().exponent < -8: raise ValueError('At most 8 decimal places')
    return str(number)

class Scope(Strict):
    supplier_id: str = Field(min_length=1, max_length=64)
    item_id: str = Field(min_length=1, max_length=64)
    packaging_version: str = Field(min_length=1, max_length=64)
    shipment_ref: str = Field(min_length=1, max_length=80)
    destination: str = Field(min_length=1, max_length=120)
    delivery_date: date

class Receipt(Strict):
    event_id: str = Field(min_length=1, max_length=80)
    source_id: str
    quantity: str | None
    unit: Literal['case', 'each', 'carton', 'pallet', 'kg']
    semantics: Literal['incremental', 'cumulative', 'unknown']
    movement: Literal['receipt', 'return'] = 'receipt'
    accepted: str | None = None
    rejected: str | None = None
    granularity: Literal['item', 'container'] = 'item'
    shipment_ref: str
    destination: str
    item_id: str
    reviewed: bool = False
    _q = field_validator('quantity', 'accepted', 'rejected')(exact)

class CaseFields(Strict):
    scope: Scope
    dispatched: str | None
    dispatch_unit: Literal['case', 'each', 'carton', 'pallet', 'kg']
    dispatch_source_id: str
    receipts: list[Receipt] = Field(max_length=50)
    fields_reviewed: bool
    _q = field_validator('dispatched')(exact)

class CreateCase(Strict):
    title: str = Field(min_length=3, max_length=120)
    scope: Scope
    authority: Literal['operations_reviewer', 'authorized_shipper', 'evidence_contributor']

class EditCase(CaseFields):
    revision: int = Field(ge=1)
    reason: str = Field(min_length=3, max_length=500)

class Revision(Strict):
    revision: int = Field(ge=1)

class ApprovePacket(Revision):
    acknowledge_unknowns: bool

class FactInput(Strict):
    case_id: str
    supplier_id: str
    item_id: str
    packaging_version: str
    from_unit: Literal['case', 'each', 'carton', 'pallet', 'kg']
    to_unit: Literal['case', 'each', 'carton', 'pallet', 'kg']
    factor: str
    valid_from: date
    valid_until: date | None
    source_document_version: str
    source_anchor: str = Field(min_length=1, max_length=300)
    scope_description: str = Field(min_length=5, max_length=500)
    supersedes: str | None = None
    _q = field_validator('factor')(exact)
    @model_validator(mode='after')
    def valid(self):
        if Decimal(self.factor) <= 0: raise ValueError('Factor must be positive')
        if self.from_unit == self.to_unit: raise ValueError('Units must differ')
        if self.valid_until and self.valid_until < self.valid_from: raise ValueError('Invalid validity range')
        return self

class ApproveFact(Revision):
    share_confirmed: bool

class Redactions(Strict):
    terms: list[str] = Field(min_length=1, max_length=20)
    @field_validator('terms')
    @classmethod
    def valid_terms(cls, values):
        if any(len(x) < 3 or len(x) > 200 for x in values):
            raise ValueError('Each exact redaction string must contain 3–200 characters')
        return values

class SessionInput(Strict):
    role: Literal['reviewer', 'approver']
    workspace: Literal['demo-north', 'demo-south'] = 'demo-north'

class AgentOutput(Strict):
    summary: str = Field(max_length=2000)
    source_ids: list[str]
    fact_ids: list[str]
    finding_ids: list[str]
    unknowns: list[str]
