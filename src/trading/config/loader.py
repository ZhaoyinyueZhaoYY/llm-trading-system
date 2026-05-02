from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Any

import yaml

from trading.config.schema import (
    BrokerConfig,
    DataConfig,
    DataSourceConfig,
    KnowledgeConfig,
    LLMConfig,
    LLMProviderConfig,
    NotifyChannelConfig,
    NotifyConfig,
    QMTAccountConfig,
    QMTConfig,
    RiskConfig,
    SchedulerConfig,
    SignalsConfig,
    StrategyConfig,
    SystemConfig,
    TradingConfig,
    TrendStrategyConfig,
    ShortStrategyConfig,
    TPlusZeroConfig,
)

logger = logging.getLogger(__name__)

_DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent.parent.parent.parent / "config" / "default.yaml"


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    """Recursively merge *override* into *base*, returning a new dict."""
    result = dict(base)
    for key, value in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = value
    return result


def _apply_env_overrides(raw: dict[str, Any]) -> dict[str, Any]:
    """Apply well-known environment variable overrides to the raw config dict."""

    # LLM provider API keys
    env_key_map: dict[str, tuple[str, ...]] = {
        "ANTHROPIC_API_KEY": ("llm", "providers", "claude", "api_key"),
        "DEEPSEEK_API_KEY": ("llm", "providers", "deepseek", "api_key"),
        "MIMO_API_KEY": ("llm", "providers", "mimo", "api_key"),
    }
    for env_var, path in env_key_map.items():
        value = os.environ.get(env_var)
        if value:
            _set_nested(raw, path, value)

    # LLM default provider
    llm_provider = os.environ.get("LLM_DEFAULT_PROVIDER")
    if llm_provider:
        _set_nested(raw, ("llm", "default_provider"), llm_provider)

    # Tushare token
    tushare_token = os.environ.get("TUSHARE_TOKEN")
    if tushare_token:
        _set_nested(raw, ("data", "history", "token"), tushare_token)

    # QMT userdata path
    qmt_path = os.environ.get("QMT_USERDATA_PATH")
    if qmt_path:
        _set_nested(raw, ("broker", "qmt", "userdata_path"), qmt_path)

    return raw


def _set_nested(d: dict[str, Any], path: tuple[str, ...], value: Any) -> None:
    """Set a value in a nested dict by key path, creating intermediates."""
    for key in path[:-1]:
        d = d.setdefault(key, {})
    d[path[-1]] = value


def _build_config(raw: dict[str, Any]) -> TradingConfig:
    """Construct a TradingConfig from a raw dict, with sensible defaults."""
    return TradingConfig(
        system=SystemConfig(**raw.get("system", {})),
        llm=_build_llm(raw.get("llm", {})),
        knowledge=KnowledgeConfig(**raw.get("knowledge", {})),
        signals=SignalsConfig(
            nga_users=raw.get("signals", {}).get("nga", {}).get("users", [])
        ),
        strategy=_build_strategy(raw.get("strategy", {})),
        risk=RiskConfig(**raw.get("risk", {})),
        broker=_build_broker(raw.get("broker", {})),
        data=_build_data(raw.get("data", {})),
        notify=_build_notify(raw.get("notify", {})),
        scheduler=_build_scheduler(raw.get("scheduler", {})),
    )


def _build_llm(raw: dict[str, Any]) -> LLMConfig:
    providers_raw = raw.get("providers", {})
    providers = {
        name: LLMProviderConfig(**cfg) for name, cfg in providers_raw.items()
    }
    return LLMConfig(
        default_provider=raw.get("default_provider", "deepseek"),
        providers=providers,
    )


def _build_strategy(raw: dict[str, Any]) -> StrategyConfig:
    return StrategyConfig(
        trend=TrendStrategyConfig(**raw.get("trend", {})),
        short=ShortStrategyConfig(**raw.get("short", {})),
        t_plus_zero=TPlusZeroConfig(**raw.get("t_plus_zero", {})),
    )


def _build_broker(raw: dict[str, Any]) -> BrokerConfig:
    qmt_raw = raw.get("qmt", {})
    accounts_raw = qmt_raw.pop("accounts", {})
    accounts = {
        name: QMTAccountConfig(**cfg) for name, cfg in accounts_raw.items()
    }
    return BrokerConfig(
        mode=raw.get("mode", "paper"),
        qmt=QMTConfig(**qmt_raw, accounts=accounts),
    )


def _build_data(raw: dict[str, Any]) -> DataConfig:
    return DataConfig(
        realtime=DataSourceConfig(**raw.get("realtime", {})),
        history=DataSourceConfig(**raw.get("history", {})),
        fallback=DataSourceConfig(**raw.get("fallback", {})),
    )


def _build_notify(raw: dict[str, Any]) -> NotifyConfig:
    channels_raw = raw.get("channels", {})
    channels = {
        name: NotifyChannelConfig(**cfg) for name, cfg in channels_raw.items()
    }
    return NotifyConfig(channels=channels)


def _build_scheduler(raw: dict[str, Any]) -> SchedulerConfig:
    trading_hours = raw.get("trading_hours", {})
    return SchedulerConfig(
        trading_hours_morning=trading_hours.get("morning", ["09:30", "11:30"]),
        trading_hours_afternoon=trading_hours.get("afternoon", ["13:00", "15:00"]),
        pre_market=raw.get("pre_market", "09:15"),
        post_market=raw.get("post_market", "15:30"),
        signal_check_interval=raw.get("signal_check_interval", 300),
        strategy_run_interval=raw.get("strategy_run_interval", 60),
        risk_check_interval=raw.get("risk_check_interval", 30),
    )


def load_config(config_path: Path | str | None = None) -> TradingConfig:
    """Load configuration from YAML file with environment variable overrides.

    Resolution order:
    1. Read YAML from *config_path* (or the project default).
    2. Apply environment variable overrides.
    3. Construct and return an immutable TradingConfig.
    """
    path = Path(config_path) if config_path else _DEFAULT_CONFIG_PATH

    raw: dict[str, Any] = {}
    if path.exists():
        with open(path, encoding="utf-8") as fh:
            raw = yaml.safe_load(fh) or {}
        logger.info("Loaded config from %s", path)
    else:
        logger.warning("Config file not found at %s, using defaults", path)

    raw = _apply_env_overrides(raw)
    return _build_config(raw)
