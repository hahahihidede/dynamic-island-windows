"""
Sumber data Dynamic Island (semuanya lokal, tanpa jaringan):
  MediaBridge   - Windows Media API (Spotify, browser, Media Player, ...) + notifikasi Windows
  PipeServer    - named pipe terkunci: ekstensi browser & permintaan approval (Claude Code, dll.)
  SystemWorker  - dialog konfirmasi aplikasi lain + Teams/Zoom desktop (UI Automation)
  SessionHub    - menggabungkan semuanya jadi daftar "halaman" yang bisa dikontrol
"""
import os
import re
import json
import time
import queue
import asyncio
import secrets
import threading
from pathlib import Path
from multiprocessing.connection import Listener

from PySide6.QtCore import QObject, Signal, QTimer

import winsys

MEDIA_API = None
try:
    from winrt.windows.media.control import (
        GlobalSystemMediaTransportControlsSessionManager as MediaManager,
        GlobalSystemMediaTransportControlsSessionPlaybackStatus as PlaybackStatus,
    )
    from winrt.windows.storage.streams import Buffer, InputStreamOptions
    MEDIA_API = "winrt"
except Exception:
    try:
        from winsdk.windows.media.control import (
            GlobalSystemMediaTransportControlsSessionManager as MediaManager,
            GlobalSystemMediaTransportControlsSessionPlaybackStatus as PlaybackStatus,
        )
        from winsdk.windows.storage.streams import Buffer, InputStreamOptions
        MEDIA_API = "winsdk"
    except Exception:
        MEDIA_API = None

try:
    from winrt.windows.ui.notifications.management import UserNotificationListener
    from winrt.windows.ui.notifications import NotificationKinds, KnownNotificationBindings
    TOAST_API = True
except Exception:
    TOAST_API = False

CONFIG_DIR = Path(os.environ.get("APPDATA", str(Path.home()))) / "DynamicIsland"
KEY_FILE = CONFIG_DIR / "bridge.key"
PIPE_NAME = r"\\.\pipe\DynamicIsland-" + re.sub(r"\W", "_", os.environ.get("USERNAME", "user")) + os.environ.get("DYNAMIC_ISLAND_PIPE_SUFFIX", "")
MAX_PIPE_MSG = 1_000_000  # sama dengan batas di chrome_host.py & hook

MEETING_KINDS = {"meet", "teams", "zoom"}
KIND_LABEL = {"youtube": "YouTube", "youtube_music": "YouTube Music", "meet": "Google Meet",
              "teams": "Microsoft Teams", "zoom": "Zoom"}
BROWSER_EXE = {"Chrome": "chrome.exe", "Edge": "msedge.exe"}
APPROVAL_WORDS = re.compile(
    r"approv|permission|izin|allow|persetujuan|setuju|confirm|konfirmasi|needs your|need your|"
    r"butuh|perlu|menunggu|waiting for|review|request|verify|verifikasi|accept|terima|sign.?in",
    re.I)


def bridge_key():
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    if not KEY_FILE.exists():
        KEY_FILE.write_bytes(secrets.token_bytes(32))
    return KEY_FILE.read_bytes()


def friendly_app_name(app_id):
    name = app_id.split("!")[-1]
    if name.lower().endswith(".exe"):
        name = name[:-4]
    name = name.split(".")[-1] or app_id
    aliases = {"msedge": "Microsoft Edge", "chrome": "Google Chrome", "firefox": "Firefox",
               "zunemusic": "Media Player", "spotify": "Spotify", "vlc": "VLC"}
    return aliases.get(name.lower(), name)


def guess_exe(app_id):
    """Tebak nama proses dari app id Windows Media (untuk volume & pratinjau)."""
    base = app_id.split("!")[-1]
    if base.lower().endswith(".exe"):
        return base.lower()
    base = base.split(".")[-1].lower()
    return {"msedge": "msedge.exe", "chrome": "chrome.exe", "zunemusic": "microsoft.media.player.exe"}.get(
        base, base + ".exe")


