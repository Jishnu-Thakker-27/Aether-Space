"""
=============================================================================
Aether Space — AI Service Module (Google Gemini + Real-Time Web Search)
=============================================================================
This module handles all AI generation logic:
1. Fast-Path Responder: Instantly answers simple greetings & capability queries
   with zero network latency and zero API calls.
2. Web Search Grounding: Gathers real-time search context (from Wikipedia & DuckDuckGo)
   when the user enables Web Search or asks about current events beyond cutoff.
3. Multi-Turn Context: Builds clean conversational history for Google Gemini.
4. Model Resilience: Tries ultra-fast flash-lite models first, with automatic
   fallback to candidate models if any experience temporary spikes.
5. Clean Markdown Output: Removes awkward personalizations (e.g. "Key Context for Name:")
   and raw markdown hash signs (#) to ensure professional formatting.

Designed to be simple and clear for beginner to intermediate Python learners.
=============================================================================
"""

import os
import re
import time
from datetime import datetime, timezone, timedelta
from typing import Optional, List, Dict, Any, Tuple
from dotenv import load_dotenv
from google import genai
from google.genai import types

# Local helper for real-time web search
import web_search_service

IST = timezone(timedelta(hours=5, minutes=30))
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# ---------------------------------------------------------------------------
# Section 1: Client & Model Configuration
# ---------------------------------------------------------------------------

# Global cache so we don't recreate the client on every chat message
_CLIENT_CACHE: Optional[genai.Client] = None
_CACHED_API_KEY: Optional[str] = None

# List of candidate models prioritized by speed and reliability
ALL_CANDIDATE_MODELS = [
    "gemini-flash-lite-latest",
    "gemini-3.1-flash-lite",
    "gemini-flash-latest",
    "gemini-pro-latest"
]

# Remembers the most recently successful model for minimum latency
_LAST_WORKING_MODEL = "gemini-flash-lite-latest"


def _get_api_key() -> Optional[str]:
    """Reads and sanitizes the GEMINI_API_KEY from environment or .env file."""
    env_file = os.path.join(BASE_DIR, ".env")
    if os.path.exists(env_file):
        load_dotenv(dotenv_path=env_file, override=True)
    else:
        load_dotenv(override=True)

    key = os.getenv("GEMINI_API_KEY")
    if not key or key == "your_gemini_api_key_here":
        return None

    # Remove possible BOM characters, quotes, or accidental whitespace
    clean_key = key.replace("\ufeff", "").strip().strip("'\"")
    return clean_key if clean_key else None


def _get_client(force_refresh: bool = False) -> Tuple[Optional[genai.Client], Optional[str]]:
    """Returns a reusable GenAI client instance."""
    global _CLIENT_CACHE, _CACHED_API_KEY
    api_key = _get_api_key()
    if not api_key:
        return None, None

    if force_refresh or _CLIENT_CACHE is None or _CACHED_API_KEY != api_key:
        _CLIENT_CACHE = genai.Client(api_key=api_key)
        _CACHED_API_KEY = api_key

    return _CLIENT_CACHE, api_key


# ---------------------------------------------------------------------------
# Section 2: Fast Instant Responder (Zero Latency)
# ---------------------------------------------------------------------------

