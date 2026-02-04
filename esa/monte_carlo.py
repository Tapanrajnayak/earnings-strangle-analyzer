"""Monte Carlo simulation for strangle P&L."""

import math
import numpy as np
from models import StranglePosition


class MonteCarloSimulator:
    """Simulates option outcomes using geometric Brownian motion."""

    def __init__(self, n_sims: int = 30000):
        self.n_sims = n_sims

    def simulate_strangle_pnl(
        self,
        spot: float,
        strangle: StranglePosition,
        annual_vol: float,
        days: int,
        position_type: str = "long"
    ) -> dict:
        """Simulate P&L distribution for strangle."""
        T = max(days / 252.0, 1/252.0)
        sigma_T = annual_vol * math.sqrt(T)
        drift = -0.5 * annual_vol**2 * T

        Z = np.random.normal(size=self.n_sims)
        ST = spot * np.exp(drift + sigma_T * Z)

        # Calculate payoffs
        call_payoff = np.maximum(ST - strangle.call_strike, 0.0)
        put_payoff = np.maximum(strangle.put_strike - ST, 0.0)
        total_payoff = call_payoff + put_payoff

        premium = strangle.total_premium

        if position_type == "long":
            pnl = total_payoff - premium
        else:
            pnl = premium - total_payoff

        return {
            "prob_profit": float((pnl > 0).mean()),
            "mean_pnl": float(pnl.mean()),
            "median_pnl": float(np.median(pnl)),
            "std_pnl": float(pnl.std()),
            "max_gain": float(pnl.max()),
            "max_loss": float(pnl.min()),
            "pct_5": float(np.percentile(pnl, 5)),
            "pct_25": float(np.percentile(pnl, 25)),
            "pct_75": float(np.percentile(pnl, 75)),
            "pct_95": float(np.percentile(pnl, 95)),
            "breakeven_up": strangle.call_strike + premium,
            "breakeven_down": strangle.put_strike - premium
        }
