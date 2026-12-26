"""Real Black-Scholes option pricing, Greeks, and option chain generator."""

import math
import random
from datetime import datetime, timedelta, timezone


def _norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def _norm_pdf(x: float) -> float:
    return math.exp(-0.5 * x * x) / math.sqrt(2.0 * math.pi)


def black_scholes(
    spot: float,
    strike: float,
    time_to_expiry_years: float,
    risk_free_rate: float = 0.068,
    volatility: float = 0.16,
    option_type: str = "CE",
) -> dict:
    """Computes theoretical option price and Greeks (Delta, Gamma, Theta, Vega)."""
    T = max(time_to_expiry_years, 1 / 365.0)
    sigma = max(volatility, 0.05)
    S = max(spot, 0.01)
    K = max(strike, 0.01)
    r = risk_free_rate

    d1 = (math.log(S / K) + (r + 0.5 * sigma * sigma) * T) / (sigma * math.sqrt(T))
    d2 = d1 - sigma * math.sqrt(T)

    if option_type.upper() in ("CE", "CALL"):
        price = S * _norm_cdf(d1) - K * math.exp(-r * T) * _norm_cdf(d2)
        delta = _norm_cdf(d1)
        theta = (
            -(S * _norm_pdf(d1) * sigma) / (2 * math.sqrt(T))
            - r * K * math.exp(-r * T) * _norm_cdf(d2)
        ) / 365.0
    else:
        price = K * math.exp(-r * T) * _norm_cdf(-d2) - S * _norm_cdf(-d1)
        delta = _norm_cdf(d1) - 1.0
        theta = (
            -(S * _norm_pdf(d1) * sigma) / (2 * math.sqrt(T))
            + r * K * math.exp(-r * T) * _norm_cdf(-d2)
        ) / 365.0

    gamma = _norm_pdf(d1) / (S * sigma * math.sqrt(T))
    vega = S * _norm_pdf(d1) * math.sqrt(T) / 100.0

    return {
        "price": round(max(0.05, price), 2),
        "delta": round(delta, 4),
        "gamma": round(gamma, 6),
        "theta": round(theta, 2),
        "vega": round(vega, 2),
        "iv": round(sigma * 100, 2),
    }


def get_upcoming_expiries(count: int = 3) -> list[str]:
    """Returns next Thursday weekly/monthly expiry dates."""
    now = datetime.now(timezone.utc)
    days_ahead = (3 - now.weekday()) % 7
    if days_ahead == 0:
        days_ahead = 7
    first = now + timedelta(days=days_ahead)
    return [(first + timedelta(days=7 * i)).strftime("%Y-%m-%d") for i in range(count)]


def days_to_expiry(expiry_str: str) -> float:
    try:
        exp = datetime.strptime(expiry_str, "%Y-%m-%d").replace(tzinfo=timezone.utc)
        delta = (exp - datetime.now(timezone.utc)).total_seconds() / 86400.0
        return max(1.0, delta)
    except Exception:
        return 7.0


def generate_option_chain(
    symbol: str,
    spot: float,
    strike_step: float,
    lot_size: int,
    expiry: str,
    base_iv: float = 0.145,
) -> dict:
    """Generates a realistic 15-strike CE/PE option chain with smile IV & Open Interest."""
    dte = days_to_expiry(expiry)
    T = dte / 365.0
    atm_strike = round(spot / strike_step) * strike_step

    rng = random.Random(f"{symbol}-{expiry}")
    chain = []
    for offset in range(-7, 8):
        strike = round(atm_strike + offset * strike_step, 2)
        moneyness = abs(strike - spot) / max(spot, 1.0)
        # Volatility smile: higher IV further OTM
        smile_iv = base_iv + moneyness * 0.55 + (0.015 if strike < spot else 0.008)

        ce = black_scholes(spot, strike, T, volatility=smile_iv, option_type="CE")
        pe = black_scholes(spot, strike, T, volatility=smile_iv + 0.006, option_type="PE")

        # Realistic OI clustering near ATM and round numbers
        oi_factor = math.exp(-((offset) ** 2) / 14.0)
        ce_oi = int((85000 + rng.randint(10000, 120000)) * (0.4 + oi_factor * 1.4))
        pe_oi = int((90000 + rng.randint(10000, 120000)) * (0.4 + oi_factor * 1.4))
        # Slight put-call bias around support/resistance
        if offset > 0:
            ce_oi = int(ce_oi * 1.28)
        elif offset < 0:
            pe_oi = int(pe_oi * 1.28)

        ce_chg_pct = round(rng.uniform(-18.0, 22.0), 2)
        pe_chg_pct = round(rng.uniform(-18.0, 22.0), 2)

        chain.append({
            "strike": strike,
            "isATM": strike == atm_strike,
            "ce": {
                **ce,
                "oi": ce_oi,
                "oiChange": int(ce_oi * rng.uniform(-0.12, 0.24)),
                "volume": int(ce_oi * rng.uniform(0.35, 1.15)),
                "changePct": ce_chg_pct,
                "bid": round(max(0.05, ce["price"] - 0.15), 2),
                "ask": round(ce["price"] + 0.15, 2),
            },
            "pe": {
                **pe,
                "oi": pe_oi,
                "oiChange": int(pe_oi * rng.uniform(-0.12, 0.24)),
                "volume": int(pe_oi * rng.uniform(0.35, 1.15)),
                "changePct": pe_chg_pct,
                "bid": round(max(0.05, pe["price"] - 0.15), 2),
                "ask": round(pe["price"] + 0.15, 2),
            },
        })

    # Futures synthetic price with cost-of-carry
    fut_price = round(spot * math.exp(0.068 * T), 2)
    total_ce_oi = sum(r["ce"]["oi"] for r in chain)
    total_pe_oi = sum(r["pe"]["oi"] for r in chain)
    pcr = round(total_pe_oi / total_ce_oi, 2) if total_ce_oi > 0 else 1.0

    # Max pain strike (minimum payout across strikes)
    max_pain = atm_strike
    min_pain_val = float("inf")
    for s_row in chain:
        k = s_row["strike"]
        pain = 0.0
        for row in chain:
            pain += max(0.0, k - row["strike"]) * row["ce"]["oi"]
            pain += max(0.0, row["strike"] - k) * row["pe"]["oi"]
        if pain < min_pain_val:
            min_pain_val = pain
            max_pain = k

    return {
        "symbol": symbol,
        "spotPrice": round(spot, 2),
        "futuresPrice": fut_price,
        "strikeStep": strike_step,
        "lotSize": lot_size,
        "expiry": expiry,
        "expiries": get_upcoming_expiries(3),
        "daysToExpiry": round(dte, 1),
        "atmStrike": atm_strike,
        "pcr": pcr,
        "maxPain": max_pain,
        "totalCeOi": total_ce_oi,
        "totalPeOi": total_pe_oi,
        "chain": chain,
    }
