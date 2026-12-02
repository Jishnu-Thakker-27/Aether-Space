/**
 * ============================================================================
 * Aether Space AI Chatbot — Single Screen Tactile Application
 * ============================================================================
 * Features:
 * 1. Clean Single Screen: Direct access to Aether Space AI Chatbot without login/auth.
 * 2. Real-Time Web Search: Settings-controlled live news and knowledge grounding.
 * 3. Dynamic Greetings: Automatically detects "Good morning", "Good afternoon", or "Good evening" per time.
 * 4. Refresh & Reset: Clean refresh state greeting "What are we diving into today."
 * 5. Tactile Feedback: Web Audio API haptic clicks and pleasant completion chimes.
 * 6. Top-Of-Reply Auto-Scroll: Screen stays at the top of long AI replies.
 * 7. Clean Markdown & Code: Renders code blocks, lists, and bold headings cleanly.
 * ============================================================================
 */

// ============================================================================
// 1. Audio Synthesizer (Haptic Clicks & Chimes via Web Audio API)
// ============================================================================

class SoundSynthesizer {
  constructor() {
    this.ctx = null;
  }

  init() {
    if (!this.ctx && (window.AudioContext || window.webkitAudioContext)) {
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      this.ctx = new AudioCtx();
    }
    if (this.ctx && this.ctx.state === 'suspended') {
      this.ctx.resume();
    }
  }

  // Soft tactile haptic click
  playHapticClick(freq = 400, duration = 0.04) {
    try {
      this.init();
      if (!this.ctx) return;
      const osc = this.ctx.createOscillator();
      const gain = this.ctx.createGain();
      osc.type = 'triangle';
      osc.frequency.setValueAtTime(freq, this.ctx.currentTime);
      gain.gain.setValueAtTime(0.08, this.ctx.currentTime);
      gain.gain.exponentialRampToValueAtTime(0.001, this.ctx.currentTime + duration);
      osc.connect(gain);
      gain.connect(this.ctx.destination);
      osc.start();
      osc.stop(this.ctx.currentTime + duration);
    } catch {}
  }

  // Harmonic chime on message completion
  playChime(baseFreq = 528, duration = 0.7) {
    try {
      this.init();
      if (!this.ctx) return;
      const now = this.ctx.currentTime;
      const freqs = [baseFreq, baseFreq * 1.5, baseFreq * 2.0];

      freqs.forEach((freq, idx) => {
        const osc = this.ctx.createOscillator();
        const gain = this.ctx.createGain();
        osc.type = 'sine';
        osc.frequency.setValueAtTime(freq, now + idx * 0.08);
        gain.gain.setValueAtTime(0.12 / (idx + 1), now + idx * 0.08);
        gain.gain.exponentialRampToValueAtTime(0.0001, now + idx * 0.08 + duration);
        osc.connect(gain);
        gain.connect(this.ctx.destination);
        osc.start(now + idx * 0.08);
        osc.stop(now + idx * 0.08 + duration);
      });
    } catch {}
  }
}

const audio = new SoundSynthesizer();

// Resume AudioContext on first user interaction
['click', 'keydown', 'touchstart'].forEach((evt) => {
  window.addEventListener(evt, () => audio.init(), { once: true });
});

// ============================================================================
// 2. Network & API Fetch Wrapper
// ============================================================================

const RENDER_BACKEND_URL = 'https://python-chatbot-lcrn.onrender.com';

function resolveApiUrl(endpoint) {
  if (!endpoint.startsWith('/')) return endpoint;
  const host = window.location.hostname;
  const isLocal = host === 'localhost' || host === '127.0.0.1' || host === '0.0.0.0';
  const isRender = host.endsWith('onrender.com');
  // When served from Vercel or any static host, route /api/* directly to Render backend
  if (!isLocal && !isRender) {
    return `${RENDER_BACKEND_URL}${endpoint}`;
  }
  return endpoint;
}

