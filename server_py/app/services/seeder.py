import logging
import random
from datetime import datetime, timedelta, timezone
from app.core.database import get_database

logger = logging.getLogger("stocksim.seeder")

def generate_historical_prices(base_price: float, days: int = 30):
    prices = []
    price = base_price * 0.88
    now = datetime.now(timezone.utc)
    for i in range(days, -1, -1):
        change = (random.random() - 0.47) * 0.035
        price = max(0.50, price * (1 + change))
        rounded_price = round(price, 2)
        open_p = round(rounded_price * (1 - (random.random() - 0.5) * 0.015), 2)
        high_p = round(max(open_p, rounded_price) * (1 + random.random() * 0.012), 2)
        low_p = round(min(open_p, rounded_price) * (1 - random.random() * 0.012), 2)
        vol = random.randint(1000000, 35000000)

        prices.append({
            "date": now - timedelta(days=i),
            "price": rounded_price,
            "open": open_p,
            "high": high_p,
            "low": low_p,
            "close": rounded_price,
            "volume": vol
        })
    return prices

STOCKS_SEED = [
    {
        "symbol": "AAPL", "companyName": "Apple Inc.",
        "currentPrice": 182.50, "previousPrice": 178.40,
        "description": "Apple designs, manufactures, and markets smartphones, personal computers, tablets, wearables, and accessories worldwide. Its flagship products include iPhone, Mac, iPad, and Apple Watch.",
        "sector": "Technology", "marketCap": "2.81T", "peRatio": 29.2, "dividendYield": 0.52,
        "weekHigh52": 199.62, "weekLow52": 143.90,
        "volume": 58200000, "avgVolume": 61400000,
        "dailyHigh": 183.20, "dailyLow": 177.80,
        "priceChange": 4.10, "percentageChange": 2.30
    },
    {
        "symbol": "TSLA", "companyName": "Tesla Inc.",
        "currentPrice": 224.30, "previousPrice": 218.60,
        "description": "Tesla designs, develops, manufactures, leases, and sells electric vehicles, energy generation and storage systems, and related services. It operates Gigafactories worldwide.",
        "sector": "Automotive", "marketCap": "712B", "peRatio": 56.4, "dividendYield": 0.0,
        "weekHigh52": 299.29, "weekLow52": 138.80,
        "volume": 112000000, "avgVolume": 124000000,
        "dailyHigh": 226.50, "dailyLow": 217.10,
        "priceChange": 5.70, "percentageChange": 2.61
    },
    {
        "symbol": "NVDA", "companyName": "NVIDIA Corporation",
        "currentPrice": 912.40, "previousPrice": 878.20,
        "description": "NVIDIA is the global leader in GPUs and AI accelerators. Its chips power the vast majority of high-performance generative AI workloads and data center compute clusters.",
        "sector": "Technology", "marketCap": "2.25T", "peRatio": 74.2, "dividendYield": 0.03,
        "weekHigh52": 974.00, "weekLow52": 390.63,
        "volume": 44800000, "avgVolume": 45200000,
        "dailyHigh": 918.00, "dailyLow": 882.10,
        "priceChange": 34.20, "percentageChange": 3.89
    },
    {
        "symbol": "MSFT", "companyName": "Microsoft Corporation",
        "currentPrice": 415.60, "previousPrice": 408.20,
        "description": "Microsoft develops software, services, devices, and cloud solutions. Flagships include Azure cloud, Microsoft 365, Windows, GitHub, and Xbox gaming.",
        "sector": "Technology", "marketCap": "3.08T", "peRatio": 36.4, "dividendYield": 0.71,
        "weekHigh52": 430.82, "weekLow52": 309.45,
        "volume": 21100000, "avgVolume": 22800000,
        "dailyHigh": 418.00, "dailyLow": 407.50,
        "priceChange": 7.40, "percentageChange": 1.81
    },
    {
        "symbol": "GOOGL", "companyName": "Alphabet Inc.",
        "currentPrice": 168.20, "previousPrice": 164.80,
        "description": "Alphabet is the parent company of Google, the dominant global search engine, along with YouTube, Android, Google Cloud, and autonomous vehicle pioneer Waymo.",
        "sector": "Technology", "marketCap": "2.10T", "peRatio": 25.8, "dividendYield": 0.0,
        "weekHigh52": 175.78, "weekLow52": 115.63,
        "volume": 24400000, "avgVolume": 26600000,
        "dailyHigh": 169.40, "dailyLow": 164.10,
        "priceChange": 3.40, "percentageChange": 2.06
    },
    {
        "symbol": "AMZN", "companyName": "Amazon.com Inc.",
        "currentPrice": 184.50, "previousPrice": 181.10,
        "description": "Amazon is the world's leading e-commerce retailer and cloud infrastructure provider (AWS), with extensive logistics, Prime streaming, and AI enterprise tools.",
        "sector": "Consumer Discretionary", "marketCap": "1.92T", "peRatio": 42.1, "dividendYield": 0.0,
        "weekHigh52": 201.20, "weekLow52": 118.35,
        "volume": 36200000, "avgVolume": 38900000,
        "dailyHigh": 186.20, "dailyLow": 180.50,
        "priceChange": 3.40, "percentageChange": 1.88
    },
    {
        "symbol": "META", "companyName": "Meta Platforms Inc.",
        "currentPrice": 508.30, "previousPrice": 496.10,
        "description": "Meta operates the world's largest social platforms including Facebook, Instagram, WhatsApp, and Threads, with major investments in open AI and AR/VR glasses.",
        "sector": "Technology", "marketCap": "1.29T", "peRatio": 27.3, "dividendYield": 0.40,
        "weekHigh52": 531.49, "weekLow52": 296.36,
        "volume": 17200000, "avgVolume": 18900000,
        "dailyHigh": 512.90, "dailyLow": 498.20,
        "priceChange": 12.20, "percentageChange": 2.46
    },
    {
        "symbol": "JPM", "companyName": "JPMorgan Chase & Co.",
        "currentPrice": 198.40, "previousPrice": 201.20,
        "description": "JPMorgan Chase is the premier U.S. financial conglomerate, operating in investment banking, commercial banking, private wealth management, and capital markets.",
        "sector": "Financial", "marketCap": "568B", "peRatio": 12.1, "dividendYield": 2.30,
        "weekHigh52": 220.19, "weekLow52": 143.26,
        "volume": 9400000, "avgVolume": 9800000,
        "dailyHigh": 202.10, "dailyLow": 197.30,
        "priceChange": -2.80, "percentageChange": -1.39
    },
    {
        "symbol": "WMT", "companyName": "Walmart Inc.",
        "currentPrice": 69.80, "previousPrice": 68.40,
        "description": "Walmart operates over 10,500 hypermarkets and discount department stores across 19 countries, providing everyday essentials and a booming digital marketplace.",
        "sector": "Consumer Staples", "marketCap": "560B", "peRatio": 30.1, "dividendYield": 1.25,
        "weekHigh52": 72.95, "weekLow52": 49.85,
        "volume": 12100000, "avgVolume": 13400000,
        "dailyHigh": 70.40, "dailyLow": 68.60,
        "priceChange": 1.40, "percentageChange": 2.05
    },
    {
        "symbol": "DIS", "companyName": "The Walt Disney Company",
        "currentPrice": 114.20, "previousPrice": 112.50,
        "description": "Disney is a family entertainment titan featuring theme parks, cruise lines, movie studios (Marvel, Pixar, Star Wars), and global streaming service Disney+.",
        "sector": "Entertainment", "marketCap": "209B", "peRatio": 68.4, "dividendYield": 0.0,
        "weekHigh52": 123.74, "weekLow52": 78.73,
        "volume": 14800000, "avgVolume": 16200000,
        "dailyHigh": 115.30, "dailyLow": 112.10,
        "priceChange": 1.70, "percentageChange": 1.51
    },
    {
        "symbol": "NFLX", "companyName": "Netflix Inc.",
        "currentPrice": 648.70, "previousPrice": 632.40,
        "description": "Netflix is the dominant global streaming service with over 270 million subscribers, producing blockbuster original TV series, feature films, and live sports entertainment.",
        "sector": "Entertainment", "marketCap": "280B", "peRatio": 44.1, "dividendYield": 0.0,
        "weekHigh52": 700.99, "weekLow52": 344.73,
        "volume": 5600000, "avgVolume": 6100000,
        "dailyHigh": 652.00, "dailyLow": 635.10,
        "priceChange": 16.30, "percentageChange": 2.58
    },
    {
        "symbol": "AMD", "companyName": "Advanced Micro Devices Inc.",
        "currentPrice": 162.80, "previousPrice": 156.40,
        "description": "AMD designs high-performance microprocessors, graphics processors (Radeon), and Instinct AI accelerators for servers, supercomputers, and gaming consoles.",
        "sector": "Technology", "marketCap": "263B", "peRatio": 52.8, "dividendYield": 0.0,
        "weekHigh52": 227.30, "weekLow52": 93.11,
        "volume": 49000000, "avgVolume": 52000000,
        "dailyHigh": 164.50, "dailyLow": 157.10,
        "priceChange": 6.40, "percentageChange": 4.09
    }
]

async def seed_database_if_needed():
    db = get_database()
    count = await db.stocks.count_documents({})
    if count < len(STOCKS_SEED):
        logger.info(f"Seeding database with {len(STOCKS_SEED)} diversified stocks...")
        await db.stocks.delete_many({})
        docs = []
        for s in STOCKS_SEED:
            doc = dict(s)
            doc["historicalPrices"] = generate_historical_prices(s["currentPrice"], days=30)
            doc["createdAt"] = datetime.now(timezone.utc)
            doc["updatedAt"] = datetime.now(timezone.utc)
            docs.append(doc)
        await db.stocks.insert_many(docs)
        logger.info("Database successfully seeded with realistic market data & OHLCV candles.")
    else:
        logger.info(f"Market database already seeded with {count} stocks.")

    from app.services.seed_extended import seed_extended_data
    await seed_extended_data()
