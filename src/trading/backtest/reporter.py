from __future__ import annotations

import json
import logging
from datetime import datetime
from typing import Any

logger = logging.getLogger(__name__)


class BacktestReporter:
    """Generate human-readable and machine-readable backtest reports."""

    @staticmethod
    def generate_report(results: dict[str, Any]) -> str:
        """Return a multi-line human-readable report string.

        Parameters
        ----------
        results:
            The dict returned by BacktestEngine.run().
        """
        lines: list[str] = []
        sep = "=" * 60

        lines.append(sep)
        lines.append("  BACKTEST REPORT")
        lines.append(f"  Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        lines.append(sep)
        lines.append("")

        # ---- Portfolio summary ----
        lines.append("PORTFOLIO SUMMARY")
        lines.append("-" * 40)
        lines.append(f"  Start Value:      {results.get('start_value', 0):>14,.2f}")
        lines.append(f"  Final Value:      {results.get('final_value', 0):>14,.2f}")
        lines.append(f"  Total Return:     {results.get('total_return', 0):>13.2%}")
        lines.append(f"  Annual Return:    {results.get('annual_return', 0):>13.2%}")
        lines.append(f"  Max Drawdown:     {results.get('max_drawdown', 0):>13.2%}")
        lines.append(f"  Sharpe Ratio:     {results.get('sharpe_ratio', 0):>14.4f}")
        lines.append("")

        # ---- Trade statistics ----
        lines.append("TRADE STATISTICS")
        lines.append("-" * 40)
        lines.append(f"  Total Trades:     {results.get('total_trades', 0):>14d}")
        lines.append(f"  Winning Trades:   {results.get('win_trades', 0):>14d}")
        lines.append(f"  Losing Trades:    {results.get('loss_trades', 0):>14d}")
        lines.append(f"  Win Rate:         {results.get('win_rate', 0):>13.2%}")
        lines.append(f"  Avg Win:          {results.get('avg_win', 0):>14,.2f}")
        lines.append(f"  Avg Loss:         {results.get('avg_loss', 0):>14,.2f}")

        pf = results.get("profit_factor", 0)
        pf_str = f"{pf:.4f}" if pf != float("inf") else "Inf"
        lines.append(f"  Profit Factor:    {pf_str:>14}")
        lines.append("")

        # ---- Individual trades ----
        trades = results.get("trades", [])
        if trades:
            lines.append("TRADE LOG (most recent 20)")
            lines.append("-" * 60)
            header = f"  {'Ref':>5}  {'Open Date':<22}  {'Close Date':<22}  {'P&L':>12}"
            lines.append(header)
            for t in trades[-20:]:
                lines.append(
                    f"  {t.get('ref', ''):>5}  "
                    f"{t.get('open_date', ''):<22}  "
                    f"{t.get('close_date', ''):<22}  "
                    f"{t.get('pnlcomm', 0):>12,.2f}"
                )
            lines.append("")

        # ---- Rating ----
        lines.append("RATING")
        lines.append("-" * 40)
        rating = BacktestReporter._rate_results(results)
        lines.append(f"  {rating}")
        lines.append("")
        lines.append(sep)

        return "\n".join(lines)

    @staticmethod
    def generate_json_report(results: dict[str, Any]) -> dict[str, Any]:
        """Return a JSON-serialisable report dict."""
        report: dict[str, Any] = {
            "generated_at": datetime.now().isoformat(),
            "portfolio": {
                "start_value": results.get("start_value", 0),
                "final_value": results.get("final_value", 0),
                "total_return": results.get("total_return", 0),
                "total_return_abs": results.get("total_return_abs", 0),
                "annual_return": results.get("annual_return", 0),
                "max_drawdown": results.get("max_drawdown", 0),
                "sharpe_ratio": results.get("sharpe_ratio", 0),
            },
            "trades": {
                "total": results.get("total_trades", 0),
                "wins": results.get("win_trades", 0),
                "losses": results.get("loss_trades", 0),
                "win_rate": results.get("win_rate", 0),
                "avg_win": results.get("avg_win", 0),
                "avg_loss": results.get("avg_loss", 0),
                "profit_factor": (
                    results.get("profit_factor", 0)
                    if results.get("profit_factor") != float("inf")
                    else None
                ),
            },
            "trade_log": results.get("trades", []),
            "rating": BacktestReporter._rate_results(results),
        }
        return report

    @staticmethod
    def generate_json_string(results: dict[str, Any], indent: int = 2) -> str:
        """Return the JSON report as a formatted string."""
        return json.dumps(
            BacktestReporter.generate_json_report(results),
            indent=indent,
            ensure_ascii=False,
            default=str,
        )

    @staticmethod
    def _rate_results(results: dict[str, Any]) -> str:
        """Produce a simple textual rating based on key metrics."""
        total_return = results.get("total_return", 0)
        max_dd = results.get("max_drawdown", 0)
        sharpe = results.get("sharpe_ratio", 0)
        win_rate = results.get("win_rate", 0)

        score = 0

        if total_return > 0.5:
            score += 3
        elif total_return > 0.2:
            score += 2
        elif total_return > 0:
            score += 1

        if max_dd < 0.10:
            score += 3
        elif max_dd < 0.20:
            score += 2
        elif max_dd < 0.30:
            score += 1

        if sharpe > 2.0:
            score += 3
        elif sharpe > 1.0:
            score += 2
        elif sharpe > 0.5:
            score += 1

        if win_rate > 0.6:
            score += 2
        elif win_rate > 0.5:
            score += 1

        if score >= 9:
            return "EXCELLENT - Strong performance across all metrics"
        if score >= 7:
            return "GOOD - Solid results with room for improvement"
        if score >= 5:
            return "FAIR - Acceptable but consider tuning parameters"
        if score >= 3:
            return "WEAK - Significant issues, review strategy logic"
        return "POOR - Strategy underperforms, major rework needed"
