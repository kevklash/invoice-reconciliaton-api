from datetime import datetime, timedelta

from app.infrastructure.database.models import BankTransactionModel, InvoiceModel
from app.reconciliation.strategies.base import MatchingStrategy


class DateProximityStrategy(MatchingStrategy):
    """Strategy that scores based on date proximity."""

    def __init__(self, ideal_days: int = 3, max_days: int = 30):
        self.ideal_days = ideal_days
        self.max_days = max_days

    @property
    def name(self) -> str:
        return "date_proximity"

    @property
    def weight(self) -> float:
        return 0.2

    def calculate_score(
        self, invoice: InvoiceModel, transaction: BankTransactionModel
    ) -> float:
        if invoice.invoice_date is None:
            # If no invoice date, give a neutral score
            return 0.5

        # Convert invoice_date (date) to datetime for comparison
        invoice_datetime = datetime.combine(invoice.invoice_date, datetime.min.time())
        transaction_datetime = transaction.posted_at

        # Make both timezone-naive for comparison
        if transaction_datetime.tzinfo is not None:
            transaction_datetime = transaction_datetime.replace(tzinfo=None)

        days_diff = abs((transaction_datetime - invoice_datetime).days)

        if days_diff <= self.ideal_days:
            return 1.0
        elif days_diff <= self.max_days:
            # Linear decay from ideal to max
            decay_range = self.max_days - self.ideal_days
            days_beyond_ideal = days_diff - self.ideal_days
            score = 1.0 - (days_beyond_ideal / decay_range)
            return max(0.0, score)
        else:
            return 0.0
