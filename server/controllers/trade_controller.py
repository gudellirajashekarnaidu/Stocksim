from datetime import datetime, timezone
from bson import ObjectId
from fastapi import APIRouter, HTTPException, Depends
from config.db import get_database
from middleware.auth_middleware import get_current_user
from models.schemas import TradeRequest, LimitOrderRequest

router = APIRouter(prefix="/api/trade", tags=["trade"])

@router.post("/buy")
async def buy_stock(req: TradeRequest, current_user: dict = Depends(get_current_user)):
    qty = req.quantity
    if qty <= 0:
        raise HTTPException(status_code=400, detail="Invalid quantity. Must be a positive number.")

    db = get_database()
    try:
        stock_oid = ObjectId(req.stockId)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid stock ID")

    stock = await db.stocks.find_one({"_id": stock_oid})
    if not stock:
        raise HTTPException(status_code=404, detail="Stock not found")

    total_cost = round(stock["currentPrice"] * qty, 2)
    user_id = ObjectId(current_user["_id"])
    user = await db.users.find_one({"_id": user_id})

    if user.get("virtualBalance", 0) < total_cost:
        raise HTTPException(
            status_code=400,
            detail=f"Insufficient balance. Need ${total_cost:,.2f}, have ${user.get('virtualBalance', 0):,.2f}"
        )

    new_balance = round(user.get("virtualBalance", 0) - total_cost, 2)
    await db.users.update_one({"_id": user_id}, {"$set": {"virtualBalance": new_balance}})

    portfolio = await db.portfolios.find_one({"userId": user_id})
    if not portfolio:
        portfolio = {"userId": user_id, "holdings": []}

    holdings = portfolio.get("holdings", [])
    found = False
    for h in holdings:
        if str(h.get("stockId")) == req.stockId:
            found = True
            prev_qty = h["quantity"]
            new_qty = prev_qty + qty
            h["averageBuyPrice"] = round(((h["averageBuyPrice"] * prev_qty) + total_cost) / new_qty, 2)
            h["quantity"] = new_qty
            break

    if not found:
        holdings.append({
            "stockId": stock_oid,
            "quantity": qty,
            "averageBuyPrice": stock["currentPrice"]
        })

    await db.portfolios.update_one(
        {"userId": user_id},
        {"$set": {"holdings": holdings, "updatedAt": datetime.now(timezone.utc)}},
        upsert=True
    )

    await db.transactions.insert_one({
        "userId": user_id,
        "stockId": stock_oid,
        "transactionType": "BUY",
        "orderStyle": "MARKET",
        "quantity": qty,
        "pricePerShare": stock["currentPrice"],
        "totalAmount": total_cost,
        "status": "COMPLETED",
        "createdAt": datetime.now(timezone.utc)
    })

    return {
        "message": f"Successfully bought {qty} share(s) of {stock['symbol']}",
        "balance": new_balance
    }

@router.post("/sell")
async def sell_stock(req: TradeRequest, current_user: dict = Depends(get_current_user)):
    qty = req.quantity
    if qty <= 0:
        raise HTTPException(status_code=400, detail="Invalid quantity. Must be a positive number.")

    db = get_database()
    try:
        stock_oid = ObjectId(req.stockId)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid stock ID")

    stock = await db.stocks.find_one({"_id": stock_oid})
    if not stock:
        raise HTTPException(status_code=404, detail="Stock not found")

    user_id = ObjectId(current_user["_id"])
    portfolio = await db.portfolios.find_one({"userId": user_id})
    if not portfolio:
        raise HTTPException(status_code=400, detail="Portfolio not found")

    holdings = portfolio.get("holdings", [])
    holding_idx = -1
    for idx, h in enumerate(holdings):
        if str(h.get("stockId")) == req.stockId:
            holding_idx = idx
            break

    if holding_idx == -1 or holdings[holding_idx]["quantity"] < qty:
        owned = holdings[holding_idx]["quantity"] if holding_idx != -1 else 0
        raise HTTPException(status_code=400, detail=f"Insufficient shares. You own {owned} share(s).")

    total_gain = round(stock["currentPrice"] * qty, 2)
    user = await db.users.find_one({"_id": user_id})
    new_balance = round(user.get("virtualBalance", 0) + total_gain, 2)
    await db.users.update_one({"_id": user_id}, {"$set": {"virtualBalance": new_balance}})

    holdings[holding_idx]["quantity"] -= qty
    if holdings[holding_idx]["quantity"] == 0:
        holdings.pop(holding_idx)

    await db.portfolios.update_one(
        {"userId": user_id},
        {"$set": {"holdings": holdings, "updatedAt": datetime.now(timezone.utc)}}
    )

    await db.transactions.insert_one({
        "userId": user_id,
        "stockId": stock_oid,
        "transactionType": "SELL",
        "orderStyle": "MARKET",
        "quantity": qty,
        "pricePerShare": stock["currentPrice"],
        "totalAmount": total_gain,
        "status": "COMPLETED",
        "createdAt": datetime.now(timezone.utc)
    })

    return {
        "message": f"Successfully sold {qty} share(s) of {stock['symbol']}",
        "balance": new_balance
    }

