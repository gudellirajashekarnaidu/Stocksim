import numpy as np
import pandas as pd
from typing import List, Dict, Any

def calculate_sma(prices: List[float], window: int = 20) -> List[Any]:
    if len(prices) < window:
        return [None] * len(prices)
    series = pd.Series(prices)
    sma = series.rolling(window=window).mean().tolist()
    return [None if np.isnan(x) else round(float(x), 2) for x in sma]

def calculate_rsi(prices: List[float], period: int = 14) -> List[Any]:
    if len(prices) <= period:
        return [None] * len(prices)
    
    series = pd.Series(prices)
    delta = series.diff()
    
    gain = delta.where(delta > 0, 0.0)
    loss = -delta.where(delta < 0, 0.0)
    
    avg_gain = gain.rolling(window=period, min_periods=period).mean()
    avg_loss = loss.rolling(window=period, min_periods=period).mean()
    
    rs = avg_gain / avg_loss
    rsi = 100 - (100 / (1 + rs))
    
    res = []
    for val in rsi:
        if np.isnan(val):
            res.append(None)
        else:
            res.append(round(float(val), 2))
    return res

def calculate_bollinger_bands(prices: List[float], window: int = 20, num_std: float = 2.0) -> Dict[str, List[Any]]:
    if len(prices) < window:
        empty = [None] * len(prices)
        return {"upper": empty, "middle": empty, "lower": empty}
    
    series = pd.Series(prices)
    rolling_mean = series.rolling(window=window).mean()
    rolling_std = series.rolling(window=window).std()
    
    upper = (rolling_mean + (rolling_std * num_std)).tolist()
    lower = (rolling_mean - (rolling_std * num_std)).tolist()
    middle = rolling_mean.tolist()
    
    def clean(vals):
        return [None if np.isnan(v) else round(float(v), 2) for v in vals]
    
    return {
        "upper": clean(upper),
        "middle": clean(middle),
        "lower": clean(lower)
    }

def generate_ohlcv_from_history(historical_prices: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Converts price points into realistic OHLCV candles."""
    candles = []
    for idx, item in enumerate(historical_prices):
        price = float(item.get("price", 100.0))
        # If open/high/low/close are already present, keep them
        if "open" in item and item["open"]:
            candles.append({
                "date": item["date"],
                "open": round(item["open"], 2),
                "high": round(item["high"], 2),
                "low": round(item["low"], 2),
                "close": round(item["close"], 2),
                "volume": int(item.get("volume", 1500000))
            })
            continue

        prev_price = float(historical_prices[idx - 1].get("price", price)) if idx > 0 else price * 0.99
        open_price = prev_price
        close_price = price
        high_price = max(open_price, close_price) * (1 + (np.random.random() * 0.015))
        low_price = min(open_price, close_price) * (1 - (np.random.random() * 0.015))
        vol = int(np.random.randint(500000, 5000000))

        candles.append({
            "date": item["date"],
            "open": round(open_price, 2),
            "high": round(high_price, 2),
            "low": round(low_price, 2),
            "close": round(close_price, 2),
            "volume": vol
        })
    return candles

def compute_stock_analytics(stock: Dict[str, Any]) -> Dict[str, Any]:
    """Computes technical indicator summary and Wall Street analyst ratings."""
    history = stock.get("historicalPrices", [])
    prices = [h["price"] for h in history if "price" in h]
    
    if not prices:
        prices = [stock.get("currentPrice", 100.0)]
    
    current_price = stock.get("currentPrice", prices[-1])
    rsi_list = calculate_rsi(prices, 14)
    latest_rsi = rsi_list[-1] if (rsi_list and rsi_list[-1] is not None) else 50.0
    
    sma_20 = calculate_sma(prices, 20)
    latest_sma20 = sma_20[-1] if (sma_20 and sma_20[-1] is not None) else current_price
    
    sma_50 = calculate_sma(prices, 50)
    latest_sma50 = sma_50[-1] if (sma_50 and sma_50[-1] is not None) else current_price

    bb = calculate_bollinger_bands(prices, 20)
    bb_upper = bb["upper"][-1] if (bb["upper"] and bb["upper"][-1] is not None) else current_price * 1.05
    bb_lower = bb["lower"][-1] if (bb["lower"] and bb["lower"][-1] is not None) else current_price * 0.95

    # Technical signals
    if latest_rsi > 70:
        rsi_signal = "Overbought (Bearish)"
    elif latest_rsi < 30:
        rsi_signal = "Oversold (Bullish)"
    else:
        rsi_signal = "Neutral"
        
    trend_signal = "Bullish Uptrend" if current_price >= latest_sma20 else "Bearish Downtrend"

    # Simulated Wall Street Analyst Price Targets & Ratings
    hash_seed = sum(ord(c) for c in stock.get("symbol", "AAPL"))
    np.random.seed(hash_seed % 10000)
    
    bear_target = round(current_price * (0.80 + (np.random.random() * 0.10)), 2)
    median_target = round(current_price * (1.05 + (np.random.random() * 0.15)), 2)
    bull_target = round(current_price * (1.20 + (np.random.random() * 0.20)), 2)
    
    buy_pct = int(np.random.randint(55, 88))
    hold_pct = int(np.random.randint(8, 100 - buy_pct))
    sell_pct = 100 - buy_pct - hold_pct

    consensus = "Strong Buy" if buy_pct > 70 else ("Moderate Buy" if buy_pct > 50 else "Hold")

    return {
        "rsi": latest_rsi,
        "rsi_signal": rsi_signal,
        "sma20": latest_sma20,
        "sma50": latest_sma50,
        "trend_signal": trend_signal,
        "bb_upper": bb_upper,
        "bb_lower": bb_lower,
        "analyst": {
            "consensus": consensus,
            "buy_pct": buy_pct,
            "hold_pct": hold_pct,
            "sell_pct": sell_pct,
            "price_targets": {
                "low": bear_target,
                "median": median_target,
                "high": bull_target
            }
        }
    }
