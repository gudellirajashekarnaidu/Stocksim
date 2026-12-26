import logging
import random
from datetime import datetime, timedelta, timezone
from app.core.database import get_database

logger = logging.getLogger("stocksim.seed_extended")


def _generate_nav_history(current_nav: float, points: int = 36, annual_return: float = 0.16):
    now = datetime.now(timezone.utc)
    monthly_drift = (1 + annual_return) ** (1 / 12) - 1
    nav = current_nav / ((1 + monthly_drift) ** (points - 1))
    history = []
    for i in range(points):
        dt = now - timedelta(days=(points - 1 - i) * 30)
        shock = random.uniform(-0.032, 0.032)
        if i > 0:
            nav = max(5.0, nav * (1 + monthly_drift + shock))
        history.append({"date": dt.strftime("%Y-%m-%d"), "nav": round(nav, 2)})
    history[-1]["nav"] = round(current_nav, 2)
    return history


def _generate_stock_history(base_price: float, days: int = 30):
    prices = []
    price = base_price * 0.91
    now = datetime.now(timezone.utc)
    for i in range(days, -1, -1):
        change = (random.random() - 0.47) * 0.03
        price = max(1.0, price * (1 + change))
        rounded_price = round(price, 2)
        open_p = round(rounded_price * (1 - (random.random() - 0.5) * 0.014), 2)
        high_p = round(max(open_p, rounded_price) * (1 + random.random() * 0.012), 2)
        low_p = round(min(open_p, rounded_price) * (1 - random.random() * 0.012), 2)
        prices.append({
            "date": now - timedelta(days=i),
            "price": rounded_price,
            "open": open_p,
            "high": high_p,
            "low": low_p,
            "close": rounded_price,
            "volume": random.randint(800000, 28000000),
        })
    return prices


def _stk(symbol, name, price, prev, sector, market="IN", asset="STOCK", mcap="₹1L Cr", pe=25.0, div=0.8,
         mtf=True, lev=4, most_traded=False, fno=False, lot=100, desc=""):
    chg = round(price - prev, 2)
    pct = round((chg / prev * 100), 2) if prev > 0 else 0.0
    cur = "INR" if market == "IN" else "USD"
    return {
        "symbol": symbol, "companyName": name, "market": market, "currency": cur, "assetType": asset,
        "currentPrice": round(price, 2), "previousPrice": round(prev, 2),
        "priceChange": chg, "percentageChange": pct, "sector": sector,
        "marketCap": mcap, "peRatio": pe, "dividendYield": div,
        "weekHigh52": round(price * 1.24, 2), "weekLow52": round(price * 0.72, 2),
        "dailyHigh": round(max(price, prev) * 1.014, 2), "dailyLow": round(min(price, prev) * 0.986, 2),
        "volume": random.randint(2500000, 48000000), "avgVolume": random.randint(2000000, 35000000),
        "mtfEligible": mtf, "mtfLeverage": lev, "mostTraded": most_traded,
        "fnoEnabled": fno, "lotSize": lot,
        "description": desc or f"{name} is a leading listed company in the {sector} sector on {'NSE/BSE' if market=='IN' else 'NASDAQ/NYSE'}.",
    }


INDICES_SEED = [
    {"symbol": "NIFTY50", "name": "NIFTY 50", "type": "INDEX", "market": "IN", "currency": "INR", "price": 25280.40, "previousClose": 25526.00, "lotSize": 25, "fnoEnabled": True, "strikeStep": 50},
    {"symbol": "SENSEX", "name": "SENSEX", "type": "INDEX", "market": "IN", "currency": "INR", "price": 82179.20, "previousClose": 82965.33, "lotSize": 10, "fnoEnabled": True, "strikeStep": 100},
    {"symbol": "BANKNIFTY", "name": "BANK NIFTY", "type": "INDEX", "market": "IN", "currency": "INR", "price": 62977.10, "previousClose": 62990.50, "lotSize": 15, "fnoEnabled": True, "strikeStep": 100},
    {"symbol": "MIDCPNIFTY", "name": "Nifty Midcap Select", "type": "INDEX", "market": "IN", "currency": "INR", "price": 14182.95, "previousClose": 14300.50, "lotSize": 50, "fnoEnabled": True, "strikeStep": 25},
    {"symbol": "FINNIFTY", "name": "NIFTY Financial Services", "type": "INDEX", "market": "IN", "currency": "INR", "price": 24180.50, "previousClose": 24312.00, "lotSize": 25, "fnoEnabled": True, "strikeStep": 50},
    {"symbol": "SPX", "name": "S&P 500", "type": "INDEX", "market": "US", "currency": "USD", "price": 5840.24, "previousClose": 5812.10, "lotSize": 10, "fnoEnabled": False, "strikeStep": 25},
    {"symbol": "IXIC", "name": "NASDAQ", "type": "INDEX", "market": "US", "currency": "USD", "price": 19288.30, "previousClose": 19105.45, "lotSize": 10, "fnoEnabled": False, "strikeStep": 50},
    {"symbol": "GOLD", "name": "Gold Futures (10g)", "type": "COMMODITY", "market": "IN", "currency": "INR", "price": 78450.00, "previousClose": 78120.00, "lotSize": 10, "fnoEnabled": True, "strikeStep": 500},
    {"symbol": "SILVER", "name": "Silver Futures (1kg)", "type": "COMMODITY", "market": "IN", "currency": "INR", "price": 92340.00, "previousClose": 93110.00, "lotSize": 5, "fnoEnabled": True, "strikeStep": 1000},
    {"symbol": "CRUDEOIL", "name": "Crude Oil (bbl)", "type": "COMMODITY", "market": "IN", "currency": "INR", "price": 5890.00, "previousClose": 5842.00, "lotSize": 100, "fnoEnabled": True, "strikeStep": 50},
    {"symbol": "NATURALGAS", "name": "Natural Gas (MMBtu)", "type": "COMMODITY", "market": "IN", "currency": "INR", "price": 268.40, "previousClose": 262.10, "lotSize": 1250, "fnoEnabled": True, "strikeStep": 5},
]

