<<<<<<< HEAD
# 📈 StockSim — Python FastAPI & React Virtual Trading Platform

A modern virtual stock trading and financial market simulation platform powered by **Python FastAPI** and **React 18 + Vite**, enabling users to practice realistic Wall-Street-grade trading with $100,000 in virtual cash.

---

## 🛠 Tech Stack

| Layer | Technology |
| --- | --- |
| **Backend** | **Python 3.13**, **FastAPI**, **Uvicorn**, **Socket.IO** (ASGI) |
| **Database** | **MongoDB** (Async `motor` & `pymongo`) |
| **Quantitative & Analytics** | **NumPy**, **Pandas** (RSI, SMA 20/50, Bollinger Bands, Sharpe Ratio) |
| **Frontend** | **React 18**, **Vite**, **Chart.js**, **React Router v6**, **Axios** |
| **Authentication** | JWT (PyJWT), Bcrypt password hashing |
| **Real-time Engine** | Socket.IO WebSockets (GBM Micro-ticks every 6s, News Shocks, Order Fills) |

---

## 🚀 New Realistic Trading Features

1. **⚡ Advanced Order Types**:
   - **Market Order**: Instant execution at best available price.
   - **Limit Order**: Set target price; background order engine in Python automatically executes when the market price hits your target.
   - **Stop-Loss Order**: Automate capital protection if the stock drops below a specified safety stop.
   - **Active Orders Desk**: Track, view status (`PENDING`, `FILLED`, `CANCELLED`), and cancel open orders in real-time.

2. **🕯️ Interactive Candlestick (OHLCV) & Technical Indicator Charts**:
   - Seamlessly toggle between **Line Chart** and **Candlestick Chart** with volume and wicks.
   - Toggle **SMA 20**, **SMA 50**, **Bollinger Bands**, and **RSI (14)** sub-panel with overbought (>70) and oversold (<30) thresholds.

3. **📊 Level 2 Market Depth & Order Book**:
   - Real-time Bid & Ask queue with live price levels, order sizes, cumulative volumes, spread calculations, and depth bars.

4. **🎯 Wall Street Analyst Forecast & AI Sentiment**:
   - Consensus rating (**Strong Buy**, **Moderate Buy**, **Hold**).
   - Buy / Hold / Sell distribution bar.
   - 12-Month Price Target Ladder: Bearish Low, Median Consensus, Bullish High.

5. **💼 Comprehensive Portfolio Risk Analytics**:
   - **Sharpe Ratio** (Risk-Adjusted Return metric).
   - **Winning Trades Rate %**.
   - **Estimated Max Drawdown %**.
   - **Sector Allocation Doughnut Chart**.
   - **Account Reset Button**: Reset virtual cash back to $100,000 to practice new strategies.

6. **🔔 Custom Price Alerts**:
   - Set in-app alerts when an asset crosses above or below a chosen price target.

7. **🗺️ Sector Performance Heatmap**:
   - Visual market sector breakdown (Technology, Automotive, Financial, Entertainment, Consumer) with average % performance.

---

## 📁 Project Structure

```
stocksim/
├── client/                     # React 18 + Vite frontend
│   └── src/
│       ├── api/                # Axios client with JWT interceptor
│       ├── components/         # StockChart, OrderBook, AnalystRatings, TradeModal, ActiveOrders...
│       ├── context/            # AuthContext (JWT session)
│       ├── hooks/              # useLivePrices (Socket.IO price & notification hook)
│       └── pages/              # Market, StockDetails, Portfolio, Dashboard, Leaderboard...
├── server_py/                  # High-Performance Python Backend
│   ├── app/
│   │   ├── core/               # Database connection (Motor), config, JWT & Bcrypt security
│   │   ├── models/             # Pydantic schemas
│   │   ├── routers/            # auth, stocks, trade, market, alerts, admin
│   │   ├── services/           # Simulator (GBM), Order Engine (Limit/Stop), Indicators (NumPy), Seeder
│   │   ├── sockets.py          # Socket.IO ASGI server & emitters
│   │   └── main.py             # FastAPI app entrypoint
│   ├── requirements.txt        # Python dependencies
│   └── run.py                  # Uvicorn launcher
├── run.bat                     # Windows one-click launcher
└── package.json                # Root scripts to run both servers
```

---

## ⚡ How to Run

### 1. Prerequisites
- **Python 3.10+** (Python 3.13 tested)
- **Node.js 18+**
- **MongoDB** running locally on default port `27017`

### 2. Quick Start (Single Command)

On Windows, simply double-click `run.bat` or run:

```bash
# In project root:
npm run dev
```

This concurrently starts:
- **Python FastAPI Backend**: `http://localhost:5000` (API Docs at `/docs`)
- **React Vite Frontend**: `http://localhost:5173`

Or start them individually:

```bash
# Start Python Backend
python server_py/run.py

# Start React Frontend
cd client
npm run dev
```

---

## 🌐 API Documentation

Interactive Swagger / OpenAPI docs are available at **http://localhost:5000/docs** when the server is running.
=======
# Stocksim
StockSim is a MERN Stack-based Stock Market Simulator that allows users to explore stock prices, track real-time market movements, view historical price trends, and practice stock trading in a simulated environment without risking real money.
>>>>>>> 540f6bcb8cfd68d7903ba93210cbd84ce71c32b4
