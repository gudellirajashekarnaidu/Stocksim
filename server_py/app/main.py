import asyncio
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import socketio

from app.core.config import settings
from app.core.database import connect_db, close_db
from app.services.seeder import seed_database_if_needed
from app.services.simulator import start_simulator_task
from app.sockets import sio

from app.routers import auth, stocks, trade, market, alerts, admin, indices, fno, mutual_funds, wealth, simulation, search

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("stocksim.main")

simulator_task = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    global simulator_task
    logger.info("Starting up StockSim Python FastAPI Backend...")
    await connect_db()
    await seed_database_if_needed()
    # Launch real-time price simulator task
    simulator_task = asyncio.create_task(start_simulator_task(interval_seconds=6.0))
    yield
    logger.info("Shutting down StockSim Python Backend...")
    if simulator_task:
        simulator_task.cancel()
    await close_db()

# Create FastAPI instance
app = FastAPI(
    title=settings.PROJECT_NAME,
    version="2.0.0",
    description="StockSim Virtual Trading Platform - High Performance Python API",
    lifespan=lifespan
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routers
app.include_router(auth.router)
app.include_router(stocks.router)
app.include_router(trade.router)
app.include_router(market.router)
app.include_router(alerts.router)
app.include_router(admin.router)
app.include_router(indices.router)
app.include_router(fno.router)
app.include_router(mutual_funds.router)
app.include_router(wealth.router)
app.include_router(simulation.router)
app.include_router(search.router)

@app.get("/api/health")
async def health_check():
    return {
        "status": "OK",
        "apiVersion": "3.0.0",
        "engine": "Python FastAPI",
        "realtime": "Socket.IO ASGI",
        "database": "MongoDB Async Motor"
    }

# Wrap FastAPI with ASGI Socket.IO
asgi_app = socketio.ASGIApp(
    socketio_server=sio,
    other_asgi_app=app,
    socketio_path="socket.io"
)