# 64 Real Indian, US, and ETF Companies across every major sector!
COMPANIES_CATALOG = [
    # --- Indian Most Traded & High Momentum ---
    _stk("BOSCHLTD", "Bosch Limited", 2900.00, 3270.00, "Automotive", "IN", "STOCK", "₹85,540 Cr", 41.2, 0.95, True, 4, True, False),
    _stk("GMDC", "Gujarat Mineral Dev Corp", 461.85, 429.80, "Energy", "IN", "STOCK", "₹14,680 Cr", 19.8, 2.10, True, 4, True, False),
    _stk("REGAAL", "Regaal Resources Ltd", 105.68, 94.72, "Consumer Staples", "IN", "STOCK", "₹3,240 Cr", 24.5, 0.40, True, 3, True, False),
    _stk("RELIANCE", "Reliance Industries Ltd", 1228.80, 1235.00, "Energy", "IN", "STOCK", "₹16.6L Cr", 25.4, 0.42, True, 4, True, True, 250),
    _stk("HDFCBANK", "HDFC Bank Ltd", 859.80, 865.00, "Financial", "IN", "STOCK", "₹13.1L Cr", 18.7, 1.15, True, 4, True, True, 550),
    _stk("RVNL", "Rail Vikas Nigam Ltd", 418.20, 419.55, "Infrastructure", "IN", "STOCK", "₹87,200 Cr", 58.3, 0.52, True, 4, False, False),
    _stk("RPOWER", "Reliance Power Ltd", 42.15, 42.62, "Energy", "IN", "STOCK", "₹16,900 Cr", 14.2, 0.0, True, 2, False, False),
    _stk("SUZLON", "Suzlon Energy Ltd", 62.40, 63.01, "Energy", "IN", "STOCK", "₹85,100 Cr", 76.4, 0.0, True, 3, False, False),
    _stk("SBIFUNDS", "SBI Funds Management Ltd", 684.50, 702.40, "Financial", "IN", "STOCK", "₹34,800 Cr", 31.2, 1.40, True, 3, False, False),
    _stk("ADANIPORTS", "Adani Ports & SEZ Ltd", 1248.60, 1237.20, "Infrastructure", "IN", "STOCK", "₹2.69L Cr", 28.4, 0.48, True, 4, False, True, 400),

    # --- Nifty 50 Blue Chips ---
    _stk("TCS", "Tata Consultancy Services", 4092.40, 4045.10, "Technology", "IN", "STOCK", "₹14.8L Cr", 30.8, 1.45, True, 4, False, True, 175),
    _stk("INFY", "Infosys Ltd", 1882.30, 1859.40, "Technology", "IN", "STOCK", "₹7.81L Cr", 28.9, 2.15, True, 4, False, True, 400),
    _stk("ICICIBANK", "ICICI Bank Ltd", 1294.50, 1281.20, "Financial", "IN", "STOCK", "₹9.12L Cr", 19.4, 0.78, True, 4, False, True, 700),
    _stk("SBIN", "State Bank of India", 842.30, 836.90, "Financial", "IN", "STOCK", "₹7.52L Cr", 10.6, 1.62, True, 4, False, True, 750),
    _stk("BHARTIARTL", "Bharti Airtel Ltd", 1624.80, 1602.10, "Telecom", "IN", "STOCK", "₹9.25L Cr", 52.1, 0.49, True, 4, False, True, 475),
    _stk("ITC", "ITC Limited", 478.60, 472.40, "Consumer Staples", "IN", "STOCK", "₹5.98L Cr", 28.4, 2.88, True, 4, False, True, 1600),
    _stk("KOTAKBANK", "Kotak Mahindra Bank", 1784.20, 1796.50, "Financial", "IN", "STOCK", "₹3.54L Cr", 19.2, 0.11, True, 4, False, True, 400),
    _stk("LT", "Larsen & Toubro Ltd", 3648.00, 3601.50, "Infrastructure", "IN", "STOCK", "₹5.01L Cr", 36.2, 0.77, True, 4, False, True, 150),
    _stk("HINDUNILVR", "Hindustan Unilever Ltd", 2418.90, 2436.20, "Consumer Staples", "IN", "STOCK", "₹5.68L Cr", 54.6, 1.74, True, 4, False, True, 300),
    _stk("AXISBANK", "Axis Bank Ltd", 1142.80, 1154.00, "Financial", "IN", "STOCK", "₹3.53L Cr", 13.8, 0.09, True, 4, False, True, 625),
    _stk("MARUTI", "Maruti Suzuki India Ltd", 11840.00, 11690.00, "Automotive", "IN", "STOCK", "₹3.72L Cr", 26.8, 1.05, True, 4, False, True, 50),
    _stk("SUNPHARMA", "Sun Pharmaceutical Ind", 1846.40, 1812.00, "Healthcare", "IN", "STOCK", "₹4.43L Cr", 41.2, 0.73, True, 4, False, True, 350),
    _stk("TATAMOTORS", "Tata Motors Ltd", 786.50, 794.20, "Automotive", "IN", "STOCK", "₹2.89L Cr", 8.9, 0.76, True, 4, False, True, 550),
    _stk("TATASTEEL", "Tata Steel Ltd", 148.90, 146.30, "Metals", "IN", "STOCK", "₹1.86L Cr", 32.1, 2.42, True, 4, False, True, 5500),
    _stk("BAJFINANCE", "Bajaj Finance Ltd", 7142.00, 7068.50, "Financial", "IN", "STOCK", "₹4.42L Cr", 29.4, 0.50, True, 4, False, True, 125),
    _stk("WIPRO", "Wipro Limited", 304.20, 298.80, "Technology", "IN", "STOCK", "₹3.18L Cr", 24.6, 0.33, True, 4, False, True, 1500),
    _stk("HCLTECH", "HCL Technologies Ltd", 1894.60, 1862.40, "Technology", "IN", "STOCK", "₹5.14L Cr", 30.2, 2.75, True, 4, False, True, 350),
    _stk("NTPC", "NTPC Limited", 342.40, 338.90, "Energy", "IN", "STOCK", "₹3.32L Cr", 15.8, 2.34, True, 4, False, True, 1500),
    _stk("ONGC", "Oil & Natural Gas Corp", 256.80, 252.40, "Energy", "IN", "STOCK", "₹3.23L Cr", 7.4, 4.77, True, 4, False, True, 1925),
    _stk("COALINDIA", "Coal India Ltd", 412.60, 408.20, "Metals", "IN", "STOCK", "₹2.54L Cr", 7.1, 6.18, True, 4, False, True, 2100),
    _stk("TITAN", "Titan Company Ltd", 3428.50, 3392.10, "Consumer Discretionary", "IN", "STOCK", "₹3.04L Cr", 84.2, 0.32, True, 4, False, True, 175),
    _stk("M&M", "Mahindra & Mahindra Ltd", 3012.40, 2964.80, "Automotive", "IN", "STOCK", "₹3.74L Cr", 31.6, 0.70, True, 4, False, True, 350),
    _stk("DRREDDY", "Dr. Reddy's Laboratories", 1284.50, 1272.00, "Healthcare", "IN", "STOCK", "₹1.07L Cr", 19.4, 0.62, True, 4, False, False),
    _stk("ZOMATO", "Zomato Limited", 278.40, 268.90, "Consumer Discretionary", "IN", "STOCK", "₹2.46L Cr", 194.2, 0.0, True, 3, False, True, 2000),
    _stk("HAL", "Hindustan Aeronautics Ltd", 4286.00, 4192.00, "Defence", "IN", "STOCK", "₹2.86L Cr", 35.4, 0.82, True, 4, False, True, 150),
    _stk("BEL", "Bharat Electronics Ltd", 298.60, 291.40, "Defence", "IN", "STOCK", "₹2.18L Cr", 47.2, 0.74, True, 4, False, True, 2850),
    _stk("IRCTC", "IRCTC Limited", 814.20, 822.60, "Consumer Discretionary", "IN", "STOCK", "₹65,136 Cr", 52.8, 0.79, True, 4, False, False),
    _stk("TRENT", "Trent Limited (Tata)", 7124.00, 6980.00, "Consumer Discretionary", "IN", "STOCK", "₹2.53L Cr", 142.0, 0.05, True, 3, False, True, 100),
    _stk("DIXON", "Dixon Technologies Ltd", 16840.00, 16420.00, "Technology", "IN", "STOCK", "₹1.01L Cr", 164.0, 0.03, True, 3, False, False),
    _stk("INDIGO", "InterGlobe Aviation", 4492.00, 4418.00, "Aviation", "IN", "STOCK", "₹1.73L Cr", 22.8, 0.0, True, 4, False, False),
    _stk("ADANIENT", "Adani Enterprises Ltd", 2486.00, 2452.00, "Infrastructure", "IN", "STOCK", "₹2.87L Cr", 58.4, 0.05, True, 3, False, True, 300),
    _stk("JSWSTEEL", "JSW Steel Ltd", 948.20, 936.40, "Metals", "IN", "STOCK", "₹2.32L Cr", 36.2, 0.77, True, 4, False, False),
    _stk("ASIANPAINT", "Asian Paints Ltd", 2318.40, 2348.90, "Consumer Discretionary", "IN", "STOCK", "₹2.22L Cr", 44.8, 1.44, True, 4, False, False),
    _stk("DMART", "Avenue Supermarts (DMart)", 3782.00, 3812.50, "Consumer Staples", "IN", "STOCK", "₹2.46L Cr", 92.4, 0.0, True, 4, False, False),

    # --- Extra US Market Giants (on top of AAPL, TSLA, NVDA, MSFT, GOOGL, AMZN, META, JPM, WMT, DIS, NFLX, AMD) ---
    _stk("AVGO", "Broadcom Inc.", 224.60, 218.40, "Technology", "US", "STOCK", "$1.05T", 46.2, 1.05, True, 4, False, False),
    _stk("ORCL", "Oracle Corporation", 174.20, 171.50, "Technology", "US", "STOCK", "$486B", 38.4, 0.92, True, 4, False, False),
    _stk("CRM", "Salesforce Inc.", 334.80, 329.10, "Technology", "US", "STOCK", "$321B", 42.1, 0.48, True, 4, False, False),
    _stk("PLTR", "Palantir Technologies", 78.40, 73.20, "Technology", "US", "STOCK", "$178B", 214.0, 0.0, True, 3, False, False),
    _stk("UBER", "Uber Technologies Inc.", 68.90, 67.40, "Consumer Discretionary", "US", "STOCK", "$145B", 34.2, 0.0, True, 3, False, False),
    _stk("V", "Visa Inc.", 316.40, 312.80, "Financial", "US", "STOCK", "$624B", 31.2, 0.74, True, 4, False, False),
    _stk("MA", "Mastercard Inc.", 528.20, 521.40, "Financial", "US", "STOCK", "$485B", 37.8, 0.50, True, 4, False, False),
    _stk("KO", "The Coca-Cola Company", 63.40, 62.90, "Consumer Staples", "US", "STOCK", "$273B", 24.8, 3.06, True, 4, False, False),
    _stk("COST", "Costco Wholesale Corp", 946.20, 934.80, "Consumer Staples", "US", "STOCK", "$420B", 54.6, 0.49, True, 4, False, False),
    _stk("LLY", "Eli Lilly and Company", 792.40, 778.10, "Healthcare", "US", "STOCK", "$752B", 82.4, 0.66, True, 4, False, False),
    _stk("JNJ", "Johnson & Johnson", 148.20, 147.60, "Healthcare", "US", "STOCK", "$357B", 16.4, 3.35, True, 4, False, False),
    _stk("BRK.B", "Berkshire Hathaway Inc.", 468.40, 464.20, "Financial", "US", "STOCK", "$1.01T", 21.8, 0.0, True, 4, False, False),

    # --- ETFs (India + US) ---
    _stk("NIFTYBEES", "Nippon India ETF Nifty 50 BeES", 274.50, 277.15, "ETF", "IN", "ETF", "₹38,200 Cr", 22.4, 1.20, True, 4, False, False),
    _stk("JUNIORBEES", "Nippon India ETF Nifty Next 50", 726.40, 731.80, "ETF", "IN", "ETF", "₹6,400 Cr", 25.1, 0.90, True, 4, False, False),
    _stk("BANKBEES", "Nippon India ETF Bank BeES", 542.60, 543.10, "ETF", "IN", "ETF", "₹11,800 Cr", 15.6, 0.85, True, 4, False, False),
    _stk("GOLDBEES", "Nippon India ETF Gold BeES", 66.80, 66.20, "ETF", "IN", "ETF", "₹14,900 Cr", 0.0, 0.0, False, 1, False, False),
    _stk("SILVERBEES", "Nippon India Silver ETF", 89.40, 90.15, "ETF", "IN", "ETF", "₹7,100 Cr", 0.0, 0.0, False, 1, False, False),
    _stk("ITBEES", "Nippon India ETF Nifty IT", 44.80, 44.10, "ETF", "IN", "ETF", "₹4,900 Cr", 30.2, 1.80, True, 3, False, False),
    _stk("MON100", "Motilal Oswal Nasdaq 100 ETF", 172.30, 169.80, "ETF", "IN", "ETF", "₹9,800 Cr", 31.2, 0.60, True, 3, False, False),
    _stk("SPY", "SPDR S&P 500 ETF Trust", 584.20, 581.40, "ETF", "US", "ETF", "$592B", 24.1, 1.26, True, 4, False, False),
    _stk("QQQ", "Invesco QQQ Trust (Nasdaq-100)", 514.80, 509.60, "ETF", "US", "ETF", "$310B", 33.4, 0.56, True, 4, False, False),
]

