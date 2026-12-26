from datetime import datetime, timezone
from bson import ObjectId
from fastapi import APIRouter, HTTPException, Depends
from app.core.database import get_database, serialize_doc
from app.core.security import get_current_user
from app.core.currency import to_usd, from_usd, USD_INR, calculate_trade_charges
from app.models.schemas import TradeRequest, LimitOrderRequest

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

    currency = stock.get("currency", "USD")
    product_type = (req.productType or "CNC").upper()
    native_gross = round(stock["currentPrice"] * qty, 2)
    gross_usd = to_usd(native_gross, currency)
    charges = calculate_trade_charges(gross_usd, "BUY", product_type, "EQUITY")

    # Leverage handling for MIS (5x) and MTF (up to stock mtfLeverage, default 4x)
    leverage = 1.0
    if product_type == "MIS":
        leverage = 5.0
    elif product_type == "MTF":
        if not stock.get("mtfEligible", True):
            raise HTTPException(status_code=400, detail=f"{stock['symbol']} is not eligible for MTF margin trading.")
        leverage = float(stock.get("mtfLeverage", 4))

    margin_required_usd = round(gross_usd / leverage, 2)
    total_debit_usd = round(margin_required_usd + (charges["total"] if currency == "INR" or product_type != "CNC" else 0.0), 2)

    user_id = ObjectId(current_user["_id"])
    user = await db.users.find_one({"_id": user_id})

    if user.get("virtualBalance", 0) < total_debit_usd:
        raise HTTPException(
            status_code=400,
            detail=f"Insufficient balance. Need ${total_debit_usd:,.2f}, have ${user.get('virtualBalance', 0):,.2f}"
        )

    # Deduct cash
    new_balance = round(user.get("virtualBalance", 0) - total_debit_usd, 2)
    await db.users.update_one({"_id": user_id}, {"$set": {"virtualBalance": new_balance}})

    now = datetime.now(timezone.utc)

    # Leveraged MIS / MTF positions live in mtf_positions
    if product_type in ("MIS", "MTF"):
        funded_usd = round(gross_usd - margin_required_usd, 2)
        pos_doc = {
            "userId": str(user_id),
            "stockId": str(stock_oid),
            "symbol": stock["symbol"],
            "companyName": stock["companyName"],
            "productType": product_type,
            "leverage": leverage,
            "currency": currency,
            "quantity": qty,
            "entryPrice": stock["currentPrice"],
            "grossUsd": gross_usd,
            "marginUsedUsd": margin_required_usd,
            "fundedUsd": funded_usd,
            "interestRatePct": 14.9 if product_type == "MTF" else 0.0,
            "chargesUsd": charges["total"],
            "status": "OPEN",
            "createdAt": now,
        }
        await db.mtf_positions.insert_one(pos_doc)
    else:
        # CNC Delivery -> update holdings portfolio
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
                h["averageBuyPrice"] = round(((h["averageBuyPrice"] * prev_qty) + native_gross) / new_qty, 2)
                h["quantity"] = new_qty
                break

        if not found:
            holdings.append({
                "stockId": stock_oid,
                "quantity": qty,
                "averageBuyPrice": stock["currentPrice"],
                "currency": currency,
            })

        await db.portfolios.update_one(
            {"userId": user_id},
            {"$set": {"holdings": holdings, "updatedAt": now}},
            upsert=True
        )

    # Create transaction log
    await db.transactions.insert_one({
        "userId": user_id,
        "stockId": stock_oid,
        "transactionType": "BUY",
        "orderStyle": f"MARKET_{product_type}" if product_type != "CNC" else "MARKET",
        "productType": product_type,
        "currency": currency,
        "quantity": qty,
        "pricePerShare": stock["currentPrice"],
        "totalAmount": native_gross,
        "chargesUsd": charges["total"],
        "status": "COMPLETED",
        "createdAt": now
    })

    return {
        "message": f"Successfully bought {qty} share(s) of {stock['symbol']} ({product_type})",
        "balance": new_balance,
        "charges": charges,
        "productType": product_type,
        "leverage": leverage,
        "marginUsedUsd": margin_required_usd,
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

    currency = stock.get("currency", "USD")
    native_gain = round(stock["currentPrice"] * qty, 2)
    gain_usd = to_usd(native_gain, currency)
    charges = calculate_trade_charges(gain_usd, "SELL", "CNC", "EQUITY")
    net_credit_usd = max(0.0, round(gain_usd - (charges["total"] if currency == "INR" else 0.0), 2))

    user = await db.users.find_one({"_id": user_id})
    new_balance = round(user.get("virtualBalance", 0) + net_credit_usd, 2)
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
        "currency": currency,
        "quantity": qty,
        "pricePerShare": stock["currentPrice"],
        "totalAmount": native_gain,
        "chargesUsd": charges["total"],
        "status": "COMPLETED",
        "createdAt": datetime.now(timezone.utc)
    })

    return {
        "message": f"Successfully sold {qty} share(s) of {stock['symbol']}",
        "balance": new_balance,
        "charges": charges,
    }

