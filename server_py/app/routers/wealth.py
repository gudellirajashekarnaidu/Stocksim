import random
from datetime import datetime, timezone
from typing import Literal, Optional
from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.core.database import get_database, serialize_doc
from app.core.security import get_current_user
from app.core.currency import to_usd, USD_INR

router = APIRouter(prefix="/api", tags=["wealth"])


# --- BONDS ---
class BondBuyRequest(BaseModel):
    bondCode: str
    units: int = Field(..., gt=0, le=500)


@router.get("/bonds")
async def list_bonds():
    db = get_database()
    bonds = await db.bonds.find({}).to_list(50)
    return serialize_doc(bonds)


@router.get("/bonds/holdings")
async def get_bond_holdings(current_user: dict = Depends(get_current_user)):
    db = get_database()
    holdings = await db.bond_holdings.find({"userId": current_user["_id"]}).sort("createdAt", -1).to_list(50)
    total_inv = sum(h.get("investedInr", 0) for h in holdings)
    annual_income = sum(h.get("annualCouponInr", 0) for h in holdings)
    return {
        "holdings": serialize_doc(holdings),
        "totalInvestedInr": round(total_inv, 2),
        "estimatedAnnualIncomeInr": round(annual_income, 2),
    }


@router.post("/bonds/buy")
async def buy_bond(req: BondBuyRequest, current_user: dict = Depends(get_current_user)):
    db = get_database()
    bond = await db.bonds.find_one({"code": req.bondCode})
    if not bond:
        raise HTTPException(status_code=404, detail="Bond not found")

    total_inr = round(bond["faceValue"] * req.units, 2)
    cost_usd = to_usd(total_inr, "INR")

    uid = ObjectId(current_user["_id"])
    user = await db.users.find_one({"_id": uid})
    if user.get("virtualBalance", 0) < cost_usd:
        raise HTTPException(status_code=400, detail=f"Insufficient balance. Need ₹{total_inr:,.0f} (${cost_usd:,.2f})")

    new_balance = round(user["virtualBalance"] - cost_usd, 2)
    await db.users.update_one({"_id": uid}, {"$set": {"virtualBalance": new_balance}})

    annual_coupon = round(total_inr * (bond["yieldPct"] / 100.0), 2)
    now = datetime.now(timezone.utc)
    doc = {
        "userId": str(uid),
        "bondCode": bond["code"],
        "bondName": bond["name"],
        "issuer": bond["issuer"],
        "rating": bond["rating"],
        "yieldPct": bond["yieldPct"],
        "couponFreq": bond["couponFreq"],
        "maturityDate": bond["maturityDate"],
        "units": req.units,
        "faceValue": bond["faceValue"],
        "investedInr": total_inr,
        "investedUsd": cost_usd,
        "annualCouponInr": annual_coupon,
        "createdAt": now,
    }
    await db.bond_holdings.insert_one(doc)
    await db.notifications.insert_one({
        "userId": str(uid),
        "title": "Bond Purchased",
        "message": f"Bought {req.units} unit(s) of {bond['name']} @ {bond['yieldPct']}% yield",
        "category": "BOND",
        "read": False,
        "createdAt": now,
    })

    return {
        "message": f"Purchased {req.units} unit(s) of {bond['name']} (₹{total_inr:,.0f}). Est. annual coupon: ₹{annual_coupon:,.0f}",
        "balance": new_balance,
    }


# --- IPO CENTER ---
class IpoApplyRequest(BaseModel):
    ipoCode: str
    lots: int = Field(..., gt=0, le=15)
    bidPrice: float = Field(..., gt=0)
    upiId: str = Field("trader@upi", min_length=3)


@router.get("/ipos")
async def list_ipos():
    db = get_database()
    ipos = await db.ipos.find({}).to_list(30)
    return serialize_doc(ipos)


@router.get("/ipos/applications")
async def get_ipo_applications(current_user: dict = Depends(get_current_user)):
    db = get_database()
    apps = await db.ipo_applications.find({"userId": current_user["_id"]}).sort("createdAt", -1).to_list(50)
    return serialize_doc(apps)


