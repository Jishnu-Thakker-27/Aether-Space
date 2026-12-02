"""
=============================================================================
Aether Space — Universal Real-Time Web Search & News Grounding Service
=============================================================================
This service connects Aether to live internet information across all domains
(current events, world news, politics, sports, science, technology, markets):
1. Multi-Tier Real-Time Aggregator:
   - Google News RSS: Real-time breaking news published in the last hours/days.
   - DuckDuckGo News Engine: Recent news articles with verified dates.
   - DuckDuckGo Web Engine: In-depth web articles, announcements, and sites.
   - Wikipedia API: Factual background summaries.
2. Context-Aware Query Reformulation:
   - Understands follow-up questions by incorporating subject keywords from
     recent conversation turns so multi-turn chats search accurately.
3. Universal Temporal Grounding:
   - Supplies the AI model with verified timestamps on every news article.
   - Explicitly instructs the AI to recognize ongoing vs completed events.

Educational, clean, and beginner-to-intermediate readable Python code.
=============================================================================
"""

import re
import json
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Any, Optional

# Try importing modern 'ddgs' package (or legacy 'duckduckgo_search')
try:
    from ddgs import DDGS
except ImportError:
    try:
        from duckduckgo_search import DDGS
    except ImportError:
        DDGS = None

IST = timezone(timedelta(hours=5, minutes=30))

# General keywords that indicate the user wants fresh, real-time facts
REALTIME_PATTERNS = [
    r"\b(latest|current|currently|today|yesterday|recent|recently|breaking)\b",
    r"\b(news|updates?|score|scores|standing|standings|winner|champion|championship|title|titles|record|records)\b",
    r"\b(who is|who won|who won the|who is winning|isnt|isn't|what is happening|what happened)\b",
    r"\b(election|poll|president|prime minister|leader|ceo|stock|price|market)\b",
    r"\b(2023|2024|2025|2026|2027)\b",
    r"\b(talking about|i mean|referring to|clarification|standing|season|tournament|cup|league)\b"
]


def should_trigger_web_search(
    message: str,
    force_enabled: bool = False,
    history: Optional[List[Dict[str, Any]]] = None
) -> bool:
    """
    Decides whether web search should be executed for this message:
    - Returns True if the user toggled Web Search ON in the UI.
    - Returns True if the conversation history was already discussing real-time/recent topics.
    - Returns True if the message asks factual questions, clarifying queries, or matches real-time patterns.
    - Returns False only for pure conversational greetings ("hi", "hello") and basic pleasantries.
    """
    clean_msg = message.lower().strip()

    # Skip pure conversational greetings and basic pleasantries
    common_greetings = {
        "hi", "hello", "hey", "good morning", "good afternoon", "good evening",
        "good night", "how are you", "how are you doing", "what's up", "whats up",
        "thanks", "thank you", "bye", "goodbye", "cya", "see you"
    }
    if clean_msg.rstrip("!?. ") in common_greetings:
        return False

    # Skip web search for timeless creative/cooking/planning/coding prompts unless explicitly asking for news/recent
    timeless_patterns = r"\b(cook|recipe|dinner|lunch|breakfast|meal|productive|schedule|routine|mindfulness|meditat|write a|code|python|javascript|html|css|poem|story|joke)\b"
    explicit_realtime = r"\b(news|latest|breaking|2025|2026|2027|election|president|prime minister|champion|winner|score|standings|stock|price)\b"
    if re.search(timeless_patterns, clean_msg) and not re.search(explicit_realtime, clean_msg):
        return False

    if force_enabled:
        return True

    # Check direct patterns on current message
    for pattern in REALTIME_PATTERNS:
        if re.search(pattern, clean_msg):
            return True

    # If the user is asking any question or clarifying a subject
    if re.search(r"^(who|what|when|where|why|how|which|is|are|was|were|did|does|do|can|could|will|would|has|have|had|isnt|aren't|wasn't|tell me|talking about|i mean)\b", clean_msg):
        return True

    # Check if conversation history was already focused on real-time topics (years, standings, news)
    if history and isinstance(history, list):
        for item in reversed(history[-4:]):
            content = (item.get("content") or "").lower()
            if any(term in content for term in ["2024", "2025", "2026", "2027", "champion", "standing", "winner", "news", "latest"]):
                return True

    return False


