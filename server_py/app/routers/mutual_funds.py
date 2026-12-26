import calendar
from datetime import datetime, timedelta, timezone
from typing import List, Literal, Optional
from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from app.core.database import get_database, serialize_doc
from app.core.security import get_current_user
from app.core.currency import to_usd, USD_INR

router = APIRouter(prefix="/api/mf", tags=["mutual-funds"])

MARKET_HOLIDAYS = {(1, 1), (1, 3), (1, 26), (3, 14), (4, 18), (5, 1), (8, 15), (10, 2), (12, 25)}


def _is_holiday_or_weekend(dt: datetime) -> bool:
    return dt.weekday() >= 5 or (dt.month, dt.day) in MARKET_HOLIDAYS


def _compute_next_due_and_nav(due_day: int) -> dict:
    now = datetime.now(timezone.utc)
    day = max(1, min(28, int(due_day)))
    year, month = now.year, now.month
    last_day = calendar.monthrange(year, month)[1]
    candidate = datetime(year, month, min(day, last_day), tzinfo=timezone.utc)
    if candidate <= now:
        month += 1
        if month > 12:
            month = 1
            year += 1
        last_day = calendar.monthrange(year, month)[1]
        candidate = datetime(year, month, min(day, last_day), tzinfo=timezone.utc)

    nav_date = candidate
    holiday_note = None
    if _is_holiday_or_weekend(candidate):
        while _is_holiday_or_weekend(nav_date):
            nav_date += timedelta(days=1)
        holiday_note = f"NAV date will be {nav_date.strftime('%d %b')} as {candidate.strftime('%d %b')} is a holiday"

    return {
        "nextDueDate": candidate.strftime("%Y-%m-%d"),
        "dueDayLabel": candidate.strftime("%d"),
        "dueMonthLabel": candidate.strftime("%b"),
        "navDate": nav_date.strftime("%Y-%m-%d"),
        "holidayNote": holiday_note,
    }


def _calc_xirr(cashflows: list[tuple[datetime, float]]) -> float:
    """Computes annualized XIRR % via Newton-Raphson."""
    if len(cashflows) < 2:
        return 0.0
    t0 = cashflows[0][0]
    days = [(cf[0] - t0).total_seconds() / 86400.0 for cf in cashflows]
    amounts = [cf[1] for cf in cashflows]

    rate = 0.12
    for _ in range(60):
        f_val = 0.0
        df_val = 0.0
        for a, d in zip(amounts, days):
            t = d / 365.0
            denom = (1.0 + rate) ** t
            if denom <= 0:
                return 0.0
            f_val += a / denom
            df_val += -t * a / ((1.0 + rate) ** (t + 1.0))
        if abs(df_val) < 1e-10:
            break
        new_rate = rate - f_val / df_val
        if new_rate <= -0.95 or new_rate > 10.0:
            break
        if abs(new_rate - rate) < 1e-6:
            rate = new_rate
            break
        rate = new_rate

    return round(max(-99.0, min(500.0, rate * 100.0)), 2)


class InvestRequest(BaseModel):
    fundCode: str
    investmentType: Literal["LUMPSUM", "SIP"] = "LUMPSUM"
    amountInr: float = Field(..., gt=0)
    dueDay: Optional[int] = Field(5, ge=1, le=28)
    stepUpPct: Optional[float] = Field(0.0, ge=0.0, le=50.0)


class RedeemRequest(BaseModel):
    fundCode: str
    units: Optional[float] = None
    redeemAll: bool = False


class SipStepUpRequest(BaseModel):
    amountInr: float = Field(..., gt=0)
    stepUpPct: float = Field(0.0, ge=0.0, le=50.0)


class CartAddRequest(BaseModel):
    fundCode: str
    investmentType: Literal["LUMPSUM", "SIP"] = "SIP"
    amountInr: float = Field(..., gt=0)
    dueDay: Optional[int] = Field(5, ge=1, le=28)


class NfoSubscribeRequest(BaseModel):
    nfoCode: str
    amountInr: float = Field(..., gt=0)