@router.post("/ipos/apply")
async def apply_ipo(req: IpoApplyRequest, current_user: dict = Depends(get_current_user)):
    db = get_database()
    ipo = await db.ipos.find_one({"code": req.ipoCode})
    if not ipo:
        raise HTTPException(status_code=404, detail="IPO not found")
    if ipo["status"] != "OPEN":
        raise HTTPException(status_code=400, detail=f"IPO is currently {ipo['status']}")
    if req.bidPrice < ipo["priceBandLow"] or req.bidPrice > ipo["priceBandHigh"]:
        raise HTTPException(status_code=400, detail=f"Bid price must be between ₹{ipo['priceBandLow']} and ₹{ipo['priceBandHigh']}")

    shares = req.lots * ipo["lotSize"]
    amount_inr = round(shares * req.bidPrice, 2)
    amount_usd = to_usd(amount_inr, "INR")

    uid = ObjectId(current_user["_id"])
    user = await db.users.find_one({"_id": uid})
    if user.get("virtualBalance", 0) < amount_usd:
        raise HTTPException(status_code=400, detail=f"Insufficient funds to block ASBA mandate ₹{amount_inr:,.0f}")

    new_balance = round(user["virtualBalance"] - amount_usd, 2)
    await db.users.update_one({"_id": uid}, {"$set": {"virtualBalance": new_balance}})

    now = datetime.now(timezone.utc)
    doc = {
        "userId": str(uid),
        "ipoCode": ipo["code"],
        "ipoName": ipo["name"],
        "lots": req.lots,
        "lotSize": ipo["lotSize"],
        "shares": shares,
        "bidPrice": req.bidPrice,
        "amountBlockedInr": amount_inr,
        "amountBlockedUsd": amount_usd,
        "upiId": req.upiId,
        "gmpPct": ipo.get("gmpPct", 0.0),
        "status": "MANDATE_BLOCKED",
        "createdAt": now,
    }
    res = await db.ipo_applications.insert_one(doc)
    doc["_id"] = str(res.inserted_id)

    await db.notifications.insert_one({
        "userId": str(uid),
        "title": "IPO Application Submitted",
        "message": f"Blocked ₹{amount_inr:,.0f} for {req.lots} lot(s) of {ipo['name']}",
        "category": "IPO",
        "read": False,
        "createdAt": now,
    })

    return {
        "message": f"Applied for {req.lots} lot(s) of {ipo['name']} (₹{amount_inr:,.0f} blocked)",
        "application": serialize_doc(doc),
        "balance": new_balance,
    }


@router.post("/ipos/{app_id}/simulate-allotment")
async def simulate_ipo_allotment(app_id: str, current_user: dict = Depends(get_current_user)):
    db = get_database()
    oid = ObjectId(app_id)
    app_doc = await db.ipo_applications.find_one({"_id": oid, "userId": current_user["_id"]})
    if not app_doc or app_doc["status"] != "MANDATE_BLOCKED":
        raise HTTPException(status_code=400, detail="Application already finalized or not found")

    allotted = random.random() < 0.62
    uid = ObjectId(current_user["_id"])
    user = await db.users.find_one({"_id": uid})
    new_balance = user["virtualBalance"]
    now = datetime.now(timezone.utc)

    if allotted:
        listing_price = round(app_doc["bidPrice"] * (1 + app_doc.get("gmpPct", 12.0) / 100.0), 2)
        gain_inr = round((listing_price - app_doc["bidPrice"]) * app_doc["shares"], 2)
        # Credit simulated listing gain + principal back so user immediately sees outcome
        await db.ipo_applications.update_one(
            {"_id": oid},
            {"$set": {"status": "ALLOTTED", "listingPrice": listing_price, "listingGainInr": gain_inr, "finalizedAt": now}},
        )
        msg = f"🎉 Congratulations! Allotted {app_doc['shares']} shares of {app_doc['ipoName']}. Est. listing @ ₹{listing_price:.2f} (+₹{gain_inr:,.0f})!"
        new_balance = round(user["virtualBalance"] + to_usd(app_doc["amountBlockedInr"] + gain_inr, "INR"), 2)
        await db.users.update_one({"_id": uid}, {"$set": {"virtualBalance": new_balance}})
    else:
        new_balance = round(user["virtualBalance"] + app_doc["amountBlockedUsd"], 2)
        await db.users.update_one({"_id": uid}, {"$set": {"virtualBalance": new_balance}})
        await db.ipo_applications.update_one(
            {"_id": oid},
            {"$set": {"status": "NOT_ALLOTTED", "finalizedAt": now}},
        )
        msg = f"Not allotted in {app_doc['ipoName']}. ₹{app_doc['amountBlockedInr']:,.0f} refunded to your wallet."

    await db.notifications.insert_one({
        "userId": str(uid),
        "title": "IPO Allotment Result",
        "message": msg,
        "category": "IPO",
        "read": False,
        "createdAt": now,
    })

    return {"message": msg, "allotted": allotted, "balance": new_balance}


# --- LOANS HUB (PERSONAL LOAN & LOAN AGAINST SECURITIES) ---
class PersonalLoanRequest(BaseModel):
    amountInr: float = Field(..., ge=10000, le=5000000)
    tenureMonths: int = Field(..., ge=6, le=60)
    purpose: str = "Trading Capital"


