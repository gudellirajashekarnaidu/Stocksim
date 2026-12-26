from datetime import datetime, timezone
from bson import ObjectId
from fastapi import APIRouter, HTTPException, Depends
from app.core.database import get_database
from app.core.security import get_current_user
from app.models.schemas import PriceAlertRequest

router = APIRouter(prefix="/api/alerts", tags=["alerts"])

@router.get("")
async def get_alerts(current_user: dict = Depends(get_current_user)):
    db = get_database()
    cursor = db.alerts.find({"userId": current_user["_id"]}).sort("createdAt", -1)
    alerts = await cursor.to_list(50)
    for a in alerts:
        a["_id"] = str(a["_id"])
    return alerts

@router.post("")
async def create_alert(req: PriceAlertRequest, current_user: dict = Depends(get_current_user)):
    db = get_database()
    try:
        stock_oid = ObjectId(req.stockId)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid stock ID")

    stock = await db.stocks.find_one({"_id": stock_oid})
    if not stock:
        raise HTTPException(status_code=404, detail="Stock not found")

    currency = stock.get("currency", "USD")
    sym = "₹" if currency == "INR" else "$"
    alert_doc = {
        "userId": current_user["_id"],
        "stockId": req.stockId,
        "symbol": stock["symbol"],
        "currency": currency,
        "targetPrice": req.targetPrice,
        "condition": req.condition,
        "triggered": False,
        "createdAt": datetime.now(timezone.utc)
    }

    res = await db.alerts.insert_one(alert_doc)
    alert_doc["_id"] = str(res.inserted_id)

    return {
        "message": f"Alert set for {stock['symbol']} when price crosses {sym}{req.targetPrice:,.2f}",
        "alert": alert_doc
    }

@router.delete("/{alert_id}")
async def delete_alert(alert_id: str, current_user: dict = Depends(get_current_user)):
    db = get_database()
    try:
        oid = ObjectId(alert_id)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid alert ID")

    result = await db.alerts.delete_one({"_id": oid, "userId": current_user["_id"]})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Alert not found")
    return {"message": "Alert deleted"}