class SipCalcRequest(BaseModel):
    monthlyInr: float = Field(5000, gt=0)
    annualReturnPct: float = Field(14.0, ge=1.0, le=40.0)
    years: int = Field(10, ge=1, le=40)
    stepUpPct: float = Field(0.0, ge=0.0, le=30.0)


@router.get("")
async def list_mutual_funds(
    search: Optional[str] = None,
    category: Optional[str] = None,
    collection: Optional[str] = None,
    sortBy: Optional[str] = Query("y3"),
    beatingOnly: Optional[bool] = False,
    popularOnly: Optional[bool] = False,
    risingOnly: Optional[bool] = False,
):
    db = get_database()
    query = {}
    if search:
        query["$or"] = [
            {"name": {"$regex": search, "$options": "i"}},
            {"amc": {"$regex": search, "$options": "i"}},
            {"category": {"$regex": search, "$options": "i"}},
        ]
    if category:
        if category.lower() == "index only":
            query["category"] = "Index"
        else:
            query["category"] = {"$regex": category, "$options": "i"}
    if collection:
        query["collections"] = collection
    if beatingOnly:
        query["beatingBenchmark"] = True
    if popularOnly:
        query["popular"] = True
    if risingOnly:
        query["rising"] = True

    sort_map = {
        "y3": ("returns.y3", -1),
        "y1": ("returns.y1", -1),
        "m6": ("returns.m6", -1),
        "d1": ("returns.d1", -1),
        "rating": ("rating", -1),
        "expense": ("expenseRatio", 1),
        "nav": ("nav", -1),
    }
    sf, sd = sort_map.get(sortBy or "y3", ("returns.y3", -1))

    funds = await db.mutual_funds.find(query, {"navHistory": 0}).sort(sf, sd).to_list(100)
    return {
        "funds": serialize_doc(funds),
        "total": len(funds),
    }


@router.get("/nfos")
async def list_nfos():
    db = get_database()
    nfos = await db.nfos.find({}).to_list(20)
    return serialize_doc(nfos)


@router.post("/nfos/subscribe")
async def subscribe_nfo(req: NfoSubscribeRequest, current_user: dict = Depends(get_current_user)):
    db = get_database()
    nfo = await db.nfos.find_one({"code": req.nfoCode})
    if not nfo:
        raise HTTPException(status_code=404, detail="NFO not found")
    if req.amountInr < nfo.get("minInvest", 500):
        raise HTTPException(status_code=400, detail=f"Minimum NFO subscription is ₹{nfo['minInvest']}")

    cost_usd = to_usd(req.amountInr, "INR")
    uid = ObjectId(current_user["_id"])
    user = await db.users.find_one({"_id": uid})
    if user.get("virtualBalance", 0) < cost_usd:
        raise HTTPException(status_code=400, detail=f"Insufficient balance. Need ${cost_usd:,.2f}")

    new_balance = round(user["virtualBalance"] - cost_usd, 2)
    await db.users.update_one({"_id": uid}, {"$set": {"virtualBalance": new_balance}})

    # Ensure NFO exists as a trackable holding using nfoCode
    units = round(req.amountInr / nfo["nfoNav"], 4)
    now = datetime.now(timezone.utc)
    existing = await db.mf_holdings.find_one({"userId": str(uid), "fundCode": nfo["code"]})
    if existing:
        await db.mf_holdings.update_one(
            {"_id": existing["_id"]},
            {"$inc": {"units": units, "investedInr": req.amountInr, "investedUsd": cost_usd}},
        )
    else:
        await db.mf_holdings.insert_one({
            "userId": str(uid),
            "fundCode": nfo["code"],
            "fundName": nfo["name"],
            "category": nfo["category"],
            "investmentMode": "NFO",
            "units": units,
            "avgNav": nfo["nfoNav"],
            "currentNav": nfo["nfoNav"],
            "investedInr": round(req.amountInr, 2),
            "investedUsd": round(cost_usd, 2),
            "source": "NFO",
            "createdAt": now,
            "updatedAt": now,
        })

    await db.notifications.insert_one({
        "userId": str(uid),
        "title": "NFO Subscribed",
        "message": f"Allotted {units:.2f} units in {nfo['name']} @ ₹{nfo['nfoNav']:.2f}",
        "category": "MF",
        "read": False,
        "createdAt": now,
    })

    return {
        "message": f"Subscribed ₹{req.amountInr:,.0f} to {nfo['name']} ({units:.2f} units allotted @ ₹{nfo['nfoNav']:.2f})",
        "balance": new_balance,
    }


