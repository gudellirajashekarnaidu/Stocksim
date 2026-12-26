from bson import ObjectId
from fastapi import APIRouter, HTTPException, Depends
from config.db import get_database
from middleware.auth_middleware import get_current_user

router = APIRouter(prefix="/api/market", tags=["market"])

@router.get("/movers")
async def get_market_movers():
    db = get_database()
    cursor = db.stocks.find(
        {},
        {"symbol": 1, "companyName": 1, "currentPrice": 1, "previousPrice": 1, "priceChange": 1, "percentageChange": 1, "sector": 1}
    )
    stocks = await cursor.to_list(100)

    calculated = []
    for s in stocks:
        prev = s.get("previousPrice", 0)
        curr = s.get("currentPrice", 0)
        change = round(curr - prev, 2)
        pct = round((change / prev * 100), 2) if prev > 0 else 0.0
        calculated.append({
            "_id": str(s["_id"]),
            "symbol": s["symbol"],
            "companyName": s["companyName"],
            "currentPrice": curr,
            "previousPrice": prev,
            "priceChange": change,
            "percentageChange": pct,
            "pct": pct,
            "sector": s.get("sector")
        })

    sorted_by_pct = sorted(calculated, key=lambda x: x["pct"], reverse=True)
    gainers = sorted_by_pct[:5]
    losers = sorted(calculated, key=lambda x: x["pct"])[:5]

    return {"gainers": gainers, "losers": losers}

@router.get("/leaderboard")
async def get_leaderboard():
    db = get_database()
    users = await db.users.find({"role": "USER"}, {"name": 1, "virtualBalance": 1}).to_list(100)
    
    portfolios = await db.portfolios.find({}).to_list(100)
    stocks = await db.stocks.find({}, {"currentPrice": 1}).to_list(100)
    stock_prices = {str(s["_id"]): s["currentPrice"] for s in stocks}

    portfolio_map = {}
    for p in portfolios:
        uid = str(p["userId"])
        h_val = 0.0
        for h in p.get("holdings", []):
            sid = str(h["stockId"])
            price = stock_prices.get(sid, 0.0)
            h_val += h["quantity"] * price
        portfolio_map[uid] = round(h_val, 2)

    ranked = []
    for u in users:
        uid = str(u["_id"])
        cash = u.get("virtualBalance", 100000.0)
        holdings_val = portfolio_map.get(uid, 0.0)
        tot = round(cash + holdings_val, 2)
        return_pct = round(((tot - 100000.0) / 100000.0) * 100, 2)
        
        ranked.append({
            "_id": uid,
            "name": u.get("name", "Trader"),
            "cashBalance": cash,
            "holdingsValue": holdings_val,
            "totalValue": tot,
            "returnPct": return_pct
        })

    ranked.sort(key=lambda x: x["totalValue"], reverse=True)
    for i, item in enumerate(ranked):
        item["rank"] = i + 1

    return ranked[:25]

@router.get("/watchlist")
async def get_watchlist(current_user: dict = Depends(get_current_user)):
    db = get_database()
    user_id = ObjectId(current_user["_id"])
    wl = await db.watchlists.find_one({"userId": user_id})
    if not wl or not wl.get("stocks"):
        return []

    stock_ids = [ObjectId(sid) for sid in wl["stocks"] if ObjectId.is_valid(sid)]
    cursor = db.stocks.find(
        {"_id": {"$in": stock_ids}},
        {"symbol": 1, "companyName": 1, "currentPrice": 1, "previousPrice": 1, "sector": 1, "priceChange": 1, "percentageChange": 1}
    )
    stocks = await cursor.to_list(50)
    for s in stocks:
        s["_id"] = str(s["_id"])
    return stocks

@router.post("/watchlist/{stock_id}")
async def toggle_watchlist(stock_id: str, current_user: dict = Depends(get_current_user)):
    db = get_database()
    user_id = ObjectId(current_user["_id"])
    wl = await db.watchlists.find_one({"userId": user_id})

    if not wl:
        await db.watchlists.insert_one({"userId": user_id, "stocks": [stock_id]})
        return {"watched": True, "message": "Added to watchlist"}

    stocks_list = wl.get("stocks", [])
    if stock_id in stocks_list:
        stocks_list.remove(stock_id)
        await db.watchlists.update_one({"userId": user_id}, {"$set": {"stocks": stocks_list}})
        return {"watched": False, "message": "Removed from watchlist"}
    else:
        stocks_list.append(stock_id)
        await db.watchlists.update_one({"userId": user_id}, {"$set": {"stocks": stocks_list}})
        return {"watched": True, "message": "Added to watchlist"}

@router.get("/watchlist/{stock_id}/status")
async def get_watch_status(stock_id: str, current_user: dict = Depends(get_current_user)):
    db = get_database()
    user_id = ObjectId(current_user["_id"])
    wl = await db.watchlists.find_one({"userId": user_id})
    watched = (stock_id in wl.get("stocks", [])) if wl else False
    return {"watched": watched}

@router.get("/overview")
async def get_market_overview():
    db = get_database()
    stocks = await db.stocks.find({}, {"currentPrice": 1, "previousPrice": 1}).to_list(100)
    advancing = sum(1 for s in stocks if s.get("currentPrice", 0) >= s.get("previousPrice", 0))
    declining = len(stocks) - advancing

    return {
        "totalStocks": len(stocks),
        "advancing": advancing,
        "declining": declining,
        "marketStatus": "REGULAR_HOURS_OPEN",
        "benchmarkSp500": 5140.24,
        "benchmarkNasdaq": 16288.30
    }

@router.get("/sectors")
async def get_sector_performance():
    db = get_database()
    stocks = await db.stocks.find({}, {"sector": 1, "percentageChange": 1, "currentPrice": 1}).to_list(100)
    
    sector_stats = {}
    for s in stocks:
        sec = s.get("sector") or "General"
        pct = s.get("percentageChange", 0.0)
        if sec not in sector_stats:
            sector_stats[sec] = {"totalPct": 0.0, "count": 0}
        sector_stats[sec]["totalPct"] += pct
        sector_stats[sec]["count"] += 1

    result = []
    for sec, data in sector_stats.items():
        avg_pct = round(data["totalPct"] / data["count"], 2) if data["count"] > 0 else 0.0
        result.append({
            "sector": sec,
            "averageChange": avg_pct,
            "stockCount": data["count"]
        })

    result.sort(key=lambda x: x["averageChange"], reverse=True)
    return result
