from abc import ABC, abstractmethod

from app.infrastructure.database.models import BankTransactionModel, InvoiceModel


class MatchingStrategy(ABC):
    """Base class for matching strategies."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Return the name of this strategy."""
        pass

    @property
    @abstractmethod
    def weight(self) -> float:
        """Return the weight of this strategy in the overall score."""
        pass

    @abstractmethod
    def calculate_score(
        self, invoice: InvoiceModel, transaction: BankTransactionModel
    ) -> float:
        """
        Calculate a score between 0 and 1 for how well the invoice
        matches the transaction according to this strategy.

        Returns:
            float: Score between 0.0 (no match) and 1.0 (perfect match)
        """
        pass
