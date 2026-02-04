#!/usr/bin/env python3
"""Compare theta profiles across different expirations."""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from models import OptionData, StranglePosition, OptionType, PositionType
from greeks import ThetaAnalyzer


def main():
    spot = 100.0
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

    analyzer = ThetaAnalyzer()
    expirations = [7, 14, 21, 30, 45]
    profiles = analyzer.compare_expirations(strangle, spot, expirations)

    print(f"{'DTE':<6} {'Daily Theta':<15} {'Theta %':<12} {'Optimal Exit':<15}")
    print("-" * 50)
    for days, profile in profiles.items():
        optimal = profile.optimal_exit_day if profile.optimal_exit_day else "N/A"
        print(f"{days:<6} ${profile.daily_theta:<14.2f} {profile.theta_pct:<11.2f}% Day {optimal}")

    print("\nShorter expirations have higher theta % but lower absolute theta.")


if __name__ == "__main__":
    main()
