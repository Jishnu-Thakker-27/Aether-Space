# 🌟 Aether Space — AI Chatbot Companion
### FastAPI + Vite Architecture

A full-stack, tactile conversational AI companion application designed for mindfulness, study, daily guidance, and real-time knowledge retrieval. Features an authentic claymorphic design system, high-performance FastAPI backend, Google Gemini API integration, and conflict-free port management.

- **Frontend:** Semantic HTML5 + Pure CSS3 (Claymorphic Design System) + Vanilla JavaScript (ES6+) bundled with **Vite**
- **Backend:** **FastAPI** + **Uvicorn** with automatic OpenAPI/Swagger documentation (`/docs`)
- **AI Engine:** Google Gemini API (via `google-genai` SDK with sub-second `gemini-3.1-flash-lite` and instant fast-path responder)
- **Real-Time Web Grounding:** Multi-tier live internet search (DuckDuckGo News/Web + Wikipedia) for post-cutoff events and live news
- **Database:** SQLite with Write-Ahead Logging (WAL mode) for concurrency and zero-configuration local persistence (`chatbot_local.db`)
- **Audio Engine:** Browser Web Audio API (432Hz ambient soundscapes, tactile haptic pops, Tibetan singing bowl completion chimes, and browser TTS)

---

## 📁 Project Structure

```
Aether Space/
├── index.html              # Frontend user interface (Single-screen claymorphic chatbot)
├── style.css               # Complete claymorphic stylesheet (100% pure CSS)
├── app.js                  # Frontend logic, Web Audio engine, IST time, & REST client
├── main.py                 # FastAPI backend application with Uvicorn & OpenAPI docs
├── server.py               # Server runner alias (runs FastAPI / Uvicorn with port conflict auto-fix)
├── port_manager.py         # Smart port manager (auto-frees occupied ports & prevents conflicts)
├── web_search_service.py   # Multi-tier real-time web search grounding service
├── vite.config.js          # Vite build & development server configuration (proxies /api)
├── package.json            # Node/Vite dependency configuration
├── database.py             # SQLite WAL-mode chat history persistence
├── ai_service.py           # Google Gemini AI client with instant fast-path, web grounding & clean formatting
├── setup_database.sql      # Optional MySQL schema creation script
├── requirements.txt        # Python dependencies (fastapi, uvicorn, google-genai, ddgs, etc.)
├── run.bat                 # One-click Windows launch script (clears port 8000, starts server & opens browser)
├── dev.bat                 # Development launch script (runs Vite dev server + FastAPI backend)
├── .env                    # Environment variables (GEMINI_API_KEY)
├── .env.example            # Environment variables template
├── chatbot_local.db        # SQLite database for zero-configuration local development
└── README.md               # Project documentation & setup instructions
```

---

## 🚀 Quick Start Guide

### 1. Prerequisites
- **Python 3.10+** installed
- **Node.js (v18+)** installed

### 2. Configure Environment (`.env`)
Create or edit `.env` in the root directory:

```env
# Google Gemini API Key (Get a free key from https://aistudio.google.com/)
GEMINI_API_KEY=your_actual_gemini_api_key
PORT=8000
```

### 3. Install Dependencies

**Python Dependencies:**
```bash
pip install -r requirements.txt
```

**Frontend Dependencies (Vite):**
```bash
npm install
```

---

### 4. Running the Application

#### Option A: One-Click Launch (Windows)
Double-click `run.bat` or run:
```bash
python server.py
```
* **Frontend UI:** `http://127.0.0.1:8000`
* **Swagger API Documentation:** `http://127.0.0.1:8000/docs`
* **ReDoc Documentation:** `http://127.0.0.1:8000/redoc`

#### Option B: Full-Stack Development Mode (FastAPI + Vite Dev Server)
1. Double-click `dev.bat` or run:
   ```bash
   python server.py 8000
   ```
2. Start Vite Dev Server with HMR:
   ```bash
   npm run dev
   ```
   * Open `http://localhost:5173` (Vite dev server automatically proxies `/api` calls to FastAPI on port 8000).

#### Option C: Production Build
```bash
npm run build
python server.py
```
Vite compiles optimized production assets into `dist/`, which FastAPI automatically serves on port 8000.

---

## 🌟 Key Features

1. **FastAPI High-Performance Backend:**
   - Asynchronous request handling with Uvicorn.
   - Pydantic schema validation for strict type safety.
   - Interactive Swagger UI (`/docs`) and ReDoc (`/redoc`) API explorer.
   - Clean REST API: `/api/health`, `/api/chat`, and `/api/history`.

2. **Vite Modern Frontend Tooling:**
   - Instant cold server start with Hot Module Replacement (HMR).
   - Rollup-optimized production bundling (`npm run build`) in `dist/`.
   - Built-in proxy configuration to backend API.

3. **Claymorphic UI Aesthetic:**
   - 3D tactile clay buttons, recessed inset input fields, and smooth debossed text shadows.
   - Custom animated 3D clay avatar with headphones and online status pip.
   - Centered time-detected greetings (*"Good evening!!!"*, *"Good morning!!!"*, *"Good afternoon!!!"*).
   - Responsive card container that scales effortlessly between desktop laptops and mobile viewports.

4. **Real-Time Web Search Grounding:**
   - Multi-tier live internet retrieval (DuckDuckGo News/Web + Wikipedia API) for questions beyond training cutoff date.
   - Intelligent context isolation: standalone queries are queried directly without keyword leakage from prior conversation turns.
   - Direct, authoritative responses with zero robotic deflection phrases and zero bracketed citation markers.
   - Quick settings toggle in the Settings modal (`⚙️`).

5. **Sub-Second AI Inference & IST Sync:**
   - Prioritized `gemini-3.1-flash-lite` responding in ~0.7s - 1.0s.
   - Sub-30ms instant fast-path for conversational greetings (*"hi"*, *"how are you"*, *"what can you do"*).
   - Strict Indian Standard Time (IST, UTC+5:30) calculations for daily greetings.
   - Clean markdown formatting without artificial meta-labels or raw hash symbols.

6. **Integrated Web Audio Engine:**
   - **Haptic Clicks:** Client-side oscillator clicks synthesized on keypresses and button taps.
   - **Meditation Chime:** 528Hz Solfeggio tone with harmonic 5th overtone and bandpass filter on response arrival.
   - **Text-to-Speech (TTS):** Browser SpeechSynthesis utterance integration on every assistant message.

7. **Conflict-Free Smart Port Management:**
   - **Zero "Port Already in Use" Errors:** Automatically detects whether port 8000 is occupied by a stale process and frees it cleanly on startup.
   - **Seamless Windows Launch:** `run.bat` and `dev.bat` automatically resolve socket conflicts and launch the server cleanly.

8. **Top-Of-Reply Auto-Scroll:**
   - On receiving long AI responses, the viewport automatically positions the user at the top of the incoming reply so reading begins immediately without manual scrolling.
