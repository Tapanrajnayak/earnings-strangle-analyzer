#!/usr/bin/env python3
"""
Enhanced Strangle Analysis Example

This example demonstrates how to use the new modular options_core library
to perform comprehensive strangle analysis with:
- Greeks and theta analysis
- IV crush prediction
- Spread quality evaluation
- Long vs short decision framework
"""

import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from models import OptionData, StranglePosition, OptionType, PositionType
from data_providers import YFinanceProvider
from greeks import ThetaAnalyzer, calculate_strangle_greeks
from volatility import IVCrushAnalyzer
from spreads import SpreadEvaluator
from strategies import PositionComparator


def analyze_earnings_strangle_example(ticker: str):
    """
    Complete example: Analyze a potential earnings strangle trade.

    This shows the full workflow for evaluating whether to trade a strangle
    and whether to go LONG or SHORT.
    """
    print("=" * 80)
    print("ENHANCED EARNINGS STRANGLE ANALYSIS")
    print("=" * 80)

    # Initialize components
    provider = YFinanceProvider()
    theta_analyzer = ThetaAnalyzer()
    iv_crush_analyzer = IVCrushAnalyzer(provider)
    spread_evaluator = SpreadEvaluator()
    position_comparator = PositionComparator()

    # Example ticker
    print(f"\nAnalyzing: {ticker}")

    # Get current price
    try:
        spot = provider.get_spot_price(ticker)
        print(f"Current Price: ${spot:.2f}")
    except Exception as e:
        print(f"Error getting spot price: {e}")
        return

    # Get earnings date
    earnings_date = provider.get_earnings_date(ticker)
    if earnings_date:
        print(f"Next Earnings: {earnings_date.strftime('%Y-%m-%d')}")
    else:
        print("Next Earnings: Not available")

    # Example strangle (you'd normally get this from option chains)
    # Let's create a sample 5% OTM strangle
    print("\n" + "-" * 80)
    print("EXAMPLE STRANGLE (5% OTM each side)")
    print("-" * 80)

    put_strike = spot * 0.95
    call_strike = spot * 1.05

    # Sample option data (in reality, fetch from option chain)
    put_option = OptionData(
        strike=put_strike,
        option_type=OptionType.PUT,
        bid=2.40,
        ask=2.60,
        mid=2.50,
        last=2.55,
        volume=150,
        open_interest=500,
        implied_volatility=0.35  # 35% IV
    )

    call_option = OptionData(
        strike=call_strike,
        option_type=OptionType.CALL,
        bid=2.30,
        ask=2.50,
        mid=2.40,
        last=2.45,
        volume=200,
        open_interest=600,
        implied_volatility=0.33  # 33% IV
    )

    strangle = StranglePosition(
        put_strike=put_strike,
        call_strike=call_strike,
        put_option=put_option,
        call_option=call_option,
        position_type=PositionType.LONG
    )

    print(f"Put Strike: ${put_strike:.2f} @ ${put_option.mid:.2f} (IV: {put_option.implied_volatility:.1%})")
    print(f"Call Strike: ${call_strike:.2f} @ ${call_option.mid:.2f} (IV: {call_option.implied_volatility:.1%})")
    print(f"Total Premium: ${strangle.total_premium:.2f}")
    print(f"Breakevens: ${strangle.put_breakeven:.2f} - ${strangle.call_breakeven:.2f}")

    # 1. GREEKS ANALYSIS
    print("\n" + "-" * 80)
    print("1. GREEKS & THETA ANALYSIS")
    print("-" * 80)

    days_to_expiry = 30
    position_greeks = calculate_strangle_greeks(
        spot=spot,
        put_strike=put_strike,
        call_strike=call_strike,
        days_to_expiry=days_to_expiry,
        put_mid=put_option.mid,
        call_mid=call_option.mid,
        put_iv=put_option.implied_volatility,
        call_iv=call_option.implied_volatility,
        position_type="long"
    )

    print(f"Delta: {position_greeks.total_delta:.3f} (near-neutral: {position_greeks.is_delta_neutral()})")
    print(f"Gamma: {position_greeks.total_gamma:.4f} (convexity)")
    print(f"Theta: ${position_greeks.total_theta:.2f} per day (time decay)")
    print(f"Vega: ${position_greeks.total_vega:.2f} per 1% IV change")

    # Detailed theta analysis
    theta_profile = theta_analyzer.analyze_theta_profile(
        strangle=strangle,
        spot=spot,
        days_to_expiry=days_to_expiry,
        expected_edge_pct=0.15  # Expecting 15% edge
    )

    print(f"\nTheta Profile:")
    print(f"  Daily Decay: ${theta_profile.daily_theta:.2f} ({theta_profile.theta_pct:.2f}% of position)")
    if theta_profile.breakeven_day:
        print(f"  Break-even Day: {theta_profile.breakeven_day}")
    if theta_profile.optimal_exit_day:
        print(f"  Optimal Exit: Day {theta_profile.optimal_exit_day}")

    print(f"\nTheta Recommendations:")
    for rec in theta_profile.recommendations:
        print(f"  {rec}")

    # 2. IV CRUSH ANALYSIS
    print("\n" + "-" * 80)
    print("2. IV CRUSH ANALYSIS")
    print("-" * 80)

    try:
        # Use average IV of both legs
        current_iv = (put_option.implied_volatility + call_option.implied_volatility) / 2
        iv_crush_forecast = iv_crush_analyzer.analyze_iv_crush(ticker, current_iv)

        print(f"Current IV: {iv_crush_forecast.current_iv:.1%}")
        print(f"Historical Average IV: {iv_crush_forecast.historical_average_iv:.1%}")
        print(f"IV Elevation: +{iv_crush_forecast.iv_elevation_pct:.1f}%")
        print(f"Expected Crush: {iv_crush_forecast.expected_crush_pct:.1%}")
        print(f"Predicted Post-IV: {iv_crush_forecast.predicted_post_iv:.1%}")
        print(f"Estimated Vega Loss: {iv_crush_forecast.vega_loss_estimate:.1%} of premium")
        print(f"\nTiming Recommendation:")
        print(f"  {iv_crush_forecast.timing_recommendation}")
    except Exception as e:
        print(f"Could not complete IV crush analysis: {e}")
        iv_crush_forecast = None

    # 3. SPREAD QUALITY ANALYSIS
    print("\n" + "-" * 80)
    print("3. SPREAD QUALITY ANALYSIS")
    print("-" * 80)

    contracts = 5  # Example position size
    spread_quality = spread_evaluator.evaluate_strangle(strangle, contracts=contracts)

    print(f"Overall Rating: {spread_quality.rating.upper()}")
    print(f"Max Spread: {spread_quality.spread_pct:.2f}%")
    print(f"Expected Slippage: ${spread_quality.expected_slippage:.2f} per contract")
    print(f"Total Slippage ({contracts} contracts): ${spread_quality.total_slippage:.2f}")
    print(f"Fill Probability at Mid: {spread_quality.fill_probability:.0%}")

    print(f"\nSpread Recommendations:")
    for rec in spread_quality.recommendations:
        print(f"  {rec}")

    # 4. LONG VS SHORT DECISION
    print("\n" + "-" * 80)
    print("4. LONG VS SHORT COMPARISON")
    print("-" * 80)

    comparison = position_comparator.compare_strategies(
        strangle=strangle,
        spot=spot,
        iv_crush_forecast=iv_crush_forecast,
        theta_profile=theta_profile,
        spread_quality=spread_quality,
        expected_move_pct=0.06,  # Example: expecting 6% move
        historical_earnings_vol=0.08  # Example: 8% historical avg
    )

    print(f"RECOMMENDATION: {comparison.recommendation}")
    print(f"Reason: {comparison.reason}")

    print(f"\nLONG Strangle Profile:")
    print(f"  Max Profit: {'Unlimited' if comparison.long_profile.max_profit == float('inf') else f'${comparison.long_profile.max_profit:.2f}'}")
    print(f"  Max Loss: ${comparison.long_profile.max_loss:.2f}")
    print(f"  Win Probability: {comparison.long_profile.profit_probability:.1%}")
    print(f"  Expected Value: ${comparison.long_profile.expected_value:.2f}")
    print(f"  Capital Required: ${comparison.long_profile.capital_required:.2f}")
    print(f"  Best Scenario: {comparison.long_profile.best_scenario}")

    print(f"\nSHORT Strangle Profile:")
    print(f"  Max Profit: ${comparison.short_profile.max_profit:.2f}")
    print(f"  Max Loss: {'Unlimited' if comparison.short_profile.max_loss == float('inf') else f'${comparison.short_profile.max_loss:.2f}'}")
    print(f"  Win Probability: {comparison.short_profile.profit_probability:.1%}")
    print(f"  Expected Value: ${comparison.short_profile.expected_value:.2f}")
    print(f"  Margin Required: ${comparison.short_profile.margin_required:.2f}")
    print(f"  Best Scenario: {comparison.short_profile.best_scenario}")

    if comparison.crossover_scenarios:
        print(f"\nCrossover Scenarios:")
        for scenario, description in comparison.crossover_scenarios.items():
            print(f"  {scenario}: {description}")

    # 5. FINAL SUMMARY
    print("\n" + "=" * 80)
    print("FINAL RECOMMENDATION SUMMARY")
    print("=" * 80)

    print(f"\nPosition: {comparison.recommendation} {ticker} ${put_strike:.0f}/{call_strike:.0f} Strangle")
    print(f"Contracts: {contracts}")
    print(f"Total Capital: ${comparison.long_profile.capital_required * contracts if comparison.recommendation == 'LONG' else comparison.short_profile.margin_required * contracts:.2f}")
    print(f"\nKey Factors:")
    print(f"  • {comparison.reason}")
    print(f"  • Daily theta: ${theta_profile.daily_theta * contracts:.2f}")
    print(f"  • Spread quality: {spread_quality.rating}")
    if iv_crush_forecast:
        print(f"  • IV elevation: +{iv_crush_forecast.iv_elevation_pct:.0f}%")

    print("\n" + "=" * 80)


