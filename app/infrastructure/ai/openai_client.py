import asyncio

from openai import AsyncOpenAI, OpenAIError

from app.infrastructure.ai.base import AIClient, AIError, Explanation, MatchContext


class OpenAIClient(AIClient):
    """OpenAI-based AI client for generating match explanations."""

    def __init__(self, api_key: str, model: str = "gpt-4o-mini", timeout: int = 30):
        self.client = AsyncOpenAI(api_key=api_key)
        self.model = model
        self.timeout = timeout

    async def generate_explanation(self, context: MatchContext) -> Explanation:
        prompt = self._build_prompt(context)

        try:
            response = await asyncio.wait_for(
                self.client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {
                            "role": "system",
                            "content": (
                                "You are a financial reconciliation assistant. "
                                "Your task is to explain why an invoice and bank transaction "
                                "might or might not be a match. Be concise (2-4 sentences) "
                                "and focus on the key factors."
                            ),
                        },
                        {"role": "user", "content": prompt},
                    ],
                    max_tokens=200,
                    temperature=0.3,
                ),
                timeout=self.timeout,
            )

            text = response.choices[0].message.content or ""
            confidence = self._determine_confidence(context.match_score)

            return Explanation(text=text.strip(), confidence=confidence, source="ai")

        except asyncio.TimeoutError as e:
            raise AIError(f"OpenAI request timed out after {self.timeout}s") from e
        except OpenAIError as e:
            raise AIError(f"OpenAI API error: {e}") from e

    def _build_prompt(self, context: MatchContext) -> str:
        score_details = "\n".join(
            f"  - {name}: {score:.2f}" for name, score in context.score_breakdown.items()
        )

        return f"""Analyze this potential match between an invoice and bank transaction:

Invoice:
- Amount: {context.invoice_amount}
- Date: {context.invoice_date or "Not specified"}
- Description: {context.invoice_description or "None"}
- Invoice Number: {context.invoice_number or "None"}

Bank Transaction:
- Amount: {context.transaction_amount}
- Posted Date: {context.transaction_date}
- Description: {context.transaction_description or "None"}

Match Analysis:
- Overall Score: {context.match_score:.2f} (0-1 scale)
- Score Breakdown:
{score_details}

Explain why these items are or are not likely to be a match. Focus on the most significant factors."""

    def _determine_confidence(self, score: float) -> str:
        if score >= 0.8:
            return "high"
        elif score >= 0.5:
            return "medium"
        else:
            return "low"
