from typing import List, Optional, Literal
from pydantic import BaseModel, Field
from datetime import datetime

# --- AUTH SCHEMAS ---
class UserRegisterRequest(BaseModel):
    name: str = Field(..., min_length=2)
    email: str
    password: str = Field(..., min_length=6)

class UserLoginRequest(BaseModel):
    email: str
    password: str

class UserResponse(BaseModel):
    id: str = Field(..., alias="_id")
    name: str
    email: str
    role: str
    virtualBalance: float
    token: Optional[str] = None

    class Config:
        populate_by_name = True

# --- STOCK SCHEMAS ---
class HistoricalPriceItem(BaseModel):
    date: datetime
    price: float
    open: Optional[float] = None
    high: Optional[float] = None
    low: Optional[float] = None
    close: Optional[float] = None
    volume: Optional[int] = None

class StockBase(BaseModel):
    symbol: str
    companyName: str
    currentPrice: float
    previousPrice: float
    priceChange: Optional[float] = 0.0
    percentageChange: Optional[float] = 0.0
    description: Optional[str] = None
    sector: Optional[str] = None
    logo: Optional[str] = None
    dailyHigh: Optional[float] = None
    dailyLow: Optional[float] = None
    weekHigh52: Optional[float] = None
    weekLow52: Optional[float] = None
    marketCap: Optional[str] = None
    volume: Optional[int] = 0
    avgVolume: Optional[int] = 0
    peRatio: Optional[float] = None
    dividendYield: Optional[float] = 0.0

class StockDetailResponse(StockBase):
    id: str = Field(..., alias="_id")
    historicalPrices: List[HistoricalPriceItem] = []

    class Config:
        populate_by_name = True

# --- TRADE & ORDERS SCHEMAS ---
class TradeRequest(BaseModel):
    stockId: str
    quantity: int = Field(..., gt=0)
    productType: Optional[Literal["CNC", "MIS", "MTF"]] = "CNC"

class LimitOrderRequest(BaseModel):
    stockId: str
    orderType: Literal["BUY", "SELL"]
    orderStyle: Literal["LIMIT", "STOP_LOSS"] = "LIMIT"
    targetPrice: float = Field(..., gt=0)
    quantity: int = Field(..., gt=0)

class OrderResponse(BaseModel):
    id: str = Field(..., alias="_id")
    userId: str
    stockId: str
    symbol: str
    companyName: str
    orderType: str
    orderStyle: str
    quantity: int
    targetPrice: float
    status: str # PENDING, FILLED, CANCELLED
    createdAt: datetime
    filledAt: Optional[datetime] = None
    fillPrice: Optional[float] = None

    class Config:
        populate_by_name = True

# --- PRICE ALERTS ---
class PriceAlertRequest(BaseModel):
    stockId: str
    targetPrice: float = Field(..., gt=0)
    condition: Literal["ABOVE", "BELOW"] = "ABOVE"

class PriceAlertResponse(BaseModel):
    id: str = Field(..., alias="_id")
    userId: str
    stockId: str
    symbol: str
    targetPrice: float
    condition: str
    triggered: bool = False
    createdAt: datetime

    class Config:
        populate_by_name = True

# --- PORTFOLIO SCHEMAS ---
class PortfolioHoldingItem(BaseModel):
    stockId: str
    symbol: str
    companyName: str
    quantity: int
    averageBuyPrice: float
    currentPrice: float
    currentValue: float
    profitLoss: float
    profitLossPercentage: float

class PortfolioSummaryResponse(BaseModel):
    holdings: List[PortfolioHoldingItem]
    investedAmount: float
    currentValue: float
    totalProfitLoss: float
    profitLossPercentage: float
    cashBalance: float
    netWorth: float
    sharpeRatio: Optional[float] = 0.0
    winRate: Optional[float] = 0.0
    maxDrawdown: Optional[float] = 0.0
