const chatEl = document.getElementById("chat");
const welcomeEl = document.getElementById("welcome");
const formEl = document.getElementById("ask-form");
const queryEl = document.getElementById("query");
const apiUrlEl = document.getElementById("api-url");
const submitBtn = document.getElementById("submit-btn");
const useStreamEl = document.getElementById("use-stream");
const sessionListEl = document.getElementById("session-list");
const sessionEmptyEl = document.getElementById("session-empty");
const sessionCountEl = document.getElementById("session-count");
const newChatBtn = document.getElementById("new-chat-btn");
const chatTitleEl = document.getElementById("chat-title");
const chatSubtitleEl = document.getElementById("chat-subtitle");
const sidebarEl = document.getElementById("sidebar");
const sidebarToggle = document.getElementById("sidebar-toggle");
const sidebarBackdrop = document.getElementById("sidebar-backdrop");
const apiStatusEl = document.getElementById("api-status");

const userTpl = document.getElementById("message-user-template");
const agentTpl = document.getElementById("message-agent-template");

const API_URL_KEY = "product-agent-api-url";
const SESSIONS_KEY = "product-agent-sessions";
const MAX_SESSIONS = 20;

const SOURCE_LABELS = {
  ollie: "Ollie",
  eprel: "EPREL",
  gfk: "GFK",
  exa: "Exa",
  comparison: "Comparação",
  reviews: "Reviews",
  general: "Geral",
  unknown: "Desconhecido",
};

/** @type {{ id: string, title: string, updatedAt: number, messages: object[] } | null} */
let activeSession = null;

function loadApiUrl() {
  const saved = localStorage.getItem(API_URL_KEY);
  if (saved) apiUrlEl.value = saved;
}

function saveApiUrl() {
  localStorage.setItem(API_URL_KEY, apiUrlEl.value.replace(/\/$/, ""));
}

function getApiBase() {
  return apiUrlEl.value.replace(/\/$/, "");
}

function loadSessions() {
  try {
    return JSON.parse(localStorage.getItem(SESSIONS_KEY) || "[]");
  } catch {
    return [];
  }
}

function saveSessions(sessions) {
  localStorage.setItem(SESSIONS_KEY, JSON.stringify(sessions.slice(0, MAX_SESSIONS)));
}

function sessionTitleFromQuery(query) {
  const t = query.trim();
  return t.length > 48 ? `${t.slice(0, 45)}…` : t;
}

function formatTime(ts) {
  const d = new Date(ts);
  const now = new Date();
  const diffMs = now - d;
  const diffMin = Math.floor(diffMs / 60000);

  if (diffMin < 1) return "Agora";
  if (diffMin < 60) return `Há ${diffMin} min`;
  if (d.toDateString() === now.toDateString()) {
    return d.toLocaleTimeString("pt-PT", { hour: "2-digit", minute: "2-digit" });
  }
  return d.toLocaleDateString("pt-PT", { day: "2-digit", month: "short" });
}

function formatSource(source) {
  return SOURCE_LABELS[source] || source || "Desconhecido";
}

function storeInitials(name) {
  const words = String(name || "L").trim().split(/\s+/).filter(Boolean);
  if (words.length >= 2) return (words[0][0] + words[1][0]).toUpperCase();
  return (words[0]?.slice(0, 2) || "L").toUpperCase();
}

function domainFromUrl(url) {
  try {
    return new URL(url).hostname.replace(/^www\./, "");
  } catch {
    return "Review";
  }
}

function loadingHtml() {
  return `<p>A pesquisar<span class="typing-dots" aria-hidden="true"><span></span><span></span><span></span></span></p>`;
}

function renderSessionList() {
  const sessions = loadSessions();
  sessionListEl.innerHTML = "";
  sessionCountEl.textContent = String(sessions.length);

  if (sessions.length === 0) {
    sessionEmptyEl.classList.remove("hidden");
    return;
  }

  sessionEmptyEl.classList.add("hidden");

  for (const session of sessions) {
    const li = document.createElement("li");
    li.className = "session-item";
    if (activeSession && session.id === activeSession.id) {
      li.classList.add("is-active");
    }

    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "session-item__btn";
    btn.title = session.title;
    btn.innerHTML = `
      <span class="session-item__title">${escapeHtml(session.title)}</span>
      <span class="session-item__time">${escapeHtml(formatTime(session.updatedAt))}</span>
    `;
    btn.addEventListener("click", () => {
      openSession(session.id);
      closeSidebar();
    });

    const del = document.createElement("button");
    del.type = "button";
    del.className = "session-item__delete";
    del.title = "Apagar conversa";
    del.textContent = "×";
    del.addEventListener("click", (e) => {
      e.stopPropagation();
      deleteSession(session.id);
    });

    li.append(btn, del);
    sessionListEl.appendChild(li);
  }
}

