import re

from app.infrastructure.database.models import BankTransactionModel, InvoiceModel
from app.reconciliation.strategies.base import MatchingStrategy


class TextSimilarityStrategy(MatchingStrategy):
    """Strategy that scores based on text similarity between descriptions."""

    @property
    def name(self) -> str:
        return "text_similarity"

    @property
    def weight(self) -> float:
        return 0.2

    def calculate_score(
        self, invoice: InvoiceModel, transaction: BankTransactionModel
    ) -> float:
        invoice_text = self._normalize_text(invoice.description or "")
        transaction_text = self._normalize_text(transaction.description or "")

        # Also include invoice number if present
        if invoice.invoice_number:
            invoice_text += " " + self._normalize_text(invoice.invoice_number)

        if not invoice_text or not transaction_text:
            return 0.3  # Neutral score when no text to compare

        # Extract meaningful tokens
        invoice_tokens = set(self._tokenize(invoice_text))
        transaction_tokens = set(self._tokenize(transaction_text))

        if not invoice_tokens or not transaction_tokens:
            return 0.3

        # Calculate Jaccard similarity
        intersection = invoice_tokens & transaction_tokens
        union = invoice_tokens | transaction_tokens

        if not union:
            return 0.3

        jaccard = len(intersection) / len(union)

        # Also check for substring containment
        containment_score = 0.0
        for token in invoice_tokens:
            if len(token) >= 4:  # Only check meaningful tokens
                if token in transaction_text:
                    containment_score = max(containment_score, 0.5)
                    break

        # Combine scores
        return min(1.0, max(jaccard, containment_score))

    def _normalize_text(self, text: str) -> str:
        """Normalize text for comparison."""
        # Convert to lowercase
        text = text.lower()
        # Remove special characters except alphanumeric and spaces
        text = re.sub(r"[^a-z0-9\s]", " ", text)
        # Normalize whitespace
        text = " ".join(text.split())
        return text

    def _tokenize(self, text: str) -> list[str]:
        """Split text into meaningful tokens."""
        tokens = text.split()
        # Filter out very short tokens and common words
        stopwords = {"the", "a", "an", "and", "or", "for", "to", "of", "in", "on", "at"}
        return [t for t in tokens if len(t) >= 2 and t not in stopwords]
