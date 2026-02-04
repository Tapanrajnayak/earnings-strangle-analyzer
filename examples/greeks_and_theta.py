#!/usr/bin/env python3
"""Greeks calculation and theta decay profiling for a sample strangle."""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from models import OptionData, StranglePosition, OptionType, PositionType
from greeks import ThetaAnalyzer, calculate_strangle_greeks


def main():
    spot = 100.0
    put_strike = 95.0
    call_strike = 105.0
    days_to_expiry = 30

    put_option = OptionData(
        strike=put_strike, option_type=OptionType.PUT,
        bid=2.40, ask=2.60, mid=2.50, last=2.55,
        volume=150, open_interest=500, implied_volatility=0.35
    )
    call_option = OptionData(
        strike=call_strike, option_type=OptionType.CALL,
        bid=2.30, ask=2.50, mid=2.40, last=2.45,
        volume=200, open_interest=600, implied_volatility=0.33
    )
    strangle = StranglePosition(
        put_strike=put_strike, call_strike=call_strike,
        put_option=put_option, call_option=call_option,
        position_type=PositionType.LONG
    )

    # Position Greeks
    greeks = calculate_strangle_greeks(
        spot=spot, put_strike=put_strike, call_strike=call_strike,
        days_to_expiry=days_to_expiry,
        put_mid=put_option.mid, call_mid=call_option.mid,
        put_iv=put_option.implied_volatility, call_iv=call_option.implied_volatility,
        position_type="long"
    )

    print("GREEKS")
    print(f"  Delta: {greeks.total_delta:.3f} (near-neutral: {greeks.is_delta_neutral()})")
    print(f"  Gamma: {greeks.total_gamma:.4f}")
    print(f"  Theta: ${greeks.total_theta:.2f}/day")
    print(f"  Vega:  ${greeks.total_vega:.2f} per 1% IV change")

    # Theta profile
    analyzer = ThetaAnalyzer()
    profile = analyzer.analyze_theta_profile(
        strangle=strangle, spot=spot,
        days_to_expiry=days_to_expiry, expected_edge_pct=0.15
    )

    print(f"\nTHETA PROFILE")
    print(f"  Daily Decay: ${profile.daily_theta:.2f} ({profile.theta_pct:.2f}%)")
    if profile.breakeven_day:
        print(f"  Break-even Day: {profile.breakeven_day}")
    if profile.optimal_exit_day:
        print(f"  Optimal Exit: Day {profile.optimal_exit_day}")

    print(f"\nRecommendations:")
    for rec in profile.recommendations:
        print(f"  {rec}")


if __name__ == "__main__":
    main()