function upsertSession(session) {
  const sessions = loadSessions().filter((s) => s.id !== session.id);
  sessions.unshift(session);
  saveSessions(sessions);
  renderSessionList();
}

function deleteSession(id) {
  const sessions = loadSessions().filter((s) => s.id !== id);
  saveSessions(sessions);
  if (activeSession && activeSession.id === id) {
    createNewSession();
  } else {
    renderSessionList();
  }
}

function createNewSession() {
  activeSession = {
    id: crypto.randomUUID(),
    title: "Nova conversa",
    updatedAt: Date.now(),
    messages: [],
  };
  chatTitleEl.textContent = "Nova conversa";
  chatSubtitleEl.textContent = "Pergunta sobre produtos, comparações ou reviews";
  renderChat();
  renderSessionList();
  queryEl.focus();
}

function openSession(id) {
  const session = loadSessions().find((s) => s.id === id);
  if (!session) return;
  activeSession = structuredClone(session);
  chatTitleEl.textContent = session.title;
  chatSubtitleEl.textContent = `Actualizada ${formatTime(session.updatedAt)}`;
  renderChat();
  renderSessionList();
}

function persistActiveSession() {
  if (!activeSession) return;
  activeSession.updatedAt = Date.now();
  upsertSession(activeSession);
  chatSubtitleEl.textContent = `Actualizada ${formatTime(activeSession.updatedAt)}`;
}

function toggleWelcome() {
  const hasMessages = activeSession && activeSession.messages.length > 0;
  welcomeEl.classList.toggle("hidden", hasMessages);
}

function openSidebar() {
  sidebarEl.classList.add("is-open");
  sidebarBackdrop.classList.remove("hidden");
}

function closeSidebar() {
  sidebarEl.classList.remove("is-open");
  sidebarBackdrop.classList.add("hidden");
}

async function checkApiStatus() {
  const textEl = apiStatusEl.querySelector(".status-pill__text");
  try {
    const res = await fetch(`${getApiBase()}/health`, { signal: AbortSignal.timeout(3000) });
    if (res.ok) {
      apiStatusEl.className = "status-pill status-pill--ok";
      textEl.textContent = "Online";
    } else {
      throw new Error("not ok");
    }
  } catch {
    apiStatusEl.className = "status-pill status-pill--error";
    textEl.textContent = "Offline";
  }
}

