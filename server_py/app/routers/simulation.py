"""Time-travel simulation engine: executes monthly SIPs, bond coupons, dividends, and loan/MTF interest."""

from datetime import datetime, timezone
from bson import ObjectId
from fastapi import APIRouter, Depends

from app.core.database import get_database
from app.core.security import get_current_user
from app.core.currency import to_usd, USD_INR

router = APIRouter(prefix="/api/simulation", tags=["simulation"])


@router.get("/status")
async def get_simulation_status():
    return {
        "marketSession": "REGULAR_HOURS_OPEN",
        "usdInr": USD_INR,
        "tickIntervalSec": 6.0,
        "exchanges": ["NSE", "BSE", "NASDAQ", "NYSE", "MCX"],
    }


@router.post("/advance-month")
async def advance_one_month(current_user: dict = Depends(get_current_user)):
    """
    Simulates 1 full calendar month passing for the user's real-world financial plan:
      1. Executes every ACTIVE SIP (debits wallet, allots units at live NAV, handles annual step-up)
      2. Credits monthly Bond coupon payouts
      3. Credits monthly equivalent Stock dividends (based on dividendYield)
      4. Charges monthly MTF margin financing interest (14.9% p.a. / 12)
      5. Charges/deducts monthly Loan interest / EMI on active Personal & LAS loans
    """
    db = get_database()
    uid_str = current_user["_id"]
    uid_oid = ObjectId(uid_str)
    user = await db.users.find_one({"_id": uid_oid})
    balance_usd = float(user.get("virtualBalance", 0.0))
    now = datetime.now(timezone.utc)

    summary = {
        "sipsExecuted": 0,
        "sipsSkippedInsufficient": 0,
        "sipsDebitedInr": 0.0,
        "bondCouponsCreditedInr": 0.0,
        "dividendsCreditedUsd": 0.0,
        "mtfInterestChargedUsd": 0.0,
        "loanInterestChargedInr": 0.0,
        "events": [],
    }

    # 1. Execute all ACTIVE SIPs
    active_sips = await db.sips.find({"userId": uid_str, "status": "ACTIVE"}).to_list(100)
    for sip in active_sips:
        fund = await db.mutual_funds.find_one({"code": sip["fundCode"]})
        if not fund:
            continue
        amt_inr = float(sip["amountInr"])
        cost_usd = to_usd(amt_inr, "INR")
        if balance_usd < cost_usd:
            summary["sipsSkippedInsufficient"] += 1
            summary["events"].append(f"SIP skipped (low funds): {sip.get('shortName', sip['fundCode'])} (₹{amt_inr:,.0f})")
            continue

        balance_usd = round(balance_usd - cost_usd, 2)
        units = round(amt_inr / fund["nav"], 4)
        existing = await db.mf_holdings.find_one({"userId": uid_str, "fundCode": fund["code"]})
        if existing:
            new_units = round(existing["units"] + units, 4)
            new_inv = round(existing["investedInr"] + amt_inr, 2)
            await db.mf_holdings.update_one(
                {"_id": existing["_id"]},
                {"$set": {
                    "units": new_units,
                    "investedInr": new_inv,
                    "investedUsd": round(existing["investedUsd"] + cost_usd, 2),
                    "avgNav": round(new_inv / new_units, 4),
                    "currentNav": fund["nav"],
                    "updatedAt": now,
                }},
            )
        else:
            await db.mf_holdings.insert_one({
                "userId": uid_str,
                "fundCode": fund["code"],
                "fundName": fund["name"],
                "category": fund["category"],
                "investmentMode": "SIP",
                "units": units,
                "avgNav": fund["nav"],
                "currentNav": fund["nav"],
                "investedInr": amt_inr,
                "investedUsd": cost_usd,
                "source": "GROWW",
                "createdAt": now,
                "updatedAt": now,
            })

        new_count = int(sip.get("installmentsPaid", 0)) + 1
        next_amt = amt_inr
        if new_count % 12 == 0 and float(sip.get("stepUpPct", 0)) > 0:
            next_amt = round(amt_inr * (1.0 + float(sip["stepUpPct"]) / 100.0), 0)
        await db.sips.update_one(
            {"_id": sip["_id"]},
            {"$set": {"installmentsPaid": new_count, "amountInr": next_amt, "lastExecutedAt": now}},
        )
        summary["sipsExecuted"] += 1
        summary["sipsDebitedInr"] = round(summary["sipsDebitedInr"] + amt_inr, 2)
        summary["events"].append(f"SIP allotted: ₹{amt_inr:,.0f} → {units:.2f} units of {fund['shortName']}")

    # 2. Credit monthly Bond coupons
    bonds = await db.bond_holdings.find({"userId": uid_str}).to_list(100)
    total_coupon_inr = sum(float(b.get("annualCouponInr", 0.0)) / 12.0 for b in bonds)
    if total_coupon_inr > 0:
        total_coupon_inr = round(total_coupon_inr, 2)
        balance_usd = round(balance_usd + to_usd(total_coupon_inr, "INR"), 2)
        summary["bondCouponsCreditedInr"] = total_coupon_inr
        summary["events"].append(f"Bond coupons credited: +₹{total_coupon_inr:,.2f}")

    # 3. Credit monthly Stock dividends
    port = await db.portfolios.find_one({"userId": uid_oid})
    div_usd = 0.0
    if port and port.get("holdings"):
        sids = [h["stockId"] for h in port["holdings"]]
        smap = {}
        async for s in db.stocks.find({"_id": {"$in": sids}}, {"currentPrice": 1, "dividendYield": 1, "currency": 1}):
            smap[str(s["_id"])] = s
        for h in port["holdings"]:
            s = smap.get(str(h["stockId"]))
            if not s or not s.get("dividendYield"):
                continue
            val_usd = to_usd(h["quantity"] * s["currentPrice"], s.get("currency", "USD"))
            div_usd += val_usd * (float(s["dividendYield"]) / 100.0) / 12.0
    if div_usd > 0.01:
        div_usd = round(div_usd, 2)
        balance_usd = round(balance_usd + div_usd, 2)
        summary["dividendsCreditedUsd"] = div_usd
        summary["events"].append(f"Stock dividends credited: +${div_usd:,.2f}")

    # 4. Accrue MTF Margin Interest (14.9% p.a. / 12)
    mtf_pos = await db.mtf_positions.find({"userId": uid_str, "status": "OPEN", "productType": "MTF"}).to_list(100)
    mtf_int_usd = sum(float(p.get("fundedUsd", 0.0)) * (float(p.get("interestRatePct", 14.9)) / 100.0) / 12.0 for p in mtf_pos)
    if mtf_int_usd > 0.01:
        mtf_int_usd = round(mtf_int_usd, 2)
        balance_usd = max(0.0, round(balance_usd - mtf_int_usd, 2))
        summary["mtfInterestChargedUsd"] = mtf_int_usd
        summary["events"].append(f"MTF margin interest charged: -${mtf_int_usd:,.2f}")

    # 5. Active Loan Monthly Interest / EMI
    loans = await db.loans.find({"userId": uid_str, "status": "ACTIVE"}).to_list(50)
    total_loan_int_inr = 0.0
    for l in loans:
        interest_inr = round(float(l["outstandingInr"]) * (float(l["interestRatePct"]) / 100.0) / 12.0, 2)
        total_loan_int_inr += interest_inr
        if l["loanType"] == "PERSONAL":
            emi_inr = min(float(l["outstandingInr"]), float(l.get("emiInr", interest_inr)))
            pay_usd = to_usd(emi_inr, "INR")
            if balance_usd >= pay_usd:
                balance_usd = round(balance_usd - pay_usd, 2)
                new_out = round(max(0.0, float(l["outstandingInr"]) - max(0.0, emi_inr - interest_inr)), 2)
                status = "CLOSED" if new_out < 1.0 else "ACTIVE"
                await db.loans.update_one({"_id": l["_id"]}, {"$set": {"outstandingInr": new_out, "status": status}})
                summary["events"].append(f"Personal Loan EMI paid: ₹{emi_inr:,.0f} (Principal reduced, bal: ₹{new_out:,.0f})")
        else:
            pay_usd = to_usd(interest_inr, "INR")
            balance_usd = max(0.0, round(balance_usd - pay_usd, 2))
            summary["events"].append(f"LAS monthly interest paid: ₹{interest_inr:,.0f}")
    summary["loanInterestChargedInr"] = round(total_loan_int_inr, 2)

    await db.users.update_one({"_id": uid_oid}, {"$set": {"virtualBalance": balance_usd}})

    summary_msg = (
        f"Simulated +1 Month: {summary['sipsExecuted']} SIP(s), "
        f"+₹{summary['bondCouponsCreditedInr']:,.0f} coupons, "
        f"+${summary['dividendsCreditedUsd']:,.2f} dividends, "
        f"-₹{summary['loanInterestChargedInr']:,.0f} loan interest."
    )
    await db.notifications.insert_one({
        "userId": uid_str,
        "title": "Monthly Cycle Settled",
        "message": summary_msg,
        "category": "SIMULATION",
        "read": False,
        "createdAt": now,
    })

    return {"message": summary_msg, "balance": balance_usd, "summary": summary}
