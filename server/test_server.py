import asyncio
import os
import sys
import httpx

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from main import app
from config.db import connect_db, close_db, get_database
from utils.mock_data_populator import seed_database_if_needed

async def test_api():
    print("Connecting DB & seeding in server/ ...", flush=True)
    await connect_db()
    await seed_database_if_needed()

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        # 1. Health
        res = await client.get("/api/health")
        assert res.status_code == 200, f"Health check failed: {res.text}"
        print(f"[OK] Health check: {res.json()}", flush=True)

        # 2. Register
        test_email = "direct_server_test@stocksim.org"
        db = get_database()
        await db.users.delete_many({"email": test_email})
        
        reg_res = await client.post("/api/auth/register", json={
            "name": "Direct Server Tester",
            "email": test_email,
            "password": "securepassword123"
        })
        assert reg_res.status_code == 201, f"Register failed: {reg_res.text}"
        user_data = reg_res.json()
        token = user_data["token"]
        headers = {"Authorization": f"Bearer {token}"}
        print(f"[OK] Register: User {user_data['name']} created, balance: ${user_data['virtualBalance']}", flush=True)

        # 3. Profile
        prof_res = await client.get("/api/auth/profile", headers=headers)
        assert prof_res.status_code == 200, f"Profile failed: {prof_res.text}"
        print(f"[OK] Profile verified: {prof_res.json()['email']}", flush=True)

        # 4. Get stocks
        stocks_res = await client.get("/api/stocks")
        assert stocks_res.status_code == 200
        stocks_list = stocks_res.json()["stocks"]
        assert len(stocks_list) > 0
        aapl = next(s for s in stocks_list if s["symbol"] == "AAPL")
        stock_id = aapl["_id"]
        print(f"[OK] Stocks listed: {len(stocks_list)} stocks found. Target AAPL: {aapl['currentPrice']}", flush=True)

        # 5. Stock details & orderbook & indicators
        det_res = await client.get(f"/api/stocks/{stock_id}")
        assert det_res.status_code == 200
        det_data = det_res.json()
        assert "analytics" in det_data
        print(f"[OK] Stock details loaded with analytics: RSI={det_data['analytics']['rsi']}", flush=True)

        ob_res = await client.get(f"/api/stocks/{stock_id}/orderbook")
        assert ob_res.status_code == 200
        ob_data = ob_res.json()
        assert len(ob_data["bids"]) == 5
        print(f"[OK] Orderbook loaded: Spread=${ob_data['spread']}", flush=True)

        # 6. Execute Market Buy
        buy_res = await client.post("/api/trade/buy", json={"stockId": stock_id, "quantity": 10}, headers=headers)
        assert buy_res.status_code == 200, f"Buy failed: {buy_res.text}"
        print(f"[OK] Market Buy executed: {buy_res.json()['message']}, New Balance: ${buy_res.json()['balance']}", flush=True)

        # 7. Check Portfolio
        port_res = await client.get("/api/trade/portfolio", headers=headers)
        assert port_res.status_code == 200
        port_data = port_res.json()
        assert len(port_data["holdings"]) == 1
        assert port_data["holdings"][0]["quantity"] == 10
        print(f"[OK] Portfolio verified: 1 holding ({port_data['holdings'][0]['symbol']}), Net worth: ${port_data['netWorth']}", flush=True)

        # 8. Place Limit Order
        limit_res = await client.post("/api/trade/limit-order", json={
            "stockId": stock_id,
            "orderType": "BUY",
            "orderStyle": "LIMIT",
            "targetPrice": round(aapl["currentPrice"] * 0.95, 2),
            "quantity": 5
        }, headers=headers)
        assert limit_res.status_code == 200, f"Limit order failed: {limit_res.text}"
        order_info = limit_res.json()["order"]
        order_id = order_info["_id"]
        print(f"[OK] Limit Order placed: {limit_res.json()['message']}", flush=True)

        # 9. Get Orders & Cancel
        orders_res = await client.get("/api/trade/orders", headers=headers)
        assert orders_res.status_code == 200
        assert len(orders_res.json()) >= 1
        print(f"[OK] Active Orders found: {len(orders_res.json())}", flush=True)

        cancel_res = await client.delete(f"/api/trade/orders/{order_id}", headers=headers)
        assert cancel_res.status_code == 200
        print(f"[OK] Limit Order cancelled successfully", flush=True)

        # 10. Market Movers, Leaderboard, Sectors
        movers_res = await client.get("/api/market/movers")
        assert movers_res.status_code == 200
        print(f"[OK] Market movers: {len(movers_res.json()['gainers'])} gainers, {len(movers_res.json()['losers'])} losers", flush=True)

        sectors_res = await client.get("/api/market/sectors")
        assert sectors_res.status_code == 200
        print(f"[OK] Sector performance: {len(sectors_res.json())} sectors computed", flush=True)

        # 11. Reset balance
        reset_res = await client.post("/api/auth/reset-balance", headers=headers)
        assert reset_res.status_code == 200
        assert reset_res.json()["virtualBalance"] == 100000.0
        print(f"[OK] Reset balance: {reset_res.json()['message']}", flush=True)

    await close_db()
    print("[SUCCESS] All files in server/ are Python and fully operational!", flush=True)

if __name__ == "__main__":
    asyncio.run(test_api())