@router.get("/compare")
async def compare_funds(codes: str = Query(..., description="Comma-separated fund codes")):
    db = get_database()
    code_list = [c.strip() for c in codes.split(",") if c.strip()][:4]
    funds = await db.mutual_funds.find({"code": {"$in": code_list}}).to_list(10)
    return serialize_doc(funds)


@router.post("/sip-calculator")
async def calculate_sip(req: SipCalcRequest):
    monthly_rate = (req.annualReturnPct / 100.0) / 12.0
    total_months = req.years * 12
    invested = 0.0
    corpus = 0.0
    current_sip = req.monthlyInr
    yearly_breakdown = []

    for m in range(1, total_months + 1):
        invested += current_sip
        corpus = (corpus + current_sip) * (1.0 + monthly_rate)
        if m % 12 == 0:
            yr = m // 12
            yearly_breakdown.append({
                "year": yr,
                "invested": round(invested, 0),
                "estimatedValue": round(corpus, 0),
                "gains": round(corpus - invested, 0),
            })
            current_sip = current_sip * (1.0 + req.stepUpPct / 100.0)

    return {
        "invested": round(invested, 0),
        "estimatedReturns": round(corpus - invested, 0),
        "totalValue": round(corpus, 0),
        "yearlyBreakdown": yearly_breakdown,
    }


@router.get("/holdings")
async def get_mf_holdings(current_user: dict = Depends(get_current_user)):
    db = get_database()
    holdings = await db.mf_holdings.find({"userId": current_user["_id"]}).to_list(100)
    codes = [h["fundCode"] for h in holdings]
    funds_map = {}
    if codes:
        async for f in db.mutual_funds.find({"code": {"$in": codes}}, {"navHistory": 0}):
            funds_map[f["code"]] = f

    total_invested_inr = 0.0
    total_current_inr = 0.0
    total_d1_inr = 0.0
    cashflows = []
    enriched = []

    for h in holdings:
        fund = funds_map.get(h["fundCode"])
        curr_nav = fund["nav"] if fund else h.get("currentNav", h.get("avgNav", 10.0))
        prev_nav = fund.get("previousNav", curr_nav) if fund else curr_nav
        units = h["units"]
        invested = h["investedInr"]
        current_val = round(units * curr_nav, 2)
        d1_val = round(units * (curr_nav - prev_nav), 2)
        ret_inr = round(current_val - invested, 2)
        ret_pct = round((ret_inr / invested * 100), 2) if invested > 0 else 0.0

        total_invested_inr += invested
        total_current_inr += current_val
        total_d1_inr += d1_val

        dt = h.get("createdAt") or (datetime.now(timezone.utc) - timedelta(days=90))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        cashflows.append((dt, -invested))

        enriched.append({
            **serialize_doc(h),
            "currentNav": curr_nav,
            "currentValueInr": current_val,
            "returnsInr": ret_inr,
            "returnsPct": ret_pct,
            "dayChangeInr": d1_val,
            "dayChangePct": round(((curr_nav - prev_nav) / prev_nav * 100), 2) if prev_nav > 0 else 0.0,
            "logoText": fund.get("logoText", "MF") if fund else "MF",
            "logoColor": fund.get("logoColor", "#3b82f6") if fund else "#3b82f6",
        })

    if total_current_inr > 0:
        cashflows.append((datetime.now(timezone.utc), total_current_inr))
        xirr = _calc_xirr(sorted(cashflows, key=lambda x: x[0]))
    else:
        xirr = 0.0

    total_returns_inr = round(total_current_inr - total_invested_inr, 2)
    total_returns_pct = round((total_returns_inr / total_invested_inr * 100), 2) if total_invested_inr > 0 else 0.0
    d1_pct = round((total_d1_inr / (total_current_inr - total_d1_inr) * 100), 2) if (total_current_inr - total_d1_inr) > 0 else 0.0

    return {
        "holdings": enriched,
        "count": len(enriched),
        "investedInr": round(total_invested_inr, 2),
        "currentValueInr": round(total_current_inr, 2),
        "totalReturnsInr": total_returns_inr,
        "totalReturnsPct": total_returns_pct,
        "dayReturnsInr": round(total_d1_inr, 2),
        "dayReturnsPct": d1_pct,
        "xirr": xirr,
    }


