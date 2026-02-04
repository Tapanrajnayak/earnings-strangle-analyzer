#!/usr/bin/env python3
"""Long vs short strategy comparison for an earnings strangle."""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from models import OptionData, StranglePosition, OptionType, PositionType
from data_providers import YFinanceProvider
from greeks import ThetaAnalyzer
from volatility import IVCrushAnalyzer
from spreads import SpreadEvaluator
from strategies import PositionComparator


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

    # Build inputs
    provider = YFinanceProvider()
    theta_profile = ThetaAnalyzer().analyze_theta_profile(
        strangle=strangle, spot=spot, days_to_expiry=30, expected_edge_pct=0.15
    )
    avg_iv = (put_option.implied_volatility + call_option.implied_volatility) / 2
    iv_forecast = IVCrushAnalyzer(provider).analyze_iv_crush("ARM", avg_iv)
    spread_quality = SpreadEvaluator().evaluate_strangle(strangle, contracts=5)

    # Compare
    comparator = PositionComparator()
    comparison = comparator.compare_strategies(
        strangle=strangle, spot=spot,
        iv_crush_forecast=iv_forecast,
        theta_profile=theta_profile,
        spread_quality=spread_quality,
        expected_move_pct=0.06,
        historical_earnings_vol=0.08
    )

    print(f"RECOMMENDATION: {comparison.recommendation}")
    print(f"Reason: {comparison.reason}")

    for label, profile in [("LONG", comparison.long_profile), ("SHORT", comparison.short_profile)]:
        max_p = "Unlimited" if profile.max_profit == float('inf') else f"${profile.max_profit:.2f}"
        max_l = "Unlimited" if profile.max_loss == float('inf') else f"${profile.max_loss:.2f}"
        print(f"\n{label} Profile:")
        print(f"  Max Profit: {max_p}")
        print(f"  Max Loss:   {max_l}")
        print(f"  Win Prob:   {profile.profit_probability:.1%}")
        print(f"  EV:         ${profile.expected_value:.2f}")

    if comparison.crossover_scenarios:
        print(f"\nCrossover Scenarios:")
        for scenario, desc in comparison.crossover_scenarios.items():
            print(f"  {scenario}: {desc}")


if __name__ == "__main__":
    main()
