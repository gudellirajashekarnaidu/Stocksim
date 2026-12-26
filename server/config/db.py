import logging
from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorClient
from config.config import settings

logger = logging.getLogger("stocksim.db")

class Database:
    client: AsyncIOMotorClient = None
    db = None

db_instance = Database()

def serialize_doc(doc):
    """Recursively converts all ObjectId instances to string."""
    if isinstance(doc, list):
        return [serialize_doc(item) for item in doc]
    if isinstance(doc, dict):
        return {k: serialize_doc(v) for k, v in doc.items()}
    if isinstance(doc, ObjectId):
        return str(doc)
    return doc

async def connect_db():
    try:
        logger.info(f"Connecting to MongoDB at {settings.MONGO_URI}...")
        db_instance.client = AsyncIOMotorClient(settings.MONGO_URI)
        db_instance.db = db_instance.client[settings.DB_NAME]
        
        # Confirm connection
        await db_instance.db.command("ping")
        logger.info("Connected to MongoDB successfully.")

        # Ensure indexes
        await db_instance.db.users.create_index("email", unique=True)
        await db_instance.db.stocks.create_index("symbol", unique=True)
        await db_instance.db.portfolios.create_index("userId", unique=True)
        await db_instance.db.watchlists.create_index("userId", unique=True)
        await db_instance.db.transactions.create_index("userId")
        await db_instance.db.orders.create_index([("userId", 1), ("status", 1)])
        await db_instance.db.alerts.create_index([("userId", 1), ("triggered", 1)])
    except Exception as e:
        logger.error(f"MongoDB connection error: {e}")
        raise e

async def close_db():
    if db_instance.client:
        db_instance.client.close()
        logger.info("MongoDB connection closed.")

def get_database():
    return db_instance.db

def get_collection(name: str):
    return db_instance.db[name]