MUTUAL_FUNDS_SEED = [
    {"code": "INV-MIDCAP", "name": "Invesco India Mid Cap Fund Direct Growth", "shortName": "Invesco India Mid Cap Fund", "amc": "Invesco Mutual Fund", "logoText": "INV", "logoColor": "#1d4ed8", "category": "Mid Cap", "subCategory": "Equity Mid Cap", "rating": 5, "nav": 182.45, "previousNav": 181.20, "riskLevel": "Very High", "returns": {"d1": 0.69, "m6": 12.84, "y1": 24.50, "y3": 22.88, "y5": 25.10}, "benchmark": {"name": "Nifty Midcap 150", "y3Return": 10.77}, "expenseRatio": 0.58, "aumCr": 6420, "minSip": 500, "minLumpsum": 1000, "exitLoad": "1% within 1 year", "collections": ["high_return", "best_sip", "5_star", "mid_cap"], "popular": True, "beatingBenchmark": False, "rising": True, "description": "Concentrated portfolio of high-growth mid-cap compounders with strong capital efficiency."},
    {"code": "HDFC-PHARMA", "name": "HDFC Pharma And Healthcare Fund Direct Growth", "shortName": "HDFC Pharma And Healthcare Fund", "amc": "HDFC Mutual Fund", "logoText": "HD", "logoColor": "#dc2626", "category": "Sectoral", "subCategory": "Equity Sectoral", "rating": 5, "nav": 16.82, "previousNav": 16.65, "riskLevel": "Very High", "returns": {"d1": 1.02, "m6": 18.40, "y1": 35.12, "y3": 32.27, "y5": 26.80}, "benchmark": {"name": "BSE Healthcare TRI", "y3Return": 21.40}, "expenseRatio": 0.89, "aumCr": 1850, "minSip": 100, "minLumpsum": 500, "exitLoad": "1% within 30 days", "collections": ["high_return", "5_star"], "popular": False, "beatingBenchmark": False, "rising": True, "description": "Targets domestic pharmaceutical, hospital, diagnostics, and specialty API leaders."},
    {"code": "BANDHAN-SMALL", "name": "Bandhan Small Cap Fund Direct Growth", "shortName": "Bandhan Small Cap Fund", "amc": "Bandhan Mutual Fund", "logoText": "BD", "logoColor": "#ea580c", "category": "Small Cap", "subCategory": "Equity Small Cap", "rating": 5, "nav": 48.96, "previousNav": 48.42, "riskLevel": "Very High", "returns": {"d1": 1.12, "m6": 10.26, "y1": 19.85, "y3": 17.36, "y5": 24.40}, "benchmark": {"name": "BSE 250 SmallCap TRI", "y3Return": 11.20}, "expenseRatio": 0.42, "aumCr": 8910, "minSip": 100, "minLumpsum": 500, "exitLoad": "1% within 1 year", "collections": ["high_return", "best_sip", "5_star", "small_cap"], "popular": False, "beatingBenchmark": False, "rising": False, "description": "Diversified small-cap fund blending quality, growth, and valuation discipline."},
    {"code": "INV-SMALL", "name": "Invesco India Small Cap Fund Direct Growth", "shortName": "Invesco India Small Cap Fund", "amc": "Invesco Mutual Fund", "logoText": "INV", "logoColor": "#2563eb", "category": "Small Cap", "subCategory": "Equity Small Cap", "rating": 5, "nav": 42.18, "previousNav": 41.90, "riskLevel": "Very High", "returns": {"d1": 0.67, "m6": 11.40, "y1": 22.10, "y3": 20.76, "y5": 23.95}, "benchmark": {"name": "BSE 250 SmallCap TRI", "y3Return": 11.20}, "expenseRatio": 0.46, "aumCr": 5320, "minSip": 500, "minLumpsum": 1000, "exitLoad": "1% within 1 year", "collections": ["high_return", "5_star", "small_cap"], "popular": True, "beatingBenchmark": False, "rising": True, "description": "Identifies emerging small-cap businesses poised to scale into future mid-caps."},
    {"code": "PPFAS-FLEXI", "name": "Parag Parikh Flexi Cap Fund Direct Growth", "shortName": "Parag Parikh Flexi Cap Fund", "amc": "PPFAS Mutual Fund", "logoText": "PP", "logoColor": "#059669", "category": "Flexi Cap", "subCategory": "Equity Flexi Cap", "rating": 5, "nav": 84.35, "previousNav": 84.10, "riskLevel": "Very High", "returns": {"d1": 0.30, "m6": 9.85, "y1": 17.94, "y3": 11.14, "y5": 20.60}, "benchmark": {"name": "Nifty 500 TRI", "y3Return": 9.95}, "expenseRatio": 0.63, "aumCr": 84200, "minSip": 1000, "minLumpsum": 1000, "exitLoad": "2% within 1 year", "collections": ["best_sip", "5_star"], "popular": False, "beatingBenchmark": False, "rising": False, "description": "Value-oriented flexi-cap fund with global tech holdings including Alphabet, Microsoft, and Meta."},
    {"code": "INV-LARGEMID", "name": "Invesco India Large & Mid Cap Fund Direct Growth", "shortName": "Invesco India Large & Mid Cap Fund", "amc": "Invesco Mutual Fund", "logoText": "INV", "logoColor": "#1e40af", "category": "Large Cap", "subCategory": "Equity Large & Mid Cap", "rating": 4, "nav": 96.40, "previousNav": 96.98, "riskLevel": "Very High", "returns": {"d1": -0.60, "m6": 10.12, "y1": 18.45, "y3": 13.02, "y5": 19.20}, "benchmark": {"name": "Nifty 100", "y3Return": 7.84}, "expenseRatio": 0.56, "aumCr": 6120, "minSip": 500, "minLumpsum": 1000, "exitLoad": "1% within 1 year", "collections": ["best_sip", "mid_cap"], "popular": False, "beatingBenchmark": True, "rising": False, "description": "Balanced core allocation between blue-chip large caps and agile mid-cap leaders."},
    {"code": "NIPPON-LARGE", "name": "Nippon India Large Cap Fund Direct Growth", "shortName": "Nippon India Large Cap Fund", "amc": "Nippon India Mutual Fund", "logoText": "NI", "logoColor": "#b91c1c", "category": "Large Cap", "subCategory": "Equity Large Cap", "rating": 4, "nav": 92.85, "previousNav": 91.88, "riskLevel": "Very High", "returns": {"d1": 1.05, "m6": 8.40, "y1": 15.60, "y3": 14.85, "y5": 18.10}, "benchmark": {"name": "BSE 100 TRI", "y3Return": 8.40}, "expenseRatio": 0.74, "aumCr": 35400, "minSip": 100, "minLumpsum": 500, "exitLoad": "1% within 7 days", "collections": ["best_sip"], "popular": False, "beatingBenchmark": False, "rising": False, "description": "Invests predominantly in large-cap market leaders across financials, IT, and manufacturing."},
    {"code": "MO-MIDCAP", "name": "Motilal Oswal Midcap Fund Direct Growth", "shortName": "Motilal Oswal Midcap Fund", "amc": "Motilal Oswal MF", "logoText": "MO", "logoColor": "#7c3aed", "category": "Mid Cap", "subCategory": "Equity Mid Cap", "rating": 5, "nav": 108.12, "previousNav": 107.60, "riskLevel": "Very High", "returns": {"d1": 0.48, "m6": 14.20, "y1": 26.80, "y3": 24.40, "y5": 27.15}, "benchmark": {"name": "Nifty Midcap 150", "y3Return": 10.77}, "expenseRatio": 0.65, "aumCr": 21600, "minSip": 500, "minLumpsum": 500, "exitLoad": "1% within 1 year", "collections": ["high_return", "5_star", "mid_cap"], "popular": False, "beatingBenchmark": False, "rising": True, "description": "High-conviction focused mid-cap portfolio applying Quality, Growth, and Longevity framework."},
    {"code": "AXIS-MULTI", "name": "Axis Multicap Fund Direct Growth", "shortName": "Axis Multicap Fund", "amc": "Axis Mutual Fund", "logoText": "AX", "logoColor": "#be185d", "category": "Flexi Cap", "subCategory": "Equity Multi Cap", "rating": 4, "nav": 18.42, "previousNav": 18.25, "riskLevel": "Very High", "returns": {"d1": 0.93, "m6": 10.50, "y1": 21.30, "y3": 17.66, "y5": 18.90}, "benchmark": {"name": "Nifty 500 MultiCap 50:25:25", "y3Return": 12.10}, "expenseRatio": 0.78, "aumCr": 6890, "minSip": 100, "minLumpsum": 500, "exitLoad": "1% within 1 year", "collections": ["best_sip", "high_return"], "popular": True, "beatingBenchmark": False, "rising": False, "description": "Mandatory minimum 25% each across large, mid, and small cap equities."},
    {"code": "ICICI-MULTI", "name": "ICICI Prudential Multi Asset Allocation Fund", "shortName": "ICICI Prudential Multi Asset Allocation Fund", "amc": "ICICI Prudential MF", "logoText": "IC", "logoColor": "#c2410c", "category": "Multi Asset", "subCategory": "Hybrid Multi Asset", "rating": 5, "nav": 768.20, "previousNav": 766.10, "riskLevel": "High", "returns": {"d1": 0.27, "m6": 7.90, "y1": 14.80, "y3": 11.43, "y5": 17.50}, "benchmark": {"name": "Nifty 200 + Debt + Gold", "y3Return": 8.90}, "expenseRatio": 0.69, "aumCr": 52100, "minSip": 100, "minLumpsum": 5000, "exitLoad": "1% within 1 year", "collections": ["best_sip", "5_star"], "popular": True, "beatingBenchmark": False, "rising": False, "description": "Dynamically allocates across equity, debt, gold, silver, and REITs for smoother returns."},
    {"code": "JIO-NIFTY50", "name": "JioBlackRock Nifty 50 Index Fund Direct Growth", "shortName": "JioBlackRock Nifty 50 Index Fund", "amc": "JioBlackRock MF", "logoText": "JB", "logoColor": "#0f766e", "category": "Index", "subCategory": "Equity · Large Cap", "rating": 4, "nav": 12.14, "previousNav": 12.26, "riskLevel": "Very High", "returns": {"d1": -0.96, "m6": 4.20, "y1": 11.80, "y3": 10.45, "y5": 13.60}, "benchmark": {"name": "Nifty 50 TRI", "y3Return": 10.40}, "expenseRatio": 0.12, "aumCr": 4120, "minSip": 500, "minLumpsum": 500, "exitLoad": "Nil", "collections": ["best_sip"], "popular": False, "beatingBenchmark": False, "rising": False, "description": "Ultra-low-cost passive index fund replicating the flagship Nifty 50 benchmark."},
    {"code": "EDEL-USTECH", "name": "Edelweiss US Technology Equity FoF Direct Growth", "shortName": "Edelweiss US Technology Equity FoF Fund", "amc": "Edelweiss MF", "logoText": "ED", "logoColor": "#0284c7", "category": "International", "subCategory": "Equity · International", "rating": 4, "nav": 28.94, "previousNav": 28.71, "riskLevel": "Very High", "returns": {"d1": 0.79, "m6": 15.60, "y1": 29.40, "y3": 18.20, "y5": 22.80}, "benchmark": {"name": "Russell 1000 Equal Wt Tech", "y3Return": 15.10}, "expenseRatio": 0.72, "aumCr": 2980, "minSip": 500, "minLumpsum": 5000, "exitLoad": "1% within 3 months", "collections": ["high_return"], "popular": False, "beatingBenchmark": False, "rising": True, "description": "Global Fund-of-Funds investing in disruptive US AI, cloud, and semiconductor pioneers."},
    {"code": "TATA-RES", "name": "Tata Resources & Energy Fund Direct Growth", "shortName": "Tata Resources & Energy Fund", "amc": "Tata Mutual Fund", "logoText": "TA", "logoColor": "#0369a1", "category": "Sectoral", "subCategory": "Equity · Thematic", "rating": 4, "nav": 44.52, "previousNav": 44.69, "riskLevel": "Very High", "returns": {"d1": -0.39, "m6": 6.45, "y1": 16.20, "y3": 15.40, "y5": 21.10}, "benchmark": {"name": "Nifty Commodities TRI", "y3Return": 12.60}, "expenseRatio": 0.59, "aumCr": 1120, "minSip": 150, "minLumpsum": 5000, "exitLoad": "0.25% within 30 days", "collections": ["high_return"], "popular": False, "beatingBenchmark": False, "rising": False, "description": "Thematic portfolio capturing metals, energy transition, chemicals, and power utilities."},
    {"code": "HSBC-MIDCAP", "name": "HSBC Midcap Fund Direct Growth", "shortName": "HSBC Midcap Fund", "amc": "HSBC Mutual Fund", "logoText": "HS", "logoColor": "#dc2626", "category": "Mid Cap", "subCategory": "Equity Mid Cap", "rating": 4, "nav": 412.60, "previousNav": 410.20, "riskLevel": "Very High", "returns": {"d1": 0.58, "m6": 11.80, "y1": 23.10, "y3": 19.60, "y5": 21.40}, "benchmark": {"name": "Nifty Midcap 150", "y3Return": 10.77}, "expenseRatio": 0.67, "aumCr": 11800, "minSip": 500, "minLumpsum": 5000, "exitLoad": "1% within 1 year", "collections": ["mid_cap", "high_return"], "popular": False, "beatingBenchmark": True, "rising": False, "description": "Consistent benchmark-beating mid-cap growth fund with low portfolio churn."},
    {"code": "BOI-SMALL", "name": "Bank of India Small Cap Fund Direct Growth", "shortName": "Bank of India Small Cap Fund", "amc": "BOI Mutual Fund", "logoText": "BI", "logoColor": "#0d9488", "category": "Small Cap", "subCategory": "Equity Small Cap", "rating": 4, "nav": 46.85, "previousNav": 46.40, "riskLevel": "Very High", "returns": {"d1": 0.97, "m6": 9.90, "y1": 18.70, "y3": 16.21, "y5": 25.30}, "benchmark": {"name": "Nifty Smallcap 250", "y3Return": 9.68}, "expenseRatio": 0.54, "aumCr": 1540, "minSip": 500, "minLumpsum": 5000, "exitLoad": "1% within 1 year", "collections": ["small_cap", "best_sip"], "popular": False, "beatingBenchmark": True, "rising": False, "description": "Outperforms small-cap benchmarks via high-RoE niche manufacturing and financial plays."},
    {"code": "NIPPON-SILVER", "name": "Nippon India Silver ETF FoF Direct Growth", "shortName": "Nippon India Silver Fund", "amc": "Nippon India MF", "logoText": "AG", "logoColor": "#64748b", "category": "Commodity", "subCategory": "Commodity · Silver", "rating": 4, "nav": 17.64, "previousNav": 17.42, "riskLevel": "High", "returns": {"d1": 1.26, "m6": 14.30, "y1": 28.50, "y3": 19.10, "y5": 16.20}, "benchmark": {"name": "Domestic Silver Price", "y3Return": 18.90}, "expenseRatio": 0.36, "aumCr": 2150, "minSip": 100, "minLumpsum": 500, "exitLoad": "Nil", "collections": ["silver_funds"], "popular": False, "beatingBenchmark": False, "rising": True, "description": "Convenient SIP-friendly access to physical silver without needing a demat account."},
    {"code": "HDFC-SILVER", "name": "HDFC Silver ETF Fund of Fund Direct Growth", "shortName": "HDFC Silver ETF FoF", "amc": "HDFC Mutual Fund", "logoText": "HS", "logoColor": "#94a3b8", "category": "Commodity", "subCategory": "Commodity · Silver", "rating": 4, "nav": 16.92, "previousNav": 16.74, "riskLevel": "High", "returns": {"d1": 1.07, "m6": 13.80, "y1": 27.60, "y3": 18.40, "y5": 15.80}, "benchmark": {"name": "Domestic Silver Price", "y3Return": 18.90}, "expenseRatio": 0.40, "aumCr": 1680, "minSip": 100, "minLumpsum": 500, "exitLoad": "Nil", "collections": ["silver_funds"], "popular": False, "beatingBenchmark": False, "rising": False, "description": "Invests in HDFC Silver ETF tracking domestic spot prices with tight tracking error."},
    {"code": "UTI-NIFTY50", "name": "UTI Nifty 50 Index Fund Direct Growth", "shortName": "UTI Nifty 50 Index Fund", "amc": "UTI Mutual Fund", "logoText": "UT", "logoColor": "#1d4ed8", "category": "Index", "subCategory": "Equity · Index", "rating": 5, "nav": 164.80, "previousNav": 166.38, "riskLevel": "Very High", "returns": {"d1": -0.95, "m6": 4.40, "y1": 12.10, "y3": 10.65, "y5": 14.20}, "benchmark": {"name": "Nifty 50 TRI", "y3Return": 10.40}, "expenseRatio": 0.18, "aumCr": 19800, "minSip": 500, "minLumpsum": 5000, "exitLoad": "Nil", "collections": ["best_sip", "5_star"], "popular": False, "beatingBenchmark": False, "rising": False, "description": "India's largest passive Nifty 50 index mutual fund with decades of tracking accuracy."},
    {"code": "QUANT-ELSS", "name": "Quant ELSS Tax Saver Fund Direct Growth", "shortName": "Quant ELSS Tax Saver Fund", "amc": "Quant Mutual Fund", "logoText": "QE", "logoColor": "#9333ea", "category": "Flexi Cap", "subCategory": "Equity · ELSS Tax Saver", "rating": 5, "nav": 412.10, "previousNav": 407.60, "riskLevel": "Very High", "returns": {"d1": 1.10, "m6": 11.90, "y1": 23.40, "y3": 21.85, "y5": 28.40}, "benchmark": {"name": "Nifty 500 TRI", "y3Return": 9.95}, "expenseRatio": 0.71, "aumCr": 10400, "minSip": 500, "minLumpsum": 500, "exitLoad": "3 Year Lock-in", "collections": ["high_return", "5_star", "best_sip"], "popular": False, "beatingBenchmark": True, "rising": True, "description": "Dynamic VLRT-driven tax-saving fund with top quartile 5-year compounding."},
    {"code": "HDFC-BAF", "name": "HDFC Balanced Advantage Fund Direct Growth", "shortName": "HDFC Balanced Advantage Fund", "amc": "HDFC Mutual Fund", "logoText": "HB", "logoColor": "#15803d", "category": "Multi Asset", "subCategory": "Hybrid · Balanced Advantage", "rating": 5, "nav": 532.40, "previousNav": 530.10, "riskLevel": "High", "returns": {"d1": 0.43, "m6": 8.60, "y1": 16.90, "y3": 18.40, "y5": 21.20}, "benchmark": {"name": "NIFTY 50 Hybrid Composite Debt", "y3Return": 11.10}, "expenseRatio": 0.78, "aumCr": 94200, "minSip": 100, "minLumpsum": 100, "exitLoad": "1% within 1 year", "collections": ["best_sip", "5_star"], "popular": False, "beatingBenchmark": True, "rising": False, "description": "India's largest hybrid fund balancing equity growth with fixed-income stability."},
    {"code": "SBI-CONTRA", "name": "SBI Contra Fund Direct Growth", "shortName": "SBI Contra Fund", "amc": "SBI Mutual Fund", "logoText": "SC", "logoColor": "#0284c7", "category": "Flexi Cap", "subCategory": "Equity · Contra", "rating": 5, "nav": 408.90, "previousNav": 405.80, "riskLevel": "Very High", "returns": {"d1": 0.76, "m6": 10.10, "y1": 21.20, "y3": 20.15, "y5": 26.90}, "benchmark": {"name": "BSE 500 TRI", "y3Return": 11.20}, "expenseRatio": 0.62, "aumCr": 41200, "minSip": 500, "minLumpsum": 5000, "exitLoad": "1% within 1 year", "collections": ["high_return", "5_star"], "popular": False, "beatingBenchmark": True, "rising": False, "description": "Contrarian value investing targeting temporarily out-of-favor market leaders."},
    {"code": "ICICI-TECH", "name": "ICICI Prudential Technology Fund Direct", "shortName": "ICICI Pru Technology Fund", "amc": "ICICI Prudential MF", "logoText": "IT", "logoColor": "#4f46e5", "category": "Sectoral", "subCategory": "Equity · Technology", "rating": 4, "nav": 214.30, "previousNav": 210.90, "riskLevel": "Very High", "returns": {"d1": 1.61, "m6": 16.40, "y1": 28.90, "y3": 17.80, "y5": 25.40}, "benchmark": {"name": "BSE Teck TRI", "y3Return": 14.20}, "expenseRatio": 0.96, "aumCr": 14200, "minSip": 100, "minLumpsum": 5000, "exitLoad": "1% within 15 days", "collections": ["high_return"], "popular": False, "beatingBenchmark": False, "rising": True, "description": "Invests in global & Indian IT services, SaaS, digital platforms, and semiconductor firms."},
    {"code": "MIRAE-LARGE", "name": "Mirae Asset Large Cap Fund Direct Growth", "shortName": "Mirae Asset Large Cap Fund", "amc": "Mirae Asset MF", "logoText": "MA", "logoColor": "#f97316", "category": "Large Cap", "subCategory": "Equity · Large Cap", "rating": 4, "nav": 112.40, "previousNav": 111.95, "riskLevel": "Very High", "returns": {"d1": 0.40, "m6": 7.80, "y1": 14.90, "y3": 12.60, "y5": 16.80}, "benchmark": {"name": "Nifty 100 TRI", "y3Return": 7.84}, "expenseRatio": 0.54, "aumCr": 39800, "minSip": 500, "minLumpsum": 5000, "exitLoad": "1% within 1 year", "collections": ["best_sip"], "popular": False, "beatingBenchmark": False, "rising": False, "description": "Core blue-chip large-cap equity portfolio focused on earnings consistency."},
    {"code": "NIPPON-SMALL", "name": "Nippon India Small Cap Fund Direct Growth", "shortName": "Nippon India Small Cap Fund", "amc": "Nippon India MF", "logoText": "NS", "logoColor": "#dc2626", "category": "Small Cap", "subCategory": "Equity · Small Cap", "rating": 5, "nav": 178.50, "previousNav": 176.90, "riskLevel": "Very High", "returns": {"d1": 0.90, "m6": 11.20, "y1": 21.60, "y3": 23.10, "y5": 28.90}, "benchmark": {"name": "Nifty Smallcap 250", "y3Return": 9.68}, "expenseRatio": 0.68, "aumCr": 61500, "minSip": 100, "minLumpsum": 5000, "exitLoad": "1% within 1 year", "collections": ["high_return", "small_cap", "5_star"], "popular": False, "beatingBenchmark": True, "rising": True, "description": "India's largest small-cap fund diversified across 200+ emerging growth companies."},
]