def extract_topic_keywords(text: str) -> List[str]:
    """
    Extracts high-signal topical keywords and entities from a text block,
    filtering out common conversational stopwords and prepositions.
    """
    if not text:
        return []

    # Strip markdown formatting and punctuation
    clean = re.sub(r"[*_`#\[\]()\"'.,;:!?/\\<>{}]", " ", text)
    stop_words = {
        "a", "an", "the", "and", "or", "but", "is", "are", "was", "were", "be", "been",
        "being", "have", "has", "had", "do", "does", "did", "to", "from", "in", "out",
        "on", "off", "over", "under", "again", "further", "then", "once", "here", "there",
        "when", "where", "why", "how", "all", "any", "both", "each", "few", "more", "most",
        "other", "some", "such", "no", "nor", "not", "only", "own", "same", "so", "than",
        "too", "very", "s", "t", "can", "will", "just", "don", "should", "now", "i", "me",
        "my", "myself", "we", "our", "ours", "ourselves", "you", "your", "yours", "yourself",
        "yourselves", "he", "him", "his", "himself", "she", "her", "hers", "herself", "it",
        "its", "itself", "they", "them", "their", "theirs", "themselves", "what", "which",
        "who", "whom", "this", "that", "these", "those", "am", "isnt", "isn", "talking",
        "mean", "tell", "about", "hello", "hi", "hey", "please", "could", "would",
        "of", "at", "by", "for", "with"
    }

    tokens: List[str] = []
    for token in clean.split():
        low = token.lower()
        if low not in stop_words and len(low) > 1:
            tokens.append(token)
    return tokens


def clean_search_keywords(text: str) -> str:
    """
    Strips conversational preamble, question phrasing, and punctuation
    to produce clean, high-signal search keywords.
    """
    if not text:
        return ""

    cleaned = re.sub(
        r"^(?:can you tell me|could you tell me|please tell me|what is|what are|who is|who are|tell me about|what about|isnt|isn't|i am talking about|i mean|talk about)\s+",
        "",
        text,
        flags=re.IGNORECASE
    )
    cleaned = re.sub(r"[?!,;:\'\"()\[\]{}]", " ", cleaned)
    cleaned = " ".join(cleaned.split())
    return cleaned.strip()


FOLLOWUP_PRONOUNS = re.compile(
    r"\b(he|him|his|she|her|hers|they|them|their|theirs|it|its|this|that|these|those)\b",
    re.IGNORECASE
)
FOLLOWUP_PHRASES = re.compile(
    r"\b(talking about|i mean|referring to|what about|and what about|how about|why is that|who is that|isnt|isn't|wasnt|wasn't|aren't|arent|what else|who else|which one|why\?|when\?|how\?)\b",
    re.IGNORECASE
)


def is_followup_query(message: str) -> bool:
    """
    Determines if a message is a contextual follow-up or clarifying question
    that depends on the previous conversation turn.
    """
    clean = message.lower().strip()
    if FOLLOWUP_PRONOUNS.search(clean):
        return True
    if FOLLOWUP_PHRASES.search(clean):
        return True
    tokens = extract_topic_keywords(message)
    # If there are 0 or 1 keywords, it's almost certainly an elliptical follow-up
    if len(tokens) <= 1:
        return True
    return False


def expand_query_with_history(message: str, history: Optional[List[Dict[str, Any]]] = None) -> str:
    """
    Intelligently determines whether to incorporate context from prior turns:
    - If the message is a complete standalone question (e.g., "Who is president of usa"),
      it searches directly for the question's keywords without contaminating it with old topics.
    - If the message is an explicit follow-up (e.g., "Isnt kimi the world champion?" or "How old is he?"),
      it inherits the primary subject entities from the immediately preceding turn.
    """
    cleaned_direct = clean_search_keywords(message)
    current_tokens = extract_topic_keywords(message)

    # Standalone queries with clear subjects should NEVER be contaminated by past conversation turns
    if not is_followup_query(message) or not history or not isinstance(history, list):
        return cleaned_direct if cleaned_direct else (" ".join(current_tokens) if current_tokens else message.strip())

    # Only inspect the most recent user or assistant turn for the active subject
    prior_subject_tokens: List[str] = []
    for item in reversed(history[-2:]):
        content = item.get("content", "")
        tokens = extract_topic_keywords(content)
        for t in tokens:
            low = t.lower()
            if low not in [p.lower() for p in prior_subject_tokens] and low not in [c.lower() for c in current_tokens]:
                prior_subject_tokens.append(t)
            if len(prior_subject_tokens) >= 4:
                break
        if prior_subject_tokens:
            break

    # Combine current keywords with prior subject entities
    combined: List[str] = list(current_tokens)
    for t in prior_subject_tokens:
        if t.lower() not in [c.lower() for c in combined]:
            combined.append(t)
        if len(combined) >= 6:
            break

    return " ".join(combined) if combined else cleaned_direct


