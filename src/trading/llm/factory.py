from __future__ import annotations

import logging
from typing import Callable

from trading.config.schema import LLMConfig
from trading.llm.base import BaseLLMProvider
from trading.llm.claude_provider import ClaudeProvider
from trading.llm.deepseek_provider import DeepSeekProvider
from trading.llm.mimo_provider import MiMoProvider

logger = logging.getLogger(__name__)

# Type alias for provider constructors
ProviderFactory = Callable[..., BaseLLMProvider]


class LLMFactory:
    """Registry-based factory for creating LLM provider instances."""

    _registry: dict[str, ProviderFactory] = {}

    @classmethod
    def register(cls, name: str, factory: ProviderFactory) -> None:
        """Register a provider factory under the given name."""
        cls._registry[name] = factory
        logger.debug("Registered LLM provider: %s", name)

    @classmethod
    def get_provider(cls, name: str, config: LLMConfig) -> BaseLLMProvider:
        """Create and return a provider instance by *name* using *config*."""
        if name not in cls._registry:
            available = ", ".join(cls._registry.keys())
            raise ValueError(
                f"Unknown LLM provider '{name}'. Available: {available}"
            )

        provider_config = config.providers.get(name)
        if provider_config is None:
            raise ValueError(f"No configuration found for provider '{name}'")

        factory = cls._registry[name]
        return factory(
            model=provider_config.model,
            api_key=provider_config.api_key,
            base_url=provider_config.base_url,
            max_tokens=provider_config.max_tokens,
        )

    @classmethod
    def get_default_provider(cls, config: LLMConfig) -> BaseLLMProvider:
        """Create the default provider as specified in config."""
        return cls.get_provider(config.default_provider, config)


def _create_claude(**kwargs: object) -> BaseLLMProvider:
    return ClaudeProvider(
        model=str(kwargs.get("model", "")),
        api_key=str(kwargs.get("api_key", "")),
        max_tokens=int(kwargs.get("max_tokens", 4096)),
    )


def _create_deepseek(**kwargs: object) -> BaseLLMProvider:
    return DeepSeekProvider(
        model=str(kwargs.get("model", "")),
        api_key=str(kwargs.get("api_key", "")),
        base_url=str(kwargs.get("base_url", "https://api.deepseek.com/v1")),
        max_tokens=int(kwargs.get("max_tokens", 4096)),
    )


def _create_mimo(**kwargs: object) -> BaseLLMProvider:
    return MiMoProvider(
        model=str(kwargs.get("model", "")),
        api_key=str(kwargs.get("api_key", "")),
        base_url=str(
            kwargs.get("base_url", "https://token-plan-sgp.xiaomimimo.com/anthropic")
        ),
        max_tokens=int(kwargs.get("max_tokens", 4096)),
    )


# Register built-in providers
LLMFactory.register("claude", _create_claude)
LLMFactory.register("deepseek", _create_deepseek)
LLMFactory.register("mimo", _create_mimo)
