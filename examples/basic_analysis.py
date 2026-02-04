#!/usr/bin/env python3
"""Basic usage: analyze a single ticker for earnings strangle opportunities."""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from esa import EarningsStrangleAnalyzer


def main():
    ticker = "ARM"
    analyzer = EarningsStrangleAnalyzer([ticker])
    results = analyzer.analyze_all()
    analyzer.print_summary(results)


if __name__ == "__main__":
    main()
