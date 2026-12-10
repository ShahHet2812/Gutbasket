from app.services.ai.providers import LLMError, LLMProvider, LLMResponse


class RecordingProvider(LLMProvider):
    """Returns a fixed answer with provider-style usage and records every prompt."""

    name = "fake"
    reports_usage = True

    def __init__(self, model: str = "gemini-2.5-flash-lite", answer: str = "Fake answer.",
                 input_tokens: int = 1000, output_tokens: int = 100,
                 error: LLMError | None = None) -> None:  # fmt: skip
        super().__init__(model)
        self.answer = answer
        self.input_tokens = input_tokens
        self.output_tokens = output_tokens
        self.error = error
        self.calls: list[tuple[str, str]] = []

    def generate(self, system: str, user: str) -> LLMResponse:
        self.calls.append((system, user))
        if self.error:
            raise self.error
        return LLMResponse(
            self.answer, self.input_tokens, self.output_tokens, "provider", self.name, self.model
        )