NFOS_SEED = [
    {"code": "NFO-AI-TECH", "name": "Quant Global AI & Robotics Fund Direct", "amc": "Quant MF", "category": "Thematic", "nfoNav": 10.00, "openDate": "2026-12-20", "closeDate": "2027-01-04", "minInvest": 500, "riskLevel": "Very High", "logoText": "QA", "logoColor": "#7c3aed"},
    {"code": "NFO-DEFENCE", "name": "Motilal Oswal India Defence Index Fund", "amc": "Motilal Oswal MF", "category": "Index", "nfoNav": 10.00, "openDate": "2026-12-22", "closeDate": "2027-01-06", "minInvest": 500, "riskLevel": "Very High", "logoText": "MD", "logoColor": "#0ea5e9"},
    {"code": "NFO-GREEN", "name": "HDFC Clean Energy & EV Leaders Fund", "amc": "HDFC MF", "category": "Sectoral", "nfoNav": 10.00, "openDate": "2026-12-18", "closeDate": "2027-01-02", "minInvest": 1000, "riskLevel": "Very High", "logoText": "HE", "logoColor": "#10b981"},
    {"code": "NFO-BOND-PLUS", "name": "SBI Corporate Bond Target Maturity 2030", "amc": "SBI MF", "category": "Debt", "nfoNav": 10.00, "openDate": "2026-12-24", "closeDate": "2027-01-08", "minInvest": 5000, "riskLevel": "Moderate", "logoText": "SB", "logoColor": "#2563eb"},
]