def try_fast_instant_reply(message: str, display_name: str) -> Optional[str]:
    """
    Instantly returns replies for basic greetings and capability questions.
    This provides sub-millisecond responses without using API quota.
    """
    raw = message.strip()
    clean = raw.lower().rstrip("!?. ,")
    if not clean:
        return "Hello! How can I help you today?"

    first_name = (
        display_name.strip().split()[0]
        if display_name and display_name.strip().lower() not in ["friend", "user", "guest"]
        else ""
    )
    name_greet = f", {first_name}" if first_name else ""

    # Common greeting phrases
    if clean in ["hi", "hello", "hey", "hiya", "howdy", "heya", "greetings"]:
        return (
            f"Hello{name_greet}! 🌅 How can I help you today?\n\n"
            f"Feel free to ask questions, work on code, solve problems, or explore mindful focus routines."
        )

    if clean in ["good morning", "morning"]:
        return f"Good morning{name_greet}! ☀️ Wishing you a productive day. What are we diving into first?"
    if clean in ["good afternoon", "afternoon"]:
        return f"Good afternoon{name_greet}! 🌤️ Hope your day is going well. How can I help you right now?"
    if clean in ["good evening", "evening"]:
        return f"Good evening{name_greet}! 🌇 As the day winds down, how can I assist you?"
    if clean in ["good night", "night"]:
        return f"Good night{name_greet}! 🌙 Rest well. I'll be here whenever you're ready to pick back up."

    if clean in ["how are you", "how are you doing", "how are things", "what's up", "whats up", "how's it going"]:
        return (
            f"I'm feeling focused and ready to assist{name_greet}! 😊\n\n"
            f"How is your day going? What would you like to work on or explore?"
        )

    if clean in ["who are you", "what is your name", "whats your name", "who made you", "what are you"]:
        return (
            "I am **Aether**, an advanced AI companion in Aether Space.\n\n"
            "I can assist you with answering questions, writing and debugging code, solving math problems, "
            "summarizing topics, researching current information with real-time web search, and ambient soundscapes. "
            "What would you like to explore today?"
        )

    if clean in ["what can you do", "help", "what do you do", "commands", "menu"]:
        return (
            "Here is what I can help you with:\n\n"
            "* 💡 **Direct Questions & Explanations**: Science, history, philosophy, culture, and general knowledge\n"
            "* 🌐 **Real-Time Web Search**: Toggle Web Search in Settings for up-to-date news and facts\n"
            "* 💻 **Coding & Debugging**: Python, JavaScript, HTML/CSS, SQL, algorithms, and web tools\n"
            "* 📐 **Math & Problem Solving**: Step-by-step arithmetic, algebra, calculus, and logic\n"
            "* 🎧 **Sound & Focus**: Built-in 432Hz ambient soundscape synthesis for deep work\n"
            "* 📝 **Writing & Summarizing**: Outlines, drafts, essays, and notes\n\n"
            "Just ask whatever is on your mind!"
        )

    if clean in ["thank you", "thanks", "thanks a lot", "thank you so much", "thx", "ty"]:
        return f"You're very welcome{name_greet}! Let me know if you need anything else. ✨"

    if clean in ["bye", "goodbye", "cya", "see you", "see ya"]:
        return f"Goodbye for now{name_greet}! Have a great rest of your day! 🚀"

    return None


# ---------------------------------------------------------------------------
# Section 3: Output Formatting & Sanitization
# ---------------------------------------------------------------------------

def clean_ai_reply(text: str, user_message: str, display_name: str = "") -> str:
    """
    Cleans up the AI response for maximum professionalism:
    1. Removes awkward personalizations (e.g. '**Key Context for John Doe:**' -> '**Key Context:**').
    2. Strips raw markdown hashes (###) so sections look clean and modern.
    3. Removes redundant greetings on factual questions ('Hello User!').
    """
    if not text:
        return text

    # Step 1: Normalize headings like "**Key Context for User:**" -> "**Key Context:**"
    text = re.sub(
        r'\*\*([A-Za-z0-9\s]+?)\s+for\s+[A-Za-z0-9\s._-]+:\*\*',
        r'**\1:**',
        text,
        flags=re.IGNORECASE
    )

    # Step 2: Strip any trailing "for <Name>" in section titles
    if display_name and display_name.lower() not in ["friend", "user", "guest"]:
        text = re.sub(
            rf'\s+for\s+{re.escape(display_name)}',
            '',
            text,
            flags=re.IGNORECASE
        )

    # Step 3: Remove raw leading hashes (e.g., '### 1. Title' -> '1. Title')
    text = re.sub(r'(?m)^#{1,6}\s*', '', text)

    # Step 4: If the question was factual (not a greeting), remove opening bot greeting preamble
    msg_clean = user_message.strip().lower()
    is_user_greeting = any(
        msg_clean.startswith(g)
        for g in ["hi", "hello", "hey", "good morning", "good evening", "good afternoon"]
    )
    if not is_user_greeting:
        text = re.sub(
            r'^(?:Hello|Hi|Hey)(?:\s+[A-Za-z0-9_]+(?:\s+[A-Za-z0-9_]+)?)?[!,.]\s*(?:I am Aether[!,.]\s*)?',
            '',
            text,
            flags=re.IGNORECASE
        ).strip()

    # Step 5: Strip all bracketed citation numbers (e.g. [1], [2], [4], [2, 4, 5])
    text = re.sub(r'\[\s*\d+(?:\s*,\s*\d+)*\s*\]', '', text)
    # Clean up double spaces or spaces before punctuation caused by removed citations
    text = re.sub(r'\s+([.,;:!?])', r'\1', text)

    # Step 6: Strip artificial meta-headers like "Key Context:", "**Key Context:**", "Key Context"
    text = re.sub(r'(?i)\*{0,2}key\s+context\*{0,2}:?\s*', '', text)
    text = re.sub(r'[ \t]{2,}', ' ', text)

    return text.strip()