@router.post("/invest")
async def invest_mutual_fund(req: InvestRequest, current_user: dict = Depends(get_current_user)):
    db = get_database()
    fund = await db.mutual_funds.find_one({"code": req.fundCode})
    if not fund:
        raise HTTPException(status_code=404, detail="Mutual fund not found")

    min_req = fund.get("minSip", 100) if req.investmentType == "SIP" else fund.get("minLumpsum", 500)
    if req.amountInr < min_req:
        raise HTTPException(status_code=400, detail=f"Minimum {req.investmentType} amount is ₹{min_req:,.0f}")

    cost_usd = to_usd(req.amountInr, "INR")
    uid = ObjectId(current_user["_id"])
    user = await db.users.find_one({"_id": uid})
    if user.get("virtualBalance", 0) < cost_usd:
        raise HTTPException(
            status_code=400,
            detail=f"Insufficient balance. Need ₹{req.amountInr:,.0f} (${cost_usd:,.2f}), have ${user.get('virtualBalance', 0):,.2f}",
        )

    new_balance = round(user["virtualBalance"] - cost_usd, 2)
    await db.users.update_one({"_id": uid}, {"$set": {"virtualBalance": new_balance}})

    nav = fund["nav"]
    units = round(req.amountInr / nav, 4)
    now = datetime.now(timezone.utc)

    existing = await db.mf_holdings.find_one({"userId": str(uid), "fundCode": fund["code"]})
    if existing:
        new_units = round(existing["units"] + units, 4)
        new_inv = round(existing["investedInr"] + req.amountInr, 2)
        new_inv_usd = round(existing["investedUsd"] + cost_usd, 2)
        avg_nav = round(new_inv / new_units, 4)
        await db.mf_holdings.update_one(
            {"_id": existing["_id"]},
            {"$set": {"units": new_units, "investedInr": new_inv, "investedUsd": new_inv_usd, "avgNav": avg_nav, "currentNav": nav, "updatedAt": now}},
        )
    else:
        await db.mf_holdings.insert_one({
            "userId": str(uid),
            "fundCode": fund["code"],
            "fundName": fund["name"],
            "category": fund["category"],
            "investmentMode": req.investmentType,
            "units": units,
            "avgNav": nav,
            "currentNav": nav,
            "investedInr": round(req.amountInr, 2),
            "investedUsd": round(cost_usd, 2),
            "source": "GROWW",
            "createdAt": now,
            "updatedAt": now,
        })

    sip_doc = None
    if req.investmentType == "SIP":
        due_info = _compute_next_due_and_nav(req.dueDay or 5)
        sip_doc = {
            "userId": str(uid),
            "fundCode": fund["code"],
            "fundName": fund["name"],
            "shortName": fund.get("shortName", fund["name"]),
            "logoText": fund.get("logoText", "MF"),
            "logoColor": fund.get("logoColor", "#3b82f6"),
            "amountInr": round(req.amountInr, 2),
            "dueDay": req.dueDay or 5,
            "stepUpPct": req.stepUpPct or 0.0,
            "status": "ACTIVE",
            **due_info,
            "installmentsPaid": 1,
            "createdAt": now,
        }
        res = await db.sips.insert_one(sip_doc)
        sip_doc["_id"] = str(res.inserted_id)

    await db.notifications.insert_one({
        "userId": str(uid),
        "title": f"{req.investmentType} Executed",
        "message": f"Invested ₹{req.amountInr:,.0f} in {fund['shortName']} ({units:.3f} units @ ₹{nav:.2f})",
        "category": "MF",
        "read": False,
        "createdAt": now,
    })

    return {
        "message": f"{req.investmentType} of ₹{req.amountInr:,.0f} invested in {fund['shortName']} ({units:.3f} units)",
        "units": units,
        "nav": nav,
        "sip": serialize_doc(sip_doc) if sip_doc else None,
        "balance": new_balance,
    }


