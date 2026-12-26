import logging
from datetime import datetime, timezone
from bson import ObjectId
from config.db import get_database
from sockets import notify_order_filled, notify_price_alert

logger = logging.getLogger("stocksim.order_engine")

async def process_pending_orders_and_alerts(stock_updates: dict):
    db = get_database()
    if not db:
        return

    # 1. Process Pending Orders
    pending_orders = await db.orders.find({"status": "PENDING"}).to_list(100)
    for order in pending_orders:
        stock_id = str(order["stockId"])
        if stock_id not in stock_updates:
            continue

        stock_info = stock_updates[stock_id]
        current_price = stock_info["currentPrice"]
        target_price = order["targetPrice"]
        order_type = order["orderType"]
        order_style = order.get("orderStyle", "LIMIT")
        user_id = order["userId"]
        qty = order["quantity"]

        should_fill = False
        if order_style == "LIMIT":
            if order_type == "BUY" and current_price <= target_price:
                should_fill = True
            elif order_type == "SELL" and current_price >= target_price:
                should_fill = True
        elif order_style == "STOP_LOSS":
            if order_type == "SELL" and current_price <= target_price:
                should_fill = True

        if should_fill:
            fill_price = current_price
            total_amount = round(fill_price * qty, 2)
            try:
                user = await db.users.find_one({"_id": ObjectId(user_id)})
                if not user:
                    continue

                portfolio = await db.portfolios.find_one({"userId": ObjectId(user_id)})
                if not portfolio:
                    portfolio = {"userId": ObjectId(user_id), "holdings": []}

                if order_type == "BUY":
                    if user.get("virtualBalance", 0) < total_amount:
                        logger.warning(f"Order {order['_id']} skipped: insufficient funds.")
                        continue
                    new_bal = round(user.get("virtualBalance", 0) - total_amount, 2)
                    await db.users.update_one({"_id": ObjectId(user_id)}, {"$set": {"virtualBalance": new_bal}})

                    holdings = portfolio.get("holdings", [])
                    found = False
                    for h in holdings:
                        if str(h.get("stockId")) == stock_id:
                            found = True
                            prev_qty = h["quantity"]
                            new_qty = prev_qty + qty
                            h["averageBuyPrice"] = round(((h["averageBuyPrice"] * prev_qty) + total_amount) / new_qty, 2)
                            h["quantity"] = new_qty
                            break
                    if not found:
                        holdings.append({
                            "stockId": ObjectId(stock_id),
                            "quantity": qty,
                            "averageBuyPrice": fill_price
                        })
                    await db.portfolios.update_one(
                        {"userId": ObjectId(user_id)},
                        {"$set": {"holdings": holdings}},
                        upsert=True
                    )

                else: # SELL
                    holdings = portfolio.get("holdings", [])
                    found = False
                    for h in holdings:
                        if str(h.get("stockId")) == stock_id:
                            found = True
                            if h["quantity"] < qty:
                                logger.warning(f"Order {order['_id']} skipped: not enough shares.")
                                break
                            h["quantity"] -= qty
                            break
                    
                    holdings = [h for h in holdings if h["quantity"] > 0]
                    await db.portfolios.update_one(
                        {"userId": ObjectId(user_id)},
                        {"$set": {"holdings": holdings}}
                    )
                    new_bal = round(user.get("virtualBalance", 0) + total_amount, 2)
                    await db.users.update_one({"_id": ObjectId(user_id)}, {"$set": {"virtualBalance": new_bal}})

                await db.transactions.insert_one({
                    "userId": ObjectId(user_id),
                    "stockId": ObjectId(stock_id),
                    "transactionType": order_type,
                    "orderStyle": order_style,
                    "quantity": qty,
                    "pricePerShare": fill_price,
                    "totalAmount": total_amount,
                    "status": "COMPLETED",
                    "createdAt": datetime.now(timezone.utc)
                })

                await db.orders.update_one(
                    {"_id": order["_id"]},
                    {"$set": {
                        "status": "FILLED",
                        "fillPrice": fill_price,
                        "filledAt": datetime.now(timezone.utc)
                    }}
                )

                msg = f"Order Filled! {order_style} {order_type} {qty}x {stock_info['symbol']} at ${fill_price:.2f}"
                await notify_order_filled(str(user_id), {
                    "orderId": str(order["_id"]),
                    "symbol": stock_info["symbol"],
                    "orderType": order_type,
                    "orderStyle": order_style,
                    "quantity": qty,
                    "fillPrice": fill_price,
                    "totalAmount": total_amount,
                    "message": msg
                })
                logger.info(msg)

            except Exception as e:
                logger.error(f"Error executing order {order['_id']}: {e}")

    # 2. Process Price Alerts
    pending_alerts = await db.alerts.find({"triggered": False}).to_list(100)
    for alert in pending_alerts:
        stock_id = str(alert["stockId"])
        if stock_id not in stock_updates:
            continue
        stock_info = stock_updates[stock_id]
        current_price = stock_info["currentPrice"]
        target_price = alert["targetPrice"]
        cond = alert.get("condition", "ABOVE")

        triggered = False
        if cond == "ABOVE" and current_price >= target_price:
            triggered = True
        elif cond == "BELOW" and current_price <= target_price:
            triggered = True

        if triggered:
            await db.alerts.update_one({"_id": alert["_id"]}, {"$set": {"triggered": True, "triggeredAt": datetime.now(timezone.utc)}})
            msg = f"Price Alert: {stock_info['symbol']} crossed ${target_price:.2f} (Current: ${current_price:.2f})!"
            await notify_price_alert(str(alert["userId"]), {
                "alertId": str(alert["_id"]),
                "symbol": stock_info["symbol"],
                "targetPrice": target_price,
                "currentPrice": current_price,
                "message": msg
            })