BONDS_SEED = [
    {"code": "KEERTANA-28", "name": "Keertana Finserv Limited Jun '28", "issuer": "Keertana Finserv", "yieldPct": 12.00, "tenureMonths": 17, "rating": "A-", "minInvestment": 10000, "faceValue": 10000, "couponFreq": "Monthly", "bondType": "Corporate", "maturityDate": "2028-06-15", "logoText": "KF", "logoColor": "#f59e0b", "description": "Senior secured NCD backed by micro-enterprise loan receivables."},
    {"code": "NAVI-28", "name": "Navi Finserv Ltd. May '28", "issuer": "Navi Finserv", "yieldPct": 10.20, "tenureMonths": 17, "rating": "A+", "minInvestment": 1000, "faceValue": 1000, "couponFreq": "Monthly", "bondType": "Corporate", "maturityDate": "2028-05-20", "logoText": "NF", "logoColor": "#10b981", "description": "Digital lending NBFC senior secured bond offering predictable monthly coupons."},
    {"code": "MUTHOOT-29", "name": "Muthoot Fincorp Ltd. Sep '29", "issuer": "Muthoot Fincorp", "yieldPct": 9.10, "tenureMonths": 33, "rating": "AA", "minInvestment": 1000, "faceValue": 1000, "couponFreq": "Quarterly", "bondType": "Corporate", "maturityDate": "2029-09-30", "logoText": "MF", "logoColor": "#2563eb", "description": "Gold-loan-backed senior secured bond from India's trusted NBFC group."},
    {"code": "ADANI-ENT-29", "name": "Adani Enterprises Ltd Dec '29", "issuer": "Adani Enterprises", "yieldPct": 8.80, "tenureMonths": 36, "rating": "AA", "minInvestment": 1000, "faceValue": 1000, "couponFreq": "Annual", "bondType": "Corporate", "maturityDate": "2029-12-12", "logoText": "AE", "logoColor": "#8b5cf6", "description": "Listed senior secured debenture backed by core infrastructure incubator cash flows."},
    {"code": "GOI-2034", "name": "India Govt Bond 7.18% 2034", "issuer": "Reserve Bank of India", "yieldPct": 7.18, "tenureMonths": 96, "rating": "SOV", "minInvestment": 10000, "faceValue": 10000, "couponFreq": "Semi-Annual", "bondType": "Government", "maturityDate": "2034-08-14", "logoText": "GOI", "logoColor": "#06b6d4", "description": "Sovereign benchmark government security carrying zero credit default risk."},
    {"code": "REC-28", "name": "REC Limited Infra Bond '28", "issuer": "REC Limited (PSU)", "yieldPct": 7.85, "tenureMonths": 24, "rating": "AAA", "minInvestment": 10000, "faceValue": 10000, "couponFreq": "Annual", "bondType": "PSU", "maturityDate": "2028-12-20", "logoText": "REC", "logoColor": "#0f766e", "description": "AAA-rated Maharatna PSU power-sector infrastructure bond."},
    {"code": "PFC-30", "name": "Power Finance Corp Bond '30", "issuer": "PFC Limited (PSU)", "yieldPct": 7.95, "tenureMonths": 40, "rating": "AAA", "minInvestment": 10000, "faceValue": 10000, "couponFreq": "Annual", "bondType": "PSU", "maturityDate": "2030-04-28", "logoText": "PFC", "logoColor": "#1d4ed8", "description": "Government-backed power financing AAA debenture with strong liquidity."},
    {"code": "HDFC-CRED-27", "name": "HDFC Credila EduFin Bond '27", "issuer": "HDFC Credila", "yieldPct": 9.45, "tenureMonths": 11, "rating": "AA+", "minInvestment": 1000, "faceValue": 1000, "couponFreq": "Monthly", "bondType": "Corporate", "maturityDate": "2027-11-18", "logoText": "HC", "logoColor": "#dc2626", "description": "Short-tenure education finance secured bond with AA+ credit safety."},
]