def generate_fallback_reply(message: str, display_name: str) -> str:
    """Provides a helpful offline message if the external API is unreachable."""
    lower_msg = message.lower().strip()
    if any(g in lower_msg for g in ["hello", "hi", "hey", "morning", "evening", "afternoon"]):
        return "Hello! How can I support your thoughts, day planning, or studies today?"

    return (
        f"I received your question: \"{message}\".\n\n"
        f"The cloud connection to the Gemini API is momentarily offline or experiencing high demand. "
        f"Please verify your internet connection or check `GEMINI_API_KEY` in your `.env` file, and try again!"
    )


# ---------------------------------------------------------------------------
# Section 4: Multi-Turn History Builder
# ---------------------------------------------------------------------------

def build_chat_contents(message: str, history: Optional[List[Dict[str, Any]]] = None) -> List[types.Content]:
    """
    Constructs alternating multi-turn `types.Content` turns for the Gemini model.
    Limits history to the most recent 6 messages to keep latency low.
    """
    contents: List[types.Content] = []

    if history and isinstance(history, list):
        cleaned_history = []
        for item in history:
            if not isinstance(item, dict):
                continue
            role = "user" if item.get("role") == "user" else "model"
            text = (item.get("content") or "").strip()
            if not text:
                continue

            # Merge adjacent messages with identical roles
            if cleaned_history and cleaned_history[-1]["role"] == role:
                cleaned_history[-1]["text"] += f"\n{text}"
            else:
                cleaned_history.append({"role": role, "text": text})

        # Avoid duplicating current message if already at the end of history
        if cleaned_history and cleaned_history[-1]["role"] == "user" and cleaned_history[-1]["text"] == message.strip():
            cleaned_history.pop()

        # Keep last 6 items (3 user + 3 assistant pairs)
        for item in cleaned_history[-6:]:
            contents.append(
                types.Content(
                    role=item["role"],
                    parts=[types.Part.from_text(text=item["text"])]
                )
            )

    # Append current user prompt
    contents.append(
        types.Content(
            role="user",
            parts=[types.Part.from_text(text=message.strip())]
        )
    )
    return contents


# ---------------------------------------------------------------------------
# Section 5: Main Response Generator
# ---------------------------------------------------------------------------