@router.post("/redeem")
async def redeem_mutual_fund(req: RedeemRequest, current_user: dict = Depends(get_current_user)):
    db = get_database()
    uid = ObjectId(current_user["_id"])
    holding = await db.mf_holdings.find_one({"userId": str(uid), "fundCode": req.fundCode})
    if not holding:
        raise HTTPException(status_code=404, detail="Mutual fund holding not found")

    fund = await db.mutual_funds.find_one({"code": req.fundCode})
    curr_nav = fund["nav"] if fund else holding.get("currentNav", holding["avgNav"])

    redeem_units = holding["units"] if req.redeemAll or not req.units else min(holding["units"], req.units)
    if redeem_units <= 0:
        raise HTTPException(status_code=400, detail="Invalid units to redeem")

    proceeds_inr = round(redeem_units * curr_nav, 2)
    proceeds_usd = to_usd(proceeds_inr, "INR")

    user = await db.users.find_one({"_id": uid})
    new_balance = round(user.get("virtualBalance", 0) + proceeds_usd, 2)
    await db.users.update_one({"_id": uid}, {"$set": {"virtualBalance": new_balance}})

    remaining_units = round(holding["units"] - redeem_units, 4)
    if remaining_units < 0.001:
        await db.mf_holdings.delete_one({"_id": holding["_id"]})
    else:
        ratio = remaining_units / holding["units"]
        await db.mf_holdings.update_one(
            {"_id": holding["_id"]},
            {"$set": {
                "units": remaining_units,
                "investedInr": round(holding["investedInr"] * ratio, 2),
                "investedUsd": round(holding["investedUsd"] * ratio, 2),
            }},
        )

    return {
        "message": f"Redeemed {redeem_units:.3f} units of {holding['fundName']} for ₹{proceeds_inr:,.2f}",
        "proceedsInr": proceeds_inr,
        "balance": new_balance,
    }


@router.post("/import-external")
async def import_external_funds(current_user: dict = Depends(get_current_user)):
    """Simulates refreshing/importing external mutual fund folios (CAS fetch)."""
    db = get_database()
    uid = str(current_user["_id"])
    sample_codes = ["BANDHAN-SMALL", "NIPPON-LARGE", "INV-LARGEMID"]
    now = datetime.now(timezone.utc)
    imported = 0

    for idx, code in enumerate(sample_codes):
        exists = await db.mf_holdings.find_one({"userId": uid, "fundCode": code})
        if exists:
            continue
        fund = await db.mutual_funds.find_one({"code": code})
        if not fund:
            continue
        inv_inr = [7800, 5400, 515][idx]
        # Make external portfolio show realistic historical gains/losses
        entry_nav = round(fund["nav"] * [0.987, 0.989, 1.006][idx], 2)
        units = round(inv_inr / entry_nav, 4)
        await db.mf_holdings.insert_one({
            "userId": uid,
            "fundCode": code,
            "fundName": fund["name"],
            "category": fund["category"],
            "investmentMode": "SIP",
            "units": units,
            "avgNav": entry_nav,
            "currentNav": fund["nav"],
            "investedInr": inv_inr,
            "investedUsd": to_usd(inv_inr, "INR"),
            "source": "EXTERNAL",
            "createdAt": now - timedelta(days=120 - idx * 20),
            "updatedAt": now,
        })
        imported += 1

    # Also seed matching SIPs if user has no SIPs yet
    sip_count = await db.sips.count_documents({"userId": uid})
    if sip_count == 0:
        seed_sips = [
            ("BANDHAN-SMALL", 200, 1, "ACTIVE"),
            ("INV-LARGEMID", 1000, 3, "ACTIVE"),
            ("NIPPON-LARGE", 500, 6, "ACTIVE"),
            ("MO-MIDCAP", 560, 12, "CANCELLED"),
        ]
        for code, amt, day, status in seed_sips:
            fund = await db.mutual_funds.find_one({"code": code})
            if not fund:
                continue
            due_info = _compute_next_due_and_nav(day)
            await db.sips.insert_one({
                "userId": uid,
                "fundCode": code,
                "fundName": fund["name"],
                "shortName": fund.get("shortName", fund["name"]),
                "logoText": fund.get("logoText", "MF"),
                "logoColor": fund.get("logoColor", "#3b82f6"),
                "amountInr": amt,
                "dueDay": day,
                "stepUpPct": 10.0,
                "status": status,
                **due_info,
                "cancelledAt": (now - timedelta(days=58)).strftime("%d %b") if status == "CANCELLED" else None,
                "installmentsPaid": 6,
                "createdAt": now - timedelta(days=180),
            })

    return {"message": f"External CAS synced! Imported {imported} fund holding(s).", "imported": imported}


