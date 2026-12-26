import socketio
import logging

logger = logging.getLogger("stocksim.sockets")

sio = socketio.AsyncServer(
    async_mode="asgi",
    cors_allowed_origins="*"
)

@sio.event
async def connect(sid, environ):
    logger.info(f"Socket client connected: {sid}")

@sio.event
async def disconnect(sid):
    logger.info(f"Socket client disconnected: {sid}")

@sio.event
async def joinUserRoom(sid, data):
    user_id = data.get("userId")
    if user_id:
        await sio.enter_room(sid, f"user_{user_id}")
        logger.info(f"Client {sid} joined room user_{user_id}")

async def broadcast_price_update(payload: dict):
    await sio.emit("priceUpdate", payload)

async def broadcast_news_event(payload: dict):
    await sio.emit("newsEvent", payload)

async def notify_order_filled(user_id: str, payload: dict):
    await sio.emit("orderFilled", payload, room=f"user_{user_id}")
    await sio.emit("orderFilledNotification", payload)

async def notify_price_alert(user_id: str, payload: dict):
    await sio.emit("priceAlert", payload, room=f"user_{user_id}")
    await sio.emit("priceAlertNotification", payload)
