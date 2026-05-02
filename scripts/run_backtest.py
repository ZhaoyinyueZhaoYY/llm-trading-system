"""Run backtest on historical data."""
import asyncio
import argparse

from trading.config.loader import load_config
from trading.data.manager import DataManager
from trading.backtest.engine import BacktestEngine
from trading.backtest.reporter import BacktestReporter


async def main():
    parser = argparse.ArgumentParser(description="Run backtest")
    parser.add_argument("--stock", type=str, required=True, help="Stock code (e.g., 600519.SH)")
    parser.add_argument("--start", type=str, default="20240101", help="Start date (YYYYMMDD)")
    parser.add_argument("--end", type=str, default="20241231", help="End date (YYYYMMDD)")
    parser.add_argument("--strategy", type=str, default="trend", choices=["trend", "short", "t_plus_zero"])
    parser.add_argument("--cash", type=float, default=100000.0, help="Initial cash")
    parser.add_argument("--config", type=str, default=None, help="Config file path")
    args = parser.parse_args()

    config = load_config(args.config)
    data_manager = DataManager(config.data)

    # Get historical data
    print(f"Fetching data for {args.stock} from {args.start} to {args.end}...")
    df = await data_manager.get_history_data(args.stock, "daily", args.start, args.end)

    if df.empty:
        print("No data found. Check stock code and date range.")
        return

    print(f"Got {len(df)} data points")

    # Run backtest
    engine = BacktestEngine(initial_cash=args.cash)
    engine.add_strategy(args.strategy, **getattr(config.strategy, args.strategy).model_dump())
    engine.add_data(df, args.stock)

    results = engine.run()

    # Generate report
    report = BacktestReporter.generate_report(results)
    print(report)


if __name__ == "__main__":
    asyncio.run(main())
