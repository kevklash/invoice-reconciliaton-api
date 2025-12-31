from enum import Enum


class InvoiceStatus(str, Enum):
    OPEN = "open"
    MATCHED = "matched"
    PAID = "paid"


class MatchStatus(str, Enum):
    PROPOSED = "proposed"
    CONFIRMED = "confirmed"
    REJECTED = "rejected"
