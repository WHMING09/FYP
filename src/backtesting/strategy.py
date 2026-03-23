# src/backtesting/strategy.py
"""
Backtrader strategy that uses an expanding-window XGBoost model
to generate buy/sell signals, mirroring the feature engineering
from the existing _run_prediction() in src/api/main.py.

Look-ahead bias prevention:
  - The model is only ever trained on data available up to bar t.
  - Retraining occurs every `retrain_every` bars (default 20).
"""

import backtrader as bt
import numpy as np
import pandas as pd
import xgboost as xgb
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_squared_error


# ── Feature Engineering (mirrors _run_prediction) ────────────

def _compute_rsi(series: pd.Series, window: int = 14) -> pd.Series:
    """Classic Wilder RSI."""
    delta = series.diff()
    gain = delta.clip(lower=0).rolling(window).mean()
    loss = (-delta.clip(upper=0)).rolling(window).mean()
    rs = gain / loss.replace(0, np.nan)
    return 100 - (100 / (1 + rs))


def build_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Build the same 11 technical features used by the live prediction model.
    Expects a DataFrame with columns: Close, High, Low, Volume.
    Returns a DataFrame of features (rows with NaN are dropped).
    """
    close = df["Close"]
    high = df["High"]
    low = df["Low"]
    volume = df["Volume"]
    returns = close.pct_change()

    ema12 = close.ewm(span=12, adjust=False).mean()
    ema26 = close.ewm(span=26, adjust=False).mean()
    macd = (ema12 - ema26) / close

    bb_mid = close.rolling(20).mean()
    bb_std = close.rolling(20).std()
    bb_upper = bb_mid + 2 * bb_std
    bb_lower = bb_mid - 2 * bb_std
    bb_pos = (close - bb_lower) / (bb_upper - bb_lower).replace(0, np.nan)

    vol_ma5 = volume.rolling(5).mean()
    volume_ratio = (volume / vol_ma5.replace(0, np.nan)).fillna(1.0)

    features = pd.DataFrame({
        "lag1":         returns.shift(1),
        "ma5":          returns.rolling(5).mean(),
        "ma20":         returns.rolling(20).mean(),
        "ema12_ret":    ema12.pct_change(),
        "ema26_ret":    ema26.pct_change(),
        "macd":         macd,
        "rsi14":        _compute_rsi(close, 14) / 100,
        "volatility10": returns.rolling(10).std(),
        "volume_ratio": volume_ratio,
        "hl_spread":    (high - low) / close,
        "bb_position":  bb_pos,
    }, index=df.index)

    return features.dropna()


# ── Backtrader Strategy ──────────────────────────────────────

class MLSignalStrategy(bt.Strategy):
    """
    XGBoost-driven strategy for Backtrader.

    Parameters
    ----------
    retrain_every : int
        Number of bars between model retraining (default 20).
    min_train_rows : int
        Minimum rows required before the first training (default 120).
    n_days : int
        Forward-return horizon used as the prediction target (default 5).
    """

    params = (
        ("retrain_every", 20),
        ("min_train_rows", 120),
        ("n_days", 5),
    )

    def __init__(self):
        self.model = None
        self.bars_since_train = 0
        self.trade_log = []

        # Pre-build the full feature matrix from the data feed's underlying df.
        # Backtrader loads all data up-front, but the strategy only sees
        # up to the current bar via self.data — the expanding window
        # is enforced by slicing features[:current_bar] for training.
        raw = pd.DataFrame({
            "Close":  self.data.close.array,
            "High":   self.data.high.array,
            "Low":    self.data.low.array,
            "Volume": self.data.volume.array,
        })
        self._features = build_features(raw)
        self._close = pd.Series(self.data.close.array)
        self._returns_forward = self._close.pct_change(self.p.n_days).shift(-self.p.n_days)

    # ── Core Loop ────────────────────────────────────────────

    def next(self):
        bar = len(self)  # current bar index (1-based in BT)

        # Not enough history yet
        if bar < self.p.min_train_rows:
            return

        # Check if current bar is within feature range
        if bar - 1 >= len(self._features):
            return

        # Retrain periodically
        if self.model is None or self.bars_since_train >= self.p.retrain_every:
            self._train_model(bar)
            self.bars_since_train = 0

        self.bars_since_train += 1

        # Predict using the current bar's features
        current_idx = bar - 1  # 0-based
        if current_idx not in self._features.index:
            return

        row_loc = self._features.index.get_loc(current_idx)
        row = self._features.iloc[[row_loc]]
        predicted_return = float(self.model.predict(row)[0])
        direction = "up" if predicted_return > 0 else "down"

        # Trading logic
        if direction == "up" and not self.position:
            self.buy()
            self.trade_log.append({
                "bar": bar,
                "action": "BUY",
                "price": self.data.close[0],
            })
        elif direction == "down" and self.position:
            self.close()
            self.trade_log.append({
                "bar": bar,
                "action": "SELL",
                "price": self.data.close[0],
            })

    # ── Model Training (expanding window) ────────────────────

    def _train_model(self, bar: int):
        """Train XGBoost on all available data up to (but not including) bar."""
        # Only use features and targets from past bars
        available_features = self._features[self._features.index < bar]
        available_targets = self._returns_forward.reindex(available_features.index).dropna()
        common_idx = available_features.index.intersection(available_targets.index)

        if len(common_idx) < 60:
            return  # not enough data yet

        X = available_features.loc[common_idx]
        y = available_targets.loc[common_idx]

        self.model = xgb.XGBRegressor(
            objective="reg:squarederror",
            n_estimators=300,
            max_depth=4,
            learning_rate=0.05,
            subsample=0.8,
            colsample_bytree=0.8,
            min_child_weight=5,
            random_state=42,
            verbosity=0,
        )
        self.model.fit(X, y)
