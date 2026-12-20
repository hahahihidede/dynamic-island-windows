// Dynamic Island Bridge
// - Tidak mengirim apa pun ke internet: tidak ada fetch / XHR / WebSocket.
// - Hanya membaca & mengontrol tab YouTube, YouTube Music, Google Meet, Microsoft Teams
//   dan Zoom (dibatasi oleh host_permissions di manifest).
// - Komunikasi hanya ke aplikasi lokal lewat Native Messaging (stdin/stdout).

const HOST = "com.dynamicisland.bridge";
const SITES = [
  { kind: "youtube_music", patterns: ["https://music.youtube.com/*"] },
  { kind: "youtube", patterns: ["https://www.youtube.com/*"] },
  { kind: "meet", patterns: ["https://meet.google.com/*"] },
  { kind: "teams", patterns: ["https://teams.microsoft.com/*", "https://teams.live.com/*", "https://teams.cloud.microsoft/*"] },
  { kind: "zoom", patterns: ["https://*.zoom.us/*"] },
];
const ALLOWED_ACTIONS = new Set(["play", "next", "prev", "mic", "cam", "share", "focus", "seek"]);
const BROWSER = navigator.userAgent.includes("Edg/") ? "Edge" : "Chrome";
const POLL_MS = 2000; // hemat CPU browser

let port = null;
let polling = false;

function connect() {
  if (port) return;
  try {
    port = chrome.runtime.connectNative(HOST);
  } catch (e) {
    port = null;
    return;
  }
  port.onMessage.addListener(onMessage);
  port.onDisconnect.addListener(() => {
    void chrome.runtime.lastError;
    port = null;
  });
}

function siteOf(url) {
  if (!url) return null;
  for (const s of SITES) {
    for (const p of s.patterns) {
      const re = new RegExp("^" + p.replace(/[.]/g, "\\.").replace(/\*/g, "[^/]*").replace(/\[\^\/\]\*$/, ".*"));
      if (re.test(url)) return s;
    }
  }
  return null;
}

function isRelevant(kind, url) {
  try {
    const path = new URL(url).pathname;
    if (kind === "youtube") return /^\/(watch|shorts\/|live\/)/.test(path);
    if (kind === "meet") return /^\/[a-z]{3,4}-[a-z]{4}-[a-z]{3,4}/.test(path);
    if (kind === "zoom") return /\/wc\//.test(path);
    return true;
  } catch (e) {
    return false;
  }
}

// ---- dijalankan di dalam tab (hanya membaca DOM) ----
function readState(kind) {
  const timeline = (v) => (v && isFinite(v.duration) && v.duration > 0
    ? { position: v.currentTime, duration: v.duration } : {});
  const q = (s) => document.querySelector(s);
  const text = (el) => (el && el.textContent ? el.textContent.trim() : "");
  const visible = (el) => !!el && getComputedStyle(el).display !== "none";

  if (kind === "youtube") {
    const v = q("video.html5-main-video") || q("video");
    const title = text(q("h1.ytd-watch-metadata yt-formatted-string")) ||
      document.title.replace(/^\(\d+\)\s*/, "").replace(/ - YouTube$/, "");
    return {
      title, artist: text(q("ytd-watch-metadata #channel-name a")),
      playing: !!v && !v.paused, can_play: !!v, can_prev: !!v,
      can_next: visible(q(".ytp-next-button")), ...timeline(v),
    };
  }
  if (kind === "youtube_music") {
    const v = q("video");
    const title = text(q("ytmusic-player-bar .title"));
    return {
      title, artist: text(q("ytmusic-player-bar .byline")).split("•")[0].trim(),
      playing: !!v && !v.paused, can_play: !!title, can_prev: !!title, can_next: !!title, ...timeline(v),
    };
  }

  // ---- rapat: Meet / Teams / Zoom ----
  const els = [...document.querySelectorAll("button, [role='button']")];
  const lab = (e) => ((e.getAttribute("aria-label") || "") + " " + (e.getAttribute("data-tooltip") || "") +
    " " + (e.getAttribute("title") || "")).trim();
  const bad = /setting|pengaturan|option|opsi|effect|efek|more|lainnya/i;
  const pick = (re) => els.find((e) => e.hasAttribute("data-is-muted") && re.test(lab(e))) ||
    els.find((e) => re.test(lab(e)) && !bad.test(lab(e)));
  const state = (e) => {
    if (!e) return null;
    const m = e.getAttribute("data-is-muted");
    if (m !== null) return m !== "true";
    const l = lab(e).toLowerCase();
    if (/^(unmute|turn on|start|aktifkan|nyalakan|mulai)|unmute|start my|start video/.test(l)) return false;
    if (/^(mute|turn off|stop|matikan|nonaktifkan|berhenti)/.test(l)) return true;
    return null;
  };
  const mic = pick(/micro|mikrofon|\bmic\b|\bmute\b|unmute|audio/i);
  const cam = pick(/camera|kamera|video/i);
  const stop = els.find((e) => /stop (shar|present)|berhenti (mem|ber)|you are presenting/i.test(lab(e)));
  const share = stop || pick(/present|share|bagikan|presentasi/i);
  if (!mic && !cam) return null; // belum masuk rapat
  let title = document.title;
  if (kind === "meet") title = title.replace(/^Meet\s*[-–:]\s*/, "");
  return {
    title: title || kind, artist: "", playing: false,
    mic: state(mic), cam: state(cam), sharing: share ? !!stop : null,
  };
}

