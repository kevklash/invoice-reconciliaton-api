from dataclasses import dataclass, field
from uuid import UUID

from app.infrastructure.database.models import BankTransactionModel, InvoiceModel
from app.reconciliation.strategies.base import MatchingStrategy


@dataclass
class MatchCandidate:
    invoice_id: UUID
    transaction_id: UUID
    score: float
    score_breakdown: dict[str, float] = field(default_factory=dict)


class ReconciliationEngine:
    """
    Engine that combines multiple matching strategies to produce
    ranked match candidates between invoices and bank transactions.
    """

    def __init__(self, strategies: list[MatchingStrategy]):
        self.strategies = strategies
        # Normalize weights
        total_weight = sum(s.weight for s in strategies)
        self.normalized_weights = {
            s.name: s.weight / total_weight for s in strategies
        }

    def compute_match(
        self, invoice: InvoiceModel, transaction: BankTransactionModel
    ) -> MatchCandidate:
        """Compute match score for a single invoice-transaction pair."""
        score_breakdown = {}
        total_score = 0.0

        for strategy in self.strategies:
            raw_score = strategy.calculate_score(invoice, transaction)
            weighted_score = raw_score * self.normalized_weights[strategy.name]
            score_breakdown[strategy.name] = raw_score
            total_score += weighted_score

        return MatchCandidate(
            invoice_id=invoice.id,
            transaction_id=transaction.id,
            score=total_score,
            score_breakdown=score_breakdown,
        )

    def find_candidates(
        self,
        invoices: list[InvoiceModel],
        transactions: list[BankTransactionModel],
        top_n_per_invoice: int = 3,
    ) -> list[MatchCandidate]:
        """
        Find best match candidates for all invoice-transaction pairs.

        Returns candidates sorted by score (descending), with up to
        top_n_per_invoice candidates per invoice.
        """
        all_candidates: list[MatchCandidate] = []

        for invoice in invoices:
            invoice_candidates: list[MatchCandidate] = []

            for transaction in transactions:
                # Skip if currencies don't match
                if invoice.currency != transaction.currency:
                    continue

                candidate = self.compute_match(invoice, transaction)
                invoice_candidates.append(candidate)

            # Sort by score and take top N for this invoice
            invoice_candidates.sort(key=lambda c: c.score, reverse=True)
            all_candidates.extend(invoice_candidates[:top_n_per_invoice])

        # Sort all candidates by score
        all_candidates.sort(key=lambda c: c.score, reverse=True)

        return all_candidates

    def get_strategy_weights(self) -> dict[str, float]:
        """Return the normalized weights for each strategy."""
        return self.normalized_weights.copy()
