# earnings-strangle-analyzer

Evaluates earnings-based strangle options strategies. Automates strike selection, IV crush prediction, Greeks calculation, theta decay profiling, and entry timing signals.

Given a ticker approaching earnings, the tool answers: buy or sell premium, which strikes, when to enter, and when to exit.

## Install

```bash
cd ../python-options-core && pip install -e .
cd ../earnings-strangle-analyzer && pip install -e .
```

## Usage

### CLI

```bash
python cli.py --tickers AAPL
python cli.py --tickers AAPL MSFT GOOGL
python cli.py --tickers AAPL --classic   # disable enhanced features
```

### Python API

```python
from esa import EarningsStrangleAnalyzer

analyzer = EarningsStrangleAnalyzer(['AAPL'])
results = analyzer.analyze_all()
analyzer.print_summary(results)
```

### What It Computes

- Implied move from ATM straddle pricing
- IV crush forecast from historical earnings patterns
- Greeks (delta, gamma, theta, vega) for the position
- Theta decay profile with optimal exit day
- Spread quality and slippage estimates
- Monte Carlo simulation (30,000 paths)
- Recommendation: STRONG BUY / BUY / LONG / SHORT / WAIT / AVOID

## Project Structure

```
earnings-strangle-analyzer/
├── setup.py                              # Package setup (pip install -e .)
├── pyproject.toml                        # Build configuration
├── cli.py                                # CLI entry point
├── esa/                                  # Core package
│   ├── __init__.py                       # Public API exports
│   ├── analyzer.py                       # Main orchestrator
│   ├── volatility_analyzer.py            # Realized & implied vol
│   ├── timing_analyzer.py                # Entry timing signals
│   ├── monte_carlo.py                    # GBM simulation
│   └── strike_selector.py               # Implied-move strike selection
└── examples/
    ├── basic_analysis.py                 # Run analyzer on a ticker
    ├── greeks_and_theta.py               # Greeks + theta profiling
    ├── iv_crush.py                       # IV crush forecasting
    ├── spread_quality.py                 # Spread evaluation
    ├── long_vs_short.py                  # Strategy comparison
    └── expiration_comparison.py          # Multi-DTE theta comparison
```

## Examples

Each example is self-contained and demonstrates one feature:

```bash
python examples/basic_analysis.py          # Full analysis for a ticker
python examples/greeks_and_theta.py        # Greeks and theta decay
python examples/iv_crush.py               # IV crush prediction
python examples/spread_quality.py          # Spread quality rating
python examples/long_vs_short.py           # Long vs short decision
python examples/expiration_comparison.py   # Compare expirations
```

## Dependencies

- [python-options-core](https://github.com/Tapanrajnayak/python-options-core)
- numpy, pandas, scipy
- yfinance

## License

MIT
