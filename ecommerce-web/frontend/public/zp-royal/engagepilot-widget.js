(function () {
  "use strict";

  const VERSION = "0.4.1";
  const DEFAULT_ACCENT = "#f2bf6c";
  const DEFAULT_POSITION = "bottom-right";
  const MAX_MESSAGE_LENGTH = 700;
  const DEFAULT_EXCLUDED_PATHS = [
    "/login",
    "/register",
    "/forgot-password",
    "/reset-password",
    "/verify-email",
    "/admin",
  ];

  const QUICK_ACTIONS = [
    { label: "Find products", message: "What products are available?", icon: "search" },
    { label: "Check stock", message: "I want to check product stock.", icon: "box" },
    { label: "My orders", message: "Show me my recent orders.", icon: "bag", requiresCustomer: true },
    { label: "Return policy", message: "What is your return policy?", icon: "shield" },
  ];

  // Trusted, deterministic same-origin navigation. Never use LLM-supplied URLs,
  // arbitrary domains, or message content as a path.
  function requestedStorePage(message) {
    const text = String(message || "").toLowerCase().trim();
    const requestsPage = /\b(open|go to|navigate|take me to|visit|chalo|jana|jao|khol|kholo|dikhao|show me the|le chalo|switch to)\b/.test(text);
    const mentionsPage = /\b(page|section|screen|safha|safhay|par jana|pe jana)\b/.test(text);
    if (!requestsPage && !mentionsPage) return null;
    const routes = [
      { pattern: /\b(wishlist|wish list)\b/, path: "/wishlist", label: "wishlist" },
      { pattern: /\b(returns? page|my returns?|return requests?)\b/, path: "/returns", label: "returns" },
      { pattern: /\b(support|tickets?)\b/, path: "/tickets", label: "support tickets" },
      { pattern: /\b(order history|my orders?|orders? page)\b/, path: "/orders", label: "orders" },
      { pattern: /\b(checkout)\b/, path: "/checkout", label: "checkout" },
      { pattern: /\b(cart|basket)\b/, path: "/cart", label: "cart" },
      { pattern: /\b(products?|catalog|shop|store)\b/, path: "/products", label: "products" },
      { pattern: /\b(home|homepage|main page)\b/, path: "/", label: "home" },
    ];
    return routes.find((route) => route.pattern.test(text)) || null;
  }

  const ICONS = {
    spark: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 2.5l1.4 4.2a4 4 0 0 0 2.5 2.5l4.1 1.4-4.1 1.4a4 4 0 0 0-2.5 2.5L12 18.7l-1.4-4.2A4 4 0 0 0 8.1 12L4 10.6l4.1-1.4a4 4 0 0 0 2.5-2.5L12 2.5Z"/><path d="M19 16.8l.6 1.7c.2.6.7 1.1 1.3 1.3l1.6.6-1.6.5c-.6.2-1.1.7-1.3 1.3L19 24l-.6-1.8a2 2 0 0 0-1.2-1.3l-1.7-.5 1.7-.6c.6-.2 1-.7 1.2-1.3l.6-1.7Z"/></svg>',
    message: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M21 11.5a8.4 8.4 0 0 1-9 8.4 9.5 9.5 0 0 1-3.5-.9L3 21l1.7-5a8.5 8.5 0 1 1 16.3-4.5Z"/></svg>',
    close: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m6 6 12 12M18 6 6 18"/></svg>',
    chevron: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m6 9 6 6 6-6"/></svg>',
    send: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m22 2-7 20-4-9-9-4 20-7Z"/><path d="M22 2 11 13"/></svg>',
    search: '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m20 20-4-4"/></svg>',
    box: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m4 7 8-4 8 4-8 4-8-4Z"/><path d="m4 7 8 4 8-4v10l-8 4-8-4V7Z"/><path d="M12 11v10"/></svg>',
    bag: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 8h14l-1 13H6L5 8Z"/><path d="M9 9V6a3 3 0 0 1 6 0v3"/></svg>',
    shield: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 22s8-3.5 8-10V5l-8-3-8 3v7c0 6.5 8 10 8 10Z"/><path d="m9 12 2 2 4-4"/></svg>',
    wifi: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12.6a10.5 10.5 0 0 1 14 0M8.5 16a5.5 5.5 0 0 1 7 0"/><circle cx="12" cy="19" r="1"/></svg>',
    lock: '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="4" y="10" width="16" height="11" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0v3"/></svg>',
    check: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m5 12 4 4 10-10"/></svg>',
    x: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m6 6 12 12M18 6 6 18"/></svg>',
    arrow: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12h14M13 6l6 6-6 6"/></svg>',
  };

  const template = document.createElement("template");
  template.innerHTML = `
    <style>
      :host {
        --ep-accent: ${DEFAULT_ACCENT};
        --ep-accent-rgb: 198,255,61;
        --ep-ink: #370813;
        --ep-muted: #6c4a46;
        --ep-line: rgba(55,8,19,.09);
        position: fixed;
        z-index: 2147483000;
        font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
        color: var(--ep-ink);
        text-rendering: optimizeLegibility;
        -webkit-font-smoothing: antialiased;
      }

      :host([position="bottom-right"]), :host(:not([position])) { right: 22px; bottom: 22px; }
      :host([position="bottom-left"]) { left: 22px; bottom: 22px; }
      *, *::before, *::after { box-sizing: border-box; }
      button, textarea { font: inherit; }
      button { -webkit-tap-highlight-color: transparent; }
      svg { width: 1em; height: 1em; fill: none; stroke: currentColor; stroke-width: 1.85; stroke-linecap: round; stroke-linejoin: round; }

      .root { position: relative; }
      .launcher-wrap { display: flex; align-items: center; gap: 10px; justify-content: flex-end; }
      :host([position="bottom-left"]) .launcher-wrap { flex-direction: row-reverse; }

      .teaser {
        max-width: 240px;
        border: 1px solid rgba(255,250,242,.78);
        border-radius: 16px;
        padding: 10px 13px;
        background: rgba(255,250,242,.94);
        box-shadow: 0 14px 36px rgba(55,8,19,.14);
        backdrop-filter: blur(18px);
        color: #33382f;
        font-size: 12px;
        font-weight: 650;
        line-height: 1.35;
        opacity: 1;
        transform: translateY(0);
        transition: .2s ease;
      }
      .root.open .teaser { opacity: 0; transform: translateY(5px); pointer-events: none; }

      .launcher {
        position: relative;
        width: 62px;
        height: 62px;
        display: grid;
        place-items: center;
        border: 1px solid rgba(255,250,242,.72);
        border-radius: 21px;
        padding: 0;
        background: radial-gradient(circle at 32% 22%, #fff1d6 0, var(--ep-accent) 37%, #f2bf6c 100%);
        color: #370813;
        box-shadow: 0 18px 42px rgba(55,8,19,.24), 0 8px 24px rgba(var(--ep-accent-rgb),.22), inset 0 1px 0 rgba(255,250,242,.8);
        cursor: pointer;
        transition: transform .2s ease, box-shadow .2s ease;
      }
      .launcher:hover { transform: translateY(-3px) scale(1.02); box-shadow: 0 23px 48px rgba(55,8,19,.28), 0 10px 30px rgba(var(--ep-accent-rgb),.28); }
      .launcher::before, .launcher::after { content: ""; position: absolute; inset: -6px; border: 1px solid rgba(var(--ep-accent-rgb),.25); border-radius: 26px; animation: ep-pulse 2.7s ease-out infinite; }
      .launcher::after { inset: -12px; opacity: .45; animation-delay: .7s; }
      .root.open .launcher::before, .root.open .launcher::after { display: none; }
      .launcher-icon { width: 27px; height: 27px; transition: transform .22s ease, opacity .16s ease; }
      .launcher .close-icon { position: absolute; opacity: 0; transform: scale(.6) rotate(-45deg); }
      .root.open .launcher .message-icon { opacity: 0; transform: scale(.6) rotate(45deg); }
      .root.open .launcher .close-icon { opacity: 1; transform: scale(1) rotate(0); }
      .launcher-badge { position: absolute; top: -5px; right: -4px; min-width: 20px; height: 20px; display: none; place-items: center; border: 2px solid #fffaf2; border-radius: 999px; padding: 0 5px; background: #370813; color: #fffaf2; font-size: 9px; font-weight: 800; }
      .launcher-badge.show { display: grid; }

      .panel {
        position: absolute;
        right: 0;
        bottom: 78px;
        width: min(410px, calc(100vw - 28px));
        height: min(680px, calc(100vh - 116px));
        display: grid;
        grid-template-rows: auto minmax(0,1fr) auto auto;
        overflow: hidden;
        border: 1px solid rgba(255,250,242,.72);
        border-radius: 28px;
        background: linear-gradient(180deg, rgba(255,250,242,.995), rgba(252,242,225,.99));
        box-shadow: 0 35px 90px rgba(55,8,19,.22), 0 10px 30px rgba(55,8,19,.12), inset 0 1px 0 rgba(255,250,242,.9);
        opacity: 0;
        visibility: hidden;
        transform: translateY(18px) scale(.965);
        transform-origin: 92% 100%;
        transition: opacity .22s ease, transform .28s cubic-bezier(.2,.8,.2,1), visibility .22s ease;
      }
      :host([position="bottom-left"]) .panel { left: 0; right: auto; transform-origin: 8% 100%; }
      .root.open .panel { opacity: 1; visibility: visible; transform: translateY(0) scale(1); }

      .header {
        position: relative;
        min-height: 92px;
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 14px;
        overflow: hidden;
        padding: 18px;
        background: radial-gradient(circle at 12% 4%, rgba(var(--ep-accent-rgb),.18), transparent 31%), linear-gradient(135deg,#370813 0%,#570f1f 72%,#370813 100%);
        color: #fffaf2;
      }
      .header::after { content: ""; position: absolute; right: -65px; bottom: -96px; width: 210px; height: 210px; border: 1px solid rgba(var(--ep-accent-rgb),.13); border-radius: 50%; box-shadow: 0 0 0 24px rgba(var(--ep-accent-rgb),.035), 0 0 0 52px rgba(var(--ep-accent-rgb),.025); }
      .identity { position: relative; z-index: 1; display: flex; align-items: center; gap: 12px; min-width: 0; }
      .mark { position: relative; width: 49px; height: 49px; flex: 0 0 auto; display: grid; place-items: center; border: 1px solid rgba(var(--ep-accent-rgb),.22); border-radius: 16px; background: radial-gradient(circle at 35% 25%,#fff1d6,var(--ep-accent) 42%,#f2bf6c 100%); color: #370813; box-shadow: 0 10px 28px rgba(var(--ep-accent-rgb),.15), inset 0 1px 0 rgba(255,250,242,.75); }
      .mark svg { width: 23px; height: 23px; stroke-width: 1.5; }
      .mark::after { content:""; position:absolute; inset:6px; border:1px solid rgba(55,8,19,.13); border-radius:11px; transform:rotate(12deg); }
      .name-row { display: flex; align-items: center; gap: 7px; }
      .name-row strong { font-size: 16px; font-weight: 850; letter-spacing: -.035em; white-space: nowrap; }
      .ai-pill { min-height: 20px; display: inline-flex; align-items: center; border: 1px solid rgba(var(--ep-accent-rgb),.23); border-radius: 999px; padding: 0 7px; background: rgba(var(--ep-accent-rgb),.1); color: var(--ep-accent); font-size: 9px; font-weight: 850; letter-spacing: .08em; }
      .status { margin-top: 5px; display: flex; align-items: center; gap: 6px; color: rgba(255,250,242,.64); font-size: 10px; font-weight: 650; }
      .status-dot { width: 7px; height: 7px; border-radius: 50%; background: var(--ep-accent); box-shadow: 0 0 0 4px rgba(var(--ep-accent-rgb),.1); }
      .minimize { position: relative; z-index: 2; width: 38px; height: 38px; display: grid; place-items: center; border: 1px solid rgba(255,250,242,.11); border-radius: 12px; padding: 0; background: rgba(255,250,242,.07); color: rgba(255,250,242,.9); cursor:pointer; }
      .minimize:hover { background: rgba(255,250,242,.13); }

      .messages { min-height: 0; overflow-y: auto; overscroll-behavior: contain; padding: 15px 15px 19px; scrollbar-width: thin; scrollbar-color: #d7dad1 transparent; }
      .ambient { position: relative; display:flex; align-items:flex-start; justify-content:space-between; gap:12px; overflow:hidden; margin-bottom:18px; border:1px solid #e5e8df; border-radius:18px; padding:14px; background: radial-gradient(circle at 95% 10%,rgba(var(--ep-accent-rgb),.28),transparent 30%),linear-gradient(145deg,#fcf2e1,#fffaf2 68%); }
      .ambient-kicker { display:flex; align-items:center; gap:5px; color:#89481e; font-size:9px; font-weight:850; letter-spacing:.1em; text-transform:uppercase; }
      .ambient strong { display:block; margin-top:5px; font-size:13px; font-weight:820; letter-spacing:-.02em; }
      .ambient p { margin:5px 0 0; color:#6c4a46; font-size:11px; line-height:1.55; }
      .ambient-icon { width:32px; height:32px; flex:0 0 auto; display:grid; place-items:center; border:1px solid rgba(55,8,19,.08); border-radius:11px; background:rgba(255,250,242,.76); color:#f2bf6c; }

      .row { width:100%; display:flex; align-items:flex-end; gap:8px; margin-top:12px; }
      .row.user { justify-content:flex-end; }
      .avatar { width:30px; height:30px; flex:0 0 auto; display:grid; place-items:center; border:1px solid rgba(var(--ep-accent-rgb),.22); border-radius:10px; background:linear-gradient(145deg,#fff1d6,var(--ep-accent)); color:#370813; }
      .avatar svg { width:14px; height:14px; }
      .stack { max-width:82%; display:grid; gap:5px; }
      .user .stack { justify-items:end; }
      .meta { display:flex; align-items:center; gap:5px; padding-left:3px; color:#6c4a46; font-size:9px; font-weight:760; letter-spacing:.035em; text-transform:uppercase; }
      .bubble { border:1px solid #e4e7df; border-radius:17px 17px 17px 5px; padding:10px 12px; background:#fffaf2; box-shadow:0 7px 20px rgba(55,8,19,.045); color:#570f1f; font-size:12px; line-height:1.58; white-space:pre-wrap; overflow-wrap:anywhere; }
      .user .bubble { border-color:#570f1f; border-radius:17px 17px 5px 17px; background:#370813; color:#fffaf2; box-shadow:0 8px 22px rgba(55,8,19,.14); }
      .bubble.welcome { background:linear-gradient(145deg,#fffaf2,#fcf2e1); }

      .action-card { margin-top:5px; overflow:hidden; border:1px solid #dfe4d9; border-radius:16px; background:#fffaf2; box-shadow:0 10px 25px rgba(55,8,19,.05); }
      .action-head { display:flex; align-items:flex-start; gap:9px; padding:11px 12px; background:#fcf2e1; }
      .action-icon { width:28px; height:28px; display:grid; place-items:center; border-radius:9px; background:rgba(var(--ep-accent-rgb),.35); color:#89481e; }
      .action-head strong { display:block; font-size:11px; font-weight:820; }
      .action-head p { margin:3px 0 0; color:#6c4a46; font-size:10px; line-height:1.4; }
      .action-buttons { display:grid; grid-template-columns:1fr 1fr; gap:8px; padding:9px; }
      .action-buttons button { min-height:38px; border-radius:11px; border:1px solid #e2e5dd; background:#fffaf2; color:#383d34; font-size:11px; font-weight:780; cursor:pointer; }
      .action-buttons .confirm { border-color:#370813; background:#370813; color:#fffaf2; }
      .action-buttons button:disabled { opacity:.5; cursor:not-allowed; }

      .typing { display:flex; align-items:center; gap:4px; min-width:54px; min-height:35px; border:1px solid #e4e7df; border-radius:15px 15px 15px 5px; padding:0 12px; background:#fffaf2; }
      .typing span { width:5px; height:5px; border-radius:50%; background:#6c4a46; animation:ep-bounce 1.15s infinite ease-in-out; }
      .typing span:nth-child(2){animation-delay:.13s}.typing span:nth-child(3){animation-delay:.26s}

      .quick { display:flex; gap:7px; overflow-x:auto; padding:10px 12px 9px; border-top:1px solid #eed8bb; scrollbar-width:none; background:rgba(255,250,242,.9); }
      .quick::-webkit-scrollbar { display:none; }
      .quick button { flex:0 0 auto; min-height:34px; display:inline-flex; align-items:center; gap:6px; border:1px solid #e0e4da; border-radius:999px; padding:0 10px; background:#fffaf2; color:#6c4a46; font-size:10px; font-weight:750; cursor:pointer; }
      .quick button:hover { border-color:#c9d0be; transform:translateY(-1px); }
      .quick svg { width:13px; height:13px; color:#89481e; }

      .composer-wrap { padding:0 12px 11px; background:#fffaf2; }
      .composer { display:flex; align-items:flex-end; gap:8px; border:1px solid #dfe3d8; border-radius:17px; padding:7px 7px 7px 12px; background:#fffaf2; box-shadow:inset 0 1px 0 #fffaf2; transition:border-color .18s ease, box-shadow .18s ease; }
      .composer:focus-within { border-color:rgba(var(--ep-accent-rgb),.88); box-shadow:0 0 0 3px rgba(var(--ep-accent-rgb),.14); }
      textarea { width:100%; min-height:36px; max-height:100px; resize:none; border:0; outline:0; padding:8px 0 5px; background:transparent; color:#570f1f; font-size:12px; line-height:1.45; }
      textarea::placeholder { color:#6c4a46; }
      .send { width:39px; height:39px; flex:0 0 auto; display:grid; place-items:center; border:0; border-radius:12px; padding:0; background:#370813; color:#fffaf2; cursor:pointer; transition:transform .18s ease, background .18s ease; }
      .send:hover { transform:translateY(-1px); background:#570f1f; }
      .send:disabled { opacity:.42; cursor:not-allowed; transform:none; }
      .send svg { width:16px; height:16px; }
      .footer { display:flex; align-items:center; justify-content:center; gap:5px; padding:0 12px 10px; background:#fffaf2; color:#6c4a46; font-size:8.5px; font-weight:650; }
      .footer svg { width:10px; height:10px; }
      .error { margin:0 12px 8px; border:1px solid #f1c9c5; border-radius:10px; padding:8px 10px; background:#fcf2e1; color:#a63c32; font-size:10px; line-height:1.4; }

      @keyframes ep-pulse { 0% { transform:scale(.92); opacity:.72; } 70%,100% { transform:scale(1.18); opacity:0; } }
      @keyframes ep-bounce { 0%,60%,100%{ transform:translateY(0); opacity:.55 } 30%{ transform:translateY(-4px); opacity:1 } }

      @media (max-width: 560px) {
        :host, :host([position="bottom-right"]), :host([position="bottom-left"]) { right: 12px; left: auto; bottom: 12px; }
        .teaser { display:none; }
        .launcher { width:58px; height:58px; border-radius:19px; }
        .panel { position:fixed; inset:8px; width:auto; height:auto; max-width:none; border-radius:24px; transform-origin:95% 100%; }
        .root.open .panel { transform:none; }
        .header { min-height:86px; padding:16px; }
        .messages { padding-inline:12px; }
        .stack { max-width:86%; }
      }

      @media (prefers-reduced-motion: reduce) {
        *, *::before, *::after { animation-duration:.01ms !important; animation-iteration-count:1 !important; transition-duration:.01ms !important; scroll-behavior:auto !important; }
      }
    </style>

    <div class="root">
      <section class="panel" role="dialog" aria-label="EngagePilot customer assistant" aria-hidden="true">
        <header class="header">
          <div class="identity">
            <div class="mark">${ICONS.spark}</div>
            <div>
              <div class="name-row"><strong class="brand-name">EngagePilot</strong><span class="ai-pill">AI AGENT</span></div>
              <div class="status"><span class="status-dot"></span><span class="status-text">Ready to help</span></div>
            </div>
          </div>
          <button class="minimize" type="button" aria-label="Minimize EngagePilot">${ICONS.chevron}</button>
        </header>

        <main class="messages" aria-live="polite">
          <div class="ambient">
            <div>
              <div class="ambient-kicker">${ICONS.spark}<span>Shopping copilot</span></div>
              <strong>Ask. Decide. Get it done.</strong>
              <p>Products, stock, policies, orders and store actions — in one conversation.</p>
            </div>
            <span class="ambient-icon">${ICONS.wifi}</span>
          </div>
          <div class="thread"></div>
        </main>

        <div class="quick" aria-label="Quick actions"></div>

        <div>
          <div class="error" hidden></div>
          <div class="composer-wrap">
            <form class="composer">
              <textarea maxlength="${MAX_MESSAGE_LENGTH}" rows="1" aria-label="Message EngagePilot" placeholder="Ask about products, stock, orders…"></textarea>
              <button class="send" type="submit" aria-label="Send message">${ICONS.send}</button>
            </form>
          </div>
          <div class="footer">${ICONS.lock}<span>Powered securely by EngagePilot</span></div>
        </div>
      </section>

      <div class="launcher-wrap">
        <div class="teaser">Ask Zarposh AI ✨</div>
        <button class="launcher" type="button" aria-label="Open EngagePilot" aria-expanded="false">
          <span class="launcher-icon message-icon">${ICONS.message}</span>
          <span class="launcher-icon close-icon">${ICONS.close}</span>
          <span class="launcher-badge">1</span>
        </button>
      </div>
    </div>
  `;

  function makeId(prefix) {
    return `${prefix}-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
  }

  function normalizeUrl(value) {
    return String(value || "").trim().replace(/\/$/, "");
  }

  function parseBoolean(value, fallback) {
    if (value == null || value === "") return fallback;
    return !["0", "false", "no", "off"].includes(String(value).toLowerCase());
  }

  function hexToRgb(hex) {
    const raw = String(hex || "").trim().replace(/^#/, "");
    const normalized = raw.length === 3 ? raw.split("").map((x) => x + x).join("") : raw;
    if (!/^[0-9a-f]{6}$/i.test(normalized)) return [198, 255, 61];
    return [parseInt(normalized.slice(0, 2), 16), parseInt(normalized.slice(2, 4), 16), parseInt(normalized.slice(4, 6), 16)];
  }

  function safeText(value, fallback) {
    const normalized = String(value == null ? "" : value).trim();
    return normalized || fallback;
  }

  class EngagePilotWidget extends HTMLElement {
    static get observedAttributes() {
      return [
        "accent", "brand-name", "position", "customer-name", "bridge-url",
        "connection-id", "identity-bridge-url", "auth-token-storage-key",
        "refresh-token-storage-key", "authenticated-user-storage-key",
        "auth-refresh-url", "exclude-paths", "debug", "demo"
      ];
    }

    constructor() {
      super();
      this.attachShadow({ mode: "open" });
      this.shadowRoot.appendChild(template.content.cloneNode(true));
      this.messages = [];
      this.pendingAction = null;
      this.isSending = false;
      this.sessionToken = null;
      this.sessionId = null;
      this.identityMode = "unknown";
      this.sessionExpiresAt = null;
      this.boundMerchantAccessToken = null;
      this.lastIdentityError = null;
      this.identitySyncPromise = null;
      this.publicConfig = null;
      this.quickActions = QUICK_ACTIONS.slice();
      this.publicWelcomeMessage = null;
      this.boundOutsideKey = this.onDocumentKeydown.bind(this);
      this.boundNavigationChange = this.onNavigationChange.bind(this);
      this.boundWindowFocus = this.onWindowFocus.bind(this);
      this.boundStorageChange = this.onStorageChange.bind(this);
    }

    connectedCallback() {
      this.cacheElements();
      this.applyConfiguration();
      this.bindEvents();
      this.updateRouteVisibility();
      window.addEventListener("keydown", this.boundOutsideKey);
      window.addEventListener("popstate", this.boundNavigationChange);
      window.addEventListener("hashchange", this.boundNavigationChange);
      window.addEventListener("engagepilot:navigation", this.boundNavigationChange);
      window.addEventListener("focus", this.boundWindowFocus);
      window.addEventListener("storage", this.boundStorageChange);

      this.loadPublicConfiguration()
        .catch(() => null)
        .finally(async () => {
          await this.syncIdentity({ allowRefresh: true }).catch(() => false);
          this.renderQuickActions();
          if (!this.messages.length) {
            this.addMessage({ role: "assistant", type: "welcome", text: this.welcomeText() });
          }
          this.dispatchEvent(new CustomEvent("engagepilot:ready", { detail: { version: VERSION }, bubbles: true, composed: true }));
        });
    }

    disconnectedCallback() {
      window.removeEventListener("keydown", this.boundOutsideKey);
      window.removeEventListener("popstate", this.boundNavigationChange);
      window.removeEventListener("hashchange", this.boundNavigationChange);
      window.removeEventListener("engagepilot:navigation", this.boundNavigationChange);
      window.removeEventListener("focus", this.boundWindowFocus);
      window.removeEventListener("storage", this.boundStorageChange);
    }

    attributeChangedCallback(name) {
      if (!this.isConnected) return;
      this.applyConfiguration();
      if (name === "exclude-paths") this.updateRouteVisibility();
    }

    cacheElements() {
      const $ = (selector) => this.shadowRoot.querySelector(selector);
      this.root = $(".root");
      this.panel = $(".panel");
      this.launcher = $(".launcher");
      this.minimize = $(".minimize");
      this.thread = $(".thread");
      this.messagesEl = $(".messages");
      this.quickEl = $(".quick");
      this.form = $(".composer");
      this.textarea = $("textarea");
      this.sendButton = $(".send");
      this.errorEl = $(".error");
      this.brandEl = $(".brand-name");
      this.statusEl = $(".status-text");
    }

    applyConfiguration() {
      const accent = safeText(this.getAttribute("accent"), DEFAULT_ACCENT);
      const rgb = hexToRgb(accent);
      this.style.setProperty("--ep-accent", accent);
      this.style.setProperty("--ep-accent-rgb", rgb.join(","));
      if (this.brandEl) this.brandEl.textContent = safeText(this.getAttribute("brand-name"), "EngagePilot");
    }

    bindEvents() {
      this.launcher.addEventListener("click", () => this.toggle());
      this.minimize.addEventListener("click", () => this.close());
      this.form.addEventListener("submit", (event) => {
        event.preventDefault();
        this.submit(this.textarea.value);
      });
      this.textarea.addEventListener("input", () => this.autoResize());
      this.textarea.addEventListener("keydown", (event) => {
        if (event.key === "Enter" && !event.shiftKey) {
          event.preventDefault();
          this.submit(this.textarea.value);
        }
      });
    }

    onDocumentKeydown(event) {
      if (event.key === "Escape" && this.root && this.root.classList.contains("open")) this.close();
    }

    onNavigationChange() {
      this.updateRouteVisibility();
      if (!this.isExcludedCurrentPath()) {
        this.syncIdentity({ allowRefresh: true }).catch(() => false);
      }
    }

    onWindowFocus() {
      if (!this.isExcludedCurrentPath()) {
        this.syncIdentity({ allowRefresh: true }).catch(() => false);
      }
    }

    onStorageChange(event) {
      const accessKey = this.authTokenStorageKey();
      const refreshKey = this.refreshTokenStorageKey();
      if (!event || event.key == null || event.key === accessKey || event.key === refreshKey) {
        this.syncIdentity({ allowRefresh: true, force: true }).catch(() => false);
      }
    }

    excludedPaths() {
      const configured = safeText(this.getAttribute("exclude-paths"), "");
      const values = configured
        ? configured.split(",").map((value) => value.trim()).filter(Boolean)
        : DEFAULT_EXCLUDED_PATHS;
      return values.map((value) => value.startsWith("/") ? value : `/${value}`);
    }

    isExcludedCurrentPath() {
      const pathname = String(window.location.pathname || "/");
      return this.excludedPaths().some((path) => {
        if (path === "/") return pathname === "/";
        return pathname === path || pathname.startsWith(`${path}/`);
      });
    }

    updateRouteVisibility() {
      const hidden = this.isExcludedCurrentPath();
      this.style.display = hidden ? "none" : "";
      if (hidden && this.root?.classList.contains("open")) this.close();
    }

    debugEnabled() {
      return parseBoolean(this.getAttribute("debug"), false);
    }

    debugLog(...args) {
      if (this.debugEnabled() && typeof console !== "undefined") {
        console.info("[EngagePilot Widget]", ...args);
      }
    }

    authTokenStorageKey() {
      return safeText(this.getAttribute("auth-token-storage-key"), "access_token");
    }

    refreshTokenStorageKey() {
      return safeText(this.getAttribute("refresh-token-storage-key"), "refresh_token");
    }

    authenticatedUserStorageKey() {
      return safeText(this.getAttribute("authenticated-user-storage-key"), "authenticated_user");
    }

    storageGet(key) {
      if (!key) return null;
      try {
        return window.localStorage.getItem(key);
      } catch (_) {
        return null;
      }
    }

    storageSet(key, value) {
      if (!key || value == null || value === "") return;
      try {
        window.localStorage.setItem(key, String(value));
      } catch (_) { /* storage may be unavailable */ }
    }

    merchantAccessToken() {
      return this.storageGet(this.authTokenStorageKey());
    }

    merchantRefreshToken() {
      return this.storageGet(this.refreshTokenStorageKey());
    }

    sessionIsExpired() {
      if (!this.sessionExpiresAt) return false;
      const timestamp = Date.parse(this.sessionExpiresAt);
      if (!Number.isFinite(timestamp)) return false;
      return timestamp <= Date.now() + 30000;
    }

    setIdentityStatus(text) {
      if (this.statusEl) this.statusEl.textContent = text;
    }

    clearEngagePilotSession({ reason = "session_reset" } = {}) {
      this.debugLog("Clearing session", reason);
      this.sessionToken = null;
      this.sessionId = null;
      this.sessionExpiresAt = null;
      this.boundMerchantAccessToken = null;
      this.identityMode = "unknown";
      this.renderQuickActions();
    }

    recordIdentityError(message, statusCode = null) {
      const safeMessage = safeText(message, "Customer identity could not be synchronized.");
      this.lastIdentityError = { message: safeMessage, statusCode, at: new Date().toISOString() };
      this.debugLog("Identity sync failed", { statusCode, message: safeMessage });
      this.setIdentityStatus(this.merchantAccessToken() ? "Account sync needed" : "Ready to help");
      this.dispatchEvent(new CustomEvent("engagepilot:identity-error", {
        detail: { statusCode, message: safeMessage },
        bubbles: true,
        composed: true,
      }));
    }

    applySessionPayload(payload, fallbackMode = "guest", merchantAccessToken = null) {
      const normalized = payload && typeof payload === "object" ? payload : {};
      const sessionToken = normalized.customer_session_token || normalized.session_token || null;
      const sessionId = normalized.session_id || normalized.conversation_id || null;
      if (!sessionToken || !sessionId) return false;

      this.sessionToken = sessionToken;
      this.sessionId = sessionId;
      this.sessionExpiresAt = normalized.expires_at || null;
      this.identityMode = normalized.identity_mode || fallbackMode;
      this.lastIdentityError = null;
      this.boundMerchantAccessToken = this.identityMode === "verified"
        ? (merchantAccessToken || this.merchantAccessToken())
        : null;

      const customer = normalized.customer;
      if (this.identityMode === "verified" && customer && typeof customer === "object") {
        const customerName = safeText(customer.name, "");
        if (customerName && !this.hasAttribute("customer-name")) this.setAttribute("customer-name", customerName);
      }

      this.setIdentityStatus(this.identityMode === "verified" ? "Signed in · ready to help" : "Ready to help");
      this.renderQuickActions();
      this.dispatchEvent(new CustomEvent("engagepilot:identity", {
        detail: { identityMode: this.identityMode, sessionId: this.sessionId },
        bubbles: true,
        composed: true,
      }));
      return true;
    }

    async refreshMerchantAccessToken() {
      const refreshUrl = String(this.getAttribute("auth-refresh-url") || "").trim();
      const refreshToken = this.merchantRefreshToken();
      if (!refreshUrl || !refreshToken) return null;

      const response = await fetch(refreshUrl, {
        method: "POST",
        credentials: "omit",
        headers: {
          "Content-Type": "application/json",
          "Accept": "application/json",
        },
        body: JSON.stringify({ refresh: refreshToken }),
      });

      if (!response.ok) {
        this.debugLog("Merchant token refresh rejected", response.status);
        return null;
      }

      const payload = await response.json();
      const access = safeText(payload.access, "");
      if (!access) return null;

      this.storageSet(this.authTokenStorageKey(), access);
      if (payload.refresh) this.storageSet(this.refreshTokenStorageKey(), payload.refresh);
      if (payload.user && typeof payload.user === "object") {
        this.storageSet(this.authenticatedUserStorageKey(), JSON.stringify(payload.user));
      }
      return access;
    }

    async requestVerifiedSession(accessToken) {
      const rawIdentityBridgeUrl = String(this.getAttribute("identity-bridge-url") || "").trim();
      if (!rawIdentityBridgeUrl || !accessToken) return { ok: false, unavailable: true };
      const identityEndpoint = `${rawIdentityBridgeUrl.replace(/\/+$/, "")}/`;

      const response = await fetch(identityEndpoint, {
        method: "POST",
        credentials: "omit",
        headers: {
          "Content-Type": "application/json",
          "Accept": "application/json",
          "Authorization": `Bearer ${accessToken}`,
        },
        body: JSON.stringify({
          preferred_language: "auto",
          page: { url: location.href, title: document.title },
        }),
      });

      if (response.ok) {
        return { ok: true, payload: await response.json() };
      }

      let detail = "Customer identity bridge rejected the session request.";
      try {
        const payload = await response.json();
        detail = payload.detail || payload.message || detail;
      } catch (_) { /* keep safe default */ }
      return { ok: false, status: response.status, detail };
    }

    async tryVerifiedSession({ allowRefresh = true, force = false } = {}) {
      const identityBridgeUrl = String(this.getAttribute("identity-bridge-url") || "").trim();
      if (!identityBridgeUrl) return false;

      let accessToken = this.merchantAccessToken();

      if (!accessToken) {
        if (this.identityMode === "verified") this.clearEngagePilotSession({ reason: "merchant_logged_out" });
        this.setIdentityStatus("Ready to help");
        return false;
      }

      const tokenChanged = Boolean(
        this.boundMerchantAccessToken && this.boundMerchantAccessToken !== accessToken
      );

      if (
        !force
        && this.identityMode === "verified"
        && this.sessionToken
        && this.sessionId
        && !this.sessionIsExpired()
        && !tokenChanged
      ) {
        return true;
      }

      if (this.identityMode === "verified" && (this.sessionIsExpired() || tokenChanged || force)) {
        this.clearEngagePilotSession({ reason: tokenChanged ? "merchant_token_changed" : "verified_session_refresh" });
      }

      let result = await this.requestVerifiedSession(accessToken);

      if (!result.ok && result.status === 401 && allowRefresh) {
        const refreshedAccessToken = await this.refreshMerchantAccessToken().catch(() => null);
        if (refreshedAccessToken) {
          accessToken = refreshedAccessToken;
          result = await this.requestVerifiedSession(accessToken);
        }
      }

      if (!result.ok) {
        if (!result.unavailable) this.recordIdentityError(result.detail, result.status || null);
        return false;
      }

      return this.applySessionPayload(result.payload, "verified", accessToken);
    }

    async syncIdentity(options = {}) {
      if (this.identitySyncPromise) return this.identitySyncPromise;
      this.identitySyncPromise = this.tryVerifiedSession(options)
        .finally(() => { this.identitySyncPromise = null; });
      return this.identitySyncPromise;
    }

    welcomeText() {
      const name = safeText(this.getAttribute("customer-name"), "");
      if (this.publicWelcomeMessage) return this.publicWelcomeMessage;
      return name
        ? `Hi ${name} 👋 I’m EngagePilot. I can help you find products, check live stock, understand store policies, and help with your orders.`
        : "Hi 👋 I’m EngagePilot. I can help you discover products, check live stock, answer store questions, and guide you through store actions.";
    }

    async loadPublicConfiguration() {
      const bridgeUrl = normalizeUrl(this.getAttribute("bridge-url"));
      const connectionId = safeText(this.getAttribute("connection-id"), "");
      const demo = parseBoolean(this.getAttribute("demo"), !bridgeUrl);
      if (!bridgeUrl || !connectionId || demo) return;

      const response = await fetch(`${bridgeUrl}/config/${encodeURIComponent(connectionId)}`, {
        method: "GET",
        credentials: "omit",
        headers: { "Accept": "application/json" },
      });
      if (!response.ok) return;

      const config = await response.json();
      this.publicConfig = config;
      this.publicWelcomeMessage = safeText(config.welcome_message, "") || null;

      if (!this.hasAttribute("brand-name") && config.brand_name) {
        this.setAttribute("brand-name", String(config.brand_name));
      }
      if (!this.hasAttribute("accent") && config.accent) {
        this.setAttribute("accent", String(config.accent));
      }
      if (!this.hasAttribute("position") && (config.position === "bottom-left" || config.position === "bottom-right")) {
        this.setAttribute("position", config.position);
      }

      if (Array.isArray(config.quick_actions) && config.quick_actions.length) {
        this.quickActions = config.quick_actions
          .filter((action) => action && action.label && action.prompt)
          .slice(0, 7)
          .map((action) => ({
            label: String(action.label),
            message: String(action.prompt),
            icon: "spark",
          }));

        if (config.authenticated_customer_capabilities === true) {
          this.quickActions.push({
            label: "My orders",
            message: "Show me my recent orders.",
            icon: "bag",
            requiresCustomer: true,
          });
        }
      }

      this.applyConfiguration();
    }

    open() {
      if (this.isExcludedCurrentPath()) return;
      this.syncIdentity({ allowRefresh: true }).catch(() => false);
      this.root.classList.add("open");
      this.panel.setAttribute("aria-hidden", "false");
      this.launcher.setAttribute("aria-expanded", "true");
      setTimeout(() => this.textarea.focus(), 120);
      this.dispatchEvent(new CustomEvent("engagepilot:open", { bubbles: true, composed: true }));
    }

    close() {
      this.root.classList.remove("open");
      this.panel.setAttribute("aria-hidden", "true");
      this.launcher.setAttribute("aria-expanded", "false");
      this.dispatchEvent(new CustomEvent("engagepilot:close", { bubbles: true, composed: true }));
    }

    toggle() {
      this.root.classList.contains("open") ? this.close() : this.open();
    }

    renderQuickActions() {
      this.quickEl.textContent = "";
      (this.quickActions || QUICK_ACTIONS).forEach((action) => {
        if (action.requiresCustomer && this.identityMode !== "verified") return;
        const button = document.createElement("button");
        button.type = "button";
        button.innerHTML = `${ICONS[action.icon] || ICONS.spark}<span>${action.label}</span>`;
        button.addEventListener("click", () => this.submit(action.message));
        this.quickEl.appendChild(button);
      });
    }

    autoResize() {
      this.textarea.style.height = "auto";
      this.textarea.style.height = `${Math.min(this.textarea.scrollHeight, 100)}px`;
    }

    setError(message) {
      const text = String(message || "").trim();
      this.errorEl.hidden = !text;
      this.errorEl.textContent = text;
    }

    addMessage(message) {
      const item = {
        id: message.id || makeId(message.role || "message"),
        role: message.role || "assistant",
        type: message.type || "text",
        text: String(message.text || ""),
        capabilityKey: message.capabilityKey || null,
        route: message.route || null,
        action: message.action || null,
      };
      this.messages.push(item);
      this.renderMessage(item);
      this.scrollToBottom();
      return item;
    }

    renderMessage(message) {
      const row = document.createElement("div");
      row.className = `row ${message.role === "user" ? "user" : "assistant"}`;
      row.dataset.messageId = message.id;

      if (message.role !== "user") {
        const avatar = document.createElement("span");
        avatar.className = "avatar";
        avatar.innerHTML = ICONS.spark;
        row.appendChild(avatar);
      }

      const stack = document.createElement("div");
      stack.className = "stack";

      if (message.capabilityKey) {
        const meta = document.createElement("div");
        meta.className = "meta";
        meta.innerHTML = `${ICONS.spark}<span>${message.capabilityKey.replaceAll("_", " ").replaceAll(".", " · ")}</span>`;
        stack.appendChild(meta);
      }

      const bubble = document.createElement("div");
      bubble.className = `bubble${message.type === "welcome" ? " welcome" : ""}`;
      bubble.textContent = message.text;
      stack.appendChild(bubble);

      if (message.type === "confirmation" && message.action) {
        stack.appendChild(this.createConfirmationCard(message));
      }

      row.appendChild(stack);
      this.thread.appendChild(row);
    }

    createConfirmationCard(message) {
      const card = document.createElement("div");
      card.className = "action-card";
      card.innerHTML = `
        <div class="action-head">
          <span class="action-icon">${ICONS.shield}</span>
          <div><strong>Confirm this action</strong><p>${safeText(message.action.summary, "Review the requested store action before continuing.")}</p></div>
        </div>
        <div class="action-buttons">
          <button type="button" class="cancel">Cancel</button>
          <button type="button" class="confirm">Confirm</button>
        </div>`;

      const confirm = card.querySelector(".confirm");
      const cancel = card.querySelector(".cancel");
      const disable = () => { confirm.disabled = true; cancel.disabled = true; };
      confirm.addEventListener("click", async () => {
        disable();
        await this.resolveAction(message.action, "confirm");
      });
      cancel.addEventListener("click", async () => {
        disable();
        await this.resolveAction(message.action, "cancel");
      });
      return card;
    }

    showTyping() {
      if (this.shadowRoot.querySelector(".typing-row")) return;
      const row = document.createElement("div");
      row.className = "row assistant typing-row";
      row.innerHTML = `<span class="avatar">${ICONS.spark}</span><div class="typing"><span></span><span></span><span></span></div>`;
      this.thread.appendChild(row);
      this.scrollToBottom();
    }

    hideTyping() {
      this.shadowRoot.querySelector(".typing-row")?.remove();
    }

    scrollToBottom() {
      requestAnimationFrame(() => {
        this.messagesEl.scrollTop = this.messagesEl.scrollHeight;
      });
    }

    async submit(rawText) {
      const text = String(rawText || "").trim();
      if (!text || this.isSending) return;
      if (text.length > MAX_MESSAGE_LENGTH) {
        this.setError(`Keep your message under ${MAX_MESSAGE_LENGTH} characters.`);
        return;
      }

      this.setError("");
      this.textarea.value = "";
      this.autoResize();
      this.addMessage({ role: "user", type: "text", text });
      this.isSending = true;
      this.sendButton.disabled = true;
      this.showTyping();

      this.dispatchEvent(new CustomEvent("engagepilot:message", {
        detail: { message: text, connectionId: this.getAttribute("connection-id") || null },
        bubbles: true,
        composed: true,
      }));

      const destination = requestedStorePage(text);
      if (destination) {
        this.hideTyping();
        this.isSending = false;
        this.sendButton.disabled = false;
        this.addMessage({ role: "assistant", type: "text", text: `Opening the ${destination.label} page.` });
        if (location.pathname !== destination.path) {
          window.location.assign(new URL(destination.path, location.origin).href);
        } else {
          this.textarea.focus();
        }
        return;
      }

      try {
        const response = await this.sendToBridge(text);
        this.hideTyping();
        this.consumeResponse(response);
      } catch (error) {
        this.hideTyping();
        this.setError(error instanceof Error ? error.message : "EngagePilot could not process that request.");
      } finally {
        this.isSending = false;
        this.sendButton.disabled = false;
        this.textarea.focus();
      }
    }

    async ensureSession({ force = false } = {}) {
      if (await this.syncIdentity({ allowRefresh: true, force })) return;

      if (this.identityMode === "verified" && !this.merchantAccessToken()) {
        this.clearEngagePilotSession({ reason: "merchant_auth_missing" });
      }

      if (!force && this.sessionToken && this.sessionId && !this.sessionIsExpired()) return;
      if (this.sessionIsExpired()) this.clearEngagePilotSession({ reason: "widget_session_expired" });

      const bridgeUrl = normalizeUrl(this.getAttribute("bridge-url"));
      if (!bridgeUrl) return;

      const response = await fetch(`${bridgeUrl}/session`, {
        method: "POST",
        credentials: "omit",
        headers: { "Content-Type": "application/json", "Accept": "application/json" },
        body: JSON.stringify({ connection_id: this.getAttribute("connection-id") || null, page: { url: location.href, title: document.title } }),
      });
      if (!response.ok) throw new Error("Could not start a secure EngagePilot session.");
      this.applySessionPayload(await response.json(), "guest");
    }

    requiresVerifiedCustomerIntent(message) {
      const normalized = String(message || "").toLowerCase();
      return /\b(cart|basket|my orders?|order status|checkout|cancel my order|mera cart|meri cart|mere orders?|order mera)\b/.test(normalized);
    }

    async performWidgetChatRequest(bridgeUrl, message) {
      const headers = { "Content-Type": "application/json", "Accept": "application/json" };
      if (this.sessionToken) headers["X-EngagePilot-Customer-Token"] = this.sessionToken;
      return fetch(`${bridgeUrl}/chat`, {
        method: "POST",
        credentials: "omit",
        headers,
        body: JSON.stringify({
          connection_id: this.getAttribute("connection-id") || null,
          session_id: this.sessionId,
          message,
          page: { url: location.href, title: document.title },
        }),
      });
    }

    async sendToBridge(message) {
      const bridgeUrl = normalizeUrl(this.getAttribute("bridge-url"));
      const demo = parseBoolean(this.getAttribute("demo"), !bridgeUrl);

      if (demo || !bridgeUrl) return this.demoResponse(message);

      await this.ensureSession();

      if (
        this.identityMode !== "verified"
        && this.requiresVerifiedCustomerIntent(message)
        && this.merchantAccessToken()
        && this.lastIdentityError
      ) {
        throw new Error(
          `Your store account is signed in, but EngagePilot could not sync it (${this.lastIdentityError.statusCode || "identity error"}). Please refresh the page and try again.`
        );
      }

      let response = await this.performWidgetChatRequest(bridgeUrl, message);

      // A short-lived EngagePilot session may expire while the merchant
      // customer remains logged in. Re-bootstrap once and retry safely.
      if (response.status === 401) {
        this.clearEngagePilotSession({ reason: "gateway_session_rejected" });
        await this.ensureSession({ force: true });
        response = await this.performWidgetChatRequest(bridgeUrl, message);
      }

      if (!response.ok) {
        let detail = "The store assistant could not process that request.";
        try {
          const payload = await response.json();
          detail = payload.detail || payload.message || detail;
        } catch (_) { /* keep safe default */ }
        throw new Error(detail);
      }
      return response.json();
    }

    consumeResponse(payload) {
      const normalized = payload && typeof payload === "object" ? payload : {};
      const type = normalized.type || normalized.message_type || (normalized.confirmation_required ? "confirmation" : "text");
      const text = normalized.text || normalized.message || normalized.response || "Done.";
      const capabilityKey = normalized.capability_key || normalized.capabilityKey || null;
      const action = normalized.action || (normalized.confirmation_required ? {
        executionId: normalized.execution_id || null,
        summary: normalized.confirmation_message || text,
      } : null);

      this.addMessage({ role: "assistant", type, text, capabilityKey, route: normalized.route || null, action });
      this.notifyHostStateChange(normalized, capabilityKey);
    }

    notifyHostStateChange(payload, capabilityKey) {
      const cartMutations = new Set([
        "cart.add_item",
        "wishlist.move_to_cart",
        "cart.update_quantity",
        "cart.remove_item",
        "cart.clear",
      ]);

      if (!cartMutations.has(capabilityKey)) return;

      const processingStatus = payload.processing_status || payload.status || null;
      const messageType = payload.message_type || payload.type || null;
      const confirmationRequired = payload.confirmation_required === true;

      if (confirmationRequired) return;
      if (processingStatus && !["completed", "succeeded", "success"].includes(String(processingStatus).toLowerCase())) return;
      if (messageType && !["action_result", "text"].includes(String(messageType).toLowerCase())) return;

      const detail = {
        source: "engagepilot-widget",
        resource: "cart",
        capabilityKey,
        connectionId: this.getAttribute("connection-id") || null,
        conversationId: payload.conversation_id || null,
        agentRunId: payload.agent_run_id || null,
        executionId: payload.execution_id || null,
        timestamp: new Date().toISOString(),
      };

      window.dispatchEvent(new CustomEvent("engagepilot:cart-changed", { detail }));
      window.dispatchEvent(new CustomEvent("engagepilot:state-changed", { detail }));
      this.dispatchEvent(new CustomEvent("engagepilot:cart-changed", {
        detail,
      }));
    }

    async resolveAction(action, decision) {
      const bridgeUrl = normalizeUrl(this.getAttribute("bridge-url"));
      if (!bridgeUrl || parseBoolean(this.getAttribute("demo"), !bridgeUrl)) {
        this.addMessage({ role: "assistant", text: decision === "confirm" ? "Demo confirmation received. Live execution will be enabled when the secure store bridge is connected." : "Action cancelled." });
        return;
      }

      const headers = { "Content-Type": "application/json", "Accept": "application/json" };
      if (this.sessionToken) headers["X-EngagePilot-Customer-Token"] = this.sessionToken;
      const response = await fetch(`${bridgeUrl}/actions/${decision}`, {
        method: "POST",
        credentials: "omit",
        headers,
        body: JSON.stringify({ execution_id: action.executionId || action.execution_id || null, session_id: this.sessionId }),
      });
      if (!response.ok) throw new Error("The action decision could not be processed.");
      this.consumeResponse(await response.json());
    }

    demoResponse(message) {
      const text = message.toLowerCase();
      return new Promise((resolve) => {
        setTimeout(() => {
          if (text.includes("stock")) {
            resolve({ type: "text", route: "tool", capability_key: "inventory.check", text: "Live stock will appear here once this website's secure EngagePilot bridge is connected." });
          } else if (text.includes("order")) {
            resolve({ type: "text", route: "tool", capability_key: "orders.list", text: "Order-aware assistance is ready in the widget UI. Customer identity will be linked through the secure website bridge." });
          } else if (text.includes("return") || text.includes("policy")) {
            resolve({ type: "text", route: "rag", text: "Store policy answers will be grounded in the business Knowledge Base once the live bridge is enabled." });
          } else if (text.includes("cancel") || text.includes("clear")) {
            resolve({ type: "confirmation", route: "tool", capability_key: "store.action", text: "This action needs your confirmation before it runs.", action: { executionId: "demo", summary: "A real action summary will be shown here before execution." } });
          } else {
            resolve({ type: "text", route: "tool", capability_key: "products.search", text: "EngagePilot is ready to search this store's catalog once the secure bridge is connected." });
          }
        }, 650);
      });
    }
  }

  if (!customElements.get("engagepilot-widget")) customElements.define("engagepilot-widget", EngagePilotWidget);

  function installNavigationSignal() {
    if (window.__engagePilotNavigationSignalInstalled) return;
    window.__engagePilotNavigationSignalInstalled = true;
    ["pushState", "replaceState"].forEach((methodName) => {
      const original = window.history[methodName];
      if (typeof original !== "function") return;
      window.history[methodName] = function (...args) {
        const result = original.apply(this, args);
        window.dispatchEvent(new Event("engagepilot:navigation"));
        return result;
      };
    });
  }

  function autoMountFromScript() {
    installNavigationSignal();
    const scripts = Array.from(document.scripts);
    const script = scripts.reverse().find((item) => item.hasAttribute("data-engagepilot") || /engagepilot-widget(?:\.min)?\.js(?:\?|$)/.test(item.src || ""));
    if (!script || script.getAttribute("data-auto-mount") === "false") return;
    if (document.querySelector("engagepilot-widget[data-auto-mounted='true']")) return;

    const mount = () => {
      const widget = document.createElement("engagepilot-widget");
      widget.dataset.autoMounted = "true";
      const mapping = {
        "data-connection-id": "connection-id",
        "data-bridge-url": "bridge-url",
        "data-identity-bridge-url": "identity-bridge-url",
        "data-auth-token-storage-key": "auth-token-storage-key",
        "data-refresh-token-storage-key": "refresh-token-storage-key",
        "data-authenticated-user-storage-key": "authenticated-user-storage-key",
        "data-auth-refresh-url": "auth-refresh-url",
        "data-exclude-paths": "exclude-paths",
        "data-debug": "debug",
        "data-position": "position",
        "data-accent": "accent",
        "data-brand-name": "brand-name",
        "data-customer-name": "customer-name",
        "data-demo": "demo",
      };
      Object.entries(mapping).forEach(([source, target]) => {
        const value = script.getAttribute(source);
        if (value != null) widget.setAttribute(target, value);
      });
      document.body.appendChild(widget);
      window.EngagePilotWidget = {
        version: VERSION,
        element: widget,
        open: () => widget.open(),
        close: () => widget.close(),
        toggle: () => widget.toggle(),
      };
    };

    if (document.body) mount();
    else window.addEventListener("DOMContentLoaded", mount, { once: true });
  }

  autoMountFromScript();
})();

/* Zarposh signature v1 */
;(()=> {
const mark='data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAxMDAgMTAwIj48ZGVmcz48cmFkaWFsR3JhZGllbnQgaWQ9InIiIGN4PSIzNiUiIGN5PSIyNCUiIHI9Ijg0JSI+PHN0b3Agc3RvcC1jb2xvcj0iIzlhMjUzOCIvPjxzdG9wIG9mZnNldD0iMSIgc3RvcC1jb2xvcj0iIzM3MDUxMCIvPjwvcmFkaWFsR3JhZGllbnQ+PGxpbmVhckdyYWRpZW50IGlkPSJnIiB4Mj0iMCIgeTI9IjEiPjxzdG9wIHN0b3AtY29sb3I9IiNmZmYwY2IiLz48c3RvcCBvZmZzZXQ9IjEiIHN0b3AtY29sb3I9IiNlZGI0NTciLz48L2xpbmVhckdyYWRpZW50PjwvZGVmcz48cGF0aCBmaWxsPSJ1cmwoI3IpIiBkPSJNMCAwSDEwMFYxMDBIMFoiLz48Y2lyY2xlIGN4PSI1MCIgY3k9IjUwIiByPSI0NCIgc3Ryb2tlPSIjZWRiZDczIiBzdHJva2Utd2lkdGg9IjEuMiIgZmlsbD0ibm9uZSIvPjxnIGZpbGw9InVybCgjZykiIHRyYW5zZm9ybT0idHJhbnNsYXRlKDEgLTIwNCkgc2NhbGUoLjMzMykiPjxwYXRoIGQ9Ik04MSA3MjhRNzggNjcxIDEzNCA2NzVDMTYwIDY3NiAxOTYgNjg2IDIyOSA2NzVMMTE5IDgxM0MxNTYgODAzIDIwNSA4NDIgMjIyIDc4M1EyMjIgODUzIDE2NSA4NDRDMTI3IDgzNyA4OCA4MjEgNjAgODU2TDE4MiA3MDBDMTU0IDcxMiA5NCA2ODAgODEgNzI4WiIvPjwvZz48cGF0aCBmaWxsPSIjZmZkYThlIiBkPSJNNzMgMjBxMSA5IDkgMTAtOCAxLTkgMTAtMS05LTktMTAgOC0xIDktMTAiLz48L3N2Zz4=',logo='data:image/svg+xml;base64,PHN2ZyB4bWxuczp4bGluaz0iaHR0cDovL3d3dy53My5vcmcvMTk5OS94bGluayIgeG1sbnM9Imh0dHA6Ly93d3cudzMub3JnLzIwMDAvc3ZnIiB2aWV3Qm94PSI1NCA2NTUgMTAxNiAyMjAiIGZpbGw9IiNGRkY3RTgiIGZpbGwtcnVsZT0iZXZlbm9kZCIgcm9sZT0iaW1nIiBhcmlhLWxhYmVsPSJaQVJQT1NIIj4KPHRpdGxlPlpBUlBPU0g8L3RpdGxlPgo8cGF0aCBkPSJNODEgNzI4UTc4IDY3MSAxMzQgNjc1QzE2MCA2NzYgMTk2IDY4NiAyMjkgNjc1TDExOSA4MTNDMTU2IDgwMyAyMDUgODQyIDIyMiA3ODNRMjIyIDg1MyAxNjUgODQ0QzEyNyA4MzcgODggODIxIDYwIDg1NkwxODIgNzAwQzE1NCA3MTIgOTQgNjgwIDgxIDcyOFoiLz4KPHBhdGggZD0iTTIxMyA4MzdDMjMzIDgyNiAyMjYgODA0IDI1MCA3NTFDMjExIDcwMiAyODQgNzAyIDI5MSA2NTlDMjk3IDcwMSAzNzAgNjk2IDMyOSA3NDhDMzUxIDc4MyAzNTEgODIwIDM3MyA4MzZRMzMyIDgzMSAzMDkgODM3QzMyNyA4MjYgMzIyIDc5OSAzMjAgNzc1SDI1NUMyNTAgODAxIDI1MiA4MjkgMjcxIDgzN1EyNDYgODMyIDIxMyA4MzdaTTI1NiA3NjhIMzE5QzMxMCA3MTYgMzI1IDczMiAyOTAgNjkyQzI4NSA3MTIgMjY2IDcwOSAyNjMgNzM4WiIvPgo8cGF0aCBkPSJNMzYxIDY4MEg0MzlDNTExIDY4MCA1MDUgNzU5IDQyMCA3NjdDNDc5IDc2NiA1MDkgODg2IDU3MiA4NTFDNTAzIDkyMCA0NDcgNzg2IDQwNiA3NjhWODA1UTQwNiA4MjUgNDI0IDgzN0wzNjAgODM2UTM3OSA4MjcgMzc5IDgwMlY3MTRRMzc5IDY5MSAzNjEgNjgwWk00MDYgNjg0Vjc2NEM0NjkgNzY0IDQ3MSA2ODQgNDIxIDY4NFoiLz4KPHBhdGggZD0iTTUwMSA2ODBINTc1QzY0MiA2ODAgNjQyIDc2NyA1NzEgNzY3SDU0NVY3OTJRNTQ1IDgyNSA1NzIgODM2UTUzNyA4MzIgNTAyIDgzN1E1MTkgODI1IDUxOSA3OThWNzExUTUxOSA2OTEgNTAxIDY4MFpNNTQ1IDY4NVY3NjJINTYwQzYwMiA3NjIgNjAzIDY4NSA1NTggNjg1WiIvPgo8cGF0aCBkPSJNNzA3IDY3N0M4MTcgNjc3IDgyMiA4NDIgNzA3IDg0MkM1OTIgODQyIDU5NCA2NzcgNzA3IDY3N1pNNzA3IDY4M0M2MjYgNjgzIDYyNiA4MzYgNzA3IDgzNkM3ODcgODM2IDc4NyA2ODMgNzA3IDY4M1oiLz4KPHBhdGggZD0iTTg5NSA2NzlRODk1IDcwNyA4NzkgNzI3Qzg3NSA2OTQgODMyIDY2OCA4MjEgNjk1QzgwNyA3MjcgOTAyIDczOSA5MDIgNzk2QzkwMiA4NDQgODM5IDg2MyA3OTUgODI5UTc4NiA3OTYgODEyIDc3M0M3OTcgODA5IDg0OSA4NTYgODY4IDgyNUM4OTAgNzg5IDc4OSA3NjIgNzk2IDcxNlE4MDEgNjY0IDg2OCA2ODFRODg5IDY4OSA4OTUgNjc5WiIvPgo8cGF0aCBkPSJNOTA1IDY3OFE5MzYgNjg3IDk2NSA2NzlROTQ3IDY5MCA5NDcgNzE4Vjc1MEgxMDE3VjcxNVExMDE3IDY5MCA5OTkgNjgwUTEwMzMgNjg2IDEwNjEgNjc3UTEwNDMgNjkxIDEwNDMgNzE4VjgwMFExMDQzIDgzMCAxMDY0IDg0M1ExMDMxIDgzMCA5OTggODQyUTEwMTcgODMwIDEwMTcgODAwVjc1N0g5NDdWODAxUTk0NyA4MjggOTY4IDg0MlE5MzYgODMxIDkwMiA4NDRROTIwIDgyOSA5MjAgODAwVjcxNlE5MjAgNjkwIDkwNSA2NzhaIi8+CjxnIHRyYW5zZm9ybT0idHJhbnNsYXRlKDcwNyA3NTUpIiBmaWxsPSIjRUJCRTY5Ij4KPGcgaWQ9InBldGFsIj48cGF0aCBkPSJNMCAtNjRDLTYgLTQ3IC0zMSAtMzYgMCAtMTBDMzEgLTM2IDYgLTQ3IDAgLTY0Wk0wIC01MUMtNSAtNDAgLTE3IC0zNCAwIC0xN0MxNyAtMzQgNSAtNDAgMCAtNTFaIi8+PHBhdGggZD0iTTAgLTQ3US04IC0zNSAwIC0xOVE4IC0zNSAwIC00N003IC03UTMwIC0xOCAzMyAtMzVRMzAgLTQ1IDQyIC00NVE0MSAtMzUgMzYgLTM1UTM0IC0xOCA3IC03TTIzIC0yM1ExOSAtMzYgMjYgLTM0UTMwIC0zMiAyMyAtMjNNMjcgLTIwUTM4IC0zMCAzOSAtMjRRNDAgLTE4IDI3IC0yMCIvPjwvZz4KPHVzZSB4bGluazpocmVmPSIjcGV0YWwiIHRyYW5zZm9ybT0icm90YXRlKDkwKSIvPjx1c2UgeGxpbms6aHJlZj0iI3BldGFsIiB0cmFuc2Zvcm09InJvdGF0ZSgxODApIi8+PHVzZSB4bGluazpocmVmPSIjcGV0YWwiIHRyYW5zZm9ybT0icm90YXRlKDI3MCkiLz4KPGNpcmNsZSByPSIxMCIvPjxjaXJjbGUgcj0iNCIgZmlsbD0iI0ZGRjVERiIvPjwvZz48L3N2Zz4K';
const css=`
[data-zp-brand]{display:inline-block!important;vertical-align:middle!important;background:transparent url("${logo}") left center/contain no-repeat!important;width:clamp(104px,30vw,146px)!important;height:33px!important;max-width:100%!important;font-size:0!important;line-height:0!important;color:transparent!important;overflow:hidden!important}
[data-zp-brand] *{visibility:hidden!important}
[data-zp-emblem]{background:#4b0714 url("${mark}") center/100% 100% no-repeat!important;border:1px solid #f5cf87!important;color:transparent!important;box-shadow:0 5px 18px #37030f40!important;isolation:isolate!important}
[data-zp-emblem]::before,[data-zp-emblem]::after{display:none!important}
[data-zp-emblem] :is(svg,img,i),[data-zp-emblem] > :not([class*="badge"]):not([class*="unread"]){opacity:0!important}
[data-zp-emblem="launch"]{border-radius:50%!important;outline-offset:3px!important}
[data-zp-emblem="launch"]:focus-visible{outline:2px solid #eac082!important}
[data-zp-cream]{background:linear-gradient(115deg,#fffbf4,#ffefd6)!important;border-color:#e8c793!important}
[data-zp-close]{color:#ffe5ae!important;background:#510e1d!important;border:1px solid #e7bb6d!important;box-shadow:0 4px 16px #32061540!important}
[data-zp-close] svg{color:inherit!important}
`;
const watched=new WeakSet(),styled=new WeakSet();
const text=e=>(e.textContent||'').trim().replace(/\s+/g,' ');
const key=e=>[e.id,e.getAttribute('class'),e.getAttribute('aria-label'),e.title].join(' ');
const control='button,[role="button"]';
const nodes='div,section,header,button,aside,h1,h2,h3,h4,span,strong,p,b,small,label';
const brand=/^(?:NexaMart|Zarposh)\s*AI$/i, hello=/^How can I help you with (?:NexaMart|Zarposh)\?$/i;
function style(root){
 if(styled.has(root))return;
 const s=document.createElement('style');s.textContent=css.replace(/\[data-zp-/g,":is(#zpSigPriority,*)[data-zp-");
 (root.head||root).appendChild(s);styled.add(root)
}
function paint(box){
 const parts=[box,...box.querySelectorAll(nodes)].filter(e=>e instanceof HTMLElement);
 const exact=re=>parts.find(e=>re.test(text(e))&&!e.closest('form,textarea,[contenteditable=true]'));
 const title=parts.find(e=>brand.test(text(e))&&!e.closest('form,textarea,[contenteditable=true],[class*="message"],[data-role="user"]')),ask=exact(/^Ask Zarposh AI(?:\s*✨)?$/i);
 const known=/engage[-_ ]?pilot|shopping copilot|powered securely by engagepilot/i.test(key(box.host||box)+text(box).slice(0,320));
 if(!title&&!ask&&!known)return;
 style(box.getRootNode());
 const greeting=exact(hello);
 if(greeting&&!/Zarposh/.test(text(greeting))&&!greeting.closest('[class*="user-message"],[data-role="user"]')){
  if(!greeting.childElementCount)greeting.textContent='How can I help you with Zarposh?'
  else for(const el of [greeting,...greeting.querySelectorAll('span,b,strong')])for(const n of el.childNodes)if(n.nodeType===3&&/nexamart/i.test(n.data))n.data=n.data.replace(/nexamart/i,'Zarposh');
 }
 if(title){
  if(!title.childElementCount&&/nexamart/i.test(text(title)))title.textContent='Zarposh AI';
  title.dataset.zpBrand='';title.setAttribute('aria-label','Zarposh AI');
  let row=title;
  for(let i=0;i<6&&row&&row!==box;i++,row=row.parentElement){
   const prev=row.previousElementSibling;
   if(prev&&prev instanceof HTMLElement&&text(prev).length<4&&!prev.matches('input,textarea')){
    const r=prev.getBoundingClientRect();
    if(r.width>=26&&r.width<=100&&r.height>=26&&r.height<=100){prev.dataset.zpEmblem='header';break}
   }
  }
 }
 for(const e of parts){
  if(e===title||e.hasAttribute('data-zp-brand'))continue;
  const id=key(e);
  if(/launcher|chat-toggle|widget-toggle|open chat|open assistant|floating-button|bubble-button/i.test(id)||e.matches(control)){
   const r=e.getBoundingClientRect();
   const launcher=/launcher|chat-toggle|widget-toggle|open chat|open assistant|floating-button|bubble-button/i.test(id);
   const fixed=r.right>innerWidth-120&&r.bottom>innerHeight-112;
   if((launcher||fixed&&!title&&(ask||known))&&r.width>=42&&r.width<=104&&Math.abs(r.width-r.height)<8&&!e.closest('form,header,[class*="composer"],[class*="send"],[class*="input"]')&&!/send|minimize|collapse/i.test(id)){
    const open=!!title||e.getAttribute('aria-expanded')==='true'||/close chat/i.test(id);
    if(open){e.removeAttribute('data-zp-emblem');e.dataset.zpClose=''}
    else {e.removeAttribute('data-zp-close');e.dataset.zpEmblem='launch'}
   }
  }
  if(!title)continue;
  if(/(?:^|[-_ ])(?:avatar|brand-icon|logo-icon|bot-icon)(?:$|[-_ ])/i.test(id)&&!e.querySelector('img')&&!/user|customer/.test(id)&&text(e).length<3)e.dataset.zpEmblem='bot';
  if(/shopping copilot/i.test(text(e))&&text(e).length<190&&/ask\. decide/i.test(text(e))&&!e.querySelector('button,header'))e.dataset.zpCream='';
 }
}
function watch(root){
 if(watched.has(root))return;watched.add(root);
 let frame;
 const scan=()=>{
  frame=0;
  if(root!==document)paint(root);
  else for(const el of document.body.children){
   if(el.id==='root'||el.matches('script,style,link,noscript,svg'))continue;
   if(el.shadowRoot)watch(el.shadowRoot);
   else paint(el);
  }
  for(const host of root.querySelectorAll('[id*="engagepilot" i],[class*="engagepilot" i],engagepilot-widget,[id^="ep-"]')){
   if(host.shadowRoot)watch(host.shadowRoot);
   else if(root===document&&host.closest('#root')&&!host.parentElement.closest('[id*="engagepilot" i],[class*="engagepilot" i]'))paint(host)
  }
 };
 const schedule=()=>{if(!frame)frame=requestAnimationFrame(scan)};
 new MutationObserver(schedule).observe(root===document?document.body:root,{childList:true,subtree:true,characterData:true});
 schedule();setTimeout(schedule,800);setTimeout(schedule,2700);
}
if(document.body)watch(document);else document.addEventListener('DOMContentLoaded',()=>watch(document),{once:true});
})();
