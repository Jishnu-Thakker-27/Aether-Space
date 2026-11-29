"""
=============================================================================
Aether Space — Server Entry Point (server.py)
=============================================================================
Runs the high-performance FastAPI application using Uvicorn.
Supports:
    python server.py [port]
    python main.py [port]
    uvicorn main:app --reload --port 8000
=============================================================================
"""

import os
import sys
import uvicorn
from main import app
from port_manager import prepare_port

if __name__ == "__main__":
    desired_port = (
        int(sys.argv[1])
        if len(sys.argv) > 1 and sys.argv[1].isdigit()
        else int(os.getenv("PORT", 8000))
    )

    actual_port = prepare_port(desired_port)

    print("\n" + "=" * 65)
    print("🚀 Aether Space — FastAPI Server Launcher")
    print(f"👉 Local Access URL: http://127.0.0.1:{actual_port}")
    print(f"📖 Swagger API Docs:  http://127.0.0.1:{actual_port}/docs")
    print(f"⚡ Vite Dev URL:      http://localhost:5173")
    print("=" * 65 + "\n")

    uvicorn.run("main:app", host="0.0.0.0", port=actual_port, reload=True)
