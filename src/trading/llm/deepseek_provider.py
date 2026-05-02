from __future__ import annotations

import json
import logging

from openai import AsyncOpenAI

from trading.llm.base import BaseLLMProvider, LLMMessage, LLMResponse

logger = logging.getLogger(__name__)

_DEFAULT_BASE_URL = "https://api.deepseek.com/v1"


class DeepSeekProvider(BaseLLMProvider):
    """LLM provider backed by the DeepSeek OpenAI-compatible API."""

    def __init__(
        self,
        model: str,
        api_key: str,
        base_url: str = _DEFAULT_BASE_URL,
        max_tokens: int = 4096,
    ) -> None:
        self._model = model
        self._max_tokens = max_tokens
        self._client = AsyncOpenAI(api_key=api_key, base_url=base_url)

    async def generate(
        self, messages: list[LLMMessage], **kwargs: object
    ) -> LLMResponse:
        max_tokens = int(kwargs.get("max_tokens", self._max_tokens))

        response = await self._client.chat.completions.create(
            model=self._model,
            max_tokens=max_tokens,
            messages=[{"role": m.role, "content": m.content} for m in messages],
        )

        choice = response.choices[0]
        content = choice.message.content or ""
        usage = {}
        if response.usage:
            usage = {
                "input_tokens": response.usage.prompt_tokens,
                "output_tokens": response.usage.completion_tokens,
            }
        return LLMResponse(content=content, model=self._model, usage=usage)

    async def generate_structured(
        self, messages: list[LLMMessage], schema: dict[str, object]
    ) -> dict[str, object]:
        schema_instruction = (
            "You must respond with valid JSON that conforms to this schema:\n"
            f"{json.dumps(schema, indent=2)}\n"
            "Return ONLY the JSON object, no additional text."
        )

        full_messages: list[LLMMessage] = [
            *messages,
            LLMMessage(role="user", content=schema_instruction),
        ]

        response = await self.generate(full_messages)
        return json.loads(response.content)
