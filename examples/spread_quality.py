#!/usr/bin/env python3
"""Spread quality evaluation for a strangle position."""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from models import OptionData, StranglePosition, OptionType, PositionType
from spreads import SpreadEvaluator


def main():
    put_option = OptionData(
        strike=95.0, option_type=OptionType.PUT,
        bid=2.40, ask=2.60, mid=2.50, last=2.55,
        volume=150, open_interest=500, implied_volatility=0.35
    )
    call_option = OptionData(
        strike=105.0, option_type=OptionType.CALL,
        bid=2.30, ask=2.50, mid=2.40, last=2.45,
        volume=200, open_interest=600, implied_volatility=0.33
    )
    strangle = StranglePosition(
        put_strike=95.0, call_strike=105.0,
        put_option=put_option, call_option=call_option,
        position_type=PositionType.LONG
    )

    contracts = 5
    evaluator = SpreadEvaluator()
    quality = evaluator.evaluate_strangle(strangle, contracts=contracts)

    print("SPREAD QUALITY")
    print(f"  Rating:           {quality.rating.upper()}")
    print(f"  Max Spread:       {quality.spread_pct:.2f}%")
    print(f"  Slippage/contract: ${quality.expected_slippage:.2f}")
    print(f"  Total Slippage:   ${quality.total_slippage:.2f} ({contracts} contracts)")
    print(f"  Fill Probability: {quality.fill_probability:.0%}")

    print(f"\nRecommendations:")
    for rec in quality.recommendations:
        print(f"  {rec}")


if __name__ == "__main__":
    main()
