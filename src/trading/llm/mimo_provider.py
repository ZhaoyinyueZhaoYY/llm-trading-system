from __future__ import annotations

import json
import logging

import anthropic

from trading.llm.base import BaseLLMProvider, LLMMessage, LLMResponse

logger = logging.getLogger(__name__)

_DEFAULT_BASE_URL = "https://token-plan-sgp.xiaomimimo.com/anthropic"


class MiMoProvider(BaseLLMProvider):
    """LLM provider backed by the MiMo Anthropic-compatible API."""

    def __init__(
        self,
        model: str,
        api_key: str,
        base_url: str = _DEFAULT_BASE_URL,
        max_tokens: int = 4096,
    ) -> None:
        self._model = model
        self._max_tokens = max_tokens
        self._client = anthropic.AsyncAnthropic(api_key=api_key, base_url=base_url)

    async def generate(
        self, messages: list[LLMMessage], **kwargs: object
    ) -> LLMResponse:
        system_text, chat_messages = self._split_messages(messages)
        max_tokens = int(kwargs.get("max_tokens", self._max_tokens))

        response = await self._client.messages.create(
            model=self._model,
            max_tokens=max_tokens,
            system=system_text,
            messages=[{"role": m.role, "content": m.content} for m in chat_messages],
        )

        content = response.content[0].text if response.content else ""
        usage = {
            "input_tokens": response.usage.input_tokens,
            "output_tokens": response.usage.output_tokens,
        }
        return LLMResponse(content=content, model=self._model, usage=usage)

    async def generate_structured(
        self, messages: list[LLMMessage], schema: dict[str, object]
    ) -> dict[str, object]:
        system_text, chat_messages = self._split_messages(messages)
        schema_instruction = (
            "You must respond with valid JSON that conforms to this schema:\n"
            f"{json.dumps(schema, indent=2)}\n"
            "Return ONLY the JSON object, no additional text."
        )

        full_messages: list[LLMMessage] = [
            *chat_messages,
            LLMMessage(role="user", content=schema_instruction),
        ]

        response = await self.generate(full_messages)
        return json.loads(response.content)

    @staticmethod
    def _split_messages(
        messages: list[LLMMessage],
    ) -> tuple[str, list[LLMMessage]]:
        """Extract the system prompt and return it alongside chat messages."""
        system_parts: list[str] = []
        chat: list[LLMMessage] = []
        for msg in messages:
            if msg.role == "system":
                system_parts.append(msg.content)
            else:
                chat.append(msg)
        return "\n\n".join(system_parts), chat