# --- SIP MANAGEMENT ---
@router.get("/sips")
async def get_sips(current_user: dict = Depends(get_current_user)):
    db = get_database()
    all_sips = await db.sips.find({"userId": current_user["_id"]}).sort("dueDay", 1).to_list(100)
    active = []
    paused = []
    cancelled = []
    monthly_total = 0.0

    for s in all_sips:
        due_info = _compute_next_due_and_nav(s.get("dueDay", 5))
        s.update(due_info)
        if s.get("status") == "ACTIVE":
            monthly_total += s.get("amountInr", 0)
            active.append(serialize_doc(s))
        elif s.get("status") == "PAUSED":
            paused.append(serialize_doc(s))
        else:
            cancelled.append(serialize_doc(s))

    return {
        "monthlyTotalInr": round(monthly_total, 2),
        "active": active,
        "paused": paused,
        "cancelled": cancelled,
    }


@router.post("/sips/{sip_id}/cancel")
async def cancel_sip(sip_id: str, current_user: dict = Depends(get_current_user)):
    db = get_database()
    try:
        oid = ObjectId(sip_id)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid SIP ID")

    res = await db.sips.update_one(
        {"_id": oid, "userId": current_user["_id"]},
        {"$set": {"status": "CANCELLED", "cancelledAt": datetime.now(timezone.utc).strftime("%d %b")}},
    )
    if res.matched_count == 0:
        raise HTTPException(status_code=404, detail="SIP not found")
    return {"message": "SIP cancelled. You can restart it anytime."}


@router.post("/sips/{sip_id}/pause")
async def pause_sip(sip_id: str, current_user: dict = Depends(get_current_user)):
    db = get_database()
    oid = ObjectId(sip_id)
    res = await db.sips.update_one(
        {"_id": oid, "userId": current_user["_id"]},
        {"$set": {"status": "PAUSED"}},
    )
    if res.matched_count == 0:
        raise HTTPException(status_code=404, detail="SIP not found")
    return {"message": "SIP paused successfully."}


@router.post("/sips/{sip_id}/restart")
async def restart_sip(sip_id: str, current_user: dict = Depends(get_current_user)):
    db = get_database()
    try:
        oid = ObjectId(sip_id)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid SIP ID")

    res = await db.sips.update_one(
        {"_id": oid, "userId": current_user["_id"]},
        {"$set": {"status": "ACTIVE", "cancelledAt": None}},
    )
    if res.matched_count == 0:
        raise HTTPException(status_code=404, detail="SIP not found")
    return {"message": "SIP restarted successfully!"}


@router.post("/sips/{sip_id}/step-up")
async def update_sip_amount(sip_id: str, req: SipStepUpRequest, current_user: dict = Depends(get_current_user)):
    db = get_database()
    oid = ObjectId(sip_id)
    res = await db.sips.update_one(
        {"_id": oid, "userId": current_user["_id"]},
        {"$set": {"amountInr": round(req.amountInr, 2), "stepUpPct": req.stepUpPct}},
    )
    if res.matched_count == 0:
        raise HTTPException(status_code=404, detail="SIP not found")
    return {"message": f"SIP updated to ₹{req.amountInr:,.0f}/mo ({req.stepUpPct}% annual step-up)."}