def search_google_news(query: str, max_results: int = 3) -> List[Dict[str, str]]:
    """
    Queries Google News RSS for live breaking news published in the last hours or days.
    Works universally across all categories with published timestamps.
    """
    results: List[Dict[str, str]] = []
    if not query:
        return results

    try:
        encoded = urllib.parse.quote(query)
        rss_url = f"https://news.google.com/rss/search?q={encoded}&hl=en-US&gl=US&ceid=US:en"
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
            "Accept": "application/rss+xml, application/xml, text/xml, */*"
        }
        req = urllib.request.Request(rss_url, headers=headers)
        with urllib.request.urlopen(req, timeout=2.5) as resp:
            root = ET.fromstring(resp.read())
            items = root.findall(".//item")
            for item in items[:max_results]:
                title = item.findtext("title", "")
                link = item.findtext("link", "")
                pub_date = item.findtext("pubDate", "")
                raw_desc = item.findtext("description", "")
                clean_desc = re.sub(r"<[^>]+>", "", raw_desc).strip()
                if title:
                    results.append({
                        "title": title,
                        "snippet": clean_desc or title,
                        "date": pub_date or "Recent",
                        "source": link,
                        "type": "Live News"
                    })
    except Exception as e:
        print(f"[Web Search] Google News query note: {e}")

    return results


def search_duckduckgo_news(query: str, max_results: int = 3) -> List[Dict[str, str]]:
    """
    Queries DuckDuckGo News engine for structured news articles with dates.
    """
    results: List[Dict[str, str]] = []
    if DDGS is None or not query:
        return results

    try:
        with DDGS() as ddgs:
            hits = list(ddgs.news(query, max_results=max_results))
            for h in hits:
                title = h.get("title", "").strip()
                snippet = h.get("body", "").strip()
                date_str = h.get("date", "").strip()
                url = h.get("url", "")
                if title:
                    results.append({
                        "title": title,
                        "snippet": snippet or title,
                        "date": date_str or "Recent",
                        "source": url,
                        "type": "News"
                    })
    except Exception as e:
        print(f"[Web Search] DDGS News note: {e}")

    return results


def search_duckduckgo_web(query: str, max_results: int = 3) -> List[Dict[str, str]]:
    """
    Queries DuckDuckGo general web text search for official websites,
    analyses, reports, and encyclopedic pages.
    """
    results: List[Dict[str, str]] = []
    if DDGS is None or not query:
        return results

    try:
        with DDGS() as ddgs:
            hits = list(ddgs.text(query, max_results=max_results))
            for h in hits:
                title = h.get("title", "").strip()
                snippet = h.get("body", "").strip()
                url = h.get("href", "")
                if snippet:
                    results.append({
                        "title": title,
                        "snippet": snippet,
                        "date": "Web",
                        "source": url,
                        "type": "Web"
                    })
    except Exception as e:
        print(f"[Web Search] DDGS Web note: {e}")

    return results


