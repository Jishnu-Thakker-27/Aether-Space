"""
=============================================================================
Aether Space — FastAPI Application & API Endpoints
=============================================================================
This file powers the web API for the Aether Space AI Chatbot:
- High performance, asynchronous capability, automatic OpenAPI docs (/docs).
- AI Chat endpoint with Google Gemini and real-time web search grounding.
- Conversation history endpoints (get, clear, and reset).
- Static frontend asset serving (Vite dist / fallback HTML).
- Smart Port Management: Automatically handles port conflicts on startup.

Designed to be simple, clean, and educational for beginner-to-intermediate learners.
=============================================================================
"""

import os
import sys
import threading
from contextlib import asynccontextmanager
from typing import Optional, List, Dict, Any

from fastapi import FastAPI, HTTPException, status, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

# Local application modules
import database
import ai_service
import port_manager

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DIST_DIR = os.path.join(BASE_DIR, "dist")


# ---------------------------------------------------------------------------
# Section 1: Lifespan & App Setup
# ---------------------------------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Runs startup logic when the server launches, and cleanup when it shuts down.
    Replaces deprecated @app.on_event('startup') handlers in modern FastAPI.
    """
    print("[FastAPI Startup] Initializing database tables...")
    database.init_db()
    yield
    print("[FastAPI Shutdown] Server shutting down cleanly.")


app = FastAPI(
    title="Aether Space API",
    description="High-performance conversational AI backend powered by FastAPI, Vite, Google Gemini, and SQLite.",
    version="2.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# Enable CORS (Cross-Origin Resource Sharing) so frontend dev tools can connect smoothly
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Section 2: Pydantic Request Models
# ---------------------------------------------------------------------------

class ChatRequest(BaseModel):
    """Payload for sending a message to Aether Space AI."""
    message: str = Field(..., min_length=1, description="User's input prompt")
    username: Optional[str] = "User"
    email: Optional[str] = None
    history: Optional[List[Dict[str, Any]]] = None
    web_search: Optional[bool] = Field(False, description="Enable real-time web search grounding")


# ---------------------------------------------------------------------------
# Section 3: Health & Diagnostics
# ---------------------------------------------------------------------------

@app.api_route("/api/health", methods=["GET", "HEAD"])
def api_health():
    """Returns the operational status, framework details, and active database (supports GET & HEAD for UptimeRobot)."""
    return {
        "status": "online",
        "framework": "FastAPI + Vite",
        "message": "Aether Space Chatbot Backend is running smoothly!",
        "database": "SQLite (WAL Mode)",
        "features": {
            "web_search": True,
            "fast_instant_responder": True
        },
        "docs": "/docs"
    }


# ---------------------------------------------------------------------------
# Section 4: AI Chat & Web Search
# ---------------------------------------------------------------------------

@app.post("/api/chat")
def chat_with_ai(req: ChatRequest):
    """
    Processes chat prompts:
    - Automatically executes real-time web search if web_search is enabled or query asks for recent facts.
    - Saves user message and assistant reply asynchronously to SQLite.
    - Returns formatted answer without awkward personalizations.
    """
    message = req.message.strip()
    if not message:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Message cannot be empty.")

    username = (req.username or "User").strip()

    # 1. Asynchronously save user message to chat history
    threading.Thread(
        target=database.save_chat_message,
        args=(None, "user", message),
        daemon=True
    ).start()

    # 2. Extract conversation history turns
    history_dicts = []
    if req.history and isinstance(req.history, list):
        for h in req.history:
            if isinstance(h, dict) and "role" in h and "content" in h:
                history_dicts.append({"role": h["role"], "content": h["content"]})

    # 3. Call AI service with web_search flag
    try:
        reply_text, source = ai_service.get_ai_response(
            message=message,
            display_name=username,
            history=history_dicts,
            web_search=bool(req.web_search)
        )
    except Exception as exc:
        print(f"[Chat Error] Unexpected error generating reply: {exc}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Temporary AI service error. Please try again."
        )

    # 4. Asynchronously save bot reply to chat history
    threading.Thread(
        target=database.save_chat_message,
        args=(None, "assistant", reply_text),
        daemon=True
    ).start()

    return {
        "reply": reply_text,
        "source": source,
        "web_search_used": source == "web_search"
    }


# ---------------------------------------------------------------------------
# Section 5: Conversation History Endpoints
# ---------------------------------------------------------------------------

@app.get("/api/history")
def get_history(limit: int = Query(30, ge=1, le=100)):
    """Retrieves recent conversation messages."""
    rows = database.get_chat_history(limit=limit)
    return {"history": rows}


@app.delete("/api/history")
def clear_history():
    """Clears conversation messages."""
    success = database.clear_chat_history()
    return {"success": success, "message": "Chat history cleared successfully."}


@app.post("/api/admin/reset-data")
def reset_database_data():
    """Utility endpoint to wipe conversation data and start fresh."""
    return database.reset_all_data()


# ---------------------------------------------------------------------------
# Section 6: Frontend Static Asset Serving
# ---------------------------------------------------------------------------

# Mount compiled Vite distribution assets if available
if os.path.isdir(os.path.join(DIST_DIR, "assets")):
    app.mount("/assets", StaticFiles(directory=os.path.join(DIST_DIR, "assets")), name="dist-assets")

@app.get("/")
def serve_index():
    """Serves the primary UI (from Vite dist/ if compiled, else from root index.html)."""
    dist_index = os.path.join(DIST_DIR, "index.html")
    if os.path.isfile(dist_index):
        return FileResponse(dist_index)
    return FileResponse(os.path.join(BASE_DIR, "index.html"))

@app.get("/style.css")
def serve_css():
    """Fallback static CSS serving."""
    return FileResponse(os.path.join(BASE_DIR, "style.css"), media_type="text/css")

@app.get("/app.js")
def serve_js():
    """Fallback static JS serving."""
    return FileResponse(os.path.join(BASE_DIR, "app.js"), media_type="application/javascript")


# ---------------------------------------------------------------------------
# Section 7: Direct Execution Runner
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import uvicorn
    # Support: python main.py [port]
    target_port = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else int(os.getenv("PORT", 8000))
    # Auto-resolve port conflicts
    active_port = port_manager.prepare_port(target_port)
    print(f"\n🚀 Aether Space FastAPI Server running at: http://127.0.0.1:{active_port}")
    print(f"📖 Interactive Swagger Docs:              http://127.0.0.1:{active_port}/docs\n")
    uvicorn.run("main:app", host="0.0.0.0", port=active_port, reload=True)