@router.post("/sips/{sip_id}/execute-now")
async def execute_sip_installment_now(sip_id: str, current_user: dict = Depends(get_current_user)):
    """Executes the next SIP installment immediately at live NAV, updating units, holdings & XIRR."""
    db = get_database()
    try:
        oid = ObjectId(sip_id)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid SIP ID")

    sip = await db.sips.find_one({"_id": oid, "userId": current_user["_id"]})
    if not sip or sip.get("status") != "ACTIVE":
        raise HTTPException(status_code=404, detail="Active SIP not found")

    fund = await db.mutual_funds.find_one({"code": sip["fundCode"]})
    if not fund:
        raise HTTPException(status_code=404, detail="Underlying mutual fund not found")

    amt_inr = float(sip["amountInr"])
    cost_usd = to_usd(amt_inr, "INR")
    uid = ObjectId(current_user["_id"])
    user = await db.users.find_one({"_id": uid})
    if user.get("virtualBalance", 0.0) < cost_usd:
        raise HTTPException(status_code=400, detail=f"Insufficient balance for SIP installment ₹{amt_inr:,.0f}")

    new_balance = round(user["virtualBalance"] - cost_usd, 2)
    await db.users.update_one({"_id": uid}, {"$set": {"virtualBalance": new_balance}})

    nav = fund["nav"]
    units = round(amt_inr / nav, 4)
    now = datetime.now(timezone.utc)

    existing = await db.mf_holdings.find_one({"userId": str(uid), "fundCode": fund["code"]})
    if existing:
        new_units = round(existing["units"] + units, 4)
        new_inv = round(existing["investedInr"] + amt_inr, 2)
        new_inv_usd = round(existing["investedUsd"] + cost_usd, 2)
        avg_nav = round(new_inv / new_units, 4)
        await db.mf_holdings.update_one(
            {"_id": existing["_id"]},
            {"$set": {"units": new_units, "investedInr": new_inv, "investedUsd": new_inv_usd, "avgNav": avg_nav, "currentNav": nav, "updatedAt": now}},
        )
    else:
        await db.mf_holdings.insert_one({
            "userId": str(uid),
            "fundCode": fund["code"],
            "fundName": fund["name"],
            "category": fund["category"],
            "investmentMode": "SIP",
            "units": units,
            "avgNav": nav,
            "currentNav": nav,
            "investedInr": round(amt_inr, 2),
            "investedUsd": round(cost_usd, 2),
            "source": "GROWW",
            "createdAt": now,
            "updatedAt": now,
        })

    new_count = int(sip.get("installmentsPaid", 0)) + 1
    next_amt = amt_inr
    stepped_up = False
    if new_count % 12 == 0 and float(sip.get("stepUpPct", 0)) > 0:
        next_amt = round(amt_inr * (1.0 + float(sip["stepUpPct"]) / 100.0), 0)
        stepped_up = True

    await db.sips.update_one(
        {"_id": oid},
        {"$set": {"installmentsPaid": new_count, "amountInr": next_amt, "lastExecutedAt": now}},
    )

    msg = f"SIP Installment #{new_count} executed: ₹{amt_inr:,.0f} → {units:.3f} units of {fund['shortName']} @ ₹{nav:.2f}"
    if stepped_up:
        msg += f" (Annual Step-Up applied → ₹{next_amt:,.0f}/mo)"

    await db.notifications.insert_one({
        "userId": str(uid),
        "title": "SIP Installment Allotted",
        "message": msg,
        "category": "SIP",
        "read": False,
        "createdAt": now,
    })

    return {"message": msg, "units": units, "nav": nav, "installmentsPaid": new_count, "balance": new_balance}


# --- MF CART ---
@router.get("/cart")
async def get_mf_cart(current_user: dict = Depends(get_current_user)):
    db = get_database()
    items = await db.mf_cart.find({"userId": current_user["_id"]}).to_list(50)
    total = sum(i.get("amountInr", 0) for i in items)
    return {"items": serialize_doc(items), "count": len(items), "totalInr": round(total, 2)}


