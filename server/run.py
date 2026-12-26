import uvicorn
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config.config import settings

if __name__ == "__main__":
    print("========================================================")
    print(" 🚀 StockSim Python Backend Starting...")
    print(f" 🌐 API Server: http://localhost:{settings.PORT}")
    print(f" ⚡ WebSocket:  ws://localhost:{settings.PORT}/socket.io/")
    print(f" 📚 Docs (Swagger): http://localhost:{settings.PORT}/docs")
    print("========================================================")
    uvicorn.run("main:asgi_app", host=settings.HOST, port=settings.PORT, reload=False)
