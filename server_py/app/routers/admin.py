from bson import ObjectId
from datetime import datetime, timezone
from fastapi import APIRouter, HTTPException, Depends
from app.core.database import get_database
from app.core.security import get_current_admin
from app.sockets import broadcast_news_event, broadcast_price_update

router = APIRouter(prefix="/api/admin", tags=["admin"])

@router.post("/stocks")
async def create_stock_admin(data: dict, admin: dict = Depends(get_current_admin)):
    db = get_database()
    data["symbol"] = data["symbol"].upper().strip()
    data["createdAt"] = datetime.now(timezone.utc)
    data["updatedAt"] = datetime.now(timezone.utc)
    res = await db.stocks.insert_one(data)
    data["_id"] = str(res.inserted_id)
    return data

@router.put("/stocks/{stock_id}")
async def update_stock_admin(stock_id: str, data: dict, admin: dict = Depends(get_current_admin)):
    db = get_database()
    try:
        oid = ObjectId(stock_id)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid stock ID")

    data["updatedAt"] = datetime.now(timezone.utc)
    data.pop("_id", None)
    res = await db.stocks.update_one({"_id": oid}, {"$set": data})
    if res.matched_count == 0:
        raise HTTPException(status_code=404, detail="Stock not found")
    
    updated = await db.stocks.find_one({"_id": oid})
    updated["_id"] = str(updated["_id"])
    return updated

@router.delete("/stocks/{stock_id}")
async def delete_stock_admin(stock_id: str, admin: dict = Depends(get_current_admin)):
    db = get_database()
    try:
        oid = ObjectId(stock_id)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid stock ID")

    res = await db.stocks.delete_one({"_id": oid})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Stock not found")
    return {"message": "Stock deleted successfully"}

@router.get("/users")
async def get_all_users_admin(admin: dict = Depends(get_current_admin)):
    db = get_database()
    cursor = db.users.find({}, {"password": 0}).sort("createdAt", -1)
    users = await cursor.to_list(100)
    for u in users:
        u["_id"] = str(u["_id"])
    return users

@router.get("/transactions")
async def get_all_transactions_admin(admin: dict = Depends(get_current_admin)):
    db = get_database()
    cursor = db.transactions.find({}).sort("createdAt", -1).limit(200)
    txs = await cursor.to_list(200)

    uids = list(set([t["userId"] for t in txs if "userId" in t]))
    sids = list(set([t["stockId"] for t in txs if "stockId" in t]))

    users_map = {str(u["_id"]): u["name"] for u in await db.users.find({"_id": {"$in": uids}}).to_list(200)}
    stocks_map = {str(s["_id"]): s["symbol"] for s in await db.stocks.find({"_id": {"$in": sids}}).to_list(200)}

    for t in txs:
        t["_id"] = str(t["_id"])
        t["userId"] = {"name": users_map.get(str(t.get("userId")), "Unknown")}
        t["stockId"] = {"symbol": stocks_map.get(str(t.get("stockId")), "—")}

    return txs

@router.post("/trigger-event")
async def trigger_market_event_admin(event: dict, admin: dict = Depends(get_current_admin)):
    """Admin tool to trigger custom shock (e.g. Flash Crash, Bull Rally, Earnings Beat)"""
    headline = event.get("headline", "🚨 Surprise Fed Interest Rate Decision Announced")
    impact = float(event.get("impact", -0.05))
    symbol = event.get("symbol", "ALL")

    db = get_database()
    if symbol == "ALL":
        stocks = await db.stocks.find({}).to_list(100)
        for s in stocks:
            new_p = round(s["currentPrice"] * (1 + impact), 2)
            chg = round(new_p - s["previousPrice"], 2)
            pct = round((chg / s["previousPrice"] * 100), 2) if s["previousPrice"] > 0 else 0.0
            await db.stocks.update_one({"_id": s["_id"]}, {"$set": {"currentPrice": new_p, "priceChange": chg, "percentageChange": pct}})
            await broadcast_price_update({"_id": str(s["_id"]), "symbol": s["symbol"], "currentPrice": new_p, "priceChange": chg, "percentageChange": pct})
    else:
        stock = await db.stocks.find_one({"symbol": symbol})
        if stock:
            new_p = round(stock["currentPrice"] * (1 + impact), 2)
            chg = round(new_p - stock["previousPrice"], 2)
            pct = round((chg / stock["previousPrice"] * 100), 2) if stock["previousPrice"] > 0 else 0.0
            await db.stocks.update_one({"_id": stock["_id"]}, {"$set": {"currentPrice": new_p, "priceChange": chg, "percentageChange": pct}})
            await broadcast_price_update({"_id": str(stock["_id"]), "symbol": stock["symbol"], "currentPrice": new_p, "priceChange": chg, "percentageChange": pct})

    await broadcast_news_event({"headline": headline, "symbol": symbol, "impact": impact})
    return {"message": f"Market event '{headline}' triggered successfully with {impact*100:+.1f}% impact."}