def get_ai_response(
    message: str,
    display_name: str = "Friend",
    history: Optional[List[Dict[str, Any]]] = None,
    web_search: bool = False
) -> Tuple[str, str]:
    """
    Processes a chat query and returns: (response_text, source).
    - Source can be: 'instant', 'web_search', 'gemini', or 'fallback'.
    """
    global _LAST_WORKING_MODEL

    # Step 1: Fast-path for simple greetings
    fast_reply = try_fast_instant_reply(message, display_name)
    if fast_reply is not None:
        return fast_reply, "instant"

    # Step 2: Temporal Grounding & Real-Time Web Search
    now_ist = datetime.now(IST)
    current_date_str = now_ist.strftime("%A, %B %d, %Y")
    current_year_str = str(now_ist.year)

    # Check if Web Search should be executed (user enabled or query asks for live facts/follow-ups)
    use_web_search = web_search_service.should_trigger_web_search(
        message=message,
        force_enabled=web_search,
        history=history
    )
    search_context_str = ""
    if use_web_search:
        print(f"[Web Search] Fetching real-time web context for: '{message[:50]}'...")
        search_results = web_search_service.search_web_for_context(message=message, history=history)
        if search_results:
            search_context_str = web_search_service.format_search_context(search_results, current_date_str=current_date_str)
            print(f"[Web Search] Found {len(search_results)} relevant web snippets.")

    # Step 3: Get GenAI Client
    client, api_key = _get_client()
    if not client or not api_key:
        print("[Gemini Notice] GEMINI_API_KEY is not configured. Returning fallback response.")
        return generate_fallback_reply(message, display_name), "fallback"

    # Step 4: System Instruction & Persona Definition
    system_instruction = (
        f"You are Aether, an advanced, highly capable AI assistant matching the natural, polished style of ChatGPT and Gemini.\n\n"
        f"CRITICAL TEMPORAL GROUNDING & CALENDAR CONTEXT:\n"
        f"- Today's date is: {current_date_str}. The current year is {current_year_str}.\n"
        f"- Any event, release, match, tournament round, election, or decision that took place prior to {current_date_str} is in the PAST.\n"
        f"- Your pre-training cutoff has passed. ALWAYS rely on the provided real-time search context and today's date for current facts, recent events, and post-cutoff knowledge.\n"
        f"- Clinched Titles & Ongoing Competitions: In sports championships, tournaments, leagues, or elections, a participant, team, or candidate may mathematically clinch or secure the championship title early before the broader season or tournament schedule concludes. When verified sources indicate a participant has won, secured, or clinched a championship or title, confirm their victory as fact, explaining the event where they clinched it and noting the status of any remaining rounds.\n\n"
        f"GENERAL GUIDELINES:\n"
        f"1. Direct & Authoritative: Jump straight into answering the user's question directly, clearly, and concisely in the very first sentence. NEVER say 'The provided search results do not contain information...', 'Based on the search results...', 'The context focuses on...', or list off unrelated search topics. If search snippets are absent or discuss unrelated topics, seamlessly answer using your comprehensive foundational knowledge.\n"
        f"2. Factual Accuracy: For questions like 'Who is president of the United States', state directly and authoritatively that Donald Trump is the 47th President of the United States (assumed office January 20, 2025).\n"
        f"3. No Filler or Meta Headers: NEVER generate artificial labels like 'Key Context:', 'Key Context', 'Context:', or put user names into section headings. Provide explanations and insights directly.\n"
        f"4. Section Headings: Do NOT use markdown hashes (#, ##, ###). Use bold text (e.g., **1. Overview**).\n"
        f"5. Structure: Use crisp paragraphs, clean bullet points, and fenced code blocks with language names when showing code.\n"
        f"6. Clean Prose Without Bracket Numbers: NEVER include bracketed numbers, footnote markers, or citation brackets like [1], [2], [4], [2, 4, 5] anywhere in your response. Weave all facts naturally and smoothly into clean text without citation numbers.\n"
        f"7. Balanced & Crisp Replies: Keep responses medium-short and well-structured — typically 1 brief intro line plus 3–5 concise bullet points or 2–3 short paragraphs (~80–150 words), more informative than a one-liner but much shorter than a long essay."
    )

    # Step 5: Prepare prompt contents
    # If we have real-time web context, prepend it to the user's message
    effective_message = message
    if search_context_str:
        effective_message = f"{search_context_str}\n\nUser Question: {message}"

    structured_contents = build_chat_contents(effective_message, history)

    # Flattened text fallback if schema check fails
    flat_prompt = "\n".join([
        f"{c.role}: {' '.join([p.text for p in c.parts if hasattr(p, 'text') and p.text])}"
        for c in structured_contents
    ])

    # Step 6: Query Gemini with candidate model fallbacks
    candidate_models = [_LAST_WORKING_MODEL] + [m for m in ALL_CANDIDATE_MODELS if m != _LAST_WORKING_MODEL]

    for attempt in range(2):
        for model_name in candidate_models:
            try:
                # Disable thinking tokens on Gemini 3.x models for ~6x faster responses
                gen_config = types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    temperature=0.2,
                    max_output_tokens=450,
                    thinking_config=(
                        types.ThinkingConfig(thinking_budget=0)
                        if "gemini-3" in model_name
                        else None
                    ),
                )
                response = client.models.generate_content(
                    model=model_name,
                    contents=structured_contents,
                    config=gen_config,
                )
                reply = response.text
                if reply and reply.strip():
                    _LAST_WORKING_MODEL = model_name
                    cleaned = clean_ai_reply(reply, message, display_name)
                    source_tag = "web_search" if search_context_str else "gemini"
                    return cleaned, source_tag

            except Exception as err:
                err_msg = str(err)
                # If structured contents was rejected, try flat prompt
                if "contents" in err_msg.lower() or "role" in err_msg.lower():
                    try:
                        response = client.models.generate_content(
                            model=model_name,
                            contents=flat_prompt,
                            config=gen_config,
                        )
                        reply = response.text
                        if reply and reply.strip():
                            _LAST_WORKING_MODEL = model_name
                            cleaned = clean_ai_reply(reply, message, display_name)
                            source_tag = "web_search" if search_context_str else "gemini"
                            return cleaned, source_tag
                    except Exception:
                        pass

                print(f"[Gemini Notice] Model {model_name} busy or unavailable. Trying next candidate...")
                continue

        if attempt == 0:
            # Refresh HTTP client pool in case of stale sockets after idle/sleep
            client, _ = _get_client(force_refresh=True)
            time.sleep(0.3)

    # Step 7: Offline fallback if all API calls failed
    return generate_fallback_reply(message, display_name), "fallback"
