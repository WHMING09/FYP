# src/backtesting/engine.py

import backtrader as bt
import yfinance as yf
import pandas as pd

from src.backtesting.strategy import MLSignalStrategy


def run_backtest(
    ticker: str,
    start: str,
    cash: float = 10_000,
    retrain_every: int = 20,
    n_days: int = 5,
) -> dict:
    """
    Run a historical backtest of the ML trading strategy.
    Includes Buy & Hold comparison for benchmarking.
    """

    # Download historical data
    df = yf.download(ticker, start=start, progress=False, auto_adjust=True)

    if df.empty or len(df) < 150:
        raise ValueError(
            f"Insufficient data for '{ticker}' from {start}. "
            f"Got {len(df)} rows, need at least 150."
        )

    # Flatten MultiIndex columns if needed
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)

    # ─────────────────────────────────────────
    # BUY & HOLD BENCHMARK
    # ─────────────────────────────────────────
    buy_hold_return_pct = (
        (df["Close"].iloc[-1] / df["Close"].iloc[0]) - 1
    ) * 100

    buy_hold_final = cash * (1 + buy_hold_return_pct / 100)

    # Backtrader data feed
    data = bt.feeds.PandasData(dataname=df)

    cerebro = bt.Cerebro()
    cerebro.adddata(data)

    cerebro.broker.setcash(cash)
    cerebro.broker.setcommission(commission=0.001)

    cerebro.addstrategy(
        MLSignalStrategy,
        retrain_every=retrain_every,
        n_days=n_days,
    )

    # Run backtest
    results = cerebro.run()
    strategy = results[0]

    final_value = round(cerebro.broker.getvalue(), 2)
    strategy_return_pct = round(((final_value - cash) / cash) * 100, 2)

    return {
        "start_cash": cash,

        "strategy_final_value": final_value,
        "strategy_return_pct": strategy_return_pct,

        "buy_hold_final_value": round(buy_hold_final, 2),
        "buy_hold_return_pct": round(buy_hold_return_pct, 2),

        "total_trades": len(strategy.trade_log),
        "trade_log": strategy.trade_log,
    }