async function apiFetch(endpoint, options = {}) {
  return fetch(resolveApiUrl(endpoint), options);
}

// ============================================================================
// 3. Application State & Helpers
// ============================================================================

const state = {
  webSearchEnabled: localStorage.getItem('aether_web_search') !== 'false',
  messages: [],
  isLoading: false,
  speakingId: null,
  copiedId: null
};

// Global AbortController for instantly halting in-flight chat requests on refresh
let currentAbortController = null;

function abortActiveRequest() {
  if (currentAbortController) {
    try {
      currentAbortController.abort();
    } catch {}
    currentAbortController = null;
  }
  state.isLoading = false;
  if (DOM.thinkingIndicator) {
    DOM.thinkingIndicator.classList.add('hidden');
  }
  if ('speechSynthesis' in window) {
    window.speechSynthesis.cancel();
    state.speakingId = null;
  }
}

// Formats time in Indian Standard Time (IST, UTC+5:30)
function getISTFormattedTime() {
  const now = new Date();
  return now.toLocaleTimeString('en-US', {
    timeZone: 'Asia/Kolkata',
    hour: 'numeric',
    minute: '2-digit',
    hour12: true
  }).toLowerCase();
}

// Converts any ISO or raw database timestamp string into clean 12-hour IST format (e.g. "10:15 pm")
function formatDisplayTime(raw) {
  if (!raw) return getISTFormattedTime();
  const trimmed = String(raw).trim();
  if (/^\d{1,2}:\d{2}\s*(am|pm)$/i.test(trimmed)) {
    return trimmed.toLowerCase();
  }
  try {
    const d = new Date(trimmed.replace(' ', 'T'));
    if (!isNaN(d.getTime())) {
      return d.toLocaleTimeString('en-US', {
        timeZone: 'Asia/Kolkata',
        hour: 'numeric',
        minute: '2-digit',
        hour12: true
      }).toLowerCase();
    }
  } catch {}
  return getISTFormattedTime();
}

// Returns hour (0-23) in IST
function getISTHour() {
  const istDateString = new Date().toLocaleString('en-US', { timeZone: 'Asia/Kolkata' });
  return new Date(istDateString).getHours();
}

// Dynamic greeting calculated in IST: Title-cased ("Good Morning.", "Good Afternoon.", "Good Evening.")
function getGreeting() {
  const hour = getISTHour();
  if (hour >= 4 && hour < 12) return 'Good Morning.';
  if (hour >= 12 && hour < 17) return 'Good Afternoon.';
  return 'Good Evening.';
}

function escapeHtml(str) {
  return str
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#039;');
}