function escapeHtml(str) {
  return String(str)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function escapeAttr(str) {
  return escapeHtml(str).replaceAll("'", "&#39;");
}

function initMarkdown() {
  if (typeof marked === "undefined") return;
  marked.setOptions({ breaks: true, gfm: true });
}

function formatResponse(text) {
  const raw = (text || "").trim();
  if (!raw) return '<p class="text-muted">(sem resposta)</p>';

  if (typeof marked !== "undefined") {
    let html = marked.parse(raw);
    if (typeof DOMPurify !== "undefined") {
      html = DOMPurify.sanitize(html, { ADD_ATTR: ["target", "rel"] });
    }
    const wrap = document.createElement("div");
    wrap.innerHTML = html;
    wrap.querySelectorAll("a").forEach((a) => {
      a.target = "_blank";
      a.rel = "noopener noreferrer";
    });
    return wrap.innerHTML;
  }

  return `<p>${escapeHtml(raw)}</p>`;
}

function parsePrice(priceStr) {
  if (!priceStr) return { amount: "—", suffix: "" };
  const match = String(priceStr).match(/^([\d.,]+)\s*(.*)$/);
  if (!match) return { amount: priceStr, suffix: "" };
  return { amount: match[1], suffix: match[2] || "EUR" };
}

function buildUserMessageEl(text) {
  const fragment = userTpl.content.cloneNode(true);
  fragment.querySelector(".msg__bubble").textContent = text;
  return fragment;
}

function buildAgentMessageEl(data, { loading = false } = {}) {
  const fragment = agentTpl.content.cloneNode(true);
  const article = fragment.querySelector(".msg");
  const bubble = article.querySelector(".msg__bubble--response");

  if (loading) {
    article.classList.add("msg--loading");
    bubble.innerHTML = loadingHtml();
    return { article, bubble };
  }

  if (data.error) {
    article.classList.add("msg--error");
    bubble.innerHTML = `<p>${escapeHtml(data.error)}</p>`;
    return { article, bubble };
  }

  bubble.innerHTML = formatResponse(data.response || "(sem resposta)");

  const sourceBadge = fragment.querySelector(".badge--source");
  sourceBadge.textContent = formatSource(data.source);

  const latencyBadge = fragment.querySelector(".badge--latency");
  if (data.latency_ms != null) {
    latencyBadge.textContent = `${data.latency_ms} ms`;
    latencyBadge.classList.remove("hidden");
  }

  const reviewsBadge = fragment.querySelector(".badge--reviews");
  if (data.has_reviews) {
    const n = (data.reviews || []).length;
    reviewsBadge.textContent = n > 0 ? `${n} reviews` : "Reviews";
    reviewsBadge.classList.remove("hidden");
  }

  renderLogsInNode(fragment, data.steps || [], false);
  renderAffiliatesInNode(fragment, data.affiliate_links || []);
  renderReviewsInNode(fragment, data.reviews || []);

  return { article, bubble };
}

function renderLogsInNode(node, messages) {
  const section = node.querySelector(".msg__logs");
  const list = section.querySelector(".msg__logs-list");

  if (!messages.length) {
    section.classList.add("hidden");
    return;
  }

  section.classList.remove("hidden");
  list.innerHTML = "";
  for (const message of messages) {
    const li = document.createElement("li");
    li.className = "is-done";
    li.textContent = message;
    list.appendChild(li);
  }
}

function appendLogToArticle(article, message) {
  const section = article.querySelector(".msg__logs");
  const list = section.querySelector(".msg__logs-list");
  section.classList.remove("hidden");
  section.open = true;

  for (const item of list.querySelectorAll("li.is-active")) {
    item.classList.remove("is-active");
    item.classList.add("is-done");
  }

  const li = document.createElement("li");
  li.className = "is-active";
  li.textContent = message;
  list.appendChild(li);
  chatEl.scrollTop = chatEl.scrollHeight;
}

function renderAffiliatesInNode(node, links) {
  const section = node.querySelector(".affiliates");
  const list = section.querySelector(".affiliates__list");
  const countEl = section.querySelector(".panel__count");
  list.innerHTML = "";

  if (!links.length) {
    section.classList.add("hidden");
    return;
  }

  section.classList.remove("hidden");
  countEl.textContent = String(links.length);

  for (const link of links.slice(0, 10)) {
    const li = document.createElement("li");
    li.className = "affiliate-card";
    const name = link.product_name || link.title || "Produto";
    const store = link.store_name || link.store || "Loja";
    const url = link.url || link.affiliate_url || "#";
    const { amount, suffix } = parsePrice(link.price || "");
    const initials = storeInitials(store);

    li.innerHTML = `
      <div class="affiliate-card__top">
        <div class="affiliate-card__store-icon">${escapeHtml(initials)}</div>
        <div class="affiliate-card__info">
          <div class="affiliate-card__name">${escapeHtml(name)}</div>
          <div class="affiliate-card__store">${escapeHtml(store)}</div>
        </div>
      </div>
      <div class="affiliate-card__footer">
        <div class="affiliate-card__price">${escapeHtml(amount)}${suffix ? `<small>${escapeHtml(suffix)}</small>` : ""}</div>
        <div class="affiliate-card__cta">
          <a href="${escapeAttr(url)}" target="_blank" rel="noopener noreferrer">Comprar</a>
        </div>
      </div>
    `;
    list.appendChild(li);
  }
}

function renderReviewsInNode(node, reviews) {
  const section = node.querySelector(".reviews");
  const list = section.querySelector(".reviews__list");
  const countEl = section.querySelector(".panel__count");
  list.innerHTML = "";

  if (!reviews.length) {
    section.classList.add("hidden");
    return;
  }

  section.classList.remove("hidden");
  countEl.textContent = String(reviews.length);

  for (const review of reviews.slice(0, 5)) {
    const li = document.createElement("li");
    li.className = "review-card";
    const title = review.title || "Review";
    const url = review.url || "#";
    const domain = domainFromUrl(url);
    const snippet = (review.snippet || review.text || "").trim();
    const short = snippet.length > 220 ? `${snippet.slice(0, 217)}…` : snippet;

    li.innerHTML = `
      <div class="review-card__meta">
        <span class="review-card__domain">${escapeHtml(domain)}</span>
      </div>
      <a class="review-card__title" href="${escapeAttr(url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(title)}</a>
      ${short ? `<p class="review-card__snippet">${escapeHtml(short)}</p>` : ""}
    `;
    list.appendChild(li);
  }
}

function renderChat() {
  chatEl.innerHTML = "";
  chatEl.appendChild(welcomeEl);
  toggleWelcome();

  if (!activeSession) return;

  for (const msg of activeSession.messages) {
    if (msg.role === "user") {
      chatEl.appendChild(buildUserMessageEl(msg.text));
    } else {
      chatEl.appendChild(buildAgentMessageEl(msg.data).article);
    }
  }

  chatEl.scrollTop = chatEl.scrollHeight;
}

function setQueryAndFocus(query) {
  queryEl.value = query;
  autoResizeTextarea();
  queryEl.focus();
}

async function askStandard(query, article) {
  const res = await fetch(`${getApiBase()}/ask`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ query }),
  });

  if (!res.ok) {
    const detail = await res.text();
    throw new Error(`HTTP ${res.status}: ${detail.slice(0, 200)}`);
  }

  const data = await res.json();
  return {
    response: data.response,
    source: data.source,
    affiliate_links: data.affiliate_links,
    reviews: data.reviews || [],
    has_reviews: data.has_reviews,
    latency_ms: data.latency_ms,
    steps: data.steps || [],
  };
}

