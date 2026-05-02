from __future__ import annotations

import logging
from datetime import datetime, time

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from trading.config.schema import SchedulerConfig

logger = logging.getLogger(__name__)

# Chinese public holidays (non-trading days) for 2025-2026.
# This is a static fallback; a production system should fetch from an API.
_CHINA_HOLIDAYS_2025_2026: set[str] = {
    # 2025
    "2025-01-01",  # New Year
    "2025-01-28", "2025-01-29", "2025-01-30", "2025-01-31",
    "2025-02-01", "2025-02-02", "2025-02-03", "2025-02-04",  # Spring Festival
    "2025-04-04", "2025-04-05", "2025-04-06",  # Qingming
    "2025-05-01", "2025-05-02", "2025-05-03", "2025-05-04", "2025-05-05",  # Labor Day
    "2025-05-31", "2025-06-01", "2025-06-02",  # Dragon Boat
    "2025-10-01", "2025-10-02", "2025-10-03", "2025-10-04",
    "2025-10-05", "2025-10-06", "2025-10-07",  # National Day
    # 2026 (partial -- update annually)
    "2026-01-01", "2026-01-02",  # New Year
}


class TradingScheduler:
    """Manage recurring trading tasks within A-share market hours.

    Wraps APScheduler's AsyncIOScheduler and provides helpers for
    checking whether the market is currently open.
    """

    def __init__(self, config: SchedulerConfig) -> None:
        self.config = config
        self.scheduler = AsyncIOScheduler()
        self._running = False

    # -- time checks --------------------------------------------------------

    def is_trading_time(self) -> bool:
        """Return True if the current time falls within trading hours.

        A-share sessions:
        - Morning:  09:30 -- 11:30
        - Afternoon: 13:00 -- 15:00
        """
        now = datetime.now().time()
        morning_start = _parse_hhmm(self.config.trading_hours_morning[0])
        morning_end = _parse_hhmm(self.config.trading_hours_morning[1])
        afternoon_start = _parse_hhmm(self.config.trading_hours_afternoon[0])
        afternoon_end = _parse_hhmm(self.config.trading_hours_afternoon[1])

        return (morning_start <= now <= morning_end) or (
            afternoon_start <= now <= afternoon_end
        )

    def is_pre_market(self) -> bool:
        """Return True if current time is in the pre-market window."""
        now = datetime.now().time()
        pre = _parse_hhmm(self.config.pre_market)
        morning_start = _parse_hhmm(self.config.trading_hours_morning[0])
        return pre <= now < morning_start

    def is_post_market(self) -> bool:
        """Return True if current time is in the post-market window."""
        now = datetime.now().time()
        post = _parse_hhmm(self.config.post_market)
        afternoon_end = _parse_hhmm(self.config.trading_hours_afternoon[1])
        return afternoon_end < now <= post

    def is_trading_day(self, date: datetime | None = None) -> bool:
        """Return True if the given date is a trading day.

        A day is NOT a trading day if it is:
        - A Saturday or Sunday, or
        - A known Chinese public holiday.
        """
        dt = date or datetime.now()
        if dt.weekday() >= 5:
            return False
        date_str = dt.strftime("%Y-%m-%d")
        if date_str in _CHINA_HOLIDAYS_2025_2026:
            return False
        return True

    # -- scheduling ---------------------------------------------------------

    def schedule_tasks(self, callbacks: dict[str, object]) -> None:
        """Register recurring tasks with the scheduler.

        Parameters
        ----------
        callbacks:
            Mapping of task names to async callables. Expected keys:
            - "signal_check"  -- runs every signal_check_interval seconds
            - "strategy_run"  -- runs every strategy_run_interval seconds
            - "risk_check"    -- runs every risk_check_interval seconds

        All jobs are wrapped so they only execute during trading hours on
        trading days.
        """
        task_schedule: dict[str, int] = {
            "signal_check": self.config.signal_check_interval,
            "strategy_run": self.config.strategy_run_interval,
            "risk_check": self.config.risk_check_interval,
        }

        for task_name, interval in task_schedule.items():
            callback = callbacks.get(task_name)
            if callback is None:
                logger.warning("No callback registered for task '%s'", task_name)
                continue

            self.scheduler.add_job(
                self._guarded_run,
                "interval",
                seconds=interval,
                args=[task_name, callback],
                id=task_name,
                replace_existing=True,
            )
            logger.info("Scheduled '%s' every %d seconds", task_name, interval)

    async def _guarded_run(self, task_name: str, callback: object) -> None:
        """Execute callback only if the market is open."""
        if not self.is_trading_day():
            logger.debug("Skipping '%s': not a trading day", task_name)
            return
        if not (self.is_trading_time() or self.is_pre_market() or self.is_post_market()):
            logger.debug("Skipping '%s': outside market hours", task_name)
            return

        logger.info("Running task '%s'", task_name)
        try:
            if callable(callback):
                result = callback()
                if hasattr(result, "__await__"):
                    await result
        except Exception as exc:
            logger.error("Task '%s' failed: %s", task_name, exc)

    # -- lifecycle ----------------------------------------------------------

    def start(self) -> None:
        """Start the scheduler."""
        if not self._running:
            self.scheduler.start()
            self._running = True
            logger.info("TradingScheduler started")

    def stop(self) -> None:
        """Shutdown the scheduler gracefully."""
        if self._running:
            self.scheduler.shutdown(wait=False)
            self._running = False
            logger.info("TradingScheduler stopped")


def _parse_hhmm(value: str) -> time:
    """Parse a HH:MM string into a datetime.time."""
    parts = value.split(":")
    return time(hour=int(parts[0]), minute=int(parts[1]))