// Helper to render markdown, code blocks, bold text, headings, and lists cleanly
function renderFormattedContent(content) {
  if (!content) return '';

  // Strip bracketed citation numbers (e.g. [1], [2], [4], [2, 4, 5])
  content = content.replace(/\[\s*\d+(?:\s*,\s*\d+)*\s*\]/g, '');
  content = content.replace(/\s+([.,;:!?])/g, '$1');

  // Strip artificial meta-headers like "Key Context:", "**Key Context:**"
  content = content.replace(/\*{0,2}key\s+context\*{0,2}:?\s*/gi, '');

  // Handle multi-line code blocks
  const codeBlockRegex = /```([a-zA-Z0-9_-]*)\n([\s\S]*?)```/g;
  const processed = content.replace(codeBlockRegex, (match, lang, code) => {
    const escapedCode = escapeHtml(code.trim());
    const langBadge = lang
      ? `<div style="font-size: 10px; font-weight: 700; color: #64748b; text-transform: uppercase; margin-bottom: 4px;">${escapeHtml(lang)}</div>`
      : '';
    return `§§§CODEBLOCK_START§§§${langBadge}<pre style="margin: 6px 0; padding: 10px 12px; background: rgba(30, 41, 59, 0.08); border-radius: 10px; font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; font-size: 11px; overflow-x: auto; color: #1e293b; line-height: 1.45; border: 1px solid rgba(148, 163, 184, 0.25);"><code>${escapedCode}</code></pre>§§§CODEBLOCK_END§§§`;
  });

  const lines = processed.split('\n');
  let inCodeBlock = false;
  const outputLines = [];

  for (let line of lines) {
    if (line.includes('§§§CODEBLOCK_START§§§')) {
      inCodeBlock = true;
      line = line.replace('§§§CODEBLOCK_START§§§', '');
    }
    if (line.includes('§§§CODEBLOCK_END§§§')) {
      inCodeBlock = false;
      line = line.replace('§§§CODEBLOCK_END§§§', '');
      outputLines.push(line);
      continue;
    }
    if (inCodeBlock) {
      outputLines.push(line);
      continue;
    }

    const trimmed = line.trim();
    if (!trimmed) {
      outputLines.push('<div style="height: 6px;"></div>');
      continue;
    }

    // Parse Markdown headings (# Heading, ## Heading, ### Heading)
    const headerMatch = trimmed.match(/^(#{1,6})\s*(.*)$/);
    if (headerMatch) {
      const level = headerMatch[1].length;
      let titleText = escapeHtml(headerMatch[2].trim());
      titleText = titleText.replace(/\*\*(.*?)\*\*/g, '<strong style="font-weight: 800;">$1</strong>');
      titleText = titleText.replace(/`([^`]+)`/g, '<code style="background: rgba(82, 166, 186, 0.15); color: #0e7490; padding: 1px 4px; border-radius: 4px; font-size: 11px;">$1</code>');

      if (level === 1) {
        outputLines.push(`<div style="font-size: 14px; font-weight: 800; color: #162a3b; margin: 8px 0 3px 0; border-bottom: 1px solid rgba(82, 166, 186, 0.25); padding-bottom: 2px;">${titleText}</div>`);
      } else if (level === 2) {
        outputLines.push(`<div style="font-size: 13px; font-weight: 800; color: #1e3345; margin: 7px 0 3px 0;">${titleText}</div>`);
      } else if (level === 3) {
        outputLines.push(`<div style="font-size: 12.5px; font-weight: 800; color: #22384c; margin: 6px 0 2px 0;">${titleText}</div>`);
      } else {
        outputLines.push(`<div style="font-size: 12px; font-weight: 700; color: #2d4559; margin: 5px 0 2px 0;">${titleText}</div>`);
      }
      continue;
    }

    // Strip any other residual leading hashes
    let cleanedLine = trimmed.replace(/^#{1,6}\s*/, '');
    const isBullet = cleanedLine.startsWith('* ') || cleanedLine.startsWith('- ');
    const isNumbered = /^\d+\.\s/.test(cleanedLine);

    let text = cleanedLine;
    let prefix = '';
    if (isBullet) {
      text = cleanedLine.substring(2);
      prefix = '<span style="color: #0284c7; margin-right: 6px; font-weight: bold;">•</span>';
    } else if (isNumbered) {
      const match = cleanedLine.match(/^(\d+\.)\s/);
      if (match) {
        prefix = `<span style="color: #0284c7; margin-right: 6px; font-weight: bold;">${match[1]}</span>`;
        text = cleanedLine.replace(/^\d+\.\s/, '');
      }
    }

    let escaped = escapeHtml(text);

    // Bold text (**text**)
    escaped = escaped.replace(/\*\*(.*?)\*\*/g, '<strong style="font-weight: 750; color: #1e293b;">$1</strong>');

    // Inline code (`code`)
    escaped = escaped.replace(/`([^`]+)`/g, '<code style="background: rgba(82, 166, 186, 0.15); color: #0e7490; padding: 1px 4px; border-radius: 4px; font-size: 11px;">$1</code>');

    if (isBullet || isNumbered) {
      outputLines.push(`<div style="display: flex; align-items: baseline; margin: 3px 0; padding-left: 4px; line-height: 1.5;">${prefix}<div>${escaped}</div></div>`);
    } else {
      outputLines.push(`<p style="margin: 3px 0; line-height: 1.55;">${escaped}</p>`);
    }
  }

  return outputLines.join('');
}

// ============================================================================
// 4. DOM Elements Cache
// ============================================================================

const DOM = {
  heroWelcomeArea: document.getElementById('hero-welcome-area'),
  chatGreeting: document.getElementById('chat-greeting'),
  chatSubtitle: document.getElementById('chat-subtitle'),
  messagesContainer: document.getElementById('messages-container'),
  thinkingIndicator: document.getElementById('thinking-indicator'),
  chatInputForm: document.getElementById('chat-input-form'),
  chatMessageInput: document.getElementById('chat-message-input'),
  btnSendMessage: document.getElementById('btn-send-message'),
  btnResetChat: document.getElementById('btn-reset-chat'),

  // Settings Modal
  btnOpenSettings: document.getElementById('btn-open-settings'),
  modalSettings: document.getElementById('modal-settings'),
  toggleWebSearch: document.getElementById('toggle-web-search'),
  toggleAutoSearch: document.getElementById('toggle-auto-search'),
  btnSettingsClearChat: document.getElementById('btn-settings-clear-chat')
};

// ============================================================================
// 5. Modal Helpers
// ============================================================================

function openModal(modalEl) {
  if (!modalEl) return;
  audio.playHapticClick(350);
  modalEl.classList.remove('hidden');
}

function closeModal(modalEl) {
  if (!modalEl) return;
  audio.playHapticClick(280);
  modalEl.classList.add('hidden');
}

document.querySelectorAll('.btn-close-modal').forEach((btn) => {
  btn.addEventListener('click', (e) => {
    const modal = e.target.closest('.modal-overlay');
    if (modal) closeModal(modal);
  });
});

document.querySelectorAll('.modal-overlay').forEach((overlay) => {
  overlay.addEventListener('click', (e) => {
    if (e.target === overlay) closeModal(overlay);
  });
});

if (DOM.btnOpenSettings && DOM.modalSettings) {
  DOM.btnOpenSettings.addEventListener('click', () => openModal(DOM.modalSettings));
}

// ============================================================================
// 6. Web Search Settings Sync
// ============================================================================

function updateWebSearchUI() {
  const isEnabled = Boolean(state.webSearchEnabled);
  if (DOM.toggleWebSearch) {
    DOM.toggleWebSearch.checked = isEnabled;
  }
  try {
    localStorage.setItem('aether_web_search', isEnabled ? 'true' : 'false');
  } catch {}
}

if (DOM.toggleWebSearch) {
  DOM.toggleWebSearch.addEventListener('change', (e) => {
    state.webSearchEnabled = e.target.checked;
    updateWebSearchUI();
  });
}

// ============================================================================
// 7. Conversation History Management
// ============================================================================

// Load Chat History from Python Backend or initialize with empty welcoming hero
async function loadChatHistory() {
  try {
    const res = await apiFetch('/api/history');
    if (res.ok) {
      const data = await res.json();
      if (data.history && data.history.length > 0) {
        state.messages = data.history.map((h) => ({
          id: `hist-${h.id}`,
          role: h.role,
          content: h.message,
          timestamp: formatDisplayTime(h.created_at)
        }));
        renderMessages('bottom');
        return;
      }
    }
  } catch {}

  // Clean initial state: no redundant bubble; hero panel welcomes user
  state.messages = [];
  renderMessages('bottom');
}

// Reset / Refresh Conversation Button in Header (Halts mid-convo thinking immediately)
if (DOM.btnResetChat) {
  DOM.btnResetChat.addEventListener('click', async () => {
    audio.playHapticClick(260);
    abortActiveRequest();
    try {
      await apiFetch('/api/history', { method: 'DELETE' });
    } catch {}

    state.messages = [];
    if (DOM.chatGreeting) {
      DOM.chatGreeting.innerText = getGreeting();
    }
    renderMessages('bottom');
  });
}

// Action inside Settings Modal: Clear Conversation History
if (DOM.btnSettingsClearChat) {
  DOM.btnSettingsClearChat.addEventListener('click', async () => {
    audio.playHapticClick(280);
    abortActiveRequest();
    try {
      await apiFetch('/api/history', { method: 'DELETE' });
    } catch {}

    state.messages = [];
    if (DOM.chatGreeting) {
      DOM.chatGreeting.innerText = getGreeting();
    }
    renderMessages('bottom');
    closeModal(DOM.modalSettings);
  });
}

// ============================================================================
// 8. Message Rendering & Top-Of-Reply Auto-Scroll
// ============================================================================

function renderMessages(scrollMode = 'bottom') {
  // If there are no messages, show the centered Greeting Hero with Suggestion Chips
  if (state.messages.length === 0) {
    if (DOM.heroWelcomeArea) DOM.heroWelcomeArea.classList.remove('hidden');
    if (DOM.messagesContainer) {
      DOM.messagesContainer.classList.add('hidden');
      DOM.messagesContainer.innerHTML = '';
    }
    if (DOM.chatGreeting) {
      DOM.chatGreeting.innerText = getGreeting();
    }
    return;
  }

  // When messages exist, hide the hero greeting to give full screen to conversation
  if (DOM.heroWelcomeArea) DOM.heroWelcomeArea.classList.add('hidden');
  if (DOM.messagesContainer) DOM.messagesContainer.classList.remove('hidden');

  const previousScrollTop = DOM.messagesContainer.scrollTop;
  DOM.messagesContainer.innerHTML = '';

  state.messages.forEach((msg) => {
    const isUser = msg.role === 'user';
    const msgDiv = document.createElement('div');
    msgDiv.id = msg.id;
    msgDiv.className = `flex flex-col gap-1.5 ${isUser ? 'items-end' : 'items-start'} message-enter`;

    const bubble = document.createElement('div');
    if (isUser) {
      bubble.className = 'bubble-user';
      bubble.innerText = msg.content;
    } else {
      bubble.className = 'bubble-bot';
      bubble.innerHTML = renderFormattedContent(msg.content);
    }

    const meta = document.createElement('div');
    meta.className = 'message-meta';

    const timeSpan = document.createElement('span');
    timeSpan.style.fontSize = '12px';
    timeSpan.style.fontWeight = '600';
    timeSpan.style.color = '#385166';
    timeSpan.innerText = `${isUser ? 'You' : 'Aether'} · ${formatDisplayTime(msg.timestamp)}`;
    meta.appendChild(timeSpan);

    // If response was grounded with real-time web search, render badge
    if (!isUser && (msg.webSearchUsed || msg.source === 'web_search' || msg.source === 'gemini+web')) {
      const webBadge = document.createElement('span');
      webBadge.className = 'badge-web-grounded';
      webBadge.innerHTML = '🌐 Web Search';
      webBadge.title = 'Answer grounded in real-time web search';
      meta.appendChild(webBadge);
    }

    if (!isUser) {
      const actions = document.createElement('div');
      actions.className = 'flex items-center gap-1.5 ml-1';

      // Text-To-Speech Button
      const speakBtn = document.createElement('button');
      speakBtn.type = 'button';
      speakBtn.title = 'Listen to response';
      speakBtn.style.background = 'none';
      speakBtn.style.border = 'none';
      speakBtn.style.cursor = 'pointer';
      speakBtn.style.padding = '2px';
      speakBtn.style.color = state.speakingId === msg.id ? '#0e7490' : '#465f75';
      speakBtn.innerHTML = `
        <svg style="width: 14px; height: 14px;" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
          <polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5" />
          <path d="M15.54 8.46a5 5 0 0 1 0 7.07" />
        </svg>
      `;
      speakBtn.addEventListener('click', () => handleSpeak(msg.id, msg.content));
      actions.appendChild(speakBtn);

      // Copy Button
      const copyBtn = document.createElement('button');
      copyBtn.type = 'button';
      copyBtn.title = 'Copy response';
      copyBtn.style.background = 'none';
      copyBtn.style.border = 'none';
      copyBtn.style.cursor = 'pointer';
      copyBtn.style.padding = '2px';
      copyBtn.style.color = '#465f75';
      const isCopied = state.copiedId === msg.id;
      copyBtn.innerHTML = isCopied
        ? `<svg style="width: 14px; height: 14px; color: #059669;" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><polyline points="20 6 9 17 4 12"/></svg>`
        : `<svg style="width: 14px; height: 14px;" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><rect x="9" y="9" width="13" height="13" rx="2" ry="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>`;
      copyBtn.addEventListener('click', () => handleCopy(msg.id, msg.content));
      actions.appendChild(copyBtn);

      meta.appendChild(actions);
    }

    msgDiv.appendChild(bubble);
    msgDiv.appendChild(meta);
    DOM.messagesContainer.appendChild(msgDiv);
  });

  if (scrollMode === 'preserve') {
    DOM.messagesContainer.scrollTop = previousScrollTop;
  } else if (typeof scrollMode === 'string' && scrollMode !== 'bottom') {
    // Align the target message (user's question) cleanly at the top so question + reply are both fully visible
    requestAnimationFrame(() => {
      const targetEl = document.getElementById(scrollMode);
      if (targetEl) {
        targetEl.style.scrollMarginTop = '10px';
        targetEl.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }
    });
  } else {
    DOM.messagesContainer.scrollTop = DOM.messagesContainer.scrollHeight;
  }
}

// Speech Synthesis Helper
function handleSpeak(id, text) {
  if (!('speechSynthesis' in window)) return;

  if (state.speakingId === id) {
    window.speechSynthesis.cancel();
    state.speakingId = null;
    renderMessages('preserve');
    return;
  }

  window.speechSynthesis.cancel();
  const cleanText = text.replace(/[*#_`]/g, '');
  const utterance = new SpeechSynthesisUtterance(cleanText);
  utterance.rate = 1.0;
  utterance.pitch = 1.0;
  utterance.onend = () => {
    state.speakingId = null;
    renderMessages('preserve');
  };
  utterance.onerror = () => {
    state.speakingId = null;
    renderMessages('preserve');
  };

  state.speakingId = id;
  renderMessages('preserve');
  window.speechSynthesis.speak(utterance);
}

// Copy to Clipboard Helper
function handleCopy(id, text) {
  navigator.clipboard.writeText(text);
  state.copiedId = id;
  renderMessages('preserve');
  setTimeout(() => {
    state.copiedId = null;
    renderMessages('preserve');
  }, 2000);
}

// ============================================================================
// 9. Send Message Handler
// ============================================================================

async function sendMessage(textToSend) {
  const message = (textToSend || DOM.chatMessageInput.value).trim();
  if (!message || state.isLoading) return;

  audio.playHapticClick(450, 0.05);

  // Abort any lingering in-flight request before launching new prompt
  if (currentAbortController) {
    try {
      currentAbortController.abort();
    } catch {}
    currentAbortController = null;
  }

  currentAbortController = new AbortController();
  const signal = currentAbortController.signal;

  const userMsg = {
    id: `user-${Date.now()}`,
    role: 'user',
    content: message,
    timestamp: getISTFormattedTime()
  };

  state.messages.push(userMsg);
  DOM.chatMessageInput.value = '';
  renderMessages('bottom');

  state.isLoading = true;
  DOM.thinkingIndicator.classList.remove('hidden');
  DOM.messagesContainer.scrollTop = DOM.messagesContainer.scrollHeight;

  try {
    const historyPayload = state.messages.slice(-6).map((m) => ({
      role: m.role === 'user' ? 'user' : 'model',
      content: m.content
    }));

    const fetchChat = () => apiFetch('/api/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        message: userMsg.content,
        username: 'User',
        history: historyPayload,
        web_search: state.webSearchEnabled
      }),
      signal: signal
    });

    let response;
    try {
      response = await fetchChat();
      if (!response.ok && response.status >= 500 && !signal.aborted) {
        await new Promise((r) => setTimeout(r, 700));
        if (!signal.aborted) response = await fetchChat();
      }
    } catch (firstErr) {
      if (firstErr.name === 'AbortError' || signal.aborted) throw firstErr;
      await new Promise((r) => setTimeout(r, 700));
      if (signal.aborted) throw firstErr;
      response = await fetchChat();
    }

    // If refresh was pressed while waiting, halt immediately
    if (signal.aborted) return;

    if (!response.ok) {
      let serverErr = 'Server response failed';
      try {
        const errJson = await response.json();
        if (errJson && errJson.detail) serverErr = errJson.detail;
      } catch {}
      throw new Error(serverErr);
    }

    const data = await response.json();

    // If refresh was pressed during json parsing, halt immediately
    if (signal.aborted) return;

    audio.playChime(528, 1.0);

    const botMsg = {
      id: `bot-${Date.now()}`,
      role: 'assistant',
      content: data.reply || 'Hello! What are we diving into today.',
      timestamp: getISTFormattedTime(),
      source: data.source || 'gemini',
      webSearchUsed: Boolean(data.web_search_used || data.source === 'web_search')
    };
    state.messages.push(botMsg);
  } catch (err) {
    // If request was aborted (e.g. user clicked refresh/clear mid-conversation), exit cleanly
    if (err.name === 'AbortError' || signal.aborted) {
      return;
    }

    audio.playHapticClick(280);
    let errorContent = `⚠️ Could not reach Python backend server (port 8000). Please ensure 'run.bat' or 'python main.py' is running.`;
    if (err && err.message && !err.message.includes('fetch') && !err.message.includes('NetworkError')) {
      errorContent = `⚠️ ${err.message}`;
    }
    const fallbackMsg = {
      id: `bot-fb-${Date.now()}`,
      role: 'assistant',
      content: errorContent,
      timestamp: getISTFormattedTime()
    };
    state.messages.push(fallbackMsg);
  } finally {
    // Only update UI if this request was not cancelled
    if (!signal.aborted) {
      currentAbortController = null;
      state.isLoading = false;
      DOM.thinkingIndicator.classList.add('hidden');
      const latestBotMsg = state.messages[state.messages.length - 1];
      if (latestBotMsg && latestBotMsg.role === 'assistant') {
        // Scroll to the user's question so both the question and the reply are visible
        renderMessages(userMsg.id);
      } else {
        renderMessages('bottom');
      }
    }
  }
}

if (DOM.chatInputForm) {
  DOM.chatInputForm.addEventListener('submit', (e) => {
    e.preventDefault();
    sendMessage();
  });
}

// Suggestion Chips Click Handlers
document.querySelectorAll('.clay-suggestion-chip').forEach((chip) => {
  chip.addEventListener('click', () => {
    const prompt = chip.getAttribute('data-prompt');
    if (prompt) {
      sendMessage(prompt);
    }
  });
});

// ============================================================================
// 10. Initialization
// ============================================================================

function initChatbot() {
  const greeting = getGreeting();
  if (DOM.chatGreeting) {
    DOM.chatGreeting.innerText = greeting;
  }
  updateWebSearchUI();
  // Pre-warm backend (wakes Render immediately if it was idle)
  apiFetch('/api/health').catch(() => {});
  loadChatHistory();
}

initChatbot();
