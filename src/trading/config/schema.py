from __future__ import annotations

from pydantic import BaseModel, Field


# ── LLM ──────────────────────────────────────────────────────────────────────


class LLMProviderConfig(BaseModel):
    model: str = ""
    max_tokens: int = 4096
    base_url: str = ""
    api_key: str = ""


class LLMConfig(BaseModel):
    default_provider: str = "deepseek"
    providers: dict[str, LLMProviderConfig] = Field(default_factory=dict)


# ── Signals ──────────────────────────────────────────────────────────────────


class NGAUser(BaseModel):
    uid: str = ""
    name: str = ""
    weight: float = 1.0
    style: str = "trend"


class SignalsConfig(BaseModel):
    nga_users: list[NGAUser] = Field(default_factory=list)


# ── Strategy ─────────────────────────────────────────────────────────────────


class TrendStrategyConfig(BaseModel):
    max_position_pct: float = 0.3
    stop_loss_pct: float = 0.05
    take_profit_pct: float = 0.15
    trailing_stop_pct: float = 0.03


class ShortStrategyConfig(BaseModel):
    max_position_pct: float = 0.1
    stop_loss_pct: float = 0.03
    take_profit_pct: float = 0.08
    max_hold_days: int = 3


class TPlusZeroConfig(BaseModel):
    enabled: bool = True
    timeframe: str = "5m"
    atr_period: int = 14
    deviation_k: float = 2.0
    max_t_per_day: int = 3
    t_position_ratio: float = 0.33
    close_before: str = "14:50"
    confirm_rsi: bool = True
    confirm_volume: bool = True
    rsi_oversold: float = 30
    rsi_overbought: float = 70


class StrategyConfig(BaseModel):
    trend: TrendStrategyConfig = Field(default_factory=TrendStrategyConfig)
    short: ShortStrategyConfig = Field(default_factory=ShortStrategyConfig)
    t_plus_zero: TPlusZeroConfig = Field(default_factory=TPlusZeroConfig)


# ── Risk ─────────────────────────────────────────────────────────────────────


class RiskConfig(BaseModel):
    max_total_position_pct: float = 0.8
    max_single_position_pct: float = 0.3
    max_daily_loss_pct: float = 0.03
    max_drawdown_pct: float = 0.10
    min_cash_reserve_pct: float = 0.1


# ── Broker / QMT ─────────────────────────────────────────────────────────────


class QMTAccountConfig(BaseModel):
    account_id: str = ""
    account_type: str = "STOCK"


class QMTConfig(BaseModel):
    userdata_path: str = ""
    session_id: int = 0
    accounts: dict[str, QMTAccountConfig] = Field(default_factory=dict)


class BrokerConfig(BaseModel):
    mode: str = "paper"
    qmt: QMTConfig = Field(default_factory=QMTConfig)


# ── Data ─────────────────────────────────────────────────────────────────────


class DataSourceConfig(BaseModel):
    provider: str = ""
    token: str = ""


class DataConfig(BaseModel):
    realtime: DataSourceConfig = Field(
        default_factory=lambda: DataSourceConfig(provider="xtdata")
    )
    history: DataSourceConfig = Field(
        default_factory=lambda: DataSourceConfig(provider="tushare")
    )
    fallback: DataSourceConfig = Field(
        default_factory=lambda: DataSourceConfig(provider="akshare")
    )


# ── Notify ───────────────────────────────────────────────────────────────────


class NotifyChannelConfig(BaseModel):
    enabled: bool = False
    webhook_url: str = ""
    send_key: str = ""


class NotifyConfig(BaseModel):
    channels: dict[str, NotifyChannelConfig] = Field(default_factory=dict)


# ── Scheduler ────────────────────────────────────────────────────────────────


class SchedulerConfig(BaseModel):
    trading_hours_morning: list[str] = Field(default_factory=lambda: ["09:30", "11:30"])
    trading_hours_afternoon: list[str] = Field(
        default_factory=lambda: ["13:00", "15:00"]
    )
    pre_market: str = "09:15"
    post_market: str = "15:30"
    signal_check_interval: int = 300
    strategy_run_interval: int = 60
    risk_check_interval: int = 30


# ── Knowledge ────────────────────────────────────────────────────────────────


class KnowledgeConfig(BaseModel):
    vector_db_path: str = "./data/chromadb"
    collection_name: str = "trading_knowledge"
    chunk_size: int = 500
    chunk_overlap: int = 50
    top_k: int = 5
    embedding_model: str = "shibing624/text2vec-base-chinese"


# ── System ───────────────────────────────────────────────────────────────────


class SystemConfig(BaseModel):
    name: str = "A股量化交易系统"
    log_level: str = "INFO"
    timezone: str = "Asia/Shanghai"


# ── Top-level aggregate ──────────────────────────────────────────────────────


class TradingConfig(BaseModel):
    system: SystemConfig = Field(default_factory=SystemConfig)
    llm: LLMConfig = Field(default_factory=LLMConfig)
    knowledge: KnowledgeConfig = Field(default_factory=KnowledgeConfig)
    signals: SignalsConfig = Field(default_factory=SignalsConfig)
    strategy: StrategyConfig = Field(default_factory=StrategyConfig)
    risk: RiskConfig = Field(default_factory=RiskConfig)
    broker: BrokerConfig = Field(default_factory=BrokerConfig)
    data: DataConfig = Field(default_factory=DataConfig)
    notify: NotifyConfig = Field(default_factory=NotifyConfig)
    scheduler: SchedulerConfig = Field(default_factory=SchedulerConfig)
