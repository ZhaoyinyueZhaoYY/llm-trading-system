from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass(frozen=True)
class LLMMessage:
    """A single message in a conversation with an LLM."""

    role: str  # "system" | "user" | "assistant"
    content: str


@dataclass(frozen=True)
class LLMResponse:
    """An immutable response from an LLM provider."""

    content: str
    model: str = ""
    usage: dict[str, int] = field(default_factory=dict)


class BaseLLMProvider(ABC):
    """Abstract base class for all LLM providers."""

    @abstractmethod
    async def generate(
        self, messages: list[LLMMessage], **kwargs: object
    ) -> LLMResponse:
        """Generate a text response from the given messages."""
        ...

    @abstractmethod
    async def generate_structured(
        self, messages: list[LLMMessage], schema: dict[str, object]
    ) -> dict[str, object]:
        """Generate a structured (JSON) response conforming to *schema*."""
        ...