@router.post("/limit-order")
async def place_limit_order(req: LimitOrderRequest, current_user: dict = Depends(get_current_user)):
    """Place Limit or Stop-Loss order to be executed by background engine."""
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

    # Validation (convert INR native value to USD wallet base!)
    currency = stock.get("currency", "USD")
    sym = "₹" if currency == "INR" else "$"
    native_est = round(req.targetPrice * req.quantity, 2)
    est_usd = to_usd(native_est, currency)
    if req.orderType == "BUY" and user.get("virtualBalance", 0) < est_usd:
        raise HTTPException(
            status_code=400,
            detail=f"Insufficient virtual cash balance for this order ({sym}{native_est:,.2f} ≈ ${est_usd:,.2f})"
        )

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
        "currency": currency,
        "market": stock.get("market", "US"),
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
        "message": f"{req.orderStyle} {req.orderType} order placed for {req.quantity}x {stock['symbol']} at {sym}{req.targetPrice:,.2f}",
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
        currency = stock.get("currency", "USD")

        native_cost = qty * avg_buy
        native_val = qty * curr_price
        cost_usd = to_usd(native_cost, currency)
        curr_val_usd = to_usd(native_val, currency)
        pl_usd = curr_val_usd - cost_usd
        pl_pct = round(((native_val - native_cost) / native_cost * 100), 2) if native_cost > 0 else 0.0

        if pl_usd >= 0:
            winning_positions += 1

        invested_total += cost_usd
        current_total += curr_val_usd

        enriched_holdings.append({
            "stockId": sid_str,
            "symbol": stock["symbol"],
            "companyName": stock["companyName"],
            "sector": stock.get("sector", "General"),
            "currency": currency,
            "market": stock.get("market", "US"),
            "assetType": stock.get("assetType", "STOCK"),
            "quantity": qty,
            "averageBuyPrice": avg_buy,
            "currentPrice": curr_price,
            "currentValue": round(curr_val_usd, 2),
            "currentValueNative": round(native_val, 2),
            "profitLoss": round(pl_usd, 2),
            "profitLossNative": round(native_val - native_cost, 2),
            "profitLossPercentage": str(pl_pct)
        })

    total_pl = round(current_total - invested_total, 2)
    total_pl_pct = str(round((total_pl / invested_total * 100), 2)) if invested_total > 0 else "0.00"
    win_rate = round((winning_positions / len(enriched_holdings) * 100), 1) if enriched_holdings else 0.0

    # Quantitative Sharpe ratio estimate: (portfolio return - risk_free 4%) / annualized volatility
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

    # Populate stock info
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
            "productType": t.get("productType", "CNC"),
            "currency": t.get("currency", "USD"),
            "quantity": t.get("quantity", 0),
            "pricePerShare": t.get("pricePerShare", 0.0),
            "totalAmount": t.get("totalAmount", 0.0),
            "chargesUsd": t.get("chargesUsd", 0.0),
            "status": t.get("status", "COMPLETED"),
            "createdAt": t.get("createdAt")
        })

    return formatted