def _clean_str(v, n=200):
    return v[:n] if isinstance(v, str) else ""


def _clean_bool(v):
    return v if isinstance(v, bool) else None


def _clean_timeline(position, duration, src):
    """Posisi & durasi (detik) yang masuk akal, atau {} jika tidak ada/aneh."""
    ok = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool) and v == v  # bukan NaN
    if not (ok(position) and ok(duration)) or not (1 <= duration <= 24 * 3600):
        return {}
    return {"position": max(0.0, min(float(duration), float(position))), "duration": float(duration),
            "pos_time": time.time(), "tl_src": src}


# =====================================================================
# Windows Media API + notifikasi Windows (satu thread asyncio)
# =====================================================================
class MediaBridge(QObject):
    sessions_updated = Signal(list)
    toasts_updated = Signal(list)
    toasts_present = Signal(list)

    def __init__(self):
        super().__init__()
        self.loop = None
        self.manager = None
        self._stop = False
        self._wake = None
        self._thumbs = {}
        self.interval = 1.5
        self.toast_enabled = True
        self._toast_seen = None
        self._toast_next = 0.0

    @property
    def available(self):
        return MEDIA_API is not None

    def start(self):
        threading.Thread(target=self._run, daemon=True).start()

    def stop(self):
        self._stop = True

    def _run(self):
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)
        try:
            self.loop.run_until_complete(self._main())
        except Exception:
            pass

    async def _main(self):
        self._wake = asyncio.Event()
        if MEDIA_API:
            try:
                self.manager = await MediaManager.request_async()
            except Exception:
                self.manager = None
        while not self._stop:
            if self.manager is not None:
                try:
                    self.sessions_updated.emit(await self._collect())
                except Exception:
                    pass
            if TOAST_API and self.toast_enabled and time.time() >= self._toast_next:
                self._toast_next = time.time() + 2.5
                try:
                    await self._poll_toasts()
                except Exception:
                    pass
            try:
                await asyncio.wait_for(self._wake.wait(), self.interval)
            except (asyncio.TimeoutError, TimeoutError):
                pass
            self._wake.clear()

    # ---------- media ----------
    async def _read_thumbnail(self, props):
        try:
            if props.thumbnail is None:
                return None
            stream = await props.thumbnail.open_read_async()
            size = int(stream.size)
            if size <= 0 or size > 8_000_000:
                return None
            buf = Buffer(size)
            await stream.read_async(buf, size, InputStreamOptions.READ_AHEAD)
            return bytes(memoryview(buf))[: buf.length]
        except Exception:
            return None

    async def _collect(self):
        current = self.manager.get_current_session()
        current_id = current.source_app_user_model_id if current else None
        result = []
        for s in self.manager.get_sessions():
            try:
                app_id = s.source_app_user_model_id or "unknown"
                props = await s.try_get_media_properties_async()
                pb = s.get_playback_info()
                title, artist = props.title or "", props.artist or ""
                key = (app_id, title, artist)
                if key not in self._thumbs:
                    if len(self._thumbs) > 20:
                        self._thumbs.clear()
                    self._thumbs[key] = await self._read_thumbnail(props)
                try:
                    c = pb.controls
                    caps = (c.is_previous_enabled, c.is_play_pause_toggle_enabled, c.is_next_enabled)
                except Exception:
                    caps = (True, True, True)
                result.append({
                    "key": "app:" + app_id, "source": "gsmtc", "kind": "media",
                    "app_id": app_id, "app_name": friendly_app_name(app_id), "exe": guess_exe(app_id),
                    "title": title, "artist": artist,
                    "playing": pb.playback_status == PlaybackStatus.PLAYING,
                    "thumb": self._thumbs[key], "current": app_id == current_id,
                    "can_prev": bool(caps[0]), "can_play": bool(caps[1]), "can_next": bool(caps[2]),
                    **self._timeline(s, pb),
                })
            except Exception:
                continue
        return result

    @staticmethod
    def _timeline(s, pb):
        try:
            tl = s.get_timeline_properties()
            start = tl.start_time.total_seconds()
            dur = tl.end_time.total_seconds() - start
            pos = tl.position.total_seconds() - start
            if pb.playback_status == PlaybackStatus.PLAYING:  # posisi terakhir dilaporkan + waktu berjalan
                pos += max(0.0, time.time() - tl.last_updated_time.timestamp())
            out = _clean_timeline(pos, dur, "gsmtc")
            try:
                if out and not pb.controls.is_playback_position_enabled:
                    out["seek_disabled"] = True
            except Exception:
                pass
            return out
        except Exception:
            return {}

    def command(self, app_id, action, value=None, title=None):
        if self.loop is None or self.manager is None:
            return
        asyncio.run_coroutine_threadsafe(self._command(app_id, action, value, title), self.loop)

    async def _command(self, app_id, action, value=None, title=None):
        sessions = [s for s in self.manager.get_sessions() if s.source_app_user_model_id == app_id]
        if title and len(sessions) > 1:  # beberapa tab Chrome: pilih yang judulnya cocok
            for s in sessions:
                try:
                    if (await s.try_get_media_properties_async()).title == title:
                        sessions = [s]
                        break
                except Exception:
                    pass
        for s in sessions:
            if action == "seek":
                try:
                    start = s.get_timeline_properties().start_time.total_seconds()
                    await s.try_change_playback_position_async(int((start + float(value)) * 10_000_000))
                except Exception:
                    pass
                break
            if action == "prev":
                await s.try_skip_previous_async()
            elif action == "next":
                await s.try_skip_next_async()
            elif action == "play":
                await s.try_toggle_play_pause_async()
            break
        await asyncio.sleep(0.25)
        self._wake.set()

    # ---------- notifikasi Windows ----------
    async def _poll_toasts(self):
        listener = UserNotificationListener.current
        if self._toast_seen is None:
            await listener.request_access_async()
        notifs = await listener.get_notifications_async(NotificationKinds.TOAST)
        items = []
        for n in notifs:
            try:
                texts = [t.text for t in n.notification.visual.get_binding(
                    KnownNotificationBindings.toast_generic).get_text_elements()]
                app = n.app_info.display_info.display_name if n.app_info else "Aplikasi"
                aumid = n.app_info.app_user_model_id if n.app_info else ""
            except Exception:
                continue
            items.append({"id": int(n.id), "app": app, "aumid": aumid,
                          "title": _clean_str(texts[0] if texts else "", 150),
                          "text": _clean_str(" ".join(texts[1:]), 300)})
        if self._toast_seen is None:
            # notifikasi lama saat aplikasi baru dibuka tidak dimunculkan
            self._toast_seen = {i["id"] for i in items}
            return
        new = [i for i in items if i["id"] not in self._toast_seen]
        self._toast_seen = {i["id"] for i in items} | {i["id"] for i in new}
        self.toasts_present.emit([i["id"] for i in items])  # untuk menghapus kartu yang sudah ditutup
        if new:
            self.toasts_updated.emit(new)

    def dismiss_toast(self, toast_id):
        if self.loop is None or not TOAST_API:
            return

        async def _rm():
            try:
                UserNotificationListener.current.remove_notification(int(toast_id))
            except Exception:
                pass
        asyncio.run_coroutine_threadsafe(_rm(), self.loop)


