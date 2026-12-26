from fastapi import APIRouter, HTTPException, Depends, status
from bson import ObjectId
from app.core.database import get_database
from app.core.security import hash_password, verify_password, create_access_token, get_current_user
from app.models.schemas import UserRegisterRequest, UserLoginRequest, UserResponse
from app.core.config import settings
from datetime import datetime, timezone

router = APIRouter(prefix="/api/auth", tags=["auth"])

@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(req: UserRegisterRequest):
    db = get_database()
    email_clean = req.email.lower().strip()
    
    existing = await db.users.find_one({"email": email_clean})
    if existing:
        raise HTTPException(status_code=400, detail="User already exists")

    hashed_pw = hash_password(req.password)
    user_doc = {
        "name": req.name.strip(),
        "email": email_clean,
        "password": hashed_pw,
        "role": "USER",
        "virtualBalance": settings.STARTING_BALANCE,
        "createdAt": datetime.now(timezone.utc),
        "updatedAt": datetime.now(timezone.utc)
    }

    result = await db.users.insert_one(user_doc)
    user_id = str(result.inserted_id)

    # Initialize empty portfolio
    await db.portfolios.insert_one({
        "userId": ObjectId(user_id),
        "holdings": [],
        "createdAt": datetime.now(timezone.utc),
        "updatedAt": datetime.now(timezone.utc)
    })

    token = create_access_token(user_id)
    return {
        "_id": user_id,
        "name": user_doc["name"],
        "email": user_doc["email"],
        "role": user_doc["role"],
        "virtualBalance": user_doc["virtualBalance"],
        "token": token
    }

@router.post("/login")
async def login(req: UserLoginRequest):
    db = get_database()
    email_clean = req.email.lower().strip()
    user = await db.users.find_one({"email": email_clean})

    if not user or not verify_password(req.password, user.get("password", "")):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    user_id = str(user["_id"])
    token = create_access_token(user_id)
    return {
        "_id": user_id,
        "name": user["name"],
        "email": user["email"],
        "role": user.get("role", "USER"),
        "virtualBalance": user.get("virtualBalance", settings.STARTING_BALANCE),
        "token": token
    }

@router.get("/profile")
async def get_profile(current_user: dict = Depends(get_current_user)):
    return {
        "_id": str(current_user["_id"]),
        "name": current_user["name"],
        "email": current_user["email"],
        "role": current_user.get("role", "USER"),
        "virtualBalance": current_user.get("virtualBalance", settings.STARTING_BALANCE)
    }

@router.post("/reset-balance")
async def reset_balance(current_user: dict = Depends(get_current_user)):
    """Reset virtual cash balance back to starting balance and clear ALL asset positions."""
    db = get_database()
    uid_str = current_user["_id"]
    uid = ObjectId(uid_str)
    await db.users.update_one({"_id": uid}, {"$set": {"virtualBalance": settings.STARTING_BALANCE}})
    await db.portfolios.update_one({"userId": uid}, {"$set": {"holdings": []}})
    await db.orders.update_many({"userId": uid_str, "status": "PENDING"}, {"$set": {"status": "CANCELLED"}})
    await db.alerts.delete_many({"userId": uid_str})
    await db.mf_holdings.delete_many({"userId": uid_str})
    await db.sips.delete_many({"userId": uid_str})
    await db.mf_cart.delete_many({"userId": uid_str})
    await db.bond_holdings.delete_many({"userId": uid_str})
    await db.ipo_applications.delete_many({"userId": uid_str})
    await db.fno_positions.delete_many({"userId": uid_str})
    await db.fno_orders.delete_many({"userId": uid_str})
    await db.mtf_positions.delete_many({"userId": uid_str})
    await db.loans.delete_many({"userId": uid_str})
    await db.notifications.delete_many({"userId": uid_str})
    await db.transactions.delete_many({"userId": uid})

    return {
        "message": f"Full account reset complete! Virtual cash restored to ${settings.STARTING_BALANCE:,.2f}.",
        "virtualBalance": settings.STARTING_BALANCE
    }
