from decimal import Decimal

from app.infrastructure.database.models import BankTransactionModel, InvoiceModel
from app.reconciliation.strategies.base import MatchingStrategy


class ExactAmountStrategy(MatchingStrategy):
    """Strategy that scores based on exact amount match."""

    @property
    def name(self) -> str:
        return "exact_amount"

    @property
    def weight(self) -> float:
        return 0.4

    def calculate_score(
        self, invoice: InvoiceModel, transaction: BankTransactionModel
    ) -> float:
        if invoice.amount == transaction.amount:
            return 1.0
        return 0.0


class AmountToleranceStrategy(MatchingStrategy):
    """Strategy that scores based on amount match within tolerance."""

    def __init__(self, tolerance_percent: float = 0.01):
        self.tolerance_percent = tolerance_percent

    @property
    def name(self) -> str:
        return "amount_tolerance"

    @property
    def weight(self) -> float:
        return 0.2

    def calculate_score(
        self, invoice: InvoiceModel, transaction: BankTransactionModel
    ) -> float:
        if invoice.amount == Decimal("0"):
            return 1.0 if transaction.amount == Decimal("0") else 0.0

        diff = abs(invoice.amount - transaction.amount)
        tolerance = abs(invoice.amount) * Decimal(str(self.tolerance_percent))

        if diff == Decimal("0"):
            return 1.0
        elif diff <= tolerance:
            # Linear decay within tolerance
            score = 1.0 - float(diff / tolerance)
            return max(0.0, min(1.0, score))
        else:
            # Beyond tolerance, apply exponential decay
            ratio = float(diff / abs(invoice.amount))
            if ratio > 0.5:  # More than 50% difference
                return 0.0
            # Decay from tolerance to 50%
            return max(0.0, 1.0 - (ratio / 0.5))