# =====================================================================
# Named pipe lokal: ekstensi browser + approval (tanpa jaringan)
# =====================================================================
class PipeServer(QObject):
    tabs_received = Signal(dict)
    approval_requested = Signal(dict)
    approval_cancelled = Signal(str)

    def __init__(self):
        super().__init__()
        self.lock = threading.Lock()
        self.conns = {}  # conn -> role
        self.pending = {}  # approval id -> conn
        self.error = ""

    @property
    def browser_connected(self):
        with self.lock:
            return any(r == "browser" for r in self.conns.values())

    def start(self):
        threading.Thread(target=self._serve, daemon=True).start()

    def _serve(self):
        try:
            listener = Listener(PIPE_NAME, family="AF_PIPE", authkey=bridge_key())
        except Exception as e:
            self.error = str(e)
            return
        while True:
            try:
                conn = listener.accept()  # gagal jika kunci rahasia salah
            except Exception:
                time.sleep(0.2)
                continue
            threading.Thread(target=self._handle, args=(conn,), daemon=True).start()

    def _handle(self, conn):
        with self.lock:
            self.conns[conn] = "unknown"
        mine = []
        try:
            while True:
                msg = json.loads(conn.recv_bytes(MAX_PIPE_MSG).decode("utf-8"))
                if not isinstance(msg, dict):
                    continue
                t = msg.get("type")
                if t == "hello":
                    with self.lock:
                        self.conns[conn] = "browser" if msg.get("role") == "browser" else "client"
                elif t == "tabs":
                    with self.lock:
                        self.conns[conn] = "browser"
                    self.tabs_received.emit(msg)
                elif t == "approval_request":
                    aid = "pipe:" + _clean_str(msg.get("id"), 64)
                    with self.lock:
                        self.pending[aid] = conn
                    mine.append(aid)
                    self.approval_requested.emit({
                        "id": aid, "source": "pipe",
                        "app": _clean_str(msg.get("app"), 60) or "Aplikasi",
                        "title": _clean_str(msg.get("title"), 150),
                        "text": _clean_str(msg.get("detail"), 600),
                        "buttons": [("allow", "Izinkan"), ("deny", "Tolak"), ("ask", "Tanya di aplikasi")],
                    })
        except Exception:
            pass
        finally:
            with self.lock:
                self.conns.pop(conn, None)
                for aid in mine:
                    self.pending.pop(aid, None)
            for aid in mine:
                self.approval_cancelled.emit(aid)  # klien menyerah / timeout
            try:
                conn.close()
            except Exception:
                pass

    def answer(self, aid, decision):
        with self.lock:
            conn = self.pending.pop(aid, None)
        if conn is None:
            return
        try:
            conn.send_bytes(json.dumps({"type": "approval_result", "id": aid[5:],
                                        "decision": decision}).encode("utf-8"))
        except Exception:
            pass

    def browser_command(self, tab_id, action, value=None):
        msg = {"type": "cmd", "tabId": int(tab_id), "action": action}
        if value is not None:
            msg["value"] = float(value)
        data = json.dumps(msg).encode("utf-8")
        with self.lock:
            targets = [c for c, r in self.conns.items() if r == "browser"]
        for c in targets:
            try:
                c.send_bytes(data)
            except Exception:
                pass


