from datetime import datetime, timezone
from typing import Literal, Optional
from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from app.core.database import get_database, serialize_doc
from app.core.security import get_current_user
from app.core.currency import to_usd, USD_INR, calculate_trade_charges
from app.services.options_math import (
    black_scholes,
    days_to_expiry,
    generate_option_chain,
    get_upcoming_expiries,
)

router = APIRouter(prefix="/api/fno", tags=["fno"])


class FnoTradeRequest(BaseModel):
    symbol: str
    instrumentType: Literal["CE", "PE", "FUT"]
    side: Literal["BUY", "SELL"]
    expiry: str
    strike: Optional[float] = 0.0
    lots: int = Field(..., gt=0, le=50)
    orderStyle: Literal["MARKET", "LIMIT"] = "MARKET"


async def _find_underlying(db, symbol: str):
    sym = symbol.upper()
    idx = await db.indices.find_one({"symbol": sym})
    if idx:
        return {
            "symbol": idx["symbol"],
            "name": idx["name"],
            "spot": idx["price"],
            "previousClose": idx.get("previousClose", idx["price"]),
            "change": idx.get("change", 0.0),
            "pctChange": idx.get("pctChange", 0.0),
            "lotSize": idx.get("lotSize", 25),
            "strikeStep": idx.get("strikeStep", 50),
            "category": idx.get("type", "INDEX"),
            "currency": idx.get("currency", "INR"),
            "baseIv": 0.145 if idx.get("type") == "INDEX" else 0.18,
        }
    stock = await db.stocks.find_one({"symbol": sym})
    if stock:
        price = stock["currentPrice"]
        step = 10.0 if price < 1000 else (20.0 if price < 2500 else 50.0)
        return {
            "symbol": stock["symbol"],
            "name": stock["companyName"],
            "spot": price,
            "previousClose": stock.get("previousPrice", price),
            "change": stock.get("priceChange", 0.0),
            "pctChange": stock.get("percentageChange", 0.0),
            "lotSize": stock.get("lotSize", 250),
            "strikeStep": step,
            "category": "EQUITY",
            "currency": stock.get("currency", "INR"),
            "baseIv": 0.24,
        }
    return None


@router.get("/instruments")
async def list_fno_instruments(segment: Optional[str] = Query(None)):
    db = get_database()
    equity_indices = await db.indices.find({"type": "INDEX", "fnoEnabled": True}).to_list(20)
    commodities = await db.indices.find({"type": "COMMODITY", "fnoEnabled": True}).to_list(20)
    fno_stocks = await db.stocks.find({"fnoEnabled": True}, {"historicalPrices": 0}).to_list(20)

    def fmt_idx(d, cat):
        return {
            "symbol": d["symbol"],
            "name": d["name"],
            "price": d["price"],
            "change": d.get("change", 0.0),
            "pctChange": d.get("pctChange", 0.0),
            "lotSize": d.get("lotSize", 25),
            "strikeStep": d.get("strikeStep", 50),
            "currency": d.get("currency", "INR"),
            "category": cat,
        }

    def fmt_stk(s):
        return {
            "symbol": s["symbol"],
            "name": s["companyName"],
            "price": s["currentPrice"],
            "change": s.get("priceChange", 0.0),
            "pctChange": s.get("percentageChange", 0.0),
            "lotSize": s.get("lotSize", 250),
            "strikeStep": 20.0 if s["currentPrice"] < 2500 else 50.0,
            "currency": s.get("currency", "INR"),
            "category": "EQUITY",
        }

    equity = [fmt_idx(d, "INDEX") for d in equity_indices] + [fmt_stk(s) for s in fno_stocks]
    comms = [fmt_idx(d, "COMMODITY") for d in commodities]

    if segment and segment.upper() == "COMMODITIES":
        return {"instruments": comms, "expiries": get_upcoming_expiries(3)}
    if segment and segment.upper() == "EQUITY":
        return {"instruments": equity, "expiries": get_upcoming_expiries(3)}

    return {
        "equity": equity,
        "commodities": comms,
        "expiries": get_upcoming_expiries(3),
    }


@router.get("/option-chain/{symbol}")
async def get_option_chain(symbol: str, expiry: Optional[str] = Query(None)):
    db = get_database()
    under = await _find_underlying(db, symbol)
    if not under:
        raise HTTPException(status_code=404, detail="F&O underlying not found")

    expiries = get_upcoming_expiries(3)
    target_expiry = expiry if expiry in expiries else expiries[0]
    chain = generate_option_chain(
        symbol=under["symbol"],
        spot=under["spot"],
        strike_step=under["strikeStep"],
        lot_size=under["lotSize"],
        expiry=target_expiry,
        base_iv=under["baseIv"],
    )
    chain["name"] = under["name"]
    chain["currency"] = under["currency"]
    chain["change"] = under["change"]
    chain["pctChange"] = under["pctChange"]
    return chain