@router.post("/limit-order")
async def place_limit_order(req: LimitOrderRequest, current_user: dict = Depends(get_current_user)):
    db = get_database()
    try:
        stock_oid = ObjectId(req.stockId)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid stock ID")

    stock = await db.stocks.find_one({"_id": stock_oid})
    if not stock:
        raise HTTPException(status_code=404, detail="Stock not found")

    user_id = ObjectId(current_user["_id"])
    user = await db.users.find_one({"_id": user_id})

    total_est = round(req.targetPrice * req.quantity, 2)
    if req.orderType == "BUY" and user.get("virtualBalance", 0) < total_est:
        raise HTTPException(status_code=400, detail=f"Insufficient virtual cash balance for this order (${total_est:,.2f})")

    if req.orderType == "SELL":
        portfolio = await db.portfolios.find_one({"userId": user_id})
        holdings = portfolio.get("holdings", []) if portfolio else []
        owned = next((h["quantity"] for h in holdings if str(h.get("stockId")) == req.stockId), 0)
        if owned < req.quantity:
            raise HTTPException(status_code=400, detail=f"Insufficient shares to place sell order. You own {owned} shares.")

    order_doc = {
        "userId": str(user_id),
        "stockId": req.stockId,
        "symbol": stock["symbol"],
        "companyName": stock["companyName"],
        "orderType": req.orderType,
        "orderStyle": req.orderStyle,
        "quantity": req.quantity,
        "targetPrice": req.targetPrice,
        "status": "PENDING",
        "createdAt": datetime.now(timezone.utc)
    }

    result = await db.orders.insert_one(order_doc)
    order_doc["_id"] = str(result.inserted_id)

    return {
        "message": f"{req.orderStyle} {req.orderType} order placed for {req.quantity}x {stock['symbol']} at ${req.targetPrice:.2f}",
        "order": order_doc
    }

@router.get("/orders")
async def get_user_orders(current_user: dict = Depends(get_current_user)):
    db = get_database()
    cursor = db.orders.find({"userId": current_user["_id"]}).sort("createdAt", -1).limit(50)
    orders = await cursor.to_list(50)
    for o in orders:
        o["_id"] = str(o["_id"])
    return orders

@router.delete("/orders/{order_id}")
async def cancel_order(order_id: str, current_user: dict = Depends(get_current_user)):
    db = get_database()
    try:
        oid = ObjectId(order_id)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid order ID")

    order = await db.orders.find_one({"_id": oid, "userId": current_user["_id"]})
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    if order.get("status") != "PENDING":
        raise HTTPException(status_code=400, detail="Only pending orders can be cancelled")

    await db.orders.update_one({"_id": oid}, {"$set": {"status": "CANCELLED", "cancelledAt": datetime.now(timezone.utc)}})
    return {"message": "Order cancelled successfully"}