# =====================================================================
# Dialog konfirmasi + Teams/Zoom desktop (thread sendiri, UI Automation)
# =====================================================================
MIC_RE = re.compile(r"micro|mikrofon|\bmic\b|\bmute\b|unmute|audio", re.I)
CAM_RE = re.compile(r"camera|kamera|video", re.I)
SHARE_RE = re.compile(r"share|bagikan|present|presentasi", re.I)
OFF_RE = re.compile(r"^(unmute|turn on|start|aktifkan|nyalakan|mulai)|unmute|start my|start video", re.I)
ON_RE = re.compile(r"^(mute|turn off|stop|matikan|nonaktifkan|berhenti)", re.I)
SHARING_RE = re.compile(r"stop (shar|present)|berhenti (mem|ber)|you are presenting|sedang mempresentasikan", re.I)
DESKTOP_MEETING = {
    "zoom": {"exe": ["zoom.exe"], "label": "Zoom (aplikasi)",
             "keys": {"mic": "alt+a", "cam": "alt+v", "share": "alt+s"}},
    "teams": {"exe": ["ms-teams.exe", "teams.exe"], "label": "Microsoft Teams (aplikasi)",
              "keys": {"mic": "ctrl+shift+m", "cam": "ctrl+shift+o", "share": "ctrl+shift+e"}},
}


