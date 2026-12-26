import uvicorn
import os
import sys

# Ensure current directory is in sys.path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.core.config import settings

if __name__ == "__main__":
    print(f"🚀 Starting StockSim Python Backend v3.0 on http://{settings.HOST}:{settings.PORT}")
    print(f"⚡ Socket.IO available at ws://{settings.HOST}:{settings.PORT}/socket.io/")
    print(f"📚 OpenAPI interactive docs at http://localhost:{settings.PORT}/docs")
    uvicorn.run("app.main:asgi_app", host=settings.HOST, port=settings.PORT, reload=True, reload_dirs=[os.path.join(os.path.dirname(os.path.abspath(__file__)), "app")])