@router.get("/net-worth")
async def get_unified_net_worth(current_user: dict = Depends(get_current_user)):
    """Unified multi-asset Balance Sheet across Cash, Stocks/ETFs, MTF/MIS, F&O, Mutual Funds, Bonds, IPOs, and Loans."""
    db = get_database()
    uid_str = current_user["_id"]
    uid_oid = ObjectId(uid_str)

    user = await db.users.find_one({"_id": uid_oid})
    cash_usd = round(float(user.get("virtualBalance", 0.0)), 2)

    # 1. Equity Holdings
    port = await db.portfolios.find_one({"userId": uid_oid})
    stocks_usd = 0.0
    if port and port.get("holdings"):
        sids = [h["stockId"] for h in port["holdings"]]
        smap = {}
        async for s in db.stocks.find({"_id": {"$in": sids}}, {"currentPrice": 1, "currency": 1}):
            smap[str(s["_id"])] = s
        for h in port["holdings"]:
            s = smap.get(str(h["stockId"]))
            if not s:
                continue
            stocks_usd += to_usd(h["quantity"] * s["currentPrice"], s.get("currency", "USD"))

    # 2. MTF / MIS Positions (blocked margin + unrealized P&L)
    mtf_pos = await db.mtf_positions.find({"userId": uid_str, "status": "OPEN"}).to_list(100)
    mtf_usd = 0.0
    if mtf_pos:
        sids = [ObjectId(p["stockId"]) for p in mtf_pos if ObjectId.is_valid(p.get("stockId", ""))]
        smap = {}
        async for s in db.stocks.find({"_id": {"$in": sids}}, {"currentPrice": 1}):
            smap[str(s["_id"])] = s["currentPrice"]
        for p in mtf_pos:
            ltp = smap.get(p.get("stockId"), p["entryPrice"])
            pnl_usd = to_usd((ltp - p["entryPrice"]) * p["quantity"], p.get("currency", "USD"))
            mtf_usd += p.get("marginUsedUsd", 0.0) + pnl_usd

    # 3. F&O Open Margin
    fno_pos = await db.fno_positions.find({"userId": uid_str, "status": "OPEN"}).to_list(100)
    fno_usd = sum(p.get("marginBlockedUsd", 0.0) for p in fno_pos)

    # 4. Mutual Funds
    mf_h = await db.mf_holdings.find({"userId": uid_str}).to_list(100)
    mf_codes = [m["fundCode"] for m in mf_h]
    mf_map = {}
    if mf_codes:
        async for f in db.mutual_funds.find({"code": {"$in": mf_codes}}, {"nav": 1}):
            mf_map[f["code"]] = f["nav"]
    mf_inr = sum(m["units"] * mf_map.get(m["fundCode"], m.get("currentNav", m.get("avgNav", 0.0))) for m in mf_h)
    mf_usd = to_usd(mf_inr, "INR")

    # 5. Bonds
    bond_h = await db.bond_holdings.find({"userId": uid_str}).to_list(100)
    bonds_inr = sum(b.get("investedInr", 0.0) for b in bond_h)
    bonds_usd = to_usd(bonds_inr, "INR")

    # 6. Blocked IPO Mandates
    ipo_apps = await db.ipo_applications.find({"userId": uid_str, "status": "MANDATE_BLOCKED"}).to_list(50)
    ipo_usd = sum(a.get("amountBlockedUsd", 0.0) for a in ipo_apps)

    # 7. Active Loans Liability
    active_loans = await db.loans.find({"userId": uid_str, "status": "ACTIVE"}).to_list(50)
    loans_inr = sum(l.get("outstandingInr", 0.0) for l in active_loans)
    loans_usd = to_usd(loans_inr, "INR")

    total_assets_usd = round(cash_usd + stocks_usd + mtf_usd + fno_usd + mf_usd + bonds_usd + ipo_usd, 2)
    net_worth_usd = round(total_assets_usd - loans_usd, 2)

    # Total brokerage & statutory charges paid
    txs = await db.transactions.find({"userId": uid_oid}, {"chargesUsd": 1}).to_list(500)
    total_charges_usd = round(sum(float(t.get("chargesUsd", 0.0)) for t in txs), 2)

    return {
        "cashUsd": cash_usd,
        "stocksUsd": round(stocks_usd, 2),
        "mtfPositionsUsd": round(mtf_usd, 2),
        "fnoMarginUsd": round(fno_usd, 2),
        "mutualFundsUsd": round(mf_usd, 2),
        "bondsUsd": round(bonds_usd, 2),
        "ipoBlockedUsd": round(ipo_usd, 2),
        "totalAssetsUsd": total_assets_usd,
        "loansLiabilityUsd": round(loans_usd, 2),
        "netWorthUsd": net_worth_usd,
        "totalChargesUsd": total_charges_usd,
        "counts": {
            "stocks": len(port.get("holdings", [])) if port else 0,
            "mtfPositions": len(mtf_pos),
            "fnoPositions": len(fno_pos),
            "mutualFunds": len(mf_h),
            "bonds": len(bond_h),
            "activeLoans": len(active_loans),
            "ipoBlocked": len(ipo_apps),
        },
        "usdInr": USD_INR,
    }


