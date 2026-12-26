import asyncio
import logging
import os
import sys
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import socketio

# Ensure current directory is in sys.path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config.config import settings
from config.db import connect_db, close_db
from utils.mock_data_populator import seed_database_if_needed
from services.price_simulator import start_simulator_task
from sockets import sio

from controllers import (
    auth_controller,
    stock_controller,
    trade_controller,
    market_controller,
    alert_controller,
    admin_controller
)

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
    simulator_task = asyncio.create_task(start_simulator_task(interval_seconds=6.0))
    yield
    logger.info("Shutting down StockSim Python Backend...")
    if simulator_task:
        simulator_task.cancel()
    await close_db()

app = FastAPI(
    title=settings.PROJECT_NAME,
    version="2.0.0",
    description="StockSim Virtual Trading Platform - High Performance Python API",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register controllers
app.include_router(auth_controller.router)
app.include_router(stock_controller.router)
app.include_router(trade_controller.router)
app.include_router(market_controller.router)
app.include_router(alert_controller.router)
app.include_router(admin_controller.router)

@app.get("/api/health")
async def health_check():
    return {
        "status": "OK",
        "engine": "Python 3.13 FastAPI",
        "realtime": "Socket.IO ASGI",
        "database": "MongoDB Async Motor"
    }

asgi_app = socketio.ASGIApp(
    socketio_server=sio,
    other_asgi_app=app,
    socketio_path="socket.io"
)
