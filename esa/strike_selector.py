"""Implied-move-based strike selection."""

from __future__ import annotations
import pandas as pd
from strike_selection import StrikeSelector


class ImpliedMoveStrikeSelector(StrikeSelector):
    """Select strikes based on multiples of implied move."""

    def __init__(self, multipliers: list[float] | None = None):
        self.multipliers = multipliers or [1.0, 1.5, 2.0]

    def select_strikes(self, spot: float, calls: pd.DataFrame, puts: pd.DataFrame, **kwargs) -> list[tuple[float, float]]:
        """
        Select strike pairs based on implied move multiples.

        Args:
            spot: Current spot price
            calls: Call option chain
            puts: Put option chain
            **kwargs: Must include 'implied_move'
        """
        implied_move = kwargs.get('implied_move', 0.05)

        # Filter for liquidity
        liquid_puts = puts[puts["openInterest"] > 10].copy()
        liquid_calls = calls[calls["openInterest"] > 10].copy()

        strike_pairs = []
        for mult in self.multipliers:
            move_dollars = spot * implied_move * mult
            put_target = spot - move_dollars
            call_target = spot + move_dollars

            # Find nearest strikes
            put_strike = self._find_nearest_strike(liquid_puts, put_target, "put")
            call_strike = self._find_nearest_strike(liquid_calls, call_target, "call")

            if put_strike and call_strike and put_strike < call_strike:
                strike_pairs.append((put_strike, call_strike))

        return strike_pairs