def _label_state(name):
    if OFF_RE.search(name):
        return False
    if ON_RE.search(name):
        return True
    return None


class SystemWorker(QObject):
    dialogs_updated = Signal(list)
    meetings_updated = Signal(list)

    def __init__(self):
        super().__init__()
        self.q = queue.Queue()
        self.dialogs_enabled = True
        self.meetings_enabled = True
        self.meeting_interval = 3.0

    def start(self):
        threading.Thread(target=self._run, daemon=True).start()

    def meeting_action(self, session, action):
        self.q.put(("meeting", session, action))

    def dialog_click(self, item, key):
        self.q.put(("dialog", item, key))

    def _run(self):
        next_dlg = next_meet = 0.0
        last_dialog_ids = None
        while True:
            try:
                cmd = self.q.get(timeout=0.5)
            except queue.Empty:
                cmd = None
            try:
                if cmd:
                    self._do(cmd)
                    next_meet = 0.0
                now = time.time()
                if self.dialogs_enabled and now >= next_dlg:
                    next_dlg = now + 1.5
                    items = self._scan_dialogs()
                    ids = tuple(sorted((i["id"], i["text"]) for i in items))
                    if ids != last_dialog_ids:
                        last_dialog_ids = ids
                        self.dialogs_updated.emit(items)
                if self.meetings_enabled and now >= next_meet:
                    next_meet = now + self.meeting_interval
                    self.meetings_updated.emit(self._scan_meetings())
            except Exception:
                time.sleep(1)

    # ---------- dialog ----------
    def _scan_dialogs(self):
        items = []
        cache = getattr(self, "_dlg_cache", {})
        new_cache = {}
        for d in winsys.list_dialogs()[:10]:
            ck = (d["hwnd"], d["title"])
            if ck in cache:  # dialog yang sama -> jangan pindai ulang (hemat CPU)
                new_cache[ck] = cache[ck]
                if cache[ck] is not None:
                    items.append(cache[ck])
                continue
            new_cache[ck] = None
            text, buttons = winsys.dialog_content(d["hwnd"])
            via = "win32"
            if not buttons:
                try:
                    found = winsys.uia_buttons(d["hwnd"], limit=12)
                    buttons = [(None, name) for name, _ in found][:4]
                    via = "uia"
                except Exception:
                    buttons = []
            if not buttons:
                continue
            app = os.path.splitext(d["exe_name"])[0] or "Aplikasi"
            item = {
                "id": f"dlg:{d['hwnd']}", "source": "dialog", "hwnd": d["hwnd"], "via": via,
                "app": app, "title": d["title"] or app, "text": text[:600],
                "buttons": [(f"btn:{i}:{label}", label) for i, (_, label) in enumerate(buttons[:4])],
                "_btn_hwnds": [h for h, _ in buttons[:4]],
            }
            new_cache[ck] = item
            items.append(item)
        self._dlg_cache = new_cache
        return items

    def _click_dialog(self, item, key):
        try:
            idx = int(key.split(":")[1])
        except Exception:
            return
        if item.get("via") == "win32":
            hwnds = item.get("_btn_hwnds") or []
            if idx < len(hwnds) and hwnds[idx]:
                winsys.click_button(hwnds[idx])
        else:
            label = key.split(":", 2)[2]
            for name, el in winsys.uia_buttons(item["hwnd"], limit=12):
                if name == label:
                    winsys.uia_press(el)
                    break

    # ---------- Teams / Zoom desktop ----------
    def _scan_meetings(self):
        out = []
        for kind, cfg in DESKTOP_MEETING.items():
            wins = [w for w in winsys.all_windows_of(cfg["exe"]) if w["title"]]
            # hanya jendela rapat/panggilan yang dipindai (UI Automation di jendela utama mahal)
            if kind == "zoom":
                wins = [w for w in wins if w["cls"] in ("ZPContentViewWndClass", "ConfMultiTabContentWndClass")
                        or re.search(r"meeting|rapat", w["title"], re.I)]
            else:
                wins = [w for w in wins if re.search(r"meeting|rapat|call|panggilan|compact", w["title"], re.I)]
            for w in wins[:4]:
                state = self._read_meeting(w["hwnd"])
                if state is None:
                    continue  # tidak ada tombol rapat -> bukan jendela rapat
                out.append({
                    "key": f"desk:{kind}:{w['hwnd']}", "source": "desktop", "kind": kind,
                    "hwnd": w["hwnd"], "pid": w["pid"], "exe": w["exe_name"].lower(),
                    "app_id": f"desktop:{kind}", "app_name": cfg["label"], "title": w["title"],
                    "artist": "", "playing": False, "thumb": None, "current": False,
                    "can_prev": False, "can_play": False, "can_next": False, **state,
                })
                break
        return out

    def _read_meeting(self, hwnd):
        try:
            buttons = winsys.uia_buttons(hwnd)
        except Exception:
            return None
        mic = cam = share = None
        found = False
        for name, _ in buttons:
            if mic is None and MIC_RE.search(name) and not re.search(r"setting|pengaturan|option", name, re.I):
                mic, found = _label_state(name), True
            elif cam is None and CAM_RE.search(name) and not re.search(r"setting|pengaturan|option|effect", name, re.I):
                cam, found = _label_state(name), True
            elif SHARE_RE.search(name):
                found = True
                share = bool(SHARING_RE.search(name)) if share is None else (share or bool(SHARING_RE.search(name)))
        if not found:
            return None
        return {"mic": mic, "cam": cam, "sharing": share}

    def _do(self, cmd):
        kind, a, b = cmd
        if kind == "dialog":
            self._click_dialog(a, b)
            return
        session, action = a, b
        regex = {"mic": MIC_RE, "cam": CAM_RE, "share": SHARE_RE}.get(action)
        if action == "focus":
            winsys.focus_window(session["hwnd"])
            return
        if regex is None:
            return
        try:
            for name, el in winsys.uia_buttons(session["hwnd"]):
                if regex.search(name) and not re.search(r"setting|pengaturan|option|effect", name, re.I):
                    if winsys.uia_press(el):
                        return
        except Exception:
            pass
        # cadangan: shortcut keyboard bawaan aplikasi
        keys = DESKTOP_MEETING[session["kind"]]["keys"].get(action)
        if keys:
            winsys.send_shortcut(session["hwnd"], keys)


