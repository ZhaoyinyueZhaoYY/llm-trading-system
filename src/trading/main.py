from __future__ import annotations

import asyncio
import logging
import sys
from pathlib import Path

from trading.config.loader import load_config
from trading.config.schema import TradingConfig
from trading.llm.base import LLMMessage, LLMResponse
from trading.llm.factory import LLMFactory
from trading.models.signal import Signal
from trading.signals.aggregator import SignalAggregator
from trading.signals.manual_input import ManualInputCollector

logger = logging.getLogger(__name__)


class TradingSystem:
    """Top-level orchestrator for the A-share quantitative trading system."""

    def __init__(self, config: TradingConfig) -> None:
        self._config = config
        self._llm = LLMFactory.get_default_provider(config.llm)
        self._signal_aggregator = SignalAggregator()
        self._manual_collector = ManualInputCollector()

    @property
    def config(self) -> TradingConfig:
        return self._config

    async def analyze_text(self, text: str) -> LLMResponse:
        """Send *text* to the configured LLM and return the response."""
        messages = [LLMMessage(role="user", content=text)]
        return await self._llm.generate(messages)

    async def collect_signals(self) -> list[Signal]:
        """Collect and aggregate signals from all registered sources."""
        manual_signals = await self._manual_collector.collect()
        return self._signal_aggregator.aggregate(manual_signals)

    def add_manual_signal(self, content: str, **kwargs: object) -> None:
        """Convenience method to add a manual signal."""
        self._manual_collector.add_signal(content, **kwargs)

    async def run_interactive(self) -> None:
        """Run an interactive loop for testing the system."""
        print("=" * 60)
        print(f"  {self._config.system.name}")
        print(f"  LLM Provider: {self._config.llm.default_provider}")
        print("=" * 60)
        print("Commands:")
        print("  /signal <text>  - Add a trading signal")
        print("  /signals        - Show aggregated signals")
        print("  /ask <text>     - Ask the LLM a question")
        print("  /config         - Show current config")
        print("  /quit           - Exit")
        print("=" * 60)

        while True:
            try:
                line = await asyncio.get_event_loop().run_in_executor(
                    None, lambda: input("\n> ").strip()
                )
            except (EOFError, KeyboardInterrupt):
                print("\nExiting.")
                break

            if not line:
                continue

            if line.startswith("/quit"):
                print("Goodbye.")
                break

            if line.startswith("/signal "):
                content = line[len("/signal "):]
                self.add_manual_signal(content, author="user")
                print(f"Signal added: {content}")

            elif line.startswith("/signals"):
                signals = await self.collect_signals()
                if not signals:
                    print("No signals collected.")
                else:
                    for i, sig in enumerate(signals, 1):
                        print(
                            f"  [{i}] ({sig.source}/{sig.author}) "
                            f"weight={sig.weight:.2f} - {sig.content[:80]}"
                        )

            elif line.startswith("/ask "):
                question = line[len("/ask "):]
                print("Thinking...")
                response = await self.analyze_text(question)
                print(f"\n{response.content}")
                if response.usage:
                    print(
                        f"\n[tokens: in={response.usage.get('input_tokens', '?')} "
                        f"out={response.usage.get('output_tokens', '?')}]"
                    )

            elif line.startswith("/config"):
                print(self._config.model_dump_json(indent=2))

            else:
                # Treat unknown commands as direct LLM questions
                print("Thinking...")
                response = await self.analyze_text(line)
                print(f"\n{response.content}")


async def main() -> None:
    """Entry point for the trading system."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    config_path: str | None = None
    if len(sys.argv) > 1:
        config_path = sys.argv[1]

    config = load_config(config_path)
    logger.info("Configuration loaded successfully")

    system = TradingSystem(config)
    await system.run_interactive()


if __name__ == "__main__":
    asyncio.run(main())
