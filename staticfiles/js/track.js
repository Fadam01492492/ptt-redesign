// 批踢踢 Redesign — 使用者行為紀錄（Week 10、11）
// 1. 頁面瀏覽：每次進入頁面送一筆 page_view
// 2. 前景停留時間：只計算分頁在前景（visible）的時間，切到背景會暫停；離開／切走時送出累計毫秒數
// 3. 主要操作：HTML 上有 data-track="事件名稱" 的連結、按鈕、表單，點擊或送出時自動記錄
// 事件用 navigator.sendBeacon 送到 /api/track/，換頁也不會遺失；後端存進 Neon PostgreSQL
(function () {
  "use strict";
  const noop = function () {};
  window.pttTrack = noop;
  window.pttTrackContext = function () { return {}; };
  if (document.body.dataset.track === "off") return;

  const ENDPOINT = "/api/track/"; // 後端用同源檢查，不需要 CSRF token
  // 只有這些表單欄位會被記錄（不記密碼、推文內容、文章內文）
  const SAFE_FIELDS = ["q", "period", "board", "prefix", "sort", "cat", "tab", "kind", "page"];

  const uuid = () =>
    window.crypto && crypto.randomUUID
      ? crypto.randomUUID()
      : "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, (c) => {
          const r = (Math.random() * 16) | 0;
          return (c === "x" ? r : (r & 0x3) | 0x8).toString(16);
        });
  const readCookie = (name) =>
    document.cookie.split("; ").find((c) => c.startsWith(name + "="))?.split("=")[1];

  // 訪客 ID（cookie，保留一年）與工作階段 ID（關掉分頁就換新）
  let vid = readCookie("ptt_vid");
  if (!/^[0-9a-f-]{36}$/i.test(vid || "")) vid = uuid();
  document.cookie = `ptt_vid=${vid}; path=/; max-age=31536000; SameSite=Lax${location.protocol === "https:" ? "; Secure" : ""}`;
  let sid;
  try {
    sid = sessionStorage.getItem("ptt_sid") || uuid();
    sessionStorage.setItem("ptt_sid", sid);
  } catch (e) {
    sid = uuid();
  }
  let pv = uuid(); // 這次頁面瀏覽的 ID

  function send(events) {
    const body = JSON.stringify({ vid, sid, events });
    if (navigator.sendBeacon) {
      const fd = new FormData();
      fd.append("payload", body);
      if (navigator.sendBeacon(ENDPOINT, fd)) return;
    }
    fetch(ENDPOINT, {
      method: "POST", body, keepalive: true, credentials: "same-origin",
      headers: { "Content-Type": "application/json" },
    }).catch(noop);
  }

  function track(type, opts) {
    opts = opts || {};
    send([{ type, pv, path: location.pathname, target: opts.target || "", detail: opts.detail || {} }]);
  }
  window.pttTrack = track;
  window.pttTrackContext = () => ({ vid, sid, pv });

  // ---------- 頁面瀏覽 ----------
  function pageView() {
    send([{ type: "page_view", pv, path: location.pathname, ref: document.referrer, w: window.innerWidth }]);
  }

  // ---------- 前景停留時間 ----------
  let fgMs = 0;
  let fgSince = document.visibilityState === "visible" ? performance.now() : null;
  let lastSent = 0;
  const pause = () => {
    if (fgSince !== null) { fgMs += performance.now() - fgSince; fgSince = null; }
  };
  const total = () => fgMs + (fgSince !== null ? performance.now() - fgSince : 0);
  function flushDwell() {
    const ms = Math.round(total());
    if (ms > lastSent) {
      lastSent = ms;
      send([{ type: "page_dwell", pv, path: location.pathname, ms }]);
    }
  }
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "hidden") { pause(); flushDwell(); }
    else if (fgSince === null) fgSince = performance.now();
  });
  window.addEventListener("pagehide", () => { pause(); flushDwell(); });
  // 從「上一頁」快取回來時，視為新的一次瀏覽
  window.addEventListener("pageshow", (e) => {
    if (!e.persisted) return;
    pv = uuid(); fgMs = 0; lastSent = 0;
    fgSince = document.visibilityState === "visible" ? performance.now() : null;
    pageView();
  });
  // 每 30 秒補送一次，避免手機直接被系統關掉時整段停留時間遺失
  setInterval(() => { if (document.visibilityState === "visible") flushDwell(); }, 30000);

  // ---------- 主要操作 ----------
  const label = (el) => (el.dataset.trackTarget || el.getAttribute("aria-label") || el.textContent || "")
    .trim().replace(/\s+/g, " ").slice(0, 60);

  function formDetail(form) {
    const detail = {};
    new FormData(form).forEach((v, k) => {
      if (SAFE_FIELDS.includes(k) && typeof v === "string" && v !== "") detail[k] = v.slice(0, 60);
    });
    const content = form.querySelector("[name=content]");
    if (content) detail.length = content.value.length; // 只記字數，不記內容
    return detail;
  }

  document.addEventListener("click", (e) => {
    const el = e.target.closest("a[href], button, [data-track]:not(form)");
    if (!el || (el.closest("form[data-track]") && el.type === "submit")) return; // 表單送出另外記
    const type = el.dataset.track;
    if (type) {
      const detail = {};
      const href = el.getAttribute("href");
      if (href && !href.startsWith("javascript:")) detail.href = href.slice(0, 120);
      track(type, { target: label(el), detail });
    } else if (el.tagName === "A" && !el.closest("[data-track-ignore]")) {
      track("link_click", { target: label(el), detail: { href: (el.getAttribute("href") || "").slice(0, 120) } });
    }
  }, true);

  document.addEventListener("submit", (e) => {
    const form = e.target;
    if (form.dataset && form.dataset.track) {
      track(form.dataset.track, { target: form.dataset.trackTarget || "", detail: formDetail(form) });
    }
  }, true);

  pageView();
})();
