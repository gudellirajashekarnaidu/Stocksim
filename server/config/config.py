import os
from dotenv import load_dotenv

load_dotenv()

class Settings:
    PROJECT_NAME: str = "StockSim Python API"
    PORT: int = int(os.getenv("PORT", "5000"))
    HOST: str = os.getenv("HOST", "0.0.0.0")
    MONGO_URI: str = os.getenv("MONGO_URI", "mongodb://localhost:27017/stocksim")
    DB_NAME: str = os.getenv("DB_NAME", "stocksim")
    JWT_SECRET: str = os.getenv("JWT_SECRET", "super_secret_jwt_stocksim_key_2026")
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_DAYS: int = 30
    STARTING_BALANCE: float = float(os.getenv("STARTING_BALANCE", "100000.0"))
    CORS_ORIGINS: list = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000"
    ]

settings = Settings()
