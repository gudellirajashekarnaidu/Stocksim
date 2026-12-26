import asyncio
import logging
import math
import random
from datetime import datetime, timezone
from app.core.database import get_database
from app.sockets import broadcast_price_update, broadcast_news_event, broadcast_index_update, broadcast_mf_nav_update
from app.services.order_engine import process_pending_orders_and_alerts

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
tick_counter = 0

def gbm_step(s: float, vol: float, dt: float = 1 / 78) -> float:
    drift = 0.00012
    shock = (random.random() * 2 - 1) * math.sqrt(dt) * vol
    return max(0.50, s * math.exp((drift - 0.5 * vol * vol) * dt + shock))

def check_news_event(stock_id: str) -> dict | None:
    now = datetime.now(timezone.utc).timestamp()
    last = stock_news_cooldown.get(stock_id, 0)
    # 2.5% chance per tick with 45s cooldown
    if (now - last > 45) and random.random() < 0.025:
        stock_news_cooldown[stock_id] = now
        return random.choice(NEWS_EVENTS)
    return None

async def run_simulation_tick():
    db = get_database()
    if db is None:
        return

    try:
        stocks = await db.stocks.find({}, {"_id": 1, "symbol": 1, "companyName": 1, "currentPrice": 1, "previousPrice": 1, "sector": 1, "currency": 1, "dailyHigh": 1, "dailyLow": 1, "weekHigh52": 1, "weekLow52": 1, "volume": 1}).to_list(100)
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
            
            # Check news event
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
            w52_high = max(stock.get("weekHigh52", new_price) or new_price, new_price)
            w52_low = min(stock.get("weekLow52", new_price) or new_price, new_price)
            curr_vol = stock.get("volume", 0) + random.randint(1500, 18000)
            currency = stock.get("currency", "USD")

            # Update DB with history slice
            await db.stocks.update_one(
                {"_id": stock["_id"]},
                {
                    "$set": {
                        "currentPrice": new_price,
                        "priceChange": price_change,
                        "percentageChange": pct_change,
                        "dailyHigh": d_high,
                        "dailyLow": d_low,
                        "weekHigh52": w52_high,
                        "weekLow52": w52_low,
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
                            "$slice": -120  # Keep last 120 points
                        }
                    }
                }
            )

            payload = {
                "_id": stock_id,
                "symbol": symbol,
                "companyName": stock.get("companyName", ""),
                "currency": currency,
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

        # Trigger Limit orders & Price alerts engine
        if stock_updates_map:
            await process_pending_orders_and_alerts(stock_updates_map)

        # Tick Market Indices & Commodities
        indices = await db.indices.find({}).to_list(50)
        for idx in indices:
            vol = 0.0085 if idx.get("type") == "INDEX" else 0.014
            new_p = round(gbm_step(idx["price"], vol), 2)
            prev = idx.get("previousClose", new_p)
            chg = round(new_p - prev, 2)
            pct = round((chg / prev * 100), 2) if prev > 0 else 0.0
            await db.indices.update_one(
                {"_id": idx["_id"]},
                {"$set": {"price": new_p, "change": chg, "pctChange": pct, "updatedAt": now}}
            )
            await broadcast_index_update({
                "_id": str(idx["_id"]),
                "symbol": idx["symbol"],
                "name": idx["name"],
                "type": idx.get("type", "INDEX"),
                "price": new_p,
                "previousClose": prev,
                "change": chg,
                "pctChange": pct,
                "currency": idx.get("currency", "INR"),
            })

        # Smooth Mutual Fund NAV updates every 3rd tick
        global tick_counter
        tick_counter += 1
        if tick_counter % 3 == 0:
            funds = await db.mutual_funds.find({}, {"code": 1, "nav": 1, "previousNav": 1, "returns": 1}).to_list(100)
            for mf in funds:
                step = gbm_step(mf["nav"], 0.0035)
                new_nav = round(step, 2)
                prev_nav = mf.get("previousNav", new_nav)
                d1 = round(((new_nav - prev_nav) / prev_nav * 100), 2) if prev_nav > 0 else 0.0
                await db.mutual_funds.update_one(
                    {"_id": mf["_id"]},
                    {"$set": {"nav": new_nav, "returns.d1": d1, "updatedAt": now}}
                )
                await broadcast_mf_nav_update({"code": mf["code"], "nav": new_nav, "d1": d1})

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
