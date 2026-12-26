import asyncio
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.core.database import connect_db, close_db, get_database
from app.services.seeder import seed_database_if_needed
from app.services.indicators import compute_stock_analytics, generate_ohlcv_from_history
from app.services.order_book import generate_order_book

async def test():
    print("Testing MongoDB connection...")
    await connect_db()
    db = get_database()
    print("Seeding test...")
    await seed_database_if_needed()
    
    stock = await db.stocks.find_one({"symbol": "AAPL"})
    assert stock is not None, "AAPL stock not found"
    print(f"Found stock: {stock['symbol']}, Price: ${stock['currentPrice']}")
    
    # Test indicators
    analytics = compute_stock_analytics(stock)
    print(f"Analytics RSI: {analytics['rsi']}, Signal: {analytics['rsi_signal']}")
    print(f"Analyst Consensus: {analytics['analyst']['consensus']}, Target: ${analytics['analyst']['price_targets']['median']}")
    
    # Test order book
    ob = generate_order_book(stock['currentPrice'], stock['symbol'])
    print(f"Order book bids: {len(ob['bids'])}, asks: {len(ob['asks'])}, Spread: ${ob['spread']}")
    
    # Test OHLCV candles
    candles = generate_ohlcv_from_history(stock.get("historicalPrices", []))
    print(f"Generated {len(candles)} OHLCV candles. Latest candle: {candles[-1] if candles else None}")

    await close_db()
    print("[SUCCESS] All backend service tests passed successfully!")

if __name__ == "__main__":
    asyncio.run(test())