@router.post("/trade")
async def place_fno_trade(req: FnoTradeRequest, current_user: dict = Depends(get_current_user)):
    db = get_database()
    under = await _find_underlying(db, req.symbol)
    if not under:
        raise HTTPException(status_code=404, detail="Underlying not found")

    lot_size = under["lotSize"]
    qty = req.lots * lot_size
    T = days_to_expiry(req.expiry) / 365.0
    spot = under["spot"]
    currency = under["currency"]

    if req.instrumentType == "FUT":
        entry_price = round(spot * (1 + 0.068 * T), 2)
        notional_native = entry_price * qty
        # SPAN + Exposure margin ~18% for futures
        margin_native = round(notional_native * 0.18, 2)
        instrument_tag = "FNO_FUT"
        contract_label = f"{under['symbol']} {req.expiry} FUT"
        greeks = {"delta": 1.0, "gamma": 0.0, "theta": 0.0, "vega": 0.0, "iv": round(under["baseIv"] * 100, 2)}
    else:
        if not req.strike or req.strike <= 0:
            raise HTTPException(status_code=400, detail="Strike price required for options")
        moneyness = abs(req.strike - spot) / max(spot, 1.0)
        iv = under["baseIv"] + moneyness * 0.55
        bs = black_scholes(spot, req.strike, T, volatility=iv, option_type=req.instrumentType)
        entry_price = bs["price"]
        notional_native = entry_price * qty
        if req.side == "BUY":
            # Option buyers pay full premium
            margin_native = round(notional_native, 2)
        else:
            # Option sellers block ~20% of underlying notional margin
            margin_native = round(spot * qty * 0.20, 2)
        instrument_tag = "FNO_OPT"
        contract_label = f"{under['symbol']} {req.expiry} {int(req.strike) if req.strike.is_integer() else req.strike} {req.instrumentType}"
        greeks = bs

    margin_usd = to_usd(margin_native, currency)
    charges = calculate_trade_charges(to_usd(notional_native, currency), req.side, "MIS", instrument_tag)
    total_debit_usd = round(margin_usd + charges["total"], 2)

    uid = ObjectId(current_user["_id"])
    user = await db.users.find_one({"_id": uid})
    if user.get("virtualBalance", 0) < total_debit_usd:
        raise HTTPException(
            status_code=400,
            detail=f"Insufficient margin. Need ${total_debit_usd:,.2f} (₹{round(total_debit_usd * USD_INR):,}), available ${user.get('virtualBalance', 0):,.2f}",
        )

    new_balance = round(user["virtualBalance"] - total_debit_usd, 2)
    await db.users.update_one({"_id": uid}, {"$set": {"virtualBalance": new_balance}})

    now = datetime.now(timezone.utc)
    pos_doc = {
        "userId": str(uid),
        "symbol": under["symbol"],
        "contractLabel": contract_label,
        "instrumentType": req.instrumentType,
        "side": req.side,
        "expiry": req.expiry,
        "strike": req.strike if req.instrumentType != "FUT" else 0.0,
        "lots": req.lots,
        "lotSize": lot_size,
        "quantity": qty,
        "currency": currency,
        "entryPrice": entry_price,
        "currentPrice": entry_price,
        "marginBlockedUsd": margin_usd,
        "marginBlockedNative": margin_native,
        "chargesUsd": charges["total"],
        "greeks": greeks,
        "status": "OPEN",
        "createdAt": now,
    }
    res = await db.fno_positions.insert_one(pos_doc)
    pos_doc["_id"] = str(res.inserted_id)

    await db.fno_orders.insert_one({
        "userId": str(uid),
        "positionId": pos_doc["_id"],
        "contractLabel": contract_label,
        "symbol": under["symbol"],
        "instrumentType": req.instrumentType,
        "side": req.side,
        "lots": req.lots,
        "quantity": qty,
        "price": entry_price,
        "currency": currency,
        "chargesUsd": charges["total"],
        "status": "EXECUTED",
        "createdAt": now,
    })

    await db.notifications.insert_one({
        "userId": str(uid),
        "title": f"F&O {req.side} Executed",
        "message": f"{contract_label} · {req.lots} lot(s) ({qty} qty) @ {entry_price:.2f}",
        "category": "FNO",
        "read": False,
        "createdAt": now,
    })

    return {
        "message": f"Executed {req.side} {req.lots} lot(s) of {contract_label} @ {entry_price:.2f}",
        "position": serialize_doc(pos_doc),
        "charges": charges,
        "balance": new_balance,
    }


