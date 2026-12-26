import random
from typing import Dict, Any, List

def generate_order_book(current_price: float, symbol: str) -> Dict[str, Any]:
    """
    Generates a realistic Level 2 market depth order book.
    Produces 5 bid tiers below market and 5 ask tiers above market,
    with volume accumulation and tight spreads.
    """
    price = round(float(current_price), 2)
    spread = round(max(0.01, price * 0.0005 + random.uniform(0.01, 0.04)), 2)
    
    bids: List[Dict[str, Any]] = []
    cum_bid_vol = 0
    bid_start = round(price - (spread / 2), 2)
    for i in range(5):
        tier_price = round(bid_start - (i * random.uniform(0.02, 0.10)), 2)
        qty = random.randint(100, 2500) * 10
        cum_bid_vol += qty
        bids.append({
            "price": tier_price,
            "quantity": qty,
            "total": cum_bid_vol
        })

    asks: List[Dict[str, Any]] = []
    cum_ask_vol = 0
    ask_start = round(price + (spread / 2), 2)
    for i in range(5):
        tier_price = round(ask_start + (i * random.uniform(0.02, 0.10)), 2)
        qty = random.randint(100, 2500) * 10
        cum_ask_vol += qty
        asks.append({
            "price": tier_price,
            "quantity": qty,
            "total": cum_ask_vol
        })

    max_vol = max(cum_bid_vol, cum_ask_vol) or 1
    for b in bids:
        b["depthPct"] = round((b["total"] / max_vol) * 100, 1)
    for a in asks:
        a["depthPct"] = round((a["total"] / max_vol) * 100, 1)

    return {
        "symbol": symbol,
        "spread": spread,
        "spreadPct": round((spread / price) * 100, 3) if price > 0 else 0,
        "bids": bids,
        "asks": asks,
        "totalBidVol": cum_bid_vol,
        "totalAskVol": cum_ask_vol
    }