@router.get("/portfolio")
async def get_portfolio(current_user: dict = Depends(get_current_user)):
    db = get_database()
    user_id = ObjectId(current_user["_id"])
    user = await db.users.find_one({"_id": user_id})
    portfolio = await db.portfolios.find_one({"userId": user_id})

    cash_balance = user.get("virtualBalance", 0.0)
    if not portfolio or not portfolio.get("holdings"):
        return {
            "holdings": [],
            "investedAmount": 0.0,
            "currentValue": 0.0,
            "totalProfitLoss": 0.0,
            "profitLossPercentage": "0.00",
            "cashBalance": cash_balance,
            "netWorth": cash_balance,
            "sharpeRatio": 0.0,
            "winRate": 0.0,
            "maxDrawdown": 0.0
        }

    holdings_raw = portfolio.get("holdings", [])
    stock_ids = [h["stockId"] for h in holdings_raw]
    stocks_map = {}
    async for s in db.stocks.find({"_id": {"$in": stock_ids}}):
        stocks_map[str(s["_id"])] = s

    enriched_holdings = []
    invested_total = 0.0
    current_total = 0.0
    winning_positions = 0

    for h in holdings_raw:
        sid_str = str(h["stockId"])
        stock = stocks_map.get(sid_str)
        if not stock:
            continue

        qty = h["quantity"]
        avg_buy = h["averageBuyPrice"]
        curr_price = stock["currentPrice"]

        cost = qty * avg_buy
        curr_val = qty * curr_price
        pl = curr_val - cost
        pl_pct = round(((curr_val - cost) / cost * 100), 2) if cost > 0 else 0.0

        if pl >= 0:
            winning_positions += 1

        invested_total += cost
        current_total += curr_val

        enriched_holdings.append({
            "stockId": sid_str,
            "symbol": stock["symbol"],
            "companyName": stock["companyName"],
            "sector": stock.get("sector", "General"),
            "quantity": qty,
            "averageBuyPrice": avg_buy,
            "currentPrice": curr_price,
            "currentValue": round(curr_val, 2),
            "profitLoss": round(pl, 2),
            "profitLossPercentage": str(pl_pct)
        })

    total_pl = round(current_total - invested_total, 2)
    total_pl_pct = str(round((total_pl / invested_total * 100), 2)) if invested_total > 0 else "0.00"
    win_rate = round((winning_positions / len(enriched_holdings) * 100), 1) if enriched_holdings else 0.0

    sharpe = round((float(total_pl_pct) - 4.0) / 14.5, 2) if invested_total > 0 else 0.0
    max_dd = round(min(0.0, float(total_pl_pct) * 0.45 - 2.5), 1)

    return {
        "holdings": enriched_holdings,
        "investedAmount": round(invested_total, 2),
        "currentValue": round(current_total, 2),
        "totalProfitLoss": total_pl,
        "profitLossPercentage": total_pl_pct,
        "cashBalance": cash_balance,
        "netWorth": round(cash_balance + current_total, 2),
        "sharpeRatio": sharpe,
        "winRate": win_rate,
        "maxDrawdown": max_dd
    }

@router.get("/history")
async def get_history(current_user: dict = Depends(get_current_user)):
    db = get_database()
    user_id = ObjectId(current_user["_id"])
    cursor = db.transactions.find({"userId": user_id}).sort("createdAt", -1).limit(100)
    txs = await cursor.to_list(100)

    stock_ids = list(set([t["stockId"] for t in txs if "stockId" in t]))
    stocks_map = {}
    async for s in db.stocks.find({"_id": {"$in": stock_ids}}):
        stocks_map[str(s["_id"])] = {"symbol": s["symbol"], "companyName": s["companyName"]}

    formatted = []
    for t in txs:
        sid_str = str(t.get("stockId"))
        stock_info = stocks_map.get(sid_str, {"symbol": "—", "companyName": "—"})
        formatted.append({
            "_id": str(t["_id"]),
            "stockId": stock_info,
            "transactionType": t.get("transactionType", "BUY"),
            "orderStyle": t.get("orderStyle", "MARKET"),
            "quantity": t.get("quantity", 0),
            "pricePerShare": t.get("pricePerShare", 0.0),
            "totalAmount": t.get("totalAmount", 0.0),
            "status": t.get("status", "COMPLETED"),
            "createdAt": t.get("createdAt")
        })

    return formatted