@router.get("/positions")
async def get_fno_positions(current_user: dict = Depends(get_current_user)):
    db = get_database()
    positions = await db.fno_positions.find({"userId": current_user["_id"]}).sort("createdAt", -1).to_list(100)

    total_mtm_usd = 0.0
    enriched = []
    for p in positions:
        if p.get("status") == "OPEN":
            under = await _find_underlying(db, p["symbol"])
            if under:
                T = days_to_expiry(p["expiry"]) / 365.0
                if p["instrumentType"] == "FUT":
                    ltp = round(under["spot"] * (1 + 0.068 * T), 2)
                else:
                    moneyness = abs(p["strike"] - under["spot"]) / max(under["spot"], 1.0)
                    iv = under["baseIv"] + moneyness * 0.55
                    bs = black_scholes(under["spot"], p["strike"], T, volatility=iv, option_type=p["instrumentType"])
                    ltp = bs["price"]
                    p["greeks"] = bs
                p["currentPrice"] = ltp
                diff = (ltp - p["entryPrice"]) if p["side"] == "BUY" else (p["entryPrice"] - ltp)
                pnl_native = round(diff * p["quantity"], 2)
                pnl_usd = to_usd(pnl_native, p.get("currency", "INR"))
                p["pnlNative"] = pnl_native
                p["pnlUsd"] = pnl_usd
                p["pnlPct"] = round((pnl_native / p["marginBlockedNative"] * 100), 2) if p.get("marginBlockedNative", 0) > 0 else 0.0
                total_mtm_usd += pnl_usd
        else:
            p["pnlNative"] = p.get("realizedPnlNative", 0.0)
            p["pnlUsd"] = p.get("realizedPnlUsd", 0.0)
            p["pnlPct"] = round((p["pnlNative"] / p["marginBlockedNative"] * 100), 2) if p.get("marginBlockedNative", 0) > 0 else 0.0
        enriched.append(serialize_doc(p))

    return {
        "positions": enriched,
        "totalMtmUsd": round(total_mtm_usd, 2),
        "openCount": sum(1 for x in enriched if x["status"] == "OPEN"),
    }


@router.post("/positions/{pos_id}/square-off")
async def square_off_position(pos_id: str, current_user: dict = Depends(get_current_user)):
    db = get_database()
    try:
        oid = ObjectId(pos_id)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid position ID")

    pos = await db.fno_positions.find_one({"_id": oid, "userId": current_user["_id"]})
    if not pos or pos.get("status") != "OPEN":
        raise HTTPException(status_code=404, detail="Open F&O position not found")

    under = await _find_underlying(db, pos["symbol"])
    spot = under["spot"] if under else pos["entryPrice"]
    T = days_to_expiry(pos["expiry"]) / 365.0
    if pos["instrumentType"] == "FUT":
        exit_price = round(spot * (1 + 0.068 * T), 2)
    else:
        moneyness = abs(pos["strike"] - spot) / max(spot, 1.0)
        iv = (under["baseIv"] if under else 0.16) + moneyness * 0.55
        exit_price = black_scholes(spot, pos["strike"], T, volatility=iv, option_type=pos["instrumentType"])["price"]

    diff = (exit_price - pos["entryPrice"]) if pos["side"] == "BUY" else (pos["entryPrice"] - exit_price)
    pnl_native = round(diff * pos["quantity"], 2)
    pnl_usd = to_usd(pnl_native, pos.get("currency", "INR"))

    exit_charges = calculate_trade_charges(
        to_usd(exit_price * pos["quantity"], pos.get("currency", "INR")),
        "SELL" if pos["side"] == "BUY" else "BUY",
        "MIS",
        "FNO_FUT" if pos["instrumentType"] == "FUT" else "FNO_OPT",
    )

    credit_usd = max(0.0, round(pos["marginBlockedUsd"] + pnl_usd - exit_charges["total"], 2))
    uid = ObjectId(current_user["_id"])
    user = await db.users.find_one({"_id": uid})
    new_balance = round(user.get("virtualBalance", 0) + credit_usd, 2)
    await db.users.update_one({"_id": uid}, {"$set": {"virtualBalance": new_balance}})

    now = datetime.now(timezone.utc)
    await db.fno_positions.update_one(
        {"_id": oid},
        {
            "$set": {
                "status": "CLOSED",
                "exitPrice": exit_price,
                "currentPrice": exit_price,
                "realizedPnlNative": pnl_native,
                "realizedPnlUsd": pnl_usd,
                "closedAt": now,
            }
        },
    )

    await db.fno_orders.insert_one({
        "userId": str(uid),
        "positionId": str(oid),
        "contractLabel": pos["contractLabel"],
        "symbol": pos["symbol"],
        "instrumentType": pos["instrumentType"],
        "side": "SELL" if pos["side"] == "BUY" else "BUY",
        "lots": pos["lots"],
        "quantity": pos["quantity"],
        "price": exit_price,
        "currency": pos.get("currency", "INR"),
        "chargesUsd": exit_charges["total"],
        "status": "CLOSED",
        "createdAt": now,
    })

    return {
        "message": f"Squared off {pos['contractLabel']} @ {exit_price:.2f} (P&L: {pnl_native:+,.2f})",
        "realizedPnlNative": pnl_native,
        "realizedPnlUsd": pnl_usd,
        "balance": new_balance,
    }


@router.get("/orders")
async def get_fno_orders(current_user: dict = Depends(get_current_user)):
    db = get_database()
    orders = await db.fno_orders.find({"userId": current_user["_id"]}).sort("createdAt", -1).to_list(100)
    return serialize_doc(orders)
