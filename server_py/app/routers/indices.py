from fastapi import APIRouter
from app.core.database import get_database, serialize_doc

router = APIRouter(prefix="/api/indices", tags=["indices"])


@router.get("")
async def get_indices():
    db = get_database()
    docs = await db.indices.find({"type": "INDEX"}).sort("symbol", 1).to_list(20)
    return serialize_doc(docs)


@router.get("/commodities")
async def get_commodities():
    db = get_database()
    docs = await db.indices.find({"type": "COMMODITY"}).sort("symbol", 1).to_list(20)
    return serialize_doc(docs)


@router.get("/all")
async def get_all_indices():
    db = get_database()
    docs = await db.indices.find({}).to_list(30)
    return serialize_doc(docs)
