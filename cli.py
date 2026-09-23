#!/usr/bin/env python3
"""CLI entry point for earnings strangle analysis."""

import argparse
from esa import EarningsStrangleAnalyzer


def main():
    parser = argparse.ArgumentParser(description="Analyze earnings strangle opportunities")
    parser.add_argument("--tickers", nargs="+", required=True, help="Ticker symbols")
    parser.add_argument("--classic", action="store_true", help="Disable enhanced features (theta, IV crush, etc.)")

    args = parser.parse_args()

    analyzer = EarningsStrangleAnalyzer(
        args.tickers,
        enable_enhanced_features=not args.classic
    )
    results = analyzer.analyze_all()
    analyzer.print_summary(results)

# main
if __name__ == "__main__":
    main()