IPOS_SEED = [
    {"code": "IPO-SWIGGY-LOG", "name": "AeroGrid Logistics Ltd", "sector": "Logistics & Tech", "status": "OPEN", "priceBandLow": 412, "priceBandHigh": 435, "lotSize": 34, "issueSizeCr": 3420, "gmpPct": 24.5, "subscription": {"qib": 18.4, "nii": 29.2, "retail": 14.8, "total": 19.6}, "openDate": "2026-12-24", "closeDate": "2026-12-28", "listingDate": "2027-01-02", "description": "Automated cold-chain and AI drone-assisted last-mile logistics network across 140 cities."},
    {"code": "IPO-SOLARV", "name": "SolarVolt Renewables Ltd", "sector": "Clean Energy", "status": "OPEN", "priceBandLow": 280, "priceBandHigh": 296, "lotSize": 50, "issueSizeCr": 1850, "gmpPct": 38.2, "subscription": {"qib": 42.1, "nii": 64.5, "retail": 27.3, "total": 41.2}, "openDate": "2026-12-25", "closeDate": "2026-12-29", "listingDate": "2027-01-03", "description": "High-efficiency TOPCon solar module manufacturer expanding to 6 GW domestic capacity."},
    {"code": "IPO-QUANTUM", "name": "Bharat Quantum Chips Ltd", "sector": "Semiconductors", "status": "OPEN", "priceBandLow": 610, "priceBandHigh": 642, "lotSize": 23, "issueSizeCr": 4100, "gmpPct": 44.0, "subscription": {"qib": 54.2, "nii": 78.6, "retail": 31.4, "total": 52.8}, "openDate": "2026-12-26", "closeDate": "2026-12-30", "listingDate": "2027-01-04", "description": "Indigenous ATMP semiconductor packaging and automotive AI chip fabrication pioneer."},
    {"code": "IPO-FINPULSE", "name": "FinPulse Technologies Ltd", "sector": "Fintech", "status": "UPCOMING", "priceBandLow": 760, "priceBandHigh": 800, "lotSize": 18, "issueSizeCr": 5200, "gmpPct": 16.0, "subscription": {"qib": 0.0, "nii": 0.0, "retail": 0.0, "total": 0.0}, "openDate": "2027-01-04", "closeDate": "2027-01-07", "listingDate": "2027-01-12", "description": "Enterprise payment orchestration and embedded credit API platform serving 85,000 merchants."},
    {"code": "IPO-MEDNOVA", "name": "MedNova Diagnostics Ltd", "sector": "Healthcare", "status": "CLOSED", "priceBandLow": 520, "priceBandHigh": 548, "lotSize": 27, "issueSizeCr": 980, "gmpPct": 11.4, "subscription": {"qib": 12.8, "nii": 15.1, "retail": 8.4, "total": 11.5}, "openDate": "2026-12-16", "closeDate": "2026-12-19", "listingDate": "2026-12-24", "description": "AI-powered pathology and genomic screening chain across Tier-1 and Tier-2 metros."},
    {"code": "IPO-NEOMOB", "name": "NeoMobility EV Motors Ltd", "sector": "Automotive / EV", "status": "UPCOMING", "priceBandLow": 185, "priceBandHigh": 195, "lotSize": 76, "issueSizeCr": 2650, "gmpPct": 21.8, "subscription": {"qib": 0.0, "nii": 0.0, "retail": 0.0, "total": 0.0}, "openDate": "2027-01-08", "closeDate": "2027-01-11", "listingDate": "2027-01-16", "description": "Commercial electric 3-wheeler & last-mile fleet manufacturer operating 120+ fast swap hubs."},
]


