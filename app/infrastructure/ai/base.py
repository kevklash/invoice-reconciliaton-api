from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class MatchContext:
    """Context data for AI explanation."""

    invoice_amount: str
    invoice_date: str | None
    invoice_description: str | None
    invoice_number: str | None
    transaction_amount: str
    transaction_date: str
    transaction_description: str | None
    match_score: float
    score_breakdown: dict[str, float]


@dataclass
class Explanation:
    """AI-generated explanation of a match decision."""

    text: str
    confidence: str  # "high", "medium", "low"
    source: str  # "ai" or "fallback"


class AIClient(ABC):
    """Abstract base class for AI clients."""

    @abstractmethod
    async def generate_explanation(self, context: MatchContext) -> Explanation:
        """Generate an explanation for a match decision."""
        pass


class AIError(Exception):
    """Exception raised when AI service fails."""

    pass