@router.post("/cart")
async def add_to_cart(req: CartAddRequest, current_user: dict = Depends(get_current_user)):
    db = get_database()
    fund = await db.mutual_funds.find_one({"code": req.fundCode})
    if not fund:
        raise HTTPException(status_code=404, detail="Fund not found")

    doc = {
        "userId": current_user["_id"],
        "fundCode": fund["code"],
        "fundName": fund["name"],
        "shortName": fund.get("shortName", fund["name"]),
        "logoText": fund.get("logoText", "MF"),
        "logoColor": fund.get("logoColor", "#3b82f6"),
        "nav": fund["nav"],
        "investmentType": req.investmentType,
        "amountInr": round(req.amountInr, 2),
        "dueDay": req.dueDay or 5,
        "createdAt": datetime.now(timezone.utc),
    }
    res = await db.mf_cart.insert_one(doc)
    doc["_id"] = str(res.inserted_id)
    return {"message": f"Added {fund['shortName']} to cart", "item": serialize_doc(doc)}


@router.delete("/cart/{item_id}")
async def remove_from_cart(item_id: str, current_user: dict = Depends(get_current_user)):
    db = get_database()
    await db.mf_cart.delete_one({"_id": ObjectId(item_id), "userId": current_user["_id"]})
    return {"message": "Removed from cart"}


@router.post("/cart/checkout")
async def checkout_cart(current_user: dict = Depends(get_current_user)):
    db = get_database()
    items = await db.mf_cart.find({"userId": current_user["_id"]}).to_list(50)
    if not items:
        raise HTTPException(status_code=400, detail="Your cart is empty")

    total_inr = sum(i["amountInr"] for i in items)
    total_usd = to_usd(total_inr, "INR")
    uid = ObjectId(current_user["_id"])
    user = await db.users.find_one({"_id": uid})
    if user.get("virtualBalance", 0) < total_usd:
        raise HTTPException(status_code=400, detail=f"Insufficient balance for cart total ₹{total_inr:,.0f}")

    executed = 0
    latest_balance = user["virtualBalance"]
    for item in items:
        req = InvestRequest(
            fundCode=item["fundCode"],
            investmentType=item["investmentType"],
            amountInr=item["amountInr"],
            dueDay=item.get("dueDay", 5),
        )
        res = await invest_mutual_fund(req, current_user)
        latest_balance = res["balance"]
        executed += 1

    await db.mf_cart.delete_many({"userId": current_user["_id"]})
    return {
        "message": f"Checked out {executed} fund order(s) totaling ₹{total_inr:,.0f}!",
        "balance": latest_balance,
    }


# --- MF WATCHLIST ---
@router.get("/watchlist")
async def get_mf_watchlist(current_user: dict = Depends(get_current_user)):
    db = get_database()
    wl = await db.mf_watchlist.find_one({"userId": current_user["_id"]})
    codes = wl.get("codes", []) if wl else ["JIO-NIFTY50", "EDEL-USTECH", "TATA-RES"]
    funds = await db.mutual_funds.find({"code": {"$in": codes}}, {"navHistory": 0}).to_list(50)
    return serialize_doc(funds)


@router.post("/watchlist/{fund_code}")
async def toggle_mf_watchlist(fund_code: str, current_user: dict = Depends(get_current_user)):
    db = get_database()
    wl = await db.mf_watchlist.find_one({"userId": current_user["_id"]})
    if not wl:
        codes = ["JIO-NIFTY50", "EDEL-USTECH", "TATA-RES"]
        if fund_code in codes:
            codes.remove(fund_code)
            watched = False
        else:
            codes.append(fund_code)
            watched = True
        await db.mf_watchlist.insert_one({"userId": current_user["_id"], "codes": codes})
        return {"watched": watched, "codes": codes}

    codes = list(wl.get("codes", []))
    if fund_code in codes:
        codes.remove(fund_code)
        watched = False
    else:
        codes.append(fund_code)
        watched = True
    await db.mf_watchlist.update_one({"userId": current_user["_id"]}, {"$set": {"codes": codes}})
    return {"watched": watched, "codes": codes}


@router.get("/{fund_code}")
async def get_mutual_fund_detail(fund_code: str):
    db = get_database()
    fund = await db.mutual_funds.find_one({"code": fund_code})
    if not fund:
        raise HTTPException(status_code=404, detail="Mutual fund not found")
    return serialize_doc(fund)
