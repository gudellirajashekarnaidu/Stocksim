import socketio
import logging

logger = logging.getLogger("stocksim.sockets")

# Create Async Socket.IO Server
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
    """Allows a user to join their private room for filled orders & private alerts."""
    user_id = data.get("userId")
    if user_id:
        await sio.enter_room(sid, f"user_{user_id}")
        logger.info(f"Client {sid} joined room user_{user_id}")

async def broadcast_price_update(payload: dict):
    await sio.emit("priceUpdate", payload)

async def broadcast_news_event(payload: dict):
    await sio.emit("newsEvent", payload)

async def notify_order_filled(user_id: str, payload: dict):
    # Emit to both user private room and global if needed
    await sio.emit("orderFilled", payload, room=f"user_{user_id}")
    # Also emit generally so active dashboard catches it
    await sio.emit("orderFilledNotification", payload)

async def notify_price_alert(user_id: str, payload: dict):
    await sio.emit("priceAlert", payload, room=f"user_{user_id}")
    await sio.emit("priceAlertNotification", payload)

async def broadcast_index_update(payload: dict):
    await sio.emit("indexUpdate", payload)

async def broadcast_mf_nav_update(payload: dict):
    await sio.emit("mfNavUpdate", payload)

async def notify_user_event(user_id: str, event_type: str, payload: dict):
    await sio.emit("userNotification", {"type": event_type, **payload}, room=f"user_{user_id}")
    await sio.emit("userNotificationGlobal", {"type": event_type, **payload})
