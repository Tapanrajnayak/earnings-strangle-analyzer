"""Realized and implied volatility analysis."""

import math
import pandas as pd
from data_providers import MarketDataProvider


class VolatilityAnalyzer:
    """Analyzes realized and implied volatility."""

    def __init__(self, provider: MarketDataProvider):
        self.provider = provider

    def calculate_realized_vol(self, ticker: str) -> float:
        """Calculate annualized realized volatility."""
        try:
            hist = self.provider.get_historical_prices(ticker, period="3mo")
            if hist.empty:
                return 0.30

            returns = hist.pct_change().dropna()
            daily_vol = returns.std()
            annual_vol = daily_vol * math.sqrt(252)
            return float(annual_vol)
        except Exception:
            return 0.30  # Default fallback

    def calculate_implied_move(self, calls: pd.DataFrame, puts: pd.DataFrame, spot: float) -> float:
        """Calculate implied move from ATM straddle."""
        # Find ATM strikes
        atm_call = calls.iloc[(calls["strike"] - spot).abs().argsort()[:1]]
        atm_put = puts.iloc[(puts["strike"] - spot).abs().argsort()[:1]]

        if atm_call.empty or atm_put.empty:
            return 0.05

        # Straddle price
        call_mid = (atm_call["bid"].iloc[0] + atm_call["ask"].iloc[0]) / 2
        put_mid = (atm_put["bid"].iloc[0] + atm_put["ask"].iloc[0]) / 2
        straddle = call_mid + put_mid

        return straddle / spot

    def get_historical_earnings_moves(self, ticker: str, quarters: int = 4) -> float:
        """Get average historical earnings move."""
        try:
            earnings_history = self.provider.get_earnings_history(ticker, quarters)
            if earnings_history:
                moves = [abs(move) for _, move in earnings_history]
                return sum(moves) / len(moves) if moves else 0.05
            return 0.05
        except Exception:
            return 0.05
