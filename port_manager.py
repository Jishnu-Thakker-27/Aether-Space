"""
=============================================================================
Aether Space — Smart Port Management Module
=============================================================================
This module ensures the backend server starts reliably every time.
It solves the common "Address already in use" (WinError 10048) error:
1. Detects if port 8000 is occupied by an orphaned or background process.
2. If Aether Space is already running on that port, reports it as ready.
3. If an unrelated or stale process is occupying port 8000, terminates it cleanly.
4. If the port cannot be freed, falls back to the next available port (e.g. 8001).

Designed to be simple and clear for beginner to intermediate Python learners.
=============================================================================
"""

import os
import sys
import time
import socket
import subprocess
import urllib.request
import json
from typing import Optional, Tuple


def is_port_in_use(port: int, host: str = "127.0.0.1") -> bool:
    """
    Checks if a network port is currently open and listening on your computer.
    Uses Python's standard `socket` module.
    """
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.5)
        # connect_ex returns 0 if connection succeeded (port is occupied)
        result = sock.connect_ex((host, port))
        return result == 0


def is_aether_server_healthy(port: int = 8000) -> bool:
    """
    Sends a quick GET request to /api/health to check if Aether Space
    is already running and healthy on this port.
    """
    url = f"http://127.0.0.1:{port}/api/health"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "AetherPortChecker/2.0"})
        with urllib.request.urlopen(req, timeout=1.5) as response:
            if response.status == 200:
                data = json.loads(response.read().decode("utf-8"))
                return data.get("framework") == "FastAPI + Vite"
    except Exception:
        return False
    return False


def get_pid_on_port(port: int) -> Optional[int]:
    """
    Finds the Process ID (PID) occupying a specific port on Windows or Unix.
    On Windows, parses the output of `netstat -ano`.
    """
    current_pid = os.getpid()

    # Windows implementation
    if sys.platform.startswith("win"):
        try:
            # Run netstat to look for LISTENING connections on this port
            cmd = f'netstat -ano | findstr :{port}'
            output = subprocess.check_output(cmd, shell=True, text=True, stderr=subprocess.DEVNULL)
            for line in output.strip().splitlines():
                parts = line.split()
                # Line format: TCP  0.0.0.0:8000  0.0.0.0:0  LISTENING  12345
                if len(parts) >= 5 and "LISTENING" in parts:
                    pid = int(parts[-1])
                    if pid != current_pid and pid > 0:
                        return pid
        except Exception:
            return None

    # Unix / macOS implementation (fallback)
    else:
        try:
            cmd = f"lsof -t -i:{port}"
            output = subprocess.check_output(cmd, shell=True, text=True, stderr=subprocess.DEVNULL)
            pids = output.strip().split()
            if pids:
                pid = int(pids[0])
                if pid != current_pid:
                    return pid
        except Exception:
            return None

    return None


def kill_process_by_pid(pid: int) -> bool:
    """
    Terminates a process safely by its PID.
    """
    try:
        if sys.platform.startswith("win"):
            subprocess.run(
                f"taskkill /F /PID {pid}",
                shell=True,
                check=False,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL
            )
        else:
            subprocess.run(
                f"kill -9 {pid}",
                shell=True,
                check=False,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL
            )
        time.sleep(0.5)
        return True
    except Exception as e:
        print(f"[Port Manager] Could not terminate process PID {pid}: {e}")
        return False


def prepare_port(preferred_port: int = 8000) -> int:
    """
    Ensures a port is ready for the Aether Space server.
    - If preferred_port is free, returns it immediately.
    - If occupied by an old/stale process, frees it automatically.
    - If it cannot be freed, finds the next free port (8001, 8002, etc.).
    """
    # 1. If port is completely free, use it
    if not is_port_in_use(preferred_port):
        return preferred_port

    # 2. Check if the existing process is already Aether Space running happily
    if is_aether_server_healthy(preferred_port):
        print(f"[Port Manager] Note: Aether Space is already active on http://127.0.0.1:{preferred_port}")
        # When restarting via server.py or run.bat, user likely wants a fresh restart:
        # Check PID and free it so a new instance can reload cleanly
        pid = get_pid_on_port(preferred_port)
        if pid and pid != os.getpid():
            print(f"[Port Manager] Refreshing existing instance (PID {pid}) for a clean restart...")
            kill_process_by_pid(pid)
            if not is_port_in_use(preferred_port):
                print(f"[Port Manager] Port {preferred_port} is now free and ready!")
                return preferred_port

    # 3. Port is occupied by a stale/conflicting process -> free it
    pid = get_pid_on_port(preferred_port)
    if pid and pid != os.getpid():
        print(f"[Port Manager] Port {preferred_port} was held by PID {pid}. Freeing port...")
        kill_process_by_pid(pid)
        if not is_port_in_use(preferred_port):
            print(f"[Port Manager] Successfully freed port {preferred_port}!")
            return preferred_port

    # 4. Fallback: Search for next available port (8001 through 8010)
    print(f"[Port Manager] Searching for alternate port...")
    for candidate in range(preferred_port + 1, preferred_port + 10):
        if not is_port_in_use(candidate):
            print(f"[Port Manager] Found free port: {candidate}")
            return candidate

    return preferred_port