// ---- dijalankan di dalam tab (klik tombol milik situs itu sendiri) ----
function doAction(kind, action, value) {
  const q = (s) => document.querySelector(s);
  const visible = (el) => !!el && getComputedStyle(el).display !== "none";
  const v = kind === "youtube" ? (q("video.html5-main-video") || q("video")) : q("video");
  if (action === "seek") {
    // lompat ke detik tertentu (nilai sudah dibatasi 0..durasi)
    if (v && isFinite(v.duration) && typeof value === "number" && isFinite(value)) {
      v.currentTime = Math.max(0, Math.min(v.duration - 0.5, value));
    }
    return;
  }

  if (kind === "youtube") {
    if (action === "play") {
      const b = q(".ytp-play-button");
      if (b) b.click(); else if (v) (v.paused ? v.play() : v.pause());
    } else if (action === "next") {
      const b = q(".ytp-next-button");
      if (visible(b)) b.click();
    } else if (action === "prev") {
      const b = q(".ytp-prev-button");
      if (visible(b)) b.click(); else if (v) v.currentTime = 0;
    }
    return;
  }
  if (kind === "youtube_music") {
    const sel = { play: "#play-pause-button", next: ".next-button", prev: ".previous-button" }[action];
    const b = sel && q("ytmusic-player-bar " + sel);
    if (b) b.click();
    return;
  }
  const els = [...document.querySelectorAll("button, [role='button']")];
  const lab = (e) => ((e.getAttribute("aria-label") || "") + " " + (e.getAttribute("data-tooltip") || "") +
    " " + (e.getAttribute("title") || "")).trim();
  const bad = /setting|pengaturan|option|opsi|effect|efek|more|lainnya/i;
  const pick = (re) => els.find((e) => e.hasAttribute("data-is-muted") && re.test(lab(e))) ||
    els.find((e) => re.test(lab(e)) && !bad.test(lab(e)));
  let b = null;
  if (action === "mic") b = pick(/micro|mikrofon|\bmic\b|\bmute\b|unmute|audio/i);
  else if (action === "cam") b = pick(/camera|kamera|video/i);
  else if (action === "share") {
    b = els.find((e) => /stop (shar|present)|berhenti (mem|ber)/i.test(lab(e))) ||
      pick(/present|share|bagikan|presentasi/i);
  }
  if (b) b.click();
}

async function allTabs() {
  const out = [];
  for (const site of SITES) {
    let list = [];
    try { list = await chrome.tabs.query({ url: site.patterns }); } catch (e) { list = []; }
    for (const t of list) if (isRelevant(site.kind, t.url)) out.push({ t, site });
  }
  return out;
}

async function poll() {
  if (!port || polling) return;
  polling = true;
  const tabs = [];
  try {
    for (const { t, site } of await allTabs()) {
      try {
        const [res] = await chrome.scripting.executeScript({
          target: { tabId: t.id }, func: readState, args: [site.kind],
        });
        if (res && res.result) tabs.push({ ...res.result, tabId: t.id, kind: site.kind });
      } catch (e) { /* tab belum siap */ }
    }
    if (port) port.postMessage({ type: "tabs", browser: BROWSER, tabs });
  } finally {
    polling = false;
  }
}

async function focusTab(tab) {
  await chrome.tabs.update(tab.id, { active: true });
  await chrome.windows.update(tab.windowId, { focused: true });
}

async function onMessage(msg) {
  if (!msg || msg.type !== "cmd" || !ALLOWED_ACTIONS.has(msg.action) || !Number.isInteger(msg.tabId)) return;
  const value = (msg.action === "seek" && typeof msg.value === "number" && isFinite(msg.value)) ? msg.value : null;
  if (msg.action === "seek" && value === null) return;
  let tab;
  try { tab = await chrome.tabs.get(msg.tabId); } catch (e) { return; }
  const site = siteOf(tab.url);
  if (!site) return; // hanya tab dari situs yang diizinkan
  if (msg.action === "focus") {
    await focusTab(tab);
    return;
  }
  if (msg.action === "share") {
    // memulai share butuh pilihan layar dari Anda: tab dibawa ke depan agar pemilih layar terlihat
    await focusTab(tab);
  }
  try {
    await chrome.scripting.executeScript({ target: { tabId: tab.id }, func: doAction, args: [site.kind, msg.action, value] });
  } catch (e) { /* abaikan */ }
  setTimeout(poll, 400);
}

setInterval(() => (port ? poll() : connect()), POLL_MS);
chrome.alarms.create("keepalive", { periodInMinutes: 0.5 });
chrome.alarms.onAlarm.addListener(() => connect());
chrome.runtime.onStartup.addListener(connect);
chrome.runtime.onInstalled.addListener(connect);
chrome.tabs.onUpdated.addListener(() => connect());
connect();