async def seed_extended_data():
    db = get_database()
    if db is None:
        return

    now = datetime.now(timezone.utc)

    # 1. Indices & Commodities
    for idx in INDICES_SEED:
        existing = await db.indices.find_one({"symbol": idx["symbol"]})
        if not existing:
            doc = dict(idx)
            doc["change"] = round(doc["price"] - doc["previousClose"], 2)
            doc["pctChange"] = round((doc["change"] / doc["previousClose"]) * 100, 2)
            doc["updatedAt"] = now
            await db.indices.insert_one(doc)

    # 2. Seed all 65+ Indian, US & ETF companies (upsert by symbol without wiping existing user holdings!)
    inserted_stocks = 0
    for item in COMPANIES_CATALOG:
        existing = await db.stocks.find_one({"symbol": item["symbol"]})
        if not existing:
            doc = dict(item)
            doc["historicalPrices"] = _generate_stock_history(doc["currentPrice"], days=30)
            doc["createdAt"] = now
            doc["updatedAt"] = now
            await db.stocks.insert_one(doc)
            inserted_stocks += 1
        elif "market" not in existing or "currency" not in existing:
            await db.stocks.update_one(
                {"_id": existing["_id"]},
                {"$set": {
                    "market": item["market"],
                    "currency": item["currency"],
                    "assetType": item["assetType"],
                    "mtfEligible": item["mtfEligible"],
                    "mtfLeverage": item["mtfLeverage"],
                    "mostTraded": item["mostTraded"],
                    "fnoEnabled": item["fnoEnabled"],
                    "lotSize": item["lotSize"],
                }},
            )

    # Ensure any pre-existing stock doc has safe defaults
    await db.stocks.update_many(
        {"market": {"$exists": False}},
        {"$set": {"market": "US", "currency": "USD", "assetType": "STOCK", "mtfEligible": True, "mtfLeverage": 3, "mostTraded": False, "fnoEnabled": False}},
    )

    # 3. Mutual Funds (24 funds)
    for mf in MUTUAL_FUNDS_SEED:
        existing = await db.mutual_funds.find_one({"code": mf["code"]})
        if not existing:
            doc = dict(mf)
            annual_ret = mf["returns"]["y3"] / 100.0
            doc["navHistory"] = _generate_nav_history(mf["nav"], points=36, annual_return=annual_ret)
            doc["updatedAt"] = now
            await db.mutual_funds.insert_one(doc)

    # 4. NFOs, Bonds, IPOs
    for nfo in NFOS_SEED:
        await db.nfos.update_one({"code": nfo["code"]}, {"$setOnInsert": nfo}, upsert=True)
    for b in BONDS_SEED:
        await db.bonds.update_one({"code": b["code"]}, {"$setOnInsert": b}, upsert=True)
    for ipo in IPOS_SEED:
        await db.ipos.update_one({"code": ipo["code"]}, {"$setOnInsert": ipo}, upsert=True)

    logger.info(f"Extended super-app seeded ({inserted_stocks} new stocks added, {len(MUTUAL_FUNDS_SEED)} MFs, {len(BONDS_SEED)} bonds, {len(IPOS_SEED)} IPOs, {len(INDICES_SEED)} indices/commodities).")
