from typing import Optional
from fastapi import APIRouter, Query
from app.core.database import get_database, serialize_doc

router = APIRouter(prefix="/api/search", tags=["search"])


@router.get("")
async def unified_search(q: str = Query("", min_length=1, max_length=60)):
    """Unified omnibox search across Stocks, ETFs, Mutual Funds, Bonds, IPOs, and F&O Indices."""
    db = get_database()
    pattern = {"$regex": q.strip(), "$options": "i"}

    stocks = await db.stocks.find(
        {"$or": [{"symbol": pattern}, {"companyName": pattern}, {"sector": pattern}]},
        {"historicalPrices": 0},
    ).limit(8).to_list(8)

    funds = await db.mutual_funds.find(
        {"$or": [{"name": pattern}, {"amc": pattern}, {"category": pattern}]},
        {"navHistory": 0},
    ).limit(6).to_list(6)

    indices = await db.indices.find(
        {"$or": [{"symbol": pattern}, {"name": pattern}]}
    ).limit(4).to_list(4)

    bonds = await db.bonds.find(
        {"$or": [{"name": pattern}, {"issuer": pattern}]}
    ).limit(4).to_list(4)

    ipos = await db.ipos.find(
        {"$or": [{"name": pattern}, {"sector": pattern}]}
    ).limit(4).to_list(4)

    return {
        "query": q,
        "stocks": serialize_doc(stocks),
        "mutualFunds": serialize_doc(funds),
        "indices": serialize_doc(indices),
        "bonds": serialize_doc(bonds),
        "ipos": serialize_doc(ipos),
    }