class LasLoanRequest(BaseModel):
    amountInr: float = Field(..., ge=5000, le=150000000)


def _calc_emi(principal: float, annual_rate_pct: float, months: int) -> float:
    r = (annual_rate_pct / 100.0) / 12.0
    if r == 0:
        return round(principal / months, 2)
    factor = (1 + r) ** months
    return round(principal * r * factor / (factor - 1), 2)


async def _compute_las_eligibility(db, user_id: str) -> dict:
    # Equity value (50% LTV on stocks)
    port = await db.portfolios.find_one({"userId": ObjectId(user_id)})
    equity_inr = 0.0
    if port and port.get("holdings"):
        sids = [h["stockId"] for h in port["holdings"]]
        stocks_map = {}
        async for s in db.stocks.find({"_id": {"$in": sids}}, {"currentPrice": 1, "currency": 1}):
            stocks_map[str(s["_id"])] = s
        for h in port["holdings"]:
            s = stocks_map.get(str(h["stockId"]))
            if not s:
                continue
            val = h["quantity"] * s["currentPrice"]
            equity_inr += val if s.get("currency") == "INR" else val * USD_INR

    # MF value (55% LTV on mutual funds)
    mf_inr = 0.0
    mf_holdings = await db.mf_holdings.find({"userId": user_id}).to_list(100)
    codes = [m["fundCode"] for m in mf_holdings]
    mf_map = {}
    if codes:
        async for f in db.mutual_funds.find({"code": {"$in": codes}}, {"nav": 1}):
            mf_map[f["code"]] = f["nav"]
    for m in mf_holdings:
        nav = mf_map.get(m["fundCode"], m.get("currentNav", m.get("avgNav", 0)))
        mf_inr += m["units"] * nav

    total_collateral = round(equity_inr + mf_inr, 2)
    max_credit = round(min(150000000.0, equity_inr * 0.50 + mf_inr * 0.55), 2)

    active_las = await db.loans.find({"userId": user_id, "loanType": "LAS", "status": "ACTIVE"}).to_list(50)
    drawn = sum(l.get("outstandingInr", 0) for l in active_las)
    available = max(0.0, round(max_credit - drawn, 2))

    return {
        "equityValueInr": round(equity_inr, 2),
        "mfValueInr": round(mf_inr, 2),
        "totalCollateralInr": total_collateral,
        "maxCreditLimitInr": max_credit,
        "drawnAmountInr": round(drawn, 2),
        "availableCreditInr": available,
        "interestRatePct": 10.5,
    }


@router.get("/loans/summary")
async def get_loans_summary(current_user: dict = Depends(get_current_user)):
    db = get_database()
    uid = current_user["_id"]
    loans = await db.loans.find({"userId": uid}).sort("createdAt", -1).to_list(50)
    eligibility = await _compute_las_eligibility(db, uid)
    total_outstanding = sum(l.get("outstandingInr", 0) for l in loans if l.get("status") == "ACTIVE")
    return {
        "loans": serialize_doc(loans),
        "totalOutstandingInr": round(total_outstanding, 2),
        "lasEligibility": eligibility,
    }


@router.post("/loans/personal")
async def take_personal_loan(req: PersonalLoanRequest, current_user: dict = Depends(get_current_user)):
    db = get_database()
    rate = 11.49
    emi = _calc_emi(req.amountInr, rate, req.tenureMonths)
    total_payable = round(emi * req.tenureMonths, 2)
    credit_usd = to_usd(req.amountInr, "INR")

    uid = ObjectId(current_user["_id"])
    user = await db.users.find_one({"_id": uid})
    new_balance = round(user.get("virtualBalance", 0) + credit_usd, 2)
    await db.users.update_one({"_id": uid}, {"$set": {"virtualBalance": new_balance}})

    now = datetime.now(timezone.utc)
    loan = {
        "userId": str(uid),
        "loanType": "PERSONAL",
        "purpose": req.purpose,
        "principalInr": req.amountInr,
        "outstandingInr": req.amountInr,
        "interestRatePct": rate,
        "tenureMonths": req.tenureMonths,
        "emiInr": emi,
        "totalPayableInr": total_payable,
        "status": "ACTIVE",
        "createdAt": now,
    }
    res = await db.loans.insert_one(loan)
    loan["_id"] = str(res.inserted_id)

    await db.notifications.insert_one({
        "userId": str(uid),
        "title": "Personal Loan Disbursed",
        "message": f"₹{req.amountInr:,.0f} credited @ {rate}% p.a. (EMI: ₹{emi:,.0f}/mo)",
        "category": "LOAN",
        "read": False,
        "createdAt": now,
    })

    return {
        "message": f"Personal Loan of ₹{req.amountInr:,.0f} disbursed! Monthly EMI: ₹{emi:,.0f}",
        "loan": serialize_doc(loan),
        "balance": new_balance,
    }


