"""One CAD invoice per PO. All monetary values are integer cents."""
from typing import Annotated
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Code = Annotated[str, StringConstraints(strip_whitespace=True, to_upper=True,
                                       min_length=1, max_length=40, pattern=r"^[a-zA-Z0-9-]+$")]
Money = Annotated[int, Field(ge=0, le=1_000_000_000)]


class Invoice(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    supplier: Code
    number: Code
    po: Code
    qty: int = Field(gt=0, le=100_000)
    unit: Money = Field(gt=0)
    tax: Money
    gross: Money = Field(gt=0)


def reconcile(inv, order):
    """Return all exceptions. Never infer payment or posting approval."""
    reasons = []
    if inv.qty * inv.unit + inv.tax != inv.gross:
        reasons.append("TOTAL_MISMATCH")
    if order is None:
        return reasons + ["UNKNOWN_PO"]
    if order["supplier"] != inv.supplier:
        return reasons + ["SUPPLIER_MISMATCH"]
    if inv.unit != order["unit"]:
        reasons.append("PRICE_MISMATCH")
    if inv.qty != order["ordered"]:
        reasons.append("ORDER_QTY")
    if inv.qty != order["received"]:
        reasons.append("RECEIPT_QTY")
    return reasons
