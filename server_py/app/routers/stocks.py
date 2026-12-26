import math
from typing import Optional
from bson import ObjectId
from fastapi import APIRouter, HTTPException, Query
from app.core.database import get_database, serialize_doc
from app.services.order_book import generate_order_book
from app.services.indicators import compute_stock_analytics, generate_ohlcv_from_history

router = APIRouter(prefix="/api/stocks", tags=["stocks"])

@router.get("")
async def get_stocks(
    search: Optional[str] = None,
    sector: Optional[str] = None,
    market: Optional[str] = None,
    assetType: Optional[str] = None,
    mtfOnly: Optional[bool] = False,
    mostTraded: Optional[bool] = False,
    fnoOnly: Optional[bool] = False,
    sort: Optional[str] = None,
    page: int = Query(1, ge=1),
    limit: int = Query(100, ge=1, le=200)
):
    db = get_database()
    query = {}

    if search:
        query["$or"] = [
            {"companyName": {"$regex": search, "$options": "i"}},
            {"symbol": {"$regex": search, "$options": "i"}}
        ]
    if sector:
        query["sector"] = sector
    if market:
        query["market"] = market.upper()
    if assetType:
        query["assetType"] = assetType.upper()
    if mtfOnly:
        query["mtfEligible"] = True
    if mostTraded:
        query["mostTraded"] = True
    if fnoOnly:
        query["fnoEnabled"] = True

    sort_field = "symbol"
    sort_dir = 1
    if sort == "price_asc":
        sort_field, sort_dir = "currentPrice", 1
    elif sort == "price_desc":
        sort_field, sort_dir = "currentPrice", -1
    elif sort == "gainers":
        sort_field, sort_dir = "percentageChange", -1
    elif sort == "losers":
        sort_field, sort_dir = "percentageChange", 1
    elif sort == "volume":
        sort_field, sort_dir = "volume", -1
    elif sort == "dividend":
        sort_field, sort_dir = "dividendYield", -1
    elif sort == "pe_low":
        sort_field, sort_dir = "peRatio", 1

    total = await db.stocks.count_documents(query)
    skip = (page - 1) * limit

    cursor = db.stocks.find(query, {"historicalPrices": 0}).sort(sort_field, sort_dir).skip(skip).limit(limit)
    stocks = await cursor.to_list(limit)

    for s in stocks:
        s["_id"] = str(s["_id"])

    return {
        "stocks": stocks,
        "page": page,
        "pages": math.ceil(total / limit) if limit else 1,
        "total": total
    }


@router.get("/screener")
async def stock_screener(preset: str = Query("gainers")):
    """Quick preset market screeners (gainers, losers, dividend, value, fno, mtf)."""
    db = get_database()
    q = {}
    sf, sd = "percentageChange", -1
    if preset == "losers":
        sf, sd = "percentageChange", 1
    elif preset == "dividend":
        q["dividendYield"] = {"$gte": 1.5}
        sf, sd = "dividendYield", -1
    elif preset == "value":
        q["peRatio"] = {"$gt": 0, "$lte": 20}
        sf, sd = "peRatio", 1
    elif preset == "fno":
        q["fnoEnabled"] = True
        sf, sd = "volume", -1
    elif preset == "mtf":
        q["mtfEligible"] = True
        sf, sd = "percentageChange", -1
    docs = await db.stocks.find(q, {"historicalPrices": 0}).sort(sf, sd).limit(20).to_list(20)
    return serialize_doc(docs)

@router.get("/{stock_id}")
async def get_stock_by_id(stock_id: str):
    db = get_database()
    try:
        oid = ObjectId(stock_id)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid stock ID format")

    stock = await db.stocks.find_one({"_id": oid})
    if not stock:
        raise HTTPException(status_code=404, detail="Stock not found")

    stock["_id"] = str(stock["_id"])
    
    # Generate OHLCV candles
    if "historicalPrices" in stock and stock["historicalPrices"]:
        stock["candles"] = generate_ohlcv_from_history(stock["historicalPrices"])

    # Attach computed quantitative indicators & analyst ratings
    stock["analytics"] = compute_stock_analytics(stock)
    return serialize_doc(stock)

@router.get("/{stock_id}/orderbook")
async def get_stock_order_book(stock_id: str):
    db = get_database()
    try:
        oid = ObjectId(stock_id)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid stock ID")

    stock = await db.stocks.find_one({"_id": oid}, {"symbol": 1, "currentPrice": 1})
    if not stock:
        raise HTTPException(status_code=404, detail="Stock not found")

    return generate_order_book(stock["currentPrice"], stock["symbol"])

@router.get("/{stock_id}/indicators")
async def get_stock_indicators(stock_id: str):
    db = get_database()
    try:
        oid = ObjectId(stock_id)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid stock ID")

    stock = await db.stocks.find_one({"_id": oid})
    if not stock:
        raise HTTPException(status_code=404, detail="Stock not found")

    return compute_stock_analytics(stock)