def search_wikipedia(query: str, max_results: int = 2) -> List[Dict[str, str]]:
    """
    Queries Wikipedia API for encyclopedic background definitions.
    """
    results: List[Dict[str, str]] = []
    try:
        encoded = urllib.parse.quote(query)
        api_url = f"https://en.wikipedia.org/w/api.php?action=query&list=search&srsearch={encoded}&utf8=&format=json&srlimit={max_results}"
        req = urllib.request.Request(api_url, headers={"User-Agent": "AetherSpaceAssistant/2.1"})
        with urllib.request.urlopen(req, timeout=2.0) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            for item in data.get("query", {}).get("search", []):
                title = item.get("title", "")
                snippet = re.sub(r"<[^>]+>", "", item.get("snippet", "")).strip()
                if snippet:
                    wiki_link = f"https://en.wikipedia.org/wiki/{urllib.parse.quote(title.replace(' ', '_'))}"
                    results.append({
                        "title": f"Wikipedia: {title}",
                        "snippet": snippet,
                        "date": "Reference",
                        "source": wiki_link,
                        "type": "Encyclopedia"
                    })
    except Exception:
        pass

    return results


def search_web_for_context(
    message: str,
    history: Optional[List[Dict[str, Any]]] = None,
    max_results: int = 4
) -> List[Dict[str, str]]:
    """
    Executes a parallel multi-tier search gathering real-time live news and web articles
    concurrently for sub-2-second latency across all domains.
    """
    # Step 1: Formulate clean, contextualized search query
    search_query = expand_query_with_history(message, history)
    if not search_query:
        search_query = message.strip()

    print(f"[Web Search] Parallel search for: '{search_query}'...")

    gathered: List[Dict[str, str]] = []
    seen_titles = set()

    def _add_items(items: List[Dict[str, str]]):
        for item in items:
            key = item["title"][:50].lower()
            if key not in seen_titles:
                seen_titles.add(key)
                gathered.append(item)

    # Run Web Search, Google News RSS, and DDG News concurrently
    tasks = [
        (search_duckduckgo_web, search_query, 3),
        (search_google_news, search_query, 2),
        (search_duckduckgo_news, search_query, 2),
    ]

    lower_q = search_query.lower()
    if any(w in lower_q for w in ["champion", "championship", "tournament", "cup", "league", "standings"]):
        tasks.append((search_duckduckgo_news, f"{search_query} winner title standings", 2))

    executor = ThreadPoolExecutor(max_workers=len(tasks))
    try:
        futures = [executor.submit(fn, q, limit) for fn, q, limit in tasks]
        try:
            for fut in as_completed(futures, timeout=1.6):
                try:
                    _add_items(fut.result())
                except Exception:
                    pass
        except Exception:
            pass
    finally:
        executor.shutdown(wait=False, cancel_futures=True)

    # Fallback to Wikipedia only if live web/news returned nothing
    if not gathered:
        _add_items(search_wikipedia(search_query, max_results=2))

    return gathered[:max_results]


def format_search_context(results: List[Dict[str, str]], current_date_str: str = "") -> str:
    """
    Formats the search results into a clean, structured factual prompt block
    with exact publication dates and source citations.
    """
    if not results:
        return ""

    if not current_date_str:
        current_date_str = datetime.now(IST).strftime("%A, %B %d, %Y")

    lines = [
        f"REAL-TIME VERIFIED LIVE SEARCH & NEWS CONTEXT (Current Date: {current_date_str}):"
    ]

    for i, res in enumerate(results, start=1):
        lines.append(f"[{i}] {res['title']}")
        if res.get("date"):
            lines.append(f"    Published Date: {res['date']}")
        lines.append(f"    Summary: {res['snippet']}")
        if res.get("source"):
            lines.append(f"    Source URL: {res['source']}")

    lines.append(
        f"\nCRITICAL DIRECTIVES FOR ANSWERING (Today is {current_date_str}):\n"
        "1. Directly, authoritatively, and accurately answer the user's question. NEVER deflect, NEVER say 'The provided search results do not contain...', and never list off unrelated search topics.\n"
        "2. Ground your answer in the real-time search context above whenever relevant. State facts naturally, directly, and smoothly. NEVER use bracketed citation numbers (like [1], [2], [4]) or reference markers. Always combine live search facts with your foundational knowledge to provide a complete, accurate, and direct response to the user's question.\n"
        f"3. Temporal Grounding: Today is {current_date_str}. Any event described in the news as already completed or held prior to today has occurred in reality.\n"
        "4. Clinched Titles & Early Victories: In championships, tournaments, or leagues, a participant or team may mathematically clinch or secure the championship title early before the entire calendar concludes. If sources confirm a competitor has won or clinched a championship/title, confirm their victory clearly as fact."
    )

    return "\n".join(lines)