# =====================================================================
# Penggabung
# =====================================================================
class SessionHub(QObject):
    sessions_changed = Signal(list)

    def __init__(self, audio):
        super().__init__()
        self.media = MediaBridge()
        self.pipe = PipeServer()
        self.system = SystemWorker()
        self.audio = audio
        self.gsmtc, self.tabs, self.meetings = [], [], []
        self.tabs_time = 0.0
        self.tabs_browser = "Chrome"
        self.audio_apps = []
        self.sessions = []
        self.media.sessions_updated.connect(self._on_gsmtc)
        self.pipe.tabs_received.connect(self._on_tabs)
        self.system.meetings_updated.connect(self._on_meetings)
        audio.updated.connect(self._on_audio)
        self.timer = QTimer(self, interval=2000, timeout=self._emit)

    def start(self):
        self.media.start()
        self.pipe.start()
        self.system.start()
        self.timer.start()

    def stop(self):
        self.media.stop()

    def _on_gsmtc(self, sessions):
        if [(s["key"], s["title"], s["playing"]) for s in sessions] != \
                [(s["key"], s["title"], s["playing"]) for s in self.gsmtc] or not self.gsmtc:
            self.gsmtc = sessions
            self._emit()
        else:
            self.gsmtc = sessions

    def _on_meetings(self, meetings):
        self.meetings = meetings
        self._emit()

    def _on_audio(self, data):
        self.audio_apps = data.get("apps", [])

    def _on_tabs(self, msg):
        browser = "Edge" if msg.get("browser") == "Edge" else "Chrome"
        tabs = []
        for t in msg.get("tabs", [])[:30]:
            if not isinstance(t, dict) or t.get("kind") not in KIND_LABEL or not isinstance(t.get("tabId"), int):
                continue
            kind = t["kind"]
            tabs.append({
                "key": f"tab:{t['tabId']}", "source": "browser", "kind": kind, "tab_id": t["tabId"],
                "app_id": f"browser:{kind}", "app_name": f"{KIND_LABEL[kind]} · {browser}",
                "exe": BROWSER_EXE[browser],
                "title": _clean_str(t.get("title")), "artist": _clean_str(t.get("artist")),
                "playing": bool(t.get("playing")), "thumb": None, "current": False,
                "can_prev": bool(t.get("can_prev")), "can_play": bool(t.get("can_play")),
                "can_next": bool(t.get("can_next")),
                "mic": _clean_bool(t.get("mic")), "cam": _clean_bool(t.get("cam")),
                "sharing": _clean_bool(t.get("sharing")),
                **_clean_timeline(t.get("position"), t.get("duration"), "tab"),
            })
        self.tabs = tabs
        self.tabs_time = time.time()
        self._emit()

    def _emit(self):
        tabs = self.tabs if time.time() - self.tabs_time < 6 else []
        titles = [t["title"].lower() for t in tabs if t["title"]]
        out = []
        for g in self.gsmtc:
            gt = g["title"].lower()
            if g["exe"] in BROWSER_EXE.values() and gt and any(gt in t or t in gt for t in titles):
                # sudah diwakili tab dari ekstensi -> jangan dobel, tapi pinjam cover & posisinya
                for t in tabs:
                    tt = t["title"].lower()
                    if tt and (gt in tt or tt in gt):
                        if t.get("thumb") is None and g.get("thumb"):
                            t["thumb"] = g["thumb"]
                        if not t.get("duration") and g.get("duration"):
                            t.update({k: g[k] for k in ("position", "duration", "pos_time", "tl_src")})
                        t["gsmtc_app_id"], t["gsmtc_title"] = g["app_id"], g["title"]
                continue
            out.append(g)
        out += sorted(tabs, key=lambda t: t["tab_id"])
        out += self.meetings
        # aplikasi lain yang sedang mengeluarkan suara (game, VLC, Discord, ...)
        known = {s["exe"] for s in out}
        for a in self.audio_apps:
            name = (a["name"] or "").lower()
            if a["active"] and name and name not in known:
                known.add(name)
                label = os.path.splitext(a["name"])[0]
                out.append({
                    "key": f"audio:{a['pid']}", "source": "audio", "kind": "audio", "pid": a["pid"],
                    "exe": name, "app_id": f"audio:{name}", "app_name": label.capitalize(),
                    "title": label.capitalize(), "artist": "Sedang memutar suara", "playing": True,
                    "thumb": None, "current": False, "can_prev": False, "can_play": False, "can_next": False,
                })
        self.sessions = out
        self.sessions_changed.emit(out)

    def control(self, session, action, value=None):
        src = session["source"]
        if action == "seek":
            if value is None or not session.get("duration"):
                return
            value = max(0.0, min(float(session["duration"]), float(value)))
            if src == "browser" and session.get("tl_src") == "tab":
                self.pipe.browser_command(session["tab_id"], "seek", value)
            elif src == "gsmtc" or session.get("gsmtc_app_id"):
                self.media.command(session.get("gsmtc_app_id") or session["app_id"], "seek", value,
                                   session.get("gsmtc_title") or session.get("title"))
            return
        if src == "gsmtc":
            if action in ("prev", "play", "next"):
                self.media.command(session["app_id"], action)
        elif src == "browser":
            self.pipe.browser_command(session["tab_id"], action)
        elif src == "desktop":
            self.system.meeting_action(session, action)
