# earnings-strangle-analyzer

Evaluates earnings-based strangle options strategies. Automates strike selection, IV crush prediction, Greeks calculation, theta decay profiling, and entry timing signals.

Given a ticker approaching earnings, the tool answers: buy or sell premium, which strikes, when to enter, and when to exit.

## Install

Requires [python-options-core](https://github.com/Tapanrajnayak/python-options-core):

```bash
cd ../python-options-core && pip install -e .
pip install numpy pandas scipy yfinance
```

## Usage

### CLI

```bash
python strangle_analyzer.py --ticker AAPL
python strangle_analyzer.py --ticker AAPL MSFT GOOGL
```

### Python API

```python
from strangle_analyzer import EarningsStrangleAnalyzer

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
- Monte Carlo simulation (10,000 paths)
- Recommendation: STRONG BUY / BUY / WAIT / AVOID

## Project Structure

```
earnings-strangle-analyzer/
├── strangle_analyzer.py      # Main analyzer (CLI + library)
└── examples/
    └── strangle_analysis.py  # Detailed usage example
```

## Dependencies

- numpy, pandas, scipy
- yfinance
- python-options-core

## License

MIT
