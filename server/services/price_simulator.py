import asyncio
import logging
import math
import random
from datetime import datetime, timezone
from config.db import get_database
from sockets import broadcast_price_update, broadcast_news_event
from services.order_engine import process_pending_orders_and_alerts

logger = logging.getLogger("stocksim.simulator")

SECTOR_VOLATILITY = {
    "Technology": 0.019,
    "Automotive": 0.026,
    "Financial": 0.012,
    "Entertainment": 0.021,
    "Consumer Discretionary": 0.016,
    "Consumer Staples": 0.009,
    "Healthcare": 0.014,
    "Energy": 0.023,
    "Default": 0.017
}

NEWS_EVENTS = [
    {"headline": "🚀 Q3 Earnings beat Wall Street consensus by 18%", "impact": 0.045},
    {"headline": "📉 Regulatory inquiry initiated into supply contracts", "impact": -0.052},
    {"headline": "🤖 Breakthrough Enterprise AI integration unveiled", "impact": 0.068},
    {"headline": "🤝 Strategic mega-merger talks announced", "impact": 0.075},
    {"headline": "⚠️ Logistics bottleneck impacts international shipments", "impact": -0.038},
    {"headline": "💰 Board approves $15B accelerated share repurchase plan", "impact": 0.042},
    {"headline": "⚡ Massive energy efficiency patent approved by regulators", "impact": 0.055},
    {"headline": "📊 Tier-1 Investment Bank upgrades rating to Strong Buy", "impact": 0.034},
    {"headline": "🔻 Margin compression warnings issued for upcoming quarter", "impact": -0.041},
    {"headline": "🌐 Landmark multi-year cloud contract signed", "impact": 0.051}
]

stock_news_cooldown = {}

def gbm_step(s: float, vol: float, dt: float = 1 / 78) -> float:
    drift = 0.00012
    shock = (random.random() * 2 - 1) * math.sqrt(dt) * vol
    return max(0.50, s * math.exp((drift - 0.5 * vol * vol) * dt + shock))

def check_news_event(stock_id: str) -> dict | None:
    now = datetime.now(timezone.utc).timestamp()
    last = stock_news_cooldown.get(stock_id, 0)
    if (now - last > 45) and random.random() < 0.025:
        stock_news_cooldown[stock_id] = now
        return random.choice(NEWS_EVENTS)
    return None

async def run_simulation_tick():
    db = get_database()
    if db is None:
        return

    try:
        stocks = await db.stocks.find({}, {"_id": 1, "symbol": 1, "companyName": 1, "currentPrice": 1, "previousPrice": 1, "sector": 1, "dailyHigh": 1, "dailyLow": 1, "volume": 1}).to_list(100)
        if not stocks:
            return

        stock_updates_map = {}
        now = datetime.now(timezone.utc)

        for stock in stocks:
            stock_id = str(stock["_id"])
            symbol = stock["symbol"]
            curr_price = stock["currentPrice"]
            prev_price = stock.get("previousPrice", curr_price)
            sector = stock.get("sector", "Default")
            vol = SECTOR_VOLATILITY.get(sector, SECTOR_VOLATILITY["Default"])

            new_price = round(gbm_step(curr_price, vol), 2)
            
            news = check_news_event(stock_id)
            if news:
                new_price = round(new_price * (1 + news["impact"]), 2)
                await broadcast_news_event({
                    "headline": news["headline"],
                    "symbol": symbol,
                    "impact": news["impact"]
                })

            price_change = round(new_price - prev_price, 2)
            pct_change = round((price_change / prev_price * 100), 2) if prev_price > 0 else 0.0
            
            d_high = max(stock.get("dailyHigh", new_price) or new_price, new_price)
            d_low = min(stock.get("dailyLow", new_price) or new_price, new_price)
            curr_vol = stock.get("volume", 0) + random.randint(1500, 18000)

            await db.stocks.update_one(
                {"_id": stock["_id"]},
                {
                    "$set": {
                        "currentPrice": new_price,
                        "priceChange": price_change,
                        "percentageChange": pct_change,
                        "dailyHigh": d_high,
                        "dailyLow": d_low,
                        "volume": curr_vol,
                        "updatedAt": now
                    },
                    "$push": {
                        "historicalPrices": {
                            "$each": [{
                                "date": now,
                                "price": new_price,
                                "open": curr_price,
                                "high": max(curr_price, new_price),
                                "low": min(curr_price, new_price),
                                "close": new_price,
                                "volume": random.randint(10000, 250000)
                            }],
                            "$slice": -120
                        }
                    }
                }
            )

            payload = {
                "_id": stock_id,
                "symbol": symbol,
                "companyName": stock.get("companyName", ""),
                "currentPrice": new_price,
                "priceChange": price_change,
                "percentageChange": pct_change,
                "previousPrice": prev_price,
                "dailyHigh": d_high,
                "dailyLow": d_low,
                "volume": curr_vol
            }

            stock_updates_map[stock_id] = payload
            await broadcast_price_update(payload)

        if stock_updates_map:
            await process_pending_orders_and_alerts(stock_updates_map)

    except Exception as e:
        logger.error(f"Error in simulation tick: {e}")

async def start_simulator_task(interval_seconds: float = 6.0):
    logger.info(f"⚡ Python Market Simulator active (Tick: {interval_seconds}s)")
    while True:
        try:
            await run_simulation_tick()
        except Exception as e:
            logger.error(f"Simulator loop error: {e}")
        await asyncio.sleep(interval_seconds)
