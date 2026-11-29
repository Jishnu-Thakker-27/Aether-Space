"""
=============================================================================
Aether Space — Database & Chat History Storage Module
=============================================================================
This module manages conversation storage for the Aether Space AI Chatbot:
1. High-Performance SQLite: Configured with Write-Ahead Logging (WAL mode)
   for concurrent read/write operations with zero locking conflicts.
2. Chat History Logging: Asynchronously stores user messages and AI replies.
3. Clean & Simple: Lightweight, educational, and focused purely on chatbot
   operations without legacy authentication or login complexity.
=============================================================================
"""

import os
import sqlite3
from datetime import datetime, timezone, timedelta
from typing import Optional, Dict, Any, List

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SQLITE_DB_PATH = os.path.join(BASE_DIR, "chatbot_local.db")

# Indian Standard Time (IST, UTC+5:30)
IST = timezone(timedelta(hours=5, minutes=30))


def get_current_ist_str() -> str:
    """Returns the current IST date and time as YYYY-MM-DD HH:MM:SS."""
    return datetime.now(IST).strftime("%Y-%m-%d %H:%M:%S")


def get_current_ist_display() -> str:
    """Returns a user-friendly IST time string (e.g., '10:30 PM')."""
    return datetime.now(IST).strftime("%I:%M %p")


def get_sqlite_connection() -> sqlite3.Connection:
    """
    Creates a fast SQLite connection configured for concurrency:
    - WAL Mode: Write-Ahead Logging allows simultaneous reads and writes.
    - Busy Timeout: Waits up to 5 seconds if another thread is writing.
    - Row Factory: Returns query results as dictionary-accessible rows.
    """
    conn = sqlite3.connect(SQLITE_DB_PATH, timeout=15.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    conn.execute("PRAGMA busy_timeout=5000;")
    return conn


def init_db():
    """Initializes the database and ensures chat_history table and index exist."""
    conn = get_sqlite_connection()
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS chat_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NULL,
            role TEXT NOT NULL,
            message TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    """)
    cur.execute("CREATE INDEX IF NOT EXISTS idx_chat_created ON chat_history(created_at);")
    conn.commit()
    conn.close()
    print(f"[Database] SQLite initialized at: {SQLITE_DB_PATH} (WAL mode active)")


# ---------------------------------------------------------------------------
# Chat History Storage & Retrieval
# ---------------------------------------------------------------------------

def save_chat_message(user_id: Optional[int], role: str, message: str):
    """Saves a conversation message (user or assistant) to the database."""
    conn = get_sqlite_connection()
    try:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO chat_history (user_id, role, message, created_at) VALUES (?, ?, ?, ?);",
            (user_id, role, message, get_current_ist_str())
        )
        conn.commit()
    except Exception as e:
        print(f"[Database Error] Could not save chat message: {e}")
    finally:
        conn.close()


def get_chat_history(user_id: Optional[int] = None, limit: int = 30) -> List[Dict[str, Any]]:
    """Fetches recent conversation messages in chronological order."""
    conn = get_sqlite_connection()
    try:
        cur = conn.cursor()
        if user_id:
            cur.execute(
                "SELECT id, role, message, created_at FROM chat_history WHERE user_id = ? ORDER BY id DESC LIMIT ?;",
                (user_id, limit)
            )
        else:
            cur.execute(
                "SELECT id, role, message, created_at FROM chat_history ORDER BY id DESC LIMIT ?;",
                (limit,)
            )
        rows = cur.fetchall()
        return [
            {
                "id": r["id"],
                "role": r["role"],
                "message": r["message"],
                "created_at": r["created_at"]
            }
            for r in reversed(rows)
        ]
    finally:
        conn.close()


def clear_chat_history(user_id: Optional[int] = None) -> bool:
    """Deletes conversation history."""
    conn = get_sqlite_connection()
    try:
        cur = conn.cursor()
        if user_id:
            cur.execute("DELETE FROM chat_history WHERE user_id = ?;", (user_id,))
        else:
            cur.execute("DELETE FROM chat_history;")
        conn.commit()
        return True
    except Exception:
        return False
    finally:
        conn.close()


def clear_all_registration_data() -> dict:
    """
    Clears all stored conversation messages and vacuums the database.
    Resets autoincrement sequence for a 100% clean start.
    """
    conn = get_sqlite_connection()
    try:
        cur = conn.cursor()
        cur.execute("DELETE FROM chat_history;")
        try:
            cur.execute("DELETE FROM sqlite_sequence WHERE name = 'chat_history';")
        except Exception:
            pass
        conn.commit()
        cur.execute("VACUUM;")
        print("[Database Maintenance] Conversation history cleared successfully.")
        return {"success": True, "message": "Chat history wiped for a clean start."}
    finally:
        conn.close()


def reset_all_data() -> dict:
    """Alias for clear_all_registration_data."""
    return clear_all_registration_data()