def compare_multiple_expirations():
    """
    Example: Compare theta profiles across different expirations.

    Helps decide between weekly, bi-weekly, or monthly options.
    """
    print("\n\n" + "=" * 80)
    print("EXPIRATION COMPARISON EXAMPLE")
    print("=" * 80)

    # Sample strangle setup
    spot = 100
    put_strike = 95
    call_strike = 105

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

    analyzer = ThetaAnalyzer()
    expirations = [7, 14, 21, 30, 45]

    print("\nComparing theta profiles across expirations:\n")
    print(f"{'DTE':<6} {'Daily Theta':<15} {'Theta %':<12} {'Optimal Exit':<15}")
    print("-" * 60)

    profiles = analyzer.compare_expirations(strangle, spot, expirations)

    for days, profile in profiles.items():
        optimal = profile.optimal_exit_day if profile.optimal_exit_day else "N/A"
        print(f"{days:<6} ${profile.daily_theta:<14.2f} {profile.theta_pct:<11.2f}% Day {optimal}")

    print("\nInsight: Shorter expirations have higher theta % but lower absolute theta.")
    print("         Choose based on your timeframe and theta tolerance.")


if __name__ == "__main__":
    # Run main example
    analyze_earnings_strangle_example("ARM")

    # Run expiration comparison
    # compare_multiple_expirations()
