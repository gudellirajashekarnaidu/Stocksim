import logging
from datetime import datetime, timezone
from bson import ObjectId
from app.core.database import get_database
from app.core.currency import to_usd, calculate_trade_charges
from app.sockets import notify_order_filled, notify_price_alert

logger = logging.getLogger("stocksim.order_engine")


def _fmt_price(val: float, currency: str) -> str:
    sym = "₹" if (currency or "USD").upper() == "INR" else "$"
    return f"{sym}{val:,.2f}"


async def process_pending_orders_and_alerts(stock_updates: dict):
    """
    stock_updates: { stock_id_str: { 'currentPrice': float, 'symbol': str, 'companyName': str, 'currency': str } }
    Evaluates Limit orders, Stop-loss orders, and Price alerts against live prices
    with accurate multi-currency settlement and strict share/balance validation.
    """
    db = get_database()
    if db is None:
        return

    # 1. Process Pending Orders
    pending_orders = await db.orders.find({"status": "PENDING"}).to_list(200)
    for order in pending_orders:
        stock_id = str(order["stockId"])
        if stock_id not in stock_updates:
            continue

        stock_info = stock_updates[stock_id]
        current_price = float(stock_info["currentPrice"])
        currency = order.get("currency") or stock_info.get("currency") or "USD"
        target_price = float(order["targetPrice"])
        order_type = order["orderType"]
        order_style = order.get("orderStyle", "LIMIT")
        user_id = str(order["userId"])
        qty = int(order["quantity"])

        should_fill = False
        if order_style == "LIMIT":
            if order_type == "BUY" and current_price <= target_price:
                should_fill = True
            elif order_type == "SELL" and current_price >= target_price:
                should_fill = True
        elif order_style == "STOP_LOSS":
            if order_type == "SELL" and current_price <= target_price:
                should_fill = True
            elif order_type == "BUY" and current_price >= target_price:
                should_fill = True

        if not should_fill:
            continue

        fill_price = current_price
        native_amount = round(fill_price * qty, 2)
        amount_usd = to_usd(native_amount, currency)
        charges = calculate_trade_charges(amount_usd, order_type, "CNC", "EQUITY")
        now = datetime.now(timezone.utc)

        try:
            uid_oid = ObjectId(user_id)
            user = await db.users.find_one({"_id": uid_oid})
            if not user:
                continue

            portfolio = await db.portfolios.find_one({"userId": uid_oid})
            if not portfolio:
                portfolio = {"userId": uid_oid, "holdings": []}

            holdings = list(portfolio.get("holdings", []))

            if order_type == "BUY":
                debit_usd = round(amount_usd + (charges["total"] if currency == "INR" else 0.0), 2)
                if user.get("virtualBalance", 0.0) < debit_usd:
                    await db.orders.update_one(
                        {"_id": order["_id"]},
                        {"$set": {"status": "REJECTED", "rejectReason": "Insufficient cash balance at trigger time", "updatedAt": now}},
                    )
                    logger.warning(f"Order {order['_id']} rejected: insufficient funds ({debit_usd}).")
                    continue

                new_bal = round(user.get("virtualBalance", 0.0) - debit_usd, 2)
                await db.users.update_one({"_id": uid_oid}, {"$set": {"virtualBalance": new_bal}})

                found = False
                for h in holdings:
                    if str(h.get("stockId")) == stock_id:
                        found = True
                        prev_qty = h["quantity"]
                        new_qty = prev_qty + qty
                        h["averageBuyPrice"] = round(((h["averageBuyPrice"] * prev_qty) + native_amount) / new_qty, 2)
                        h["quantity"] = new_qty
                        h["currency"] = currency
                        break
                if not found:
                    holdings.append({
                        "stockId": ObjectId(stock_id),
                        "quantity": qty,
                        "averageBuyPrice": fill_price,
                        "currency": currency,
                    })
                await db.portfolios.update_one(
                    {"userId": uid_oid},
                    {"$set": {"holdings": holdings, "updatedAt": now}},
                    upsert=True,
                )
            else:
                # SELL — strictly verify share ownership BEFORE crediting funds!
                holding_idx = -1
                for idx, h in enumerate(holdings):
                    if str(h.get("stockId")) == stock_id:
                        holding_idx = idx
                        break

                if holding_idx == -1 or holdings[holding_idx]["quantity"] < qty:
                    owned = holdings[holding_idx]["quantity"] if holding_idx != -1 else 0
                    await db.orders.update_one(
                        {"_id": order["_id"]},
                        {"$set": {
                            "status": "REJECTED",
                            "rejectReason": f"Insufficient shares at trigger (need {qty}, own {owned})",
                            "updatedAt": now,
                        }},
                    )
                    logger.warning(f"SELL order {order['_id']} rejected: own {owned}, need {qty}.")
                    continue

                holdings[holding_idx]["quantity"] -= qty
                holdings = [h for h in holdings if h["quantity"] > 0]
                await db.portfolios.update_one(
                    {"userId": uid_oid},
                    {"$set": {"holdings": holdings, "updatedAt": now}},
                )

                credit_usd = max(0.0, round(amount_usd - (charges["total"] if currency == "INR" else 0.0), 2))
                new_bal = round(user.get("virtualBalance", 0.0) + credit_usd, 2)
                await db.users.update_one({"_id": uid_oid}, {"$set": {"virtualBalance": new_bal}})

            # Record transaction
            await db.transactions.insert_one({
                "userId": uid_oid,
                "stockId": ObjectId(stock_id),
                "transactionType": order_type,
                "orderStyle": order_style,
                "currency": currency,
                "quantity": qty,
                "pricePerShare": fill_price,
                "totalAmount": native_amount,
                "chargesUsd": charges["total"],
                "status": "COMPLETED",
                "createdAt": now,
            })

            # Mark order filled
            await db.orders.update_one(
                {"_id": order["_id"]},
                {"$set": {
                    "status": "FILLED",
                    "fillPrice": fill_price,
                    "chargesUsd": charges["total"],
                    "filledAt": now,
                }},
            )

            msg = f"Order Filled! {order_style} {order_type} {qty}x {stock_info['symbol']} at {_fmt_price(fill_price, currency)}"
            await db.notifications.insert_one({
                "userId": user_id,
                "title": f"{order_style} Order Filled",
                "message": msg,
                "category": "ORDER",
                "read": False,
                "createdAt": now,
            })
            await notify_order_filled(user_id, {
                "orderId": str(order["_id"]),
                "symbol": stock_info["symbol"],
                "orderType": order_type,
                "orderStyle": order_style,
                "currency": currency,
                "quantity": qty,
                "fillPrice": fill_price,
                "totalAmount": native_amount,
                "message": msg,
            })
            logger.info(msg)

        except Exception as e:
            logger.error(f"Error executing order {order['_id']}: {e}")

    # 2. Process Price Alerts
    pending_alerts = await db.alerts.find({"triggered": False}).to_list(200)
    for alert in pending_alerts:
        stock_id = str(alert["stockId"])
        if stock_id not in stock_updates:
            continue
        stock_info = stock_updates[stock_id]
        current_price = float(stock_info["currentPrice"])
        currency = alert.get("currency") or stock_info.get("currency") or "USD"
        target_price = float(alert["targetPrice"])
        cond = alert.get("condition", "ABOVE")

        triggered = (cond == "ABOVE" and current_price >= target_price) or (
            cond == "BELOW" and current_price <= target_price
        )
        if triggered:
            now = datetime.now(timezone.utc)
            await db.alerts.update_one(
                {"_id": alert["_id"]},
                {"$set": {"triggered": True, "triggeredAt": now, "triggeredPrice": current_price}},
            )
            msg = f"Price Alert: {stock_info['symbol']} crossed {_fmt_price(target_price, currency)} (Now {_fmt_price(current_price, currency)})!"
            await db.notifications.insert_one({
                "userId": str(alert["userId"]),
                "title": f"Price Alert · {stock_info['symbol']}",
                "message": msg,
                "category": "ALERT",
                "read": False,
                "createdAt": now,
            })
            await notify_price_alert(str(alert["userId"]), {
                "alertId": str(alert["_id"]),
                "symbol": stock_info["symbol"],
                "currency": currency,
                "targetPrice": target_price,
                "currentPrice": current_price,
                "message": msg,
            })
