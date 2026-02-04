#!/usr/bin/env python3
"""IV crush forecasting for an earnings event."""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from data_providers import YFinanceProvider
from volatility import IVCrushAnalyzer


def main():
    ticker = "ARM"
    provider = YFinanceProvider()
    analyzer = IVCrushAnalyzer(provider)

    current_iv = 0.34  # average IV across legs
    forecast = analyzer.analyze_iv_crush(ticker, current_iv)

    print("IV CRUSH FORECAST")
    print(f"  Current IV:        {forecast.current_iv:.1%}")
    print(f"  Historical Avg IV: {forecast.historical_average_iv:.1%}")
    print(f"  IV Elevation:      +{forecast.iv_elevation_pct:.1f}%")
    print(f"  Expected Crush:    {forecast.expected_crush_pct:.1%}")
    print(f"  Predicted Post-IV: {forecast.predicted_post_iv:.1%}")
    print(f"  Vega Loss:         {forecast.vega_loss_estimate:.1%} of premium")
    print(f"\n  Timing: {forecast.timing_recommendation}")


if __name__ == "__main__":
    main()