async function askStream(query, article) {
  const res = await fetch(`${getApiBase()}/ask/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ query }),
  });

  if (!res.ok) {
    const detail = await res.text();
    throw new Error(`HTTP ${res.status}: ${detail.slice(0, 200)}`);
  }

  article.classList.remove("msg--loading");
  const bubble = article.querySelector(".msg__bubble--response");
  bubble.innerHTML = "";

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let meta = null;
  const steps = [];
  let streamedText = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split("\n");
    buffer = lines.pop() || "";

    for (const line of lines) {
      if (!line.startsWith("data: ")) continue;
      const payload = line.slice(6).trim();
      if (payload === "[DONE]") continue;

      try {
        const parsed = JSON.parse(payload);
        if (parsed.log) {
          steps.push(parsed.log);
          appendLogToArticle(article, parsed.log);
        } else if (parsed.text) {
          streamedText += parsed.text;
          bubble.innerHTML = formatResponse(streamedText);
          chatEl.scrollTop = chatEl.scrollHeight;
        } else if (parsed.source) {
          meta = parsed;
        }
      } catch {
        // ignore
      }
    }
  }

  if (meta) {
    return {
      response: streamedText,
      source: meta.source,
      affiliate_links: meta.affiliate_links || [],
      reviews: meta.reviews || [],
      has_reviews: meta.has_reviews,
      latency_ms: null,
      steps: meta.steps || steps,
    };
  }

  if (!streamedText) {
    throw new Error("Stream terminou sem conteúdo");
  }

  return {
    response: streamedText,
    source: "unknown",
    affiliate_links: [],
    reviews: [],
    has_reviews: false,
    latency_ms: null,
    steps,
  };
}

async function submitQuery(query) {
  if (!query || !activeSession) return;

  saveApiUrl();
  toggleWelcome();

  if (activeSession.title === "Nova conversa") {
    activeSession.title = sessionTitleFromQuery(query);
    chatTitleEl.textContent = activeSession.title;
  }

  activeSession.messages.push({ role: "user", text: query });
  chatEl.appendChild(buildUserMessageEl(query));
  queryEl.value = "";
  autoResizeTextarea();

  const loadingFragment = agentTpl.content.cloneNode(true);
  const article = loadingFragment.querySelector(".msg");
  article.classList.add("msg--loading");
  article.querySelector(".msg__bubble--response").innerHTML = loadingHtml();
  chatEl.appendChild(article);
  chatEl.scrollTop = chatEl.scrollHeight;

  submitBtn.disabled = true;

  try {
    const data = useStreamEl.checked
      ? await askStream(query, article)
      : await askStandard(query, article);

    const { article: finished } = buildAgentMessageEl(data);
    article.replaceWith(finished);
    activeSession.messages.push({ role: "agent", data });
    persistActiveSession();
  } catch (err) {
    const { article: errArticle } = buildAgentMessageEl({
      error: `Erro ao contactar a API: ${err.message}`,
    });
    article.replaceWith(errArticle);
    activeSession.messages.push({
      role: "agent",
      data: { error: `Erro ao contactar a API: ${err.message}` },
    });
    persistActiveSession();
  } finally {
    submitBtn.disabled = false;
    queryEl.focus();
  }
}

formEl.addEventListener("submit", async (e) => {
  e.preventDefault();
  await submitQuery(queryEl.value.trim());
});

queryEl.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    formEl.requestSubmit();
  }
});

document.querySelectorAll(".suggestion").forEach((btn) => {
  btn.addEventListener("click", () => setQueryAndFocus(btn.dataset.query || ""));
});

function autoResizeTextarea() {
  queryEl.style.height = "auto";
  queryEl.style.height = `${Math.min(queryEl.scrollHeight, 140)}px`;
}

queryEl.addEventListener("input", autoResizeTextarea);

newChatBtn.addEventListener("click", () => {
  createNewSession();
  closeSidebar();
});

sidebarToggle.addEventListener("click", openSidebar);
sidebarBackdrop.addEventListener("click", closeSidebar);
apiUrlEl.addEventListener("change", () => {
  saveApiUrl();
  checkApiStatus();
});

loadApiUrl();
initMarkdown();
createNewSession();
checkApiStatus();
