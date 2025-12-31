from app.infrastructure.ai.base import Explanation, MatchContext


class FallbackExplainer:
    """Deterministic fallback for generating match explanations."""

    def generate_explanation(self, context: MatchContext) -> Explanation:
        parts = []

        # Overall assessment
        if context.match_score >= 0.8:
            parts.append(
                f"This is a strong match candidate with an overall score of {context.match_score:.0%}."
            )
        elif context.match_score >= 0.5:
            parts.append(
                f"This is a moderate match candidate with an overall score of {context.match_score:.0%}."
            )
        else:
            parts.append(
                f"This is a weak match candidate with an overall score of {context.match_score:.0%}."
            )

        # Amount analysis
        amount_score = context.score_breakdown.get("exact_amount", 0)
        tolerance_score = context.score_breakdown.get("amount_tolerance", 0)

        if amount_score == 1.0:
            parts.append(
                f"The amounts match exactly ({context.invoice_amount} = {context.transaction_amount})."
            )
        elif tolerance_score > 0.8:
            parts.append(
                f"The amounts are very close ({context.invoice_amount} vs {context.transaction_amount})."
            )
        elif tolerance_score > 0.5:
            parts.append(
                f"The amounts differ somewhat ({context.invoice_amount} vs {context.transaction_amount})."
            )
        else:
            parts.append(
                f"The amounts differ significantly ({context.invoice_amount} vs {context.transaction_amount})."
            )

        # Date analysis
        date_score = context.score_breakdown.get("date_proximity", 0)

        if context.invoice_date:
            if date_score == 1.0:
                parts.append("The dates are within the ideal range.")
            elif date_score > 0.5:
                parts.append("The dates are reasonably close.")
            elif date_score > 0:
                parts.append("The dates are somewhat far apart.")
            else:
                parts.append("The dates are too far apart.")

        # Text analysis
        text_score = context.score_breakdown.get("text_similarity", 0)

        if text_score > 0.7:
            parts.append("The descriptions share significant common terms.")
        elif text_score > 0.4:
            parts.append("The descriptions have some overlap.")
        elif context.invoice_description or context.transaction_description:
            parts.append("The descriptions have little in common.")

        confidence = self._determine_confidence(context.match_score)

        return Explanation(
            text=" ".join(parts),
            confidence=confidence,
            source="fallback",
        )

    def _determine_confidence(self, score: float) -> str:
        if score >= 0.8:
            return "high"
        elif score >= 0.5:
            return "medium"
        else:
            return "low"
