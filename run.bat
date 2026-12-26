@echo off
echo ========================================================
echo  Starting StockSim - Python FastAPI + React Trading Sim
echo ========================================================
echo.
echo Launching Python Backend on http://localhost:5000 ...
start "StockSim Python API" cmd /k "python server_py/run.py"

echo Launching React Client on http://localhost:5173 ...
cd client
npm run dev