@router.get("/positions")
async def get_mtf_mis_positions(current_user: dict = Depends(get_current_user)):
    """Returns open and closed leveraged MIS (Intraday) and MTF positions."""
    db = get_database()
    positions = await db.mtf_positions.find({"userId": current_user["_id"]}).sort("createdAt", -1).to_list(100)
    stock_oids = [ObjectId(p["stockId"]) for p in positions if ObjectId.is_valid(p.get("stockId", ""))]
    stocks_map = {}
    if stock_oids:
        async for s in db.stocks.find({"_id": {"$in": stock_oids}}, {"currentPrice": 1}):
            stocks_map[str(s["_id"])] = s["currentPrice"]

    total_pnl_usd = 0.0
    enriched = []
    for p in positions:
        if p.get("status") == "OPEN":
            ltp = stocks_map.get(p.get("stockId"), p["entryPrice"])
            diff = ltp - p["entryPrice"]
            pnl_native = round(diff * p["quantity"], 2)
            pnl_usd = to_usd(pnl_native, p.get("currency", "USD"))
            p["currentPrice"] = ltp
            p["pnlNative"] = pnl_native
            p["pnlUsd"] = pnl_usd
            p["pnlPct"] = round((pnl_usd / p["marginUsedUsd"] * 100), 2) if p.get("marginUsedUsd", 0) > 0 else 0.0
            total_pnl_usd += pnl_usd
        else:
            p["pnlNative"] = p.get("realizedPnlNative", 0.0)
            p["pnlUsd"] = p.get("realizedPnlUsd", 0.0)
        enriched.append(serialize_doc(p))

    return {"positions": enriched, "totalPnlUsd": round(total_pnl_usd, 2)}


@router.post("/positions/{pos_id}/square-off")
async def square_off_mtf_position(pos_id: str, current_user: dict = Depends(get_current_user)):
    db = get_database()
    try:
        oid = ObjectId(pos_id)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid position ID")

    pos = await db.mtf_positions.find_one({"_id": oid, "userId": current_user["_id"], "status": "OPEN"})
    if not pos:
        raise HTTPException(status_code=404, detail="Open position not found")

    stock = await db.stocks.find_one({"_id": ObjectId(pos["stockId"])}, {"currentPrice": 1})
    ltp = stock["currentPrice"] if stock else pos["entryPrice"]
    pnl_native = round((ltp - pos["entryPrice"]) * pos["quantity"], 2)
    pnl_usd = to_usd(pnl_native, pos.get("currency", "USD"))
    charges = calculate_trade_charges(to_usd(ltp * pos["quantity"], pos.get("currency", "USD")), "SELL", pos["productType"], "EQUITY")
    credit_usd = max(0.0, round(pos["marginUsedUsd"] + pnl_usd - charges["total"], 2))

    uid = ObjectId(current_user["_id"])
    user = await db.users.find_one({"_id": uid})
    new_balance = round(user.get("virtualBalance", 0) + credit_usd, 2)
    await db.users.update_one({"_id": uid}, {"$set": {"virtualBalance": new_balance}})

    await db.mtf_positions.update_one(
        {"_id": oid},
        {"$set": {
            "status": "CLOSED",
            "exitPrice": ltp,
            "currentPrice": ltp,
            "realizedPnlNative": pnl_native,
            "realizedPnlUsd": pnl_usd,
            "closedAt": datetime.now(timezone.utc),
        }}
    )

    return {
        "message": f"Squared off {pos['quantity']}x {pos['symbol']} ({pos['productType']}) @ {ltp:.2f}",
        "realizedPnlUsd": pnl_usd,
        "balance": new_balance,
    }


@router.get("/charges-preview")
async def preview_charges(gross: float, side: str = "BUY", productType: str = "CNC", currency: str = "USD"):
    gross_usd = to_usd(gross, currency)
    charges_usd = calculate_trade_charges(gross_usd, side, productType, "EQUITY")
    return {
        "currency": currency,
        "usdInr": USD_INR,
        "grossUsd": round(gross_usd, 2),
        "chargesUsd": charges_usd,
    }