@router.post("/loans/las")
async def take_las_loan(req: LasLoanRequest, current_user: dict = Depends(get_current_user)):
    db = get_database()
    uid_str = current_user["_id"]
    elig = await _compute_las_eligibility(db, uid_str)
    if req.amountInr > elig["availableCreditInr"]:
        raise HTTPException(
            status_code=400,
            detail=f"Amount exceeds your available collateral limit (₹{elig['availableCreditInr']:,.0f}). Invest in more stocks or mutual funds to increase limit.",
        )

    rate = 10.5
    monthly_interest = round(req.amountInr * (rate / 100.0) / 12.0, 2)
    credit_usd = to_usd(req.amountInr, "INR")
    uid = ObjectId(uid_str)
    user = await db.users.find_one({"_id": uid})
    new_balance = round(user.get("virtualBalance", 0) + credit_usd, 2)
    await db.users.update_one({"_id": uid}, {"$set": {"virtualBalance": new_balance}})

    now = datetime.now(timezone.utc)
    loan = {
        "userId": uid_str,
        "loanType": "LAS",
        "purpose": "Loan Against Securities (Pledged Holdings)",
        "principalInr": req.amountInr,
        "outstandingInr": req.amountInr,
        "interestRatePct": rate,
        "tenureMonths": 12,
        "emiInr": monthly_interest,
        "collateralSnapshotInr": elig["totalCollateralInr"],
        "status": "ACTIVE",
        "createdAt": now,
    }
    res = await db.loans.insert_one(loan)
    loan["_id"] = str(res.inserted_id)

    await db.notifications.insert_one({
        "userId": uid_str,
        "title": "LAS Credit Activated",
        "message": f"₹{req.amountInr:,.0f} drawn against pledged securities @ 10.5% p.a.",
        "category": "LOAN",
        "read": False,
        "createdAt": now,
    })

    return {
        "message": f"Drawn ₹{req.amountInr:,.0f} @ 10.5% p.a. against securities! Monthly interest-only: ₹{monthly_interest:,.0f}",
        "loan": serialize_doc(loan),
        "balance": new_balance,
    }


class RepayRequest(BaseModel):
    amountInr: float = Field(..., gt=0)


@router.post("/loans/{loan_id}/repay")
async def repay_loan(loan_id: str, req: RepayRequest, current_user: dict = Depends(get_current_user)):
    db = get_database()
    oid = ObjectId(loan_id)
    loan = await db.loans.find_one({"_id": oid, "userId": current_user["_id"], "status": "ACTIVE"})
    if not loan:
        raise HTTPException(status_code=404, detail="Active loan not found")

    pay_inr = min(req.amountInr, loan["outstandingInr"])
    pay_usd = to_usd(pay_inr, "INR")

    uid = ObjectId(current_user["_id"])
    user = await db.users.find_one({"_id": uid})
    if user.get("virtualBalance", 0) < pay_usd:
        raise HTTPException(status_code=400, detail=f"Insufficient balance to repay ₹{pay_inr:,.0f}")

    new_balance = round(user["virtualBalance"] - pay_usd, 2)
    await db.users.update_one({"_id": uid}, {"$set": {"virtualBalance": new_balance}})

    new_out = round(loan["outstandingInr"] - pay_inr, 2)
    new_status = "CLOSED" if new_out < 1.0 else "ACTIVE"
    await db.loans.update_one({"_id": oid}, {"$set": {"outstandingInr": max(0.0, new_out), "status": new_status}})

    return {
        "message": f"Repaid ₹{pay_inr:,.0f}. " + ("Loan fully closed! 🎉" if new_status == "CLOSED" else f"Remaining: ₹{new_out:,.0f}"),
        "outstandingInr": max(0.0, new_out),
        "status": new_status,
        "balance": new_balance,
    }


# --- NOTIFICATIONS ---
@router.get("/notifications")
async def get_notifications(current_user: dict = Depends(get_current_user)):
    db = get_database()
    docs = await db.notifications.find({"userId": current_user["_id"]}).sort("createdAt", -1).limit(30).to_list(30)
    unread = sum(1 for d in docs if not d.get("read", False))
    return {"notifications": serialize_doc(docs), "unreadCount": unread}


@router.post("/notifications/read-all")
async def mark_notifications_read(current_user: dict = Depends(get_current_user)):
    db = get_database()
    await db.notifications.update_many({"userId": current_user["_id"], "read": False}, {"$set": {"read": True}})
    return {"message": "All notifications marked as read"}
