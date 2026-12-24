"""
Dynamic Island untuk Windows (Python + PySide6) — lokal & offline

KEAMANAN
  - netguard.py dipasang paling awal: semua koneksi ke luar komputer diblokir.
  - Info media dari API lokal Windows; tab browser lewat ekstensi lokal + named pipe
    terkunci; approval Claude Code lewat hook lokal. Tidak ada server, tidak ada internet.
  - Kontrol hanya dikirim ke aplikasi/tab yang Anda izinkan di mini app.

INTERAKSI
  - Hover: membesar otomatis (bisa dimatikan). Klik di luar / pindah aplikasi: mengecil.
  - Geser (drag) island untuk memindahkan posisinya; klik kanan -> "Kembalikan ke tengah".
  - Banyak aplikasi/tab: drag kiri/kanan, scroll, panah ‹ ›, atau titik di bawah.
  - Tombol di bawah: daftar aplikasi berjalan, pengaturan, sembunyikan, matikan.
  - Ctrl+Alt+I: tampilkan / sembunyikan island.

Jalankan:  pythonw dynamic_island.py
"""
import netguard  # noqa: F401  -- HARUS pertama
from netguard import NetGuard

import os
import sys
import json
import math
import re
import time
import ctypes
import ctypes.wintypes
import subprocess
import threading
import winreg
from pathlib import Path
from datetime import datetime

from PySide6.QtCore import (
    Qt, QTimer, QRectF, QSizeF, QPointF, QPoint, QSize, QPropertyAnimation, QVariantAnimation,
    QEasingCurve, Property, Signal, QObject, QAbstractNativeEventFilter, QFileInfo,
)
from PySide6.QtGui import (
    QPainter, QColor, QFont, QFontMetrics, QPainterPath, QPixmap, QIcon, QAction,
    QCursor, QFontDatabase, QPen, QPolygonF, QImage,
)
from PySide6.QtWidgets import (
    QApplication, QWidget, QMenu, QSystemTrayIcon, QVBoxLayout, QHBoxLayout, QLabel,
    QCheckBox, QPushButton, QFrame, QScrollArea, QToolButton, QMessageBox, QComboBox,
    QFileIconProvider, QListWidget, QListWidgetItem, QAbstractItemView, QLineEdit,
)

try:
    import psutil
except ImportError:
    psutil = None

import winsys
from i18n import tr, set_language, language as current_language, system_language, LANGUAGES
from sources import (SessionHub, MEDIA_API, TOAST_API, MEETING_KINDS, KIND_LABEL, APPROVAL_WORDS,
                     CONFIG_DIR, bridge_key)

# =====================================================================
# Konfigurasi
# =====================================================================
APP_NAME = "DynamicIsland"
APP_DIR = Path(__file__).resolve().parent
TOP_MARGIN = 6
SIZE_IDLE = QSizeF(150, 28)
SIZE_IDLE_HOVER = QSizeF(170, 32)
SIZE_MEDIA = QSizeF(200, 28)
SIZE_MEDIA_HOVER = QSizeF(240, 32)
# saat aplikasi lain aktif: lebih ramping agar tidak menghalangi klik (mis. tab browser)
SIZE_IDLE_MINI = QSizeF(96, 22)
SIZE_MEDIA_MINI = QSizeF(130, 22)
SIZE_NOTIFY = QSizeF(330, 54)
EXPANDED_W = 400
IDLE_OPACITY = 0.5
HOTKEY_ID = 0x4449         # Ctrl+Alt+I : tampilkan/sembunyikan
HOTKEY_CENTER_ID = 0x444A  # Ctrl+Alt+Home : kembalikan ke tengah atas

G = {  # glyph Segoe Fluent Icons / MDL2
    "prev": "\uE892", "next": "\uE893", "play": "\uE768", "pause": "\uE769", "music": "\uE8D6",
    "plug": "\uE83E", "bat_low": "\uE851", "mic": "\uE720", "cam": "\uE714", "share": "\uE72D",
    "left": "\uE76B", "right": "\uE76C", "open": "\uE8A7", "vol": "\uE767", "mute": "\uE74F",
    "apps": "\uE71D", "settings": "\uE713", "hide": "\uED1A", "power": "\uE7E8", "close": "\uE711",
    "back": "\uE72B", "shield": "\uE83D", "bell": "\uEA8F", "quiet": "\uE708", "chat": "\uE8BD",
    "edit": "\uE70F", "stop": "\uE71A", "camera": "\uE722", "record": "\uE7C8", "copy": "\uE8C8", "video": "\uE714",
    "people": "\uE716", "power": "\uE7E8", "lock": "\uE72E", "bright": "\uE706", "bulb": "\uEA80",
}

KIND_COLOR = {"youtube": QColor(255, 0, 0), "youtube_music": QColor(230, 0, 50),
              "meet": QColor(0, 137, 123), "teams": QColor(98, 100, 167), "zoom": QColor(11, 92, 255),
              "audio": QColor(90, 90, 98), "camera": QColor(0, 120, 110), "recorder": QColor(196, 43, 28)}
NON_MEDIA_KINDS = {"audio", "camera", "recorder"}
GREEN, ORANGE, RED = QColor(52, 199, 89), QColor(255, 159, 10), QColor(255, 69, 58)

THEMES = {
    "dark": {"bg": QColor(0, 0, 0), "border": None, "text": QColor(255, 255, 255),
             "dim": QColor(255, 255, 255, 150), "faint": QColor(255, 255, 255, 90),
             "hover": QColor(255, 255, 255, 30), "chip": QColor(255, 255, 255, 40),
             "track": QColor(255, 255, 255, 50), "art": QColor(60, 60, 64)},
    "light": {"bg": QColor(247, 247, 249), "border": QColor(0, 0, 0, 45), "text": QColor(20, 20, 22),
              "dim": QColor(0, 0, 0, 140), "faint": QColor(0, 0, 0, 90),
              "hover": QColor(0, 0, 0, 22), "chip": QColor(0, 0, 0, 28),
              "track": QColor(0, 0, 0, 40), "art": QColor(215, 215, 220)},
}


def icon_family():
    return "Segoe Fluent Icons" if "Segoe Fluent Icons" in QFontDatabase.families() else "Segoe MDL2 Assets"


QUITTING = False
APP_USER_MODEL_ID = "DynamicIsland.Desktop"


def quit_app(*_):
    """Keluar sungguhan. (quit() bawaan Qt 6 batal jika ada jendela yang menolak ditutup,
    mis. jendela Pengaturan yang biasanya hanya disembunyikan.)"""
    global QUITTING
    QUITTING = True
    QApplication.exit(0)


# =====================================================================
# Pengaturan, autostart, integrasi browser & Claude Code
# =====================================================================
CONFIG_FILE = CONFIG_DIR / "settings.json"
DEFAULTS = {
    "theme": "dark",
    "hover_expand": True,
    "dim_when_inactive": True,
    "toast_mode": "approval",   # approval | all | off
    "dialogs": True,
    "desktop_meetings": True,
    "notify_media": True,
    "notify_battery": True,
    "show_stats": True,
    "volume_target": "windows",  # windows | app
    "edge_level": 0.4,           # tebal lampu tepi 0..1
    "edge_tone": "neutral",      # cool | neutral | warm
    "edge_restore": None,        # kecerahan asli selama lampu tepi menyala (dipulihkan jika aplikasi mati mendadak)
    "pos": None,                 # [center_x, top]
    "quiet_mode": False,         # notifikasi mati: hanya kontrol media + sembunyikan/tutup
    "meeting_prompt": True,      # tawarkan "mode rapat" saat rapat (Meet/Teams/Zoom) terdeteksi
    "language": None,            # id | en (None = Indonesia; instalasi baru ikut bahasa Windows)
    "launchers": None,           # urutan key pintasan yang tampil di island (None = default)
    "custom_launchers": [],      # aplikasi web tambahan: [{"key", "label", "url"}]
    "blocked_apps": [],
}


def lock_workstation():
    """Kunci layar Windows (sama seperti Win+L)."""
    ctypes.windll.user32.LockWorkStation()


def shutdown_pc():
    """Matikan komputer lewat shutdown.exe bawaan Windows. Aplikasi yang belum menyimpan tetap bisa menahan."""
    exe = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "shutdown.exe"
    subprocess.Popen([str(exe), "/s", "/t", "0"], creationflags=0x08000000)  # CREATE_NO_WINDOW


def language_switch_label():
    """Label tombol ganti bahasa: nama bahasa tujuan, dalam bahasanya sendiri."""
    return "🌐  " + LANGUAGES["en" if current_language() == "id" else "id"]


class Settings:
    def __init__(self):
        self.data = dict(DEFAULTS)
        stored = {}
        try:
            stored = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
            self.data.update(stored)
        except Exception:
            pass
        # instalasi baru: belum pernah memilih pintasan -> tampilkan pilihan saat pertama dibuka
        self.first_run = "launchers" not in stored and not CONFIG_FILE.exists()
        if "launchers" not in stored and CONFIG_FILE.exists():
            # pengguna versi lama: pertahankan pintasan yang selama ini tampil
            self.data["launchers"] = list(LEGACY_LAUNCHERS)
        set_language(self.data.get("language") or "id")

    def get(self, key):
        return self.data.get(key, DEFAULTS.get(key))

    def set(self, key, value):
        self.data[key] = value
        self.save()

    def save(self):
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        CONFIG_FILE.write_text(json.dumps(self.data, indent=2), encoding="utf-8")

    def is_allowed(self, app_id):
        return app_id not in self.get("blocked_apps")

    def set_allowed(self, app_id, allowed):
        blocked = set(self.get("blocked_apps"))
        (blocked.discard if allowed else blocked.add)(app_id)
        self.set("blocked_apps", sorted(blocked))


RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def python_exe(windowless):
    exe = Path(sys.executable)
    want = "pythonw.exe" if windowless else "python.exe"
    alt = exe.with_name(want)
    return alt if alt.exists() else exe


def autostart_command():
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}" --startup'
    return f'"{python_exe(True)}" "{Path(__file__).resolve()}" --startup'


def is_autostart_enabled():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            return bool(winreg.QueryValueEx(key, APP_NAME)[0])
    except OSError:
        return False


def autostart_points_here():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            return winreg.QueryValueEx(key, APP_NAME)[0] == autostart_command()
    except OSError:
        return False


def set_autostart(enabled):
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
        if enabled:
            winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, autostart_command())
        else:
            try:
                winreg.DeleteValue(key, APP_NAME)
            except OSError:
                pass


NATIVE_HOST_NAME = "com.dynamicisland.bridge"
EXTENSION_ID = "ajbcicpbgpkckpmgnpmpngdcneojpell"
EXTENSION_DIR = APP_DIR / "chrome_extension"
NATIVE_REG_KEYS = [
    rf"Software\Google\Chrome\NativeMessagingHosts\{NATIVE_HOST_NAME}",
    rf"Software\Microsoft\Edge\NativeMessagingHosts\{NATIVE_HOST_NAME}",
]


def install_browser_integration():
    """Daftarkan native messaging host (hanya untuk user ini, tanpa admin)."""
    native_dir = CONFIG_DIR / "native"
    native_dir.mkdir(parents=True, exist_ok=True)
    bat = native_dir / "chrome_host.bat"
    # -I = mode terisolasi: tidak memuat modul dari folder/variabel lingkungan lain
    bat.write_text(f'@echo off\r\n"{python_exe(False)}" -I "{APP_DIR / "chrome_host.py"}" %*\r\n',
                   encoding="utf-8", newline="")
    manifest = {"name": NATIVE_HOST_NAME, "description": "Dynamic Island - jembatan lokal",
                "path": str(bat), "type": "stdio",
                "allowed_origins": [f"chrome-extension://{EXTENSION_ID}/"]}
    manifest_path = native_dir / f"{NATIVE_HOST_NAME}.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    for sub in NATIVE_REG_KEYS:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, sub) as key:
            winreg.SetValueEx(key, "", 0, winreg.REG_SZ, str(manifest_path))


def uninstall_browser_integration():
    for sub in NATIVE_REG_KEYS:
        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, sub)
        except OSError:
            pass


def is_browser_integration_installed():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, NATIVE_REG_KEYS[0]) as key:
            return Path(winreg.QueryValueEx(key, "")[0]).exists()
    except OSError:
        return False


def browser_integration_points_here():
    """True jika jembatan Chrome/Edge menjalankan chrome_host.py dari folder aplikasi INI."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, NATIVE_REG_KEYS[0]) as key:
            manifest = json.loads(Path(winreg.QueryValueEx(key, "")[0]).read_text(encoding="utf-8"))
        bat = Path(manifest["path"]).read_text(encoding="utf-8", errors="replace")
        return (f'"{APP_DIR / "chrome_host.py"}"'.lower() in bat.lower()
                and f'"{python_exe(False)}"'.lower() in bat.lower()
                and manifest.get("allowed_origins") == [f"chrome-extension://{EXTENSION_ID}/"])
    except (OSError, ValueError, KeyError, TypeError):
        return False


def repair_browser_integration():
    """Integrasi terpasang tapi menunjuk ke salinan/folder lain (mis. aplikasi dipindah) -> arahkan ke sini."""
    try:
        if is_browser_integration_installed() and not browser_integration_points_here():
            install_browser_integration()
            return True
    except OSError:
        pass
    return False


CLAUDE_SETTINGS = Path.home() / ".claude" / "settings.json"
HOOK_MARK = "claude_approval_hook.py"


def claude_hook_command():
    return f'"{python_exe(False)}" -I "{APP_DIR / HOOK_MARK}"'


def _read_claude_settings(path):
    if not path.exists():
        return {}
    text = path.read_text(encoding="utf-8")
    return json.loads(text) if text.strip() else {}


def _strip_our_hook(data):
    lst = data.get("hooks", {}).get("PermissionRequest", [])
    keep = [g for g in lst if HOOK_MARK not in json.dumps(g)]
    if keep:
        data["hooks"]["PermissionRequest"] = keep
    elif "hooks" in data:
        data["hooks"].pop("PermissionRequest", None)
        if not data["hooks"]:
            data.pop("hooks")


def install_claude_hook(path=CLAUDE_SETTINGS):
    if not (APP_DIR / HOOK_MARK).exists():
        raise FileNotFoundError(f"{HOOK_MARK} tidak ada di folder aplikasi")
    data = _read_claude_settings(path)  # error JSON -> tidak menimpa apa pun
    backup = path.with_name(path.name + ".bak-dynamicisland")
    if path.exists() and not backup.exists():
        backup.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
    _strip_our_hook(data)
    # program & argumen terpisah: di Windows tanpa Git Bash, Claude Code menjalankan "command" lewat PowerShell,
    # yang menolak bentuk '"python.exe" -I "..."' (hook gagal -> permintaan ikut terblokir).
    data.setdefault("hooks", {}).setdefault("PermissionRequest", []).append(
        {"matcher": "*", "hooks": [{"type": "command", "command": str(python_exe(False)),
                                    "args": ["-I", str(APP_DIR / HOOK_MARK)], "timeout": 120}]})
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def uninstall_claude_hook(path=CLAUDE_SETTINGS):
    data = _read_claude_settings(path)
    _strip_our_hook(data)
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def is_claude_hook_installed(path=CLAUDE_SETTINGS):
    try:
        return HOOK_MARK in json.dumps(_read_claude_settings(path).get("hooks", {}))
    except Exception:
        return False


# =====================================================================
# Tombol pintasan aplikasi
#   Island sendiri tetap tanpa koneksi: alamat web dibuka oleh browser default Anda.
# =====================================================================
START_MENU_DIRS = [Path(os.environ.get("APPDATA", "")) / r"Microsoft\Windows\Start Menu\Programs",
                   Path(os.environ.get("PROGRAMDATA", "")) / r"Microsoft\Windows\Start Menu\Programs"]

CAMERA_AUMID = "Microsoft.WindowsCamera_8wekyb3d8bbwe!App"
RECORDER_AUMID = "Microsoft.WindowsSoundRecorder_8wekyb3d8bbwe!App"

LAUNCHERS = [
    # key, label, glyph/huruf, warna, cara membuka
    ("whatsapp", "WhatsApp", G["chat"], QColor(37, 211, 102), {"url": "https://web.whatsapp.com/",
                                                              "title": "whatsapp"}),
    ("gmail", "Gmail", "\uE715", QColor(234, 67, 53), {"url": "https://mail.google.com/", "title": "gmail"}),
    ("outlook", "Outlook", "\uE715", QColor(0, 114, 198), {"url": "https://outlook.office.com/mail/",
                                                           "title": "outlook"}),
    ("teams", "Teams", "T", QColor(98, 100, 167), {"url": "https://teams.microsoft.com/",
                                                   "title": "microsoft teams"}),
    ("ytmusic", "YT Music", G["music"], QColor(230, 0, 50), {"url": "https://music.youtube.com/",
                                                            "title": "youtube music"}),
    ("youtube", "YouTube", G["play"], QColor(255, 0, 0), {"url": "https://www.youtube.com/",
                                                         "title_end": "- youtube"}),
    ("gemini", "Gemini", "✦", QColor(66, 133, 244), {"url": "https://gemini.google.com/", "title": "gemini"}),
    ("claude", "Claude", "C", QColor(217, 119, 87), {"exe": "claude.exe", "names": ["Claude"],
                                                    "aumids": ["Claude_pzs8sxrjxfjjc!Claude"],
                                                    "paths": [r"%LOCALAPPDATA%\AnthropicClaude\claude.exe"]}),
    ("grok", "Grok", "G", QColor(40, 40, 44), {"title": "grok", "names": ["Grok Bot", "Grok"],
                                              "aumids": ["electron.app.Grok Bot"]}),
    ("notepad", "Notepad", G["edit"], QColor(0, 103, 192), {"exe": "notepad.exe", "cmd": "notepad.exe"}),
    ("camera", "Kamera", "\uE714", QColor(0, 120, 110), {"aumids": [CAMERA_AUMID]}),
    ("soundrec", "Rekam suara", "\uE720", QColor(196, 43, 28), {"aumids": [RECORDER_AUMID]}),
    ("screenshot", "Screenshot", "\uE722", QColor(136, 84, 208), {"action": "screenshot"}),
    ("record", "Rekam layar", "\uE7C8", QColor(214, 48, 49), {"action": "record"}),
]
CATALOG = {l[0]: l for l in LAUNCHERS}

# pilihan awal saat instalasi baru
DEFAULT_LAUNCHERS = ["ytmusic", "youtube", "whatsapp", "gmail", "outlook", "teams",
                     "record", "screenshot", "soundrec", "camera", "notepad"]
# pintasan yang tampil di versi sebelumnya (pengguna lama tidak kehilangan apa pun)
LEGACY_LAUNCHERS = ["whatsapp", "ytmusic", "youtube", "gemini", "claude", "grok",
                    "notepad", "camera", "soundrec", "screenshot", "record"]
MAX_LAUNCHERS = 17  # + tile "Tambah" = 3 baris
CUSTOM_COLORS = [QColor(0, 120, 212), QColor(16, 124, 16), QColor(202, 80, 16), QColor(135, 100, 184),
                 QColor(0, 153, 188), QColor(194, 57, 179), QColor(118, 118, 118), QColor(232, 17, 35)]


def clean_web_url(text):
    """Hanya alamat web http/https yang valid. Return URL bersih atau None.
    (Mencegah pintasan dipakai untuk menjalankan program/file lokal lewat os.startfile.)"""
    import urllib.parse
    t = (text or "").strip()
    if not t or len(t) > 2000 or re.search(r"[\s\"'<>`^{}|\\]", t):
        return None
    if not re.match(r"^[a-z][a-z0-9+.-]*://", t, re.I):
        t = "https://" + t
    try:
        u = urllib.parse.urlsplit(t)
    except ValueError:
        return None
    host = (u.hostname or "").lower()
    if u.scheme.lower() not in ("http", "https") or not host or u.username or u.password:
        return None
    if not (host == "localhost" or re.fullmatch(r"[a-z0-9-]+(\.[a-z0-9-]+)+", host)):
        return None
    return urllib.parse.urlunsplit((u.scheme.lower(), u.netloc.lower(), u.path or "/", u.query, u.fragment))


def custom_launcher(item):
    """{"key","label","url"} -> tuple pintasan seperti LAUNCHERS."""
    label = (item.get("label") or "Web").strip()[:24]
    color = CUSTOM_COLORS[sum(map(ord, item["url"])) % len(CUSTOM_COLORS)]
    letter = next((ch.upper() for ch in label if ch.isalnum()), "W")
    return (item["key"], label, letter, color, {"url": item["url"], "title": label.lower()})


def all_launchers(settings):
    """Semua pintasan yang bisa dipilih: bawaan + aplikasi web tambahan."""
    out = dict(CATALOG)
    for item in settings.get("custom_launchers") or []:
        if isinstance(item, dict) and clean_web_url(item.get("url")) == item.get("url"):
            out[item["key"]] = custom_launcher(item)
    return out


def active_launchers(settings):
    keys = settings.get("launchers")
    if keys is None:
        keys = DEFAULT_LAUNCHERS
    pool = all_launchers(settings)
    return [pool[k] for k in keys if k in pool][:MAX_LAUNCHERS]


# =====================================================================
# Screenshot & rekam layar (Snipping Tool bawaan Windows, lokal)
# =====================================================================
def _media_dir(location, sub):
    from PySide6.QtCore import QStandardPaths
    base = QStandardPaths.writableLocation(location) or str(Path.home())
    return Path(base) / sub


def screenshot_dir():
    from PySide6.QtCore import QStandardPaths
    return _media_dir(QStandardPaths.PicturesLocation, "Screenshots")


def recording_dirs():
    from PySide6.QtCore import QStandardPaths
    return [_media_dir(QStandardPaths.MoviesLocation, "Screen Recordings"),
            _media_dir(QStandardPaths.MoviesLocation, "Captures")]  # Xbox Game Bar


def _new_files(dirs, since, exts):
    out = []
    for d in dirs:
        try:
            for f in d.iterdir():
                if f.suffix.lower() in exts and f.stat().st_mtime >= since:
                    out.append(f)
        except OSError:
            pass
    return sorted(out, key=lambda f: f.stat().st_mtime)


def press_keys(*vks):
    for vk in vks:
        ctypes.windll.user32.keybd_event(vk, 0, 0, 0)
    for vk in reversed(vks):
        ctypes.windll.user32.keybd_event(vk, 0, 2, 0)


class CaptureWatcher(QObject):
    """Menunggu hasil screenshot/rekaman lalu memberi tahu island (untuk tombol Salin/Buka)."""
    finished = Signal(str, str)  # jenis ("shot"/"rec"), path

    def __init__(self):
        super().__init__()
        self.pending = None  # (jenis, waktu mulai, batas waktu)
        self._sizes = {}
        self._clip_image = None
        self.timer = QTimer(self, interval=1500, timeout=self._scan)
        QApplication.clipboard().dataChanged.connect(self._on_clipboard)

    def start(self, kind):
        now = time.time()
        self.pending = (kind, now - 1, now + (120 if kind == "shot" else 3 * 3600))
        self._sizes = {}
        self._clip_image = None
        self.timer.start()
        if kind == "shot":
            try:
                os.startfile("ms-screenclip:")  # pilih area seperti Win+Shift+S
            except OSError:
                self._fullscreen_fallback()
        else:
            press_keys(0x5B, 0x10, 0x52)  # Win+Shift+R: rekam layar Snipping Tool

    def _fullscreen_fallback(self):
        scr = QApplication.primaryScreen()
        self._clip_image = scr.grabWindow(0).toImage()
        self._save_clip()

    def _on_clipboard(self):
        if self.pending and self.pending[0] == "shot":
            img = QApplication.clipboard().image()
            if not img.isNull():
                self._clip_image = img
                QTimer.singleShot(1500, self._scan)  # beri waktu Snipping Tool menyimpan file

    def _save_clip(self):
        d = screenshot_dir()
        d.mkdir(parents=True, exist_ok=True)
        path = d / f"Screenshot {datetime.now():%Y-%m-%d %H%M%S}.png"
        self._clip_image.save(str(path), "PNG")
        self._done("shot", path)

    def _scan(self):
        if not self.pending:
            self.timer.stop()
            return
        kind, since, deadline = self.pending
        if time.time() > deadline:
            self.pending = None
            self.timer.stop()
            return
        if kind == "shot":
            files = _new_files([screenshot_dir()], since, {".png", ".jpg", ".jpeg"})
            if files:
                return self._done("shot", files[-1])
            if self._clip_image is not None:
                return self._save_clip()  # auto-simpan Snipping Tool mati -> simpan sendiri
        else:
            for f in _new_files(recording_dirs(), since, {".mp4", ".mkv", ".gif"}):
                size = f.stat().st_size
                if size > 0 and self._sizes.get(f) == size:
                    try:  # file masih ditulis? -> belum bisa dibuka eksklusif
                        with open(f, "rb+"):
                            pass
                    except OSError:
                        continue
                    return self._done("rec", f)
                self._sizes[f] = size

    def _done(self, kind, path):
        self.pending = None
        self.timer.stop()
        self.finished.emit(kind, str(path))


# =====================================================================
# Kontrol aplikasi Kamera & Perekam Suara Windows (UI Automation, lokal)
# =====================================================================
TOOL_WINDOWS = {"camera": re.compile(r"^(camera|kamera)$", re.I),
                "recorder": re.compile(r"^(sound recorder|perekam suara|perekam audio)$", re.I)}
STOP_RE = re.compile(r"stop|hentikan|berhenti", re.I)
SWITCH_RE = re.compile(r"switch to|beralih|ganti ke", re.I)
PAUSE_RE = re.compile(r"^(pause|jeda)", re.I)
RESUME_RE = re.compile(r"^(resume|lanjutkan)", re.I)


class ToolAppWorker(QObject):
    """Membaca status & menekan tombol di jendela Kamera / Perekam Suara (tanpa jaringan)."""
    updated = Signal(list)

    def __init__(self):
        super().__init__()
        self.enabled = True
        self.interval = 2.0
        self._q = __import__("queue").Queue()
        self._last = None
        threading.Thread(target=self._run, daemon=True).start()

    def action(self, session, name):
        self._q.put((session, name))

    # ---- helper UIA
    @staticmethod
    def _buttons(hwnd):
        out = {}
        for name, el in winsys.uia_buttons(hwnd, limit=300):
            try:
                aid = el.CurrentAutomationId or ""
            except Exception:
                aid = ""
            out.setdefault(aid or name, (name, el))
            out.setdefault("name:" + name.lower(), (name, el))
        return out

    @staticmethod
    def _find(btns, regex):
        for k, (name, el) in btns.items():
            if k.startswith("name:") and regex.search(name):
                return name, el
        return None

    def _state(self, kind, w):
        btns = self._buttons(w["hwnd"])
        s = {"key": f"tool:{kind}:{w['hwnd']}", "app_id": kind, "source": "tool", "kind": kind,
             "hwnd": w["hwnd"], "pid": w["pid"], "exe": "", "thumb": None, "current": False,
             "can_prev": False, "can_play": False, "can_next": False}
        if kind == "camera":
            photo = btns.get("CaptureButton_0", ("", None))[0]
            video = btns.get("CaptureButton_1", ("", None))[0]
            recording = bool(video and STOP_RE.search(video))
            mode = "photo" if photo and not SWITCH_RE.search(photo) else ("video" if video else "?")
            s.update(title="Kamera", app_name="Kamera Windows", playing=recording, recording=recording, mode=mode,
                     artist="● Merekam video" if recording else ("Mode foto" if mode == "photo" else "Mode video"))
        else:
            rec = btns.get("RecordButton", ("", None))[0]
            recording = bool(rec and STOP_RE.search(rec))
            paused = self._find(btns, RESUME_RE) is not None
            s.update(title="Perekam Suara", app_name="Perekam Suara Windows", playing=recording and not paused,
                     recording=recording, paused=paused,
                     artist=("⏸ Dijeda" if paused else "● Merekam") if recording else "Siap merekam")
        return s

    def _press(self, hwnd, key=None, regex=None):
        btns = self._buttons(hwnd)
        hit = btns.get(key) if key else self._find(btns, regex)
        if hit:
            winsys.uia_press(hit[1])
            return hit[0]
        return None

    def _do(self, s, name):
        hwnd = s["hwnd"]
        if ctypes.windll.user32.IsIconic(hwnd):
            ctypes.windll.user32.ShowWindow(hwnd, 4)  # pulihkan tanpa mencuri fokus (app UWP berhenti saat minimize)
            time.sleep(0.8)
        if name == "tool_photo":
            label = self._press(hwnd, "CaptureButton_0")
            if label and SWITCH_RE.search(label):  # sedang mode video -> pindah ke foto dulu
                time.sleep(1.3)
                self._press(hwnd, "CaptureButton_0")
        elif name == "tool_video":
            label = self._press(hwnd, "CaptureButton_1")
            if label and SWITCH_RE.search(label):  # sedang mode foto -> pindah ke video lalu mulai
                time.sleep(1.5)
                self._press(hwnd, "CaptureButton_1")
        elif name == "tool_record":
            self._press(hwnd, "RecordButton")
        elif name == "tool_pause":
            self._press(hwnd, regex=re.compile(f"{PAUSE_RE.pattern}|{RESUME_RE.pattern}", re.I))

    def _run(self):
        import queue as _queue
        next_scan = 0.0
        while True:
            try:
                item = self._q.get(timeout=0.5)
            except _queue.Empty:
                item = None
            try:
                if item:
                    self._do(*item)
                    time.sleep(0.4)
                    next_scan = 0  # status terbaru segera
                if time.time() < next_scan:
                    continue
                next_scan = time.time() + self.interval
                out = []
                if self.enabled:
                    for w in winsys.list_windows():
                        for kind, rx in TOOL_WINDOWS.items():
                            if rx.match(w["title"].strip()):
                                out.append(self._state(kind, w))
                if out != self._last:
                    self._last = out
                    self.updated.emit(out)
            except Exception:
                time.sleep(1)


IGNORED_TOAST_APPS = re.compile(r"snipping|screensketch|screenclip|windowscamera|\bcamera\b|kamera|"
                                r"soundrecorder|sound recorder|perekam", re.I)

BROWSERS = {"chrome.exe", "msedge.exe", "firefox.exe", "brave.exe", "opera.exe", "vivaldi.exe"}


def _find_start_shortcut(names):
    wanted = {n.lower() for n in names}
    for d in START_MENU_DIRS:
        if d.exists():
            for lnk in d.rglob("*.lnk"):
                if lnk.stem.lower() in wanted:
                    return lnk
    return None


def launch_app(spec):
    """Buka aplikasi/situs. Jika sudah terbuka, jendelanya dibawa ke depan. Return True jika berhasil."""
    exe, title, title_end = spec.get("exe"), spec.get("title"), spec.get("title_end")
    web = "url" in spec
    if exe or title or title_end:
        for w in winsys.list_windows():
            name, t = w["exe_name"].lower(), w["title"].lower()
            if web and name not in BROWSERS:
                continue  # versi web saja: jangan tertukar dengan aplikasi desktop (mis. WhatsApp desktop)
            if not web and name in BROWSERS:
                continue  # aplikasi desktop (Claude, Grok): jangan tertukar dengan tab browser
            t = re.sub(r"\s*[-—]\s*(google chrome|microsoft\u200b? edge|mozilla firefox|brave|opera)$", "", t)
            t = re.sub(r"^\(\d+\)\s*", "", t)  # "(3) WhatsApp" -> "WhatsApp"
            if ((exe and name == exe) or (title and title in t) or (title_end and t.endswith(title_end))):
                winsys.focus_window(w["hwnd"])
                return True
    try:
        if "url" in spec:
            os.startfile(spec["url"])  # dibuka browser default, bukan oleh island
            return True
        if "cmd" in spec:
            os.startfile(spec["cmd"])
            return True
        lnk = _find_start_shortcut(spec.get("names", []))
        if lnk:
            os.startfile(str(lnk))
            return True
        for p in spec.get("paths", []):
            p = os.path.expandvars(p)
            if os.path.exists(p):
                os.startfile(p)
                return True
        for aumid in spec.get("aumids", []):
            try:
                os.startfile("shell:AppsFolder\\" + aumid)
                return True
            except OSError:
                pass
    except OSError:
        pass
    return False


# =====================================================================
# Shortcut "Dynamic Island" di Desktop & Start Menu
# =====================================================================
ICON_FILE = CONFIG_DIR / "dynamic_island_v2.ico"


def _desktop_dir():
    buf = ctypes.create_unicode_buffer(260)
    ctypes.windll.shell32.SHGetFolderPathW(None, 0x0010, None, 0, buf)  # CSIDL_DESKTOPDIRECTORY
    return Path(buf.value or Path.home() / "Desktop")


def shortcut_paths():
    return [_desktop_dir() / "Dynamic Island.lnk", START_MENU_DIRS[0] / "Dynamic Island.lnk"]


def shortcuts_installed():
    return all(p.exists() for p in shortcut_paths())


def install_shortcuts():
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    if APP_ICON_ICO.exists():
        # salin agar shortcut tetap berikon walau folder aplikasi dipindah, dan Windows tidak memakai cache lama
        ICON_FILE.write_bytes(APP_ICON_ICO.read_bytes())
    else:
        make_icon().pixmap(256, 256).save(str(ICON_FILE), "ICO")
    import comtypes.client
    shell = comtypes.client.CreateObject("WScript.Shell", dynamic=True)
    for path in shortcut_paths():
        path.parent.mkdir(parents=True, exist_ok=True)
        sc = shell.CreateShortcut(str(path))
        sc.TargetPath = str(python_exe(True))
        sc.Arguments = f'"{APP_DIR / "dynamic_island.py"}"'
        sc.WorkingDirectory = str(APP_DIR)
        sc.Description = "Dynamic Island (offline)"
        if ICON_FILE.exists():
            sc.IconLocation = f"{ICON_FILE},0"
        sc.Save()
        try:
            set_shortcut_app_id(path)  # ikon yang di-pin menyatu dengan jendela aplikasi
        except Exception:
            pass


def uninstall_shortcuts():
    for p in shortcut_paths():
        try:
            p.unlink()
        except OSError:
            pass


# =====================================================================
# Island
# =====================================================================
class EdgeLight(QWidget):
    """Lampu tepi: bingkai terang di pinggir layar untuk menerangi wajah di depan kamera.
    Klik tembus ke aplikasi di bawahnya, dan tidak ikut terlihat di screenshot/share layar.
    Kecerahan layar (lampu latar) selalu berlaku untuk seluruh layar. Agar hanya pinggirnya yang terang,
    lampu latar dinaikkan penuh dan selain bingkai digelapkan kembali (`dim`) ke kecerahan semula."""
    TONES = {"cool": ("Putih", QColor(232, 242, 255)), "neutral": ("Netral", QColor(255, 249, 240)),
             "warm": ("Hangat", QColor(255, 214, 170))}

    def __init__(self, island):
        super().__init__()
        self.island = island
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
                            | Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.level, self.color = 0.4, self.TONES["neutral"][1]
        self.frame = QRectF()
        self.dim = 0.0    # 0..1, kegelapan lapisan di luar bingkai
        self.glow = 1.0   # meredup saat kursor di pinggir
        self._fg = 0
        self.space = winsys.EdgeReserve()  # aplikasi yang di-maximize mengecil ke dalam bingkai
        self._screen = None                # (layar, skala) yang ruangnya sedang dipesan
        self.pointer_timer = QTimer(self, interval=120, timeout=self._follow)
        self.space_timer = QTimer(self, singleShot=True, interval=350, timeout=self._reserve)

    @staticmethod
    def dim_for(wanted, backlight):
        """Kegelapan lapisan hitam agar lampu latar `backlight` terlihat seperti `wanted` (gamma 2.2)."""
        lum = lambda b: 0.05 + 0.95 * b  # 0% di laptop tidak benar-benar gelap
        return 1 - min(1.0, lum(wanted) / lum(backlight)) ** (1 / 2.2)

    def set_dim(self, dim):
        if abs(dim - self.dim) > 0.001:
            self.dim = dim
            self.update()

    def configure(self, level, tone):
        if level != self.level and self.isVisible():
            self.space_timer.start()  # tunggu slider berhenti, agar jendela lain tidak berubah ukuran terus
        self.level = level
        self.color = self.TONES.get(tone, self.TONES["neutral"])[1]
        self.update()

    def thickness(self):
        return 16 + 104 * self.level

    def turn_on(self):
        self._follow()
        self.show()
        winsys.exclude_from_capture(int(self.winId()))
        self.pointer_timer.start()
        self.island.raise_()

    def turn_off(self):
        self.pointer_timer.stop()
        self.space_timer.stop()
        self.space.release()
        self._screen = None
        self.hide()

    def _reserve(self):
        if self._screen:
            monitor, scale = self._screen
            self.space.reserve(monitor, round(self.thickness() * scale))

    def _follow(self):
        """Ikuti layar tempat island berada; meredup saat kursor di pinggir agar isi di baliknya terlihat."""
        scr = QApplication.screenAt(self.island.geometry().center()) or QApplication.primaryScreen()
        full = scr.geometry().adjusted(0, 0, 0, -1)  # -1: jangan dianggap aplikasi layar penuh oleh Windows
        if full != self.geometry():
            self.setGeometry(full)
        monitor, _ = self.space.monitor_rects(int(self.winId()))
        scale = scr.devicePixelRatio()
        if self._screen != (monitor, scale):  # baru menyala, pindah layar, atau resolusi berubah
            self.space.release()
            self._screen = (monitor, scale)
            _, work = self.space.monitor_rects(int(self.winId()))  # bingkai tidak menutupi taskbar
            self.frame = QRectF((work[0] - monitor[0]) / scale, (work[1] - monitor[1]) / scale,
                                (work[2] - work[0]) / scale, (work[3] - work[1]) / scale
                                ) & QRectF(0, 0, full.width(), full.height())
            self._reserve()
            self.update()
        geo = self.frame.toAlignedRect().translated(full.topLeft())
        fg = winsys.foreground_window()
        if fg != self._fg:  # taskbar bisa naik ke atas lapisan saat diklik
            self._fg = fg
            if self.isVisible() and not winsys.foreground_is_own():
                self.raise_()
                self.island.raise_()
        t = round(self.thickness())
        pos = QCursor.pos()
        near = (geo.contains(pos) and not geo.adjusted(t, t, -t, -t).contains(pos)
                and not self.island.geometry().contains(pos))
        glow = 0.15 if near else 1.0  # hanya bingkai yang meredup; bagian tengah tidak berubah
        if glow != self.glow:
            self.glow = glow
            self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if self.dim > 0:
            p.fillRect(self.rect(), QColor(0, 0, 0, round(255 * self.dim)))
        p.setOpacity(self.glow)
        r, t = self.frame, self.thickness()
        solid = t * 0.6
        inner = 10 + t  # sudut dalam sedikit membulat, tidak memotong sudut jendela
        path = QPainterPath()
        path.setFillRule(Qt.OddEvenFill)
        path.addRect(r)
        path.addRoundedRect(r.adjusted(solid, solid, -solid, -solid), inner - solid, inner - solid)
        p.fillPath(path, self.color)
        p.setBrush(Qt.NoBrush)
        d = solid + 0.5
        while d < t:  # memudar halus ke arah dalam
            c = QColor(self.color)
            c.setAlphaF((1 - (d - solid) / (t - solid)) ** 1.5)
            p.setPen(QPen(c, 1))
            p.drawRoundedRect(r.adjusted(d, d, -d, -d), inner - d, inner - d)
            d += 1
        p.end()


class DynamicIsland(QWidget):
    MODE_COMPACT, MODE_EXPANDED, MODE_NOTIFY, MODE_APPS, MODE_APPROVAL = range(5)
    open_settings = Signal()
    open_launchers = Signal()
    visibility_changed = Signal(bool)
    quiet_changed = Signal(bool)
    language_changed = Signal(str)

    def toggle_language(self):
        self.set_language("en" if current_language() == "id" else "id")

    def set_language(self, code):
        self.settings.set("language", code)
        set_language(code)
        self.update()
        self.language_changed.emit(current_language())

    def __init__(self, settings, hub, audio):
        super().__init__()
        self.settings, self.hub, self.audio = settings, hub, audio
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setMouseTracking(True)
        self.pal = THEMES.get(settings.get("theme"), THEMES["dark"])
        self.icon_family = icon_family()
        self._fonts = {}

        self.mode = self.MODE_COMPACT
        self.hovered = False
        self._size = QSizeF(SIZE_IDLE)
        self._content_opacity = 1.0
        self._idle_opacity = 1.0
        self._slide = 0.0
        self.buttons = {}
        self._slider_rect = QRectF()
        self._seek_rect = QRectF()
        self._seek_value = None

        self.sessions, self.pages = [], []
        self.selected_key = None
        self.manual_until = 0.0
        self._last_track = None
        self._pix = {}
        self.notify_data = None
        self.battery = None
        self.cpu = self.ram = 0.0
        self.audio_state = {"master": None, "master_muted": False, "apps": []}
        self._pending_volume = None
        self.brightness = None         # 0..1, None = layar tidak mendukung
        self._bright_rect = QRectF()
        self._bright_until = 0.0       # abaikan nilai lama dari Windows sesaat setelah digeser
        self.bright = winsys.BrightnessWorker()  # dijalankan di main()
        self.bright.updated.connect(self._on_brightness)
        self.edge = EdgeLight(self)
        self.edge_on = False
        self._edge_boost = False       # True: lampu latar penuh, slider kecerahan mengatur bagian tengah saja
        self._edge_wait = False        # menunggu nilai kecerahan terkini sebelum menaikkan lampu latar
        self._edge_rect = QRectF()
        self._edge_seen = 0.0          # terakhir kali ada rapat/kamera saat lampu tepi menyala

        self.apps_list = []
        self.apps_scroll = 0
        self._icon_cache = {}
        self.approvals = []
        self._hidden_approvals = set()
        self.launchers = active_launchers(settings)
        self.capture = CaptureWatcher()
        self.capture.finished.connect(self._on_capture_done)
        self.tool_sessions = []
        self.tools = ToolAppWorker()
        self.tools.enabled = not settings.get("quiet_mode")
        self.tools.updated.connect(self._on_tools)
        # mode rapat: island hanya menampilkan kontrol rapat (mic, kamera, share)
        self.meeting_mode = False
        self._meet_offered = set()     # rapat yang sudah ditawari (sekali per rapat)
        self._meeting_seen = 0.0       # terakhir kali ada rapat saat mode rapat aktif

        # posisi (pusat-x & atas), bisa digeser
        pos = settings.get("pos")
        self.anchor = QPointF(*pos) if pos else None

        # mouse
        self._press = None        # (pos lokal, pos global, anchor awal)
        self._drag = None         # None | "move" | "swipe" | "slider" | "bright" | "edge" | "seek"
        self._wheel_acc = 0
        self._wheel_time = 0.0
        self._mouse_was_down = False
        self._last_fg = 0
        self.other_app_active = False

        self.size_anim = QPropertyAnimation(self, b"islandSize", self)
        curve = QEasingCurve(QEasingCurve.OutBack)
        curve.setOvershoot(1.12)
        self.size_anim.setEasingCurve(curve)
        self.size_anim.setDuration(440)
        self.fade_anim = self._make_anim(240, lambda v: setattr(self, "_content_opacity", v))
        self.idle_anim = self._make_anim(300, lambda v: setattr(self, "_idle_opacity", v))
        self.slide_anim = self._make_anim(300, lambda v: setattr(self, "_slide", v))

        # timer — sebisa mungkin jarang (hemat CPU)
        self.anim_timer = QTimer(self, interval=50, timeout=self.update)  # equalizer, hanya saat perlu
        QTimer(self, interval=1000, timeout=self._tick).start()
        QTimer(self, interval=300, timeout=self._check_foreground).start()
        self.outside_timer = QTimer(self, interval=50, timeout=self._check_outside)
        self.expand_timer = QTimer(self, singleShot=True, interval=450, timeout=self._hover_expand)
        self.collapse_timer = QTimer(self, singleShot=True, interval=450, timeout=self._hover_collapse)
        self.notify_timer = QTimer(self, singleShot=True, interval=2800, timeout=self._end_notify)
        self.volume_timer = QTimer(self, singleShot=True, interval=60, timeout=self._flush_volume)
        self._stats_next = 0.0
        self._update_stats(first=True)

        hub.sessions_changed.connect(self.on_sessions)
        hub.pipe.approval_requested.connect(self.add_approval)
        hub.pipe.approval_cancelled.connect(self.remove_approval)
        hub.system.dialogs_updated.connect(self._on_dialogs)
        hub.media.toasts_updated.connect(self._on_toasts)
        hub.media.toasts_present.connect(self._on_toasts_present)
        audio.updated.connect(self._on_audio)
        self._apply_geometry()

    # ------------------------------------------------------------ util animasi
    def _make_anim(self, ms, setter):
        a = QVariantAnimation(self)
        a.setDuration(ms)
        a.setEasingCurve(QEasingCurve.OutCubic)
        a.valueChanged.connect(lambda v: (setter(float(v)), self.update()))
        return a

    def _run_anim(self, anim, start, end):
        anim.stop()
        anim.setStartValue(float(start))
        anim.setEndValue(float(end))
        anim.start()

    def set_theme(self, name):
        self.pal = THEMES.get(name, THEMES["dark"])
        self.update()

    # ------------------------------------------------------------ ukuran & posisi
    def _get_size(self):
        return self._size

    def _set_size(self, s):
        self._size = QSizeF(s)
        self._apply_geometry()
        self.update()

    islandSize = Property(QSizeF, _get_size, _set_size)

    def _screen_geo(self):
        if self.anchor is not None:
            scr = QApplication.screenAt(QPoint(int(self.anchor.x()), int(self.anchor.y()) + 5))
            if scr is not None:
                return scr.geometry()
        return QApplication.primaryScreen().geometry()

    def _anchor(self):
        geo = self._screen_geo()
        if self.anchor is None:
            return QPointF(geo.center().x(), geo.y() + TOP_MARGIN)
        return self.anchor

    def _apply_geometry(self):
        geo = self._screen_geo()
        a = self._anchor()
        w, h = max(1, round(self._size.width())), max(1, round(self._size.height()))
        x = int(min(max(a.x() - w / 2, geo.left() + 4), geo.right() - w - 4))
        y = int(min(max(a.y(), geo.top()), geo.bottom() - h - 4))
        self.setGeometry(x, y, w, h)

    def reset_position(self):
        self.anchor = None
        self.settings.set("pos", None)
        self._apply_geometry()

    def _target_size(self):
        m = self.mode
        if m == self.MODE_EXPANDED:
            return QSizeF(EXPANDED_W, self._expanded_height())
        if m == self.MODE_NOTIFY:
            return SIZE_NOTIFY
        if m == self.MODE_APPS:
            return QSizeF(EXPANDED_W, 56 + max(1, min(len(self.apps_list), 8)) * 34 + 10)
        if m == self.MODE_APPROVAL:
            return QSizeF(410, 214)
        mini = self.other_app_active and not self.hovered and not self.approvals
        if self.current():
            return SIZE_MEDIA_HOVER if self.hovered else (SIZE_MEDIA_MINI if mini else SIZE_MEDIA)
        return SIZE_IDLE_HOVER if self.hovered else (SIZE_IDLE_MINI if mini else SIZE_IDLE)

    LAUNCH_ROW_H = 54

    MEETING_H = 252  # kontrol rapat + slider volume
    BRIGHT_H = 30    # baris slider kecerahan

    def _bright_h(self):
        return 0 if self.brightness is None else self.BRIGHT_H

    def _sliders_h(self):
        """Tinggi baris tambahan: kecerahan (jika didukung) + lampu tepi (saat menyala)."""
        return self._bright_h() + (self.BRIGHT_H if self.edge_on else 0)

    def _expanded_height(self):
        if self.meeting_mode:
            return self.MEETING_H + self._sliders_h()
        if self.quiet:
            return 206 + self._seek_h() + self._sliders_h()
        return 244 + self._seek_h() + self._sliders_h() + self.LAUNCH_ROW_H * self._launch_rows()

    def _animate(self, fade=True):
        target = self._target_size()
        if self.size_anim.state() == QPropertyAnimation.Running and self.size_anim.endValue() == target:
            return
        if self.size_anim.state() != QPropertyAnimation.Running and self._size == target:
            self._update_idle_opacity()
            return
        self.size_anim.stop()
        self.size_anim.setStartValue(self._size)
        self.size_anim.setEndValue(target)
        self.size_anim.start()
        if fade:
            self._content_opacity = 0.0
            self._run_anim(self.fade_anim, 0.0, 1.0)
        self._update_idle_opacity()

    def set_mode(self, mode):
        changed = mode != self.mode
        self.mode = mode
        is_open = mode in (self.MODE_EXPANDED, self.MODE_APPS, self.MODE_APPROVAL)
        if is_open:
            self._mouse_was_down = True  # abaikan klik yang membuka island
            self._last_fg = winsys.foreground_window()
            self.outside_timer.start()
        else:
            self.outside_timer.stop()
        self.audio.interval = 1.0 if is_open else 3.0
        self.hub.media.interval = 1.0 if is_open else 1.5
        self.bright.set_active(mode == self.MODE_EXPANDED or self.edge_on)
        if mode == self.MODE_EXPANDED and psutil and self.settings.get("show_stats"):
            self._update_stats()
        self._animate(fade=changed)
        self._sync_anim_timer()

    def expand(self):
        self.notify_timer.stop()
        self.collapse_timer.stop()
        if self.approvals:
            self.set_mode(self.MODE_APPROVAL)
        else:
            self.set_mode(self.MODE_EXPANDED)

    def collapse(self):
        if self.mode in (self.MODE_EXPANDED, self.MODE_APPS):
            self.set_mode(self.MODE_COMPACT)
        elif self.mode == self.MODE_APPROVAL:
            self.set_mode(self.MODE_COMPACT)  # approval tetap tersimpan; muncul lagi saat dibuka

    @property
    def quiet(self):
        return bool(self.settings.get("quiet_mode"))

    def set_quiet(self, on):
        """Mode senyap: tanpa notifikasi/approval/volume/pintasan — hanya kontrol media,
        sembunyikan, dan tutup. Pemindaian latar juga dihentikan (lebih hemat)."""
        self.settings.set("quiet_mode", bool(on))
        s, hub = self.settings, self.hub
        hub.system.dialogs_enabled = not on and bool(s.get("dialogs"))
        hub.system.meetings_enabled = not on and bool(s.get("desktop_meetings"))
        self.tools.enabled = not on
        if on:
            self.tool_sessions = []
        hub.media.toast_enabled = not on and s.get("toast_mode") != "off"
        if on:
            for a in list(self.approvals):
                if a["source"] == "pipe":
                    hub.pipe.answer(a["id"], "ask")  # Claude Code menampilkan dialognya sendiri
            self.approvals = []
            self.notify_timer.stop()
        self.refresh_active()
        if self.mode in (self.MODE_APPS, self.MODE_APPROVAL, self.MODE_NOTIFY):
            self.set_mode(self.MODE_EXPANDED if self.mode != self.MODE_NOTIFY else self.MODE_COMPACT)
        else:
            self._animate(fade=False)
        self.quiet_changed.emit(bool(on))
        self.update()

    def set_meeting_mode(self, on, key=None):
        """Mode rapat: island hanya berisi kontrol rapat (mic, kamera, share) — tanpa pintasan,
        notifikasi media atau kartu notifikasi. Keluar otomatis saat rapat selesai."""
        on = bool(on)
        if on and self.quiet:
            self.set_quiet(False)  # mode senyap menyembunyikan rapat; mode rapat butuh kontrolnya
        self.meeting_mode = on
        # 0 = belum ada rapat sejak mode dinyalakan manual (tunggu, jangan keluar otomatis)
        self._meeting_seen = time.time() if (on and key) else 0.0
        # kartu tawaran rapat tidak relevan lagi
        for a in [a for a in self.approvals if a["source"] == "meeting"]:
            self._hidden_approvals.add(a["id"])
            self.remove_approval(a["id"])
        if on:
            self.notify_timer.stop()
            for a in list(self.approvals):
                if a["source"] in ("toast", "dialog"):
                    self._hidden_approvals.add(a["id"])
                    self.remove_approval(a["id"])
                elif a["source"] == "pipe":
                    self.hub.pipe.answer(a["id"], "ask")  # aplikasinya menampilkan dialognya sendiri
                    self.remove_approval(a["id"])
            if key:
                self.selected_key = key
                self.manual_until = time.time() + 30
        self.refresh_active()
        if self.mode in (self.MODE_APPS, self.MODE_NOTIFY) or (on and self.mode == self.MODE_APPROVAL
                                                               and not self.approvals):
            self.set_mode(self.MODE_COMPACT)
        else:
            self._animate(fade=False)
        self.update()

    def _check_meetings(self):
        """Tawarkan mode rapat saat rapat baru terdeteksi; keluar otomatis saat rapat selesai."""
        meetings = [s for s in self.sessions if s["kind"] in MEETING_KINDS and self.settings.is_allowed(s["app_id"])]
        keys = {s["key"] for s in meetings}
        # rapat yang sudah selesai -> hapus kartu tawarannya
        for a in [a for a in self.approvals if a["source"] == "meeting" and a["meet_key"] not in keys]:
            self.remove_approval(a["id"])
        now = time.time()
        if self.meeting_mode:
            self._meet_offered |= keys  # keluar manual di tengah rapat -> jangan ditawari lagi
            if meetings:
                self._meeting_seen = now
            elif self._meeting_seen and now - self._meeting_seen > 15:
                self.set_meeting_mode(False)
                self._notify_force(G["people"], "Mode rapat selesai", "Rapat sudah berakhir", GREEN)
            return
        if not self.settings.get("meeting_prompt") or self.quiet:
            self._meet_offered |= keys
            return
        for s in meetings:
            if s["key"] in self._meet_offered:
                continue
            self._meet_offered.add(s["key"])
            self.add_approval({
                "id": f"meet:{s['key']}", "source": "meeting", "meet_key": s["key"], "app": s["app_name"],
                "title": "Rapat terdeteksi. Masuk mode rapat?",
                "text": "Island hanya menampilkan kontrol rapat (mic, kamera, share), screenshot, rekam layar dan volume sampai rapat selesai.",
                "buttons": [("enter", "Mode rapat"), ("skip", "Tidak")],
            })

    def _notify_force(self, *args):
        """Pesan balasan atas klik pengguna sendiri (tetap tampil walau mode senyap)."""
        if self.mode in (self.MODE_COMPACT, self.MODE_NOTIFY):
            self.notify_data = dict(icon=args[0], title=args[1], subtitle=args[2], color=args[3], session=None)
            self.set_mode(self.MODE_NOTIFY)
            self.notify_timer.start()

    def notify(self, icon, title, subtitle="", color=GREEN, session=None):
        if self.quiet or self.meeting_mode:
            return
        if self.mode != self.MODE_COMPACT and self.mode != self.MODE_NOTIFY:
            return
        self.notify_data = dict(icon=icon, title=title, subtitle=subtitle, color=color, session=session)
        self.set_mode(self.MODE_NOTIFY)
        self.notify_timer.start()

    def _end_notify(self):
        if self.mode == self.MODE_NOTIFY:
            self.set_mode(self.MODE_APPROVAL if self.approvals else self.MODE_COMPACT)

    def toggle_visible(self):
        if self.isVisible():
            self.hide_island()
        else:
            self.show()
            self.visibility_changed.emit(True)

    def hide_island(self):
        self.collapse()
        self.hide()
        self.visibility_changed.emit(False)

    # ------------------------------------------------------------ hover, klik luar, transparansi
    def _hover_expand(self):
        if self.hovered and self.mode == self.MODE_COMPACT and self._press is None:
            self.expand()

    def _hover_collapse(self):
        if not self.hovered and self.mode in (self.MODE_EXPANDED, self.MODE_APPS) and self._press is None:
            self.collapse()

    def _check_outside(self):
        # 1) klik mouse di luar island
        down = winsys.mouse_buttons_down()
        if down and not self._mouse_was_down and not self.frameGeometry().contains(QCursor.pos()):
            if self.mode != self.MODE_APPROVAL:
                self.collapse()
            elif self.approvals and self.approvals[0]["source"] == "capture":
                self._clear_capture_cards()  # kartu hasil hanya informasi: hilang saat klik di luar
        self._mouse_was_down = down
        # 2) pindah ke aplikasi lain (juga berlaku untuk aplikasi admin seperti Task Manager,
        #    yang klik mouse-nya tidak bisa dibaca karena dilindungi Windows)
        fg = winsys.foreground_window()
        if fg != self._last_fg:
            self._last_fg = fg
            if fg and not winsys.foreground_is_own():
                if self.mode in (self.MODE_EXPANDED, self.MODE_APPS):
                    self.collapse()
                elif self.approvals and self.approvals[0]["source"] == "capture":
                    self._clear_capture_cards()

    def _check_foreground(self):
        other = winsys.foreground_is_other_app()
        if other != self.other_app_active:
            self.other_app_active = other
            self._update_idle_opacity()
            if self.mode == self.MODE_COMPACT:
                self._animate(fade=False)  # mengecil/membesar ke ukuran ramping

    def _update_idle_opacity(self):
        dim = (self.settings.get("dim_when_inactive") and self.other_app_active
               and self.mode == self.MODE_COMPACT and not self.hovered)
        target = IDLE_OPACITY if dim else 1.0
        running = self.idle_anim.state() == QVariantAnimation.Running
        heading = float(self.idle_anim.endValue()) if running else self._idle_opacity
        if abs(target - heading) > 0.01:
            self._run_anim(self.idle_anim, self._idle_opacity, target)

    # ------------------------------------------------------------ timer berkala
    def _tick(self):
        now = time.time()
        if self.mode == self.MODE_EXPANDED:
            if psutil and self.settings.get("show_stats") and now >= self._stats_next:
                self._update_stats()
        elif now >= self._stats_next + 28:
            self._update_stats()  # baterai: cukup tiap ~30 dtk saat tertutup
        if self.mode == self.MODE_APPS:
            self.refresh_apps()
        self._expire_toasts()
        self._check_edge_light(now)
        self._sync_anim_timer()
        if not self.anim_timer.isActive():
            self.update()  # jam

    def _sync_anim_timer(self):
        cur = self.current()
        need = self.isVisible() and (
            (cur is not None and cur.get("playing") and self.mode in (self.MODE_COMPACT, self.MODE_EXPANDED))
            or self.mode == self.MODE_NOTIFY)
        if need and not self.anim_timer.isActive():
            self.anim_timer.start()
        elif not need and self.anim_timer.isActive():
            self.anim_timer.stop()

    def _update_stats(self, first=False):
        self._stats_next = time.time() + 2
        if psutil is None:
            return
        if self.mode == self.MODE_EXPANDED or first:
            self.cpu = psutil.cpu_percent(interval=None)
            self.ram = psutil.virtual_memory().percent
        try:
            bat = psutil.sensors_battery()
        except Exception:
            bat = None
        if (bat is not None and not first and self.battery is not None and self.settings.get("notify_battery")):
            if bat.power_plugged and not self.battery.power_plugged:
                self.notify(G["plug"], "Mengisi daya", f"{int(bat.percent)}%", GREEN)
            elif not bat.power_plugged and self.battery.power_plugged:
                self.notify(G["plug"], "Charger dicabut", f"{int(bat.percent)}%", ORANGE)
            elif not bat.power_plugged and bat.percent <= 20 < self.battery.percent:
                self.notify(G["bat_low"], "Baterai lemah", f"{int(bat.percent)}% tersisa", RED)
        self.battery = bat

    # ------------------------------------------------------------ sesi / halaman
    def current(self):
        return next((s for s in self.pages if s["key"] == self.selected_key), None)

    def on_sessions(self, sessions):
        self.sessions = sessions
        self.refresh_active()
        self._check_meetings()

    def _on_tools(self, tools):
        new_keys = {t["key"] for t in tools} - {t["key"] for t in self.tool_sessions}
        self.tool_sessions = [] if self.quiet else tools
        if new_keys and not self.quiet:  # Kamera/Perekam baru dibuka -> langsung tampil di island
            self.selected_key = sorted(new_keys)[0]
            self.manual_until = time.time() + 20
        self.refresh_active()
        self.update()

    def refresh_active(self):
        had = self.current() is not None
        self.pages = [s for s in self.sessions + self.tool_sessions if self.settings.is_allowed(s["app_id"])
                      and (s["title"] or s["kind"] in MEETING_KINDS)]
        if self.meeting_mode:  # mode rapat: hanya rapat
            self.pages = [s for s in self.pages if s["kind"] in MEETING_KINDS]
        elif self.quiet:  # mode senyap: hanya media (lagu/video)
            self.pages = [s for s in self.pages if s["kind"] not in MEETING_KINDS and s["kind"] not in NON_MEDIA_KINDS]
        cur = self.current()
        auto = time.time() > self.manual_until
        someone_playing = any(s["playing"] and s["kind"] != "audio" for s in self.pages)
        if cur is None or (auto and not cur["playing"] and someone_playing):
            rank = (lambda s: (s["kind"] == "audio", not s["playing"], not s["current"]))
            pick = min(self.pages, key=rank) if self.pages else None
            self.selected_key = pick["key"] if pick else None
            cur = pick
        track = (cur["key"], cur["title"], cur["artist"]) if cur else None
        if track != self._last_track:
            self._last_track = track
            if (cur and cur["kind"] not in MEETING_KINDS and cur["kind"] not in NON_MEDIA_KINDS and cur["playing"]
                    and self.settings.get("notify_media")):
                self.notify(G["music"], cur["title"], cur["artist"] or cur["app_name"], GREEN, cur)
        if (had != (cur is not None) and self.mode == self.MODE_COMPACT) or self.mode == self.MODE_EXPANDED:
            self._animate(fade=False)  # mis. baris posisi muncul/hilang
        self._sync_anim_timer()

    def select_offset(self, step, from_drag=0.0):
        if len(self.pages) < 2:
            self._run_anim(self.slide_anim, from_drag, 0)
            return
        keys = [s["key"] for s in self.pages]
        i = keys.index(self.selected_key) if self.selected_key in keys else 0
        self.select_key(keys[(i + step) % len(keys)], step, from_drag)

    def select_key(self, key, direction=1, from_drag=0.0):
        self.selected_key = key
        self.manual_until = time.time() + 30
        cur = self.current()
        self._last_track = (cur["key"], cur["title"], cur["artist"]) if cur else None
        w = self.width()
        self._run_anim(self.slide_anim, (w + from_drag) if direction > 0 else (-w + from_drag), 0)
        self._animate(fade=False)

    def pixmap_for(self, s):
        if not s or not s.get("thumb"):
            return None
        k = (s["key"], s["title"], s["artist"])
        if k not in self._pix:
            if len(self._pix) > 20:
                self._pix.clear()
            pm = QPixmap()
            self._pix[k] = pm if pm.loadFromData(s["thumb"]) else None
        return self._pix[k]

    # ------------------------------------------------------------ volume
    def _on_audio(self, data):
        self.audio_state = data
        if self.mode == self.MODE_EXPANDED and not self._drag:
            self.update()

    def _audio_app_for(self, s):
        if not s:
            return None
        apps = self.audio_state.get("apps", [])
        if s.get("pid"):
            for a in apps:
                if a["pid"] == s["pid"]:
                    return a
        exe = s.get("exe")
        if exe:
            matches = [a for a in apps if (a["name"] or "").lower() == exe]
            if matches:
                return max(matches, key=lambda a: a["active"])
        return None

    def _volume_target(self):
        """(jenis, pid, nilai, bisu, label)"""
        cur = self.current()
        app = self._audio_app_for(cur)
        if app and (self.settings.get("volume_target") == "app" or (cur and cur["kind"] == "audio")):
            return "app", app["pid"], app["volume"], app["muted"], "Aplikasi"
        return "windows", None, self.audio_state.get("master"), self.audio_state.get("master_muted"), "Windows"

    def _set_volume_from_x(self, x):
        r = self._slider_rect
        if r.width() <= 0:
            return
        v = max(0.0, min(1.0, (x - r.left()) / r.width()))
        self._apply_volume(v)

    def _apply_volume(self, v):
        kind, pid, _, _, _ = self._volume_target()
        if kind == "app":
            for a in self.audio_state.get("apps", []):
                if a["pid"] == pid:
                    a["volume"] = v
        else:
            self.audio_state["master"] = v
        self._pending_volume = (kind, pid, v)
        if not self.volume_timer.isActive():
            self.volume_timer.start()
        self.update()

    def _flush_volume(self):
        if self._pending_volume:
            kind, pid, v = self._pending_volume
            self._pending_volume = None
            if kind == "app":
                self.audio.set_volume(pid, v)
            else:
                self.audio.set_master(v)

    # ------------------------------------------------------------ kecerahan layar
    def _on_brightness(self, value):
        if self._edge_wait:
            self._edge_wait = False
            if value is not None and self.edge_on:
                self._start_boost(value)
                return
        if self._edge_boost:
            # nilai sebenarnya bisa berbeda (tombol Fn, atau gagal dinaikkan) -> samakan bagian tengah
            if value is not None and time.time() >= self._bright_until:
                self.edge.set_dim(EdgeLight.dim_for(self.brightness, value))
            return
        restore = self.settings.get("edge_restore")
        if restore is not None and value is not None:  # sebelumnya mati mendadak saat lampu tepi menyala
            self.settings.set("edge_restore", None)
            if value >= 0.97:
                self._set_brightness(restore)
                return
        if self._drag == "bright" or time.time() < self._bright_until:
            return
        resized = (value is None) != (self.brightness is None)
        self.brightness = value
        if self.mode == self.MODE_EXPANDED:
            if resized:
                self._animate(fade=False)
            self.update()

    def _set_brightness(self, v):
        self.brightness = max(self.bright.MIN, min(1.0, v))
        if self._edge_boost:
            self.edge.set_dim(EdgeLight.dim_for(self.brightness, 1.0))
        else:
            self._bright_until = time.time() + 1.5
            self.bright.set(self.brightness)
        self.update()

    def _start_boost(self, before):
        self._edge_boost = True
        self.brightness = before
        self.settings.set("edge_restore", before)
        self.edge.set_dim(EdgeLight.dim_for(before, 1.0))  # gelapkan tengah dulu agar tidak menyilaukan
        self._bright_until = time.time() + 2.0
        self.bright.set(1.0)
        self.update()

    def _end_boost(self, quitting=False):
        """Kembalikan kecerahan layar ke nilai bagian tengah."""
        self._edge_wait = False
        if not self._edge_boost:
            return
        self._edge_boost = False
        if quitting:
            self.bright.stop(self.brightness)
        else:
            self._bright_until = time.time() + 1.5
            self.bright.set(self.brightness)
        self.settings.set("edge_restore", None)

    def _set_brightness_from_x(self, x):
        r = self._bright_rect
        if r.width() > 0:
            self._set_brightness((x - r.left()) / r.width())

    # ------------------------------------------------------------ lampu tepi layar
    def set_edge_light(self, on):
        if on == self.edge_on:
            return
        self.edge_on = on
        self._edge_seen = 0.0
        if on:
            self.edge.configure(self.settings.get("edge_level"), self.settings.get("edge_tone"))
            self.edge.set_dim(0.0)
            self.edge.turn_on()
            # beberapa monitor: lampu latar tiap layar tidak bisa dipastikan -> hanya bingkai, tanpa menaikkan
            if len(QApplication.screens()) == 1:
                self._edge_wait = True
                self.bright.refresh()
        else:
            self._end_boost()
            self.edge.turn_off()
        self.bright.set_active(on or self.mode == self.MODE_EXPANDED)
        self._animate(fade=False)
        self.update()

    def _set_edge_level_from_x(self, x):
        r = self._edge_rect
        if r.width() > 0:
            self._set_edge_level((x - r.left()) / r.width())

    def _set_edge_level(self, v):
        self.settings.data["edge_level"] = max(0.0, min(1.0, v))  # disimpan ke file saat selesai digeser
        self.edge.configure(self.settings.get("edge_level"), self.settings.get("edge_tone"))
        self.update()

    def _next_edge_tone(self):
        tones = list(EdgeLight.TONES)
        cur = self.settings.get("edge_tone")
        new = tones[(tones.index(cur) + 1) % len(tones)] if cur in tones else "neutral"
        self.settings.set("edge_tone", new)
        self.edge.configure(self.settings.get("edge_level"), new)
        self.update()

    def _check_edge_light(self, now):
        """Padam sendiri setelah rapat selesai / kamera ditutup (tidak berlaku jika dinyalakan tanpa keduanya)."""
        if not self.edge_on:
            return
        if any(s["kind"] in MEETING_KINDS or s["kind"] == "camera" for s in self.sessions + self.tool_sessions):
            self._edge_seen = now
        elif self._edge_seen and now - self._edge_seen > 15:
            self.set_edge_light(False)

    # ------------------------------------------------------------ jendela sesi
    def _find_window_for(self, s):
        if not s:
            return 0
        if s.get("hwnd"):
            return s["hwnd"]
        wins = winsys.list_windows()
        if s["source"] == "browser":
            t = (s["title"] or "")[:30].lower()
            for w in wins:
                if w["exe_name"].lower() == s.get("exe") and t and w["title"].lower().startswith(t):
                    return w["hwnd"]
            return 0
        for w in wins:
            if s.get("pid") and w["pid"] == s["pid"]:
                return w["hwnd"]
        for w in wins:
            if s.get("exe") and w["exe_name"].lower() == s["exe"]:
                return w["hwnd"]
        return 0

    # ------------------------------------------------------------ daftar aplikasi berjalan
    def open_apps(self):
        self.apps_scroll = 0
        self.refresh_apps()
        self.set_mode(self.MODE_APPS)

    def refresh_apps(self):
        apps = winsys.list_windows()
        if [a["hwnd"] for a in apps] != [a["hwnd"] for a in self.apps_list] or \
                [a["title"] for a in apps] != [a["title"] for a in self.apps_list]:
            self.apps_list = apps
            self.apps_scroll = min(self.apps_scroll, max(0, len(apps) - 8))
            if self.mode == self.MODE_APPS:
                self._animate(fade=False)
            self.update()

    def _app_icon(self, pid):
        if pid not in self._icon_cache:
            if len(self._icon_cache) > 80:
                self._icon_cache.clear()
            exe = winsys.process_exe(pid)
            icon = QFileIconProvider().icon(QFileInfo(exe)) if exe else QIcon()
            self._icon_cache[pid] = icon.pixmap(32, 32) if not icon.isNull() else None
        return self._icon_cache[pid]

    # ------------------------------------------------------------ approval
    def _on_capture_done(self, kind, path):
        thumb = None
        if kind == "shot":
            img = QImage(path)
            if not img.isNull():
                thumb = img.scaled(150, 84, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self.add_approval({
            "id": f"cap:{path}", "source": "capture", "kind": kind, "path": path, "thumb": thumb,
            "app": "Screenshot" if kind == "shot" else "Rekam layar",
            "title": "Screenshot tersimpan" if kind == "shot" else "Rekaman tersimpan",
            "text": os.path.basename(path),
            "buttons": [("copy", "Salin"), ("open", "Buka"), ("folder", "Folder")],
        })

    def _capture_action(self, item, key):
        path = item["path"]
        if key == "copy":
            from PySide6.QtCore import QMimeData, QUrl
            data = QMimeData()
            data.setUrls([QUrl.fromLocalFile(path)])  # bisa di-paste sebagai file (Explorer, chat, dll.)
            if item["kind"] == "shot":
                img = QImage(path)
                if not img.isNull():
                    data.setImageData(img)  # dan sebagai gambar (Paint, Word, dll.)
            QApplication.clipboard().setMimeData(data)
            self._notify_force(G["copy"], "Disalin ke clipboard", os.path.basename(path), GREEN)
        elif key == "open":
            os.startfile(path)
        elif key == "folder":
            subprocess.Popen(["explorer.exe", "/select,", os.path.normpath(path)])

    def show_power_card(self):
        """Kartu konfirmasi: kunci layar atau matikan komputer (tidak pernah langsung mati dari satu klik)."""
        self._hidden_approvals.discard("power")
        self.add_approval({"id": "power", "source": "power", "app": "Dynamic Island",
                           "title": "Kunci atau matikan komputer?",
                           "text": "Simpan pekerjaan Anda dulu sebelum mematikan komputer.",
                           "buttons": [("lock", "Kunci layar"), ("shutdown", "Matikan"), ("cancel", "Batal")]})
        if self.approvals and self.approvals[0]["id"] != "power":  # tampilkan di depan
            self.approvals.sort(key=lambda a: a["id"] != "power")
        self.set_mode(self.MODE_APPROVAL)

    def add_approval(self, item):
        if (self.quiet and item["source"] not in ("capture", "power")) or \
                (self.meeting_mode and item["source"] not in ("capture", "meeting", "power")):
            if item["source"] == "pipe":
                self.hub.pipe.answer(item["id"], "ask")
            return
        if item["id"] in self._hidden_approvals or any(a["id"] == item["id"] for a in self.approvals):
            return
        item.setdefault("time", time.time())
        self.approvals.append(item)
        if self.isVisible() and self.mode in (self.MODE_COMPACT, self.MODE_NOTIFY, self.MODE_EXPANDED):
            self.notify_timer.stop()
            self.set_mode(self.MODE_APPROVAL)
        elif not self.isVisible() and item["source"] == "pipe":
            self.show()  # permintaan izin penting -> tampilkan lagi
            self.set_mode(self.MODE_APPROVAL)
        self.update()

    def remove_approval(self, aid):
        self.approvals = [a for a in self.approvals if a["id"] != aid]
        if not self.approvals and self.mode == self.MODE_APPROVAL:
            self.set_mode(self.MODE_COMPACT)
        self.update()

    def _on_dialogs(self, items):
        if not self.settings.get("dialogs"):
            items = []
        ids = {i["id"] for i in items}
        for a in [a for a in self.approvals if a["source"] == "dialog" and a["id"] not in ids]:
            self.remove_approval(a["id"])
        self._hidden_approvals = {h for h in self._hidden_approvals if not h.startswith("dlg:") or h in ids}
        for it in items:
            self.add_approval(it)

    def _on_toasts(self, toasts):
        mode = self.settings.get("toast_mode")
        for t in toasts:
            if mode == "off":
                return
            if IGNORED_TOAST_APPS.search(f"{t['app']} {t.get('aumid', '')}"):
                continue  # Snipping Tool/Kamera/Perekam: island sudah punya kartu hasilnya sendiri
            blob = f"{t['app']} {t['title']} {t['text']}"
            if mode == "approval" and not APPROVAL_WORDS.search(blob):
                continue
            self.add_approval({
                "id": f"toast:{t['id']}", "source": "toast", "toast_id": t["id"], "app": t["app"],
                "title": t["title"] or t["app"], "text": t["text"],
                "buttons": [("open", "Buka aplikasi"), ("dismiss", "Tutup notifikasi")],
            })

    def _on_toasts_present(self, ids):
        """Notifikasi yang sudah ditutup/dihapus di Windows -> kartunya ikut hilang."""
        present = set(ids)
        for a in [a for a in self.approvals if a["source"] == "toast" and a["toast_id"] not in present]:
            self.remove_approval(a["id"])

    def _clear_capture_cards(self):
        for a in [a for a in self.approvals if a["source"] == "capture"]:
            self._hidden_approvals.add(a["id"])
            self.remove_approval(a["id"])

    def _expire_toasts(self):
        old = [a["id"] for a in self.approvals
               if (a["source"] == "toast" and time.time() - a["time"] > 45)
               or (a["source"] == "capture" and time.time() - a["time"] > 25)
               or (a["source"] == "meeting" and time.time() - a["time"] > 40)
               or (a["source"] == "power" and time.time() - a["time"] > 30)]
        for aid in old:
            self.remove_approval(aid)

    def answer_approval(self, item, key):
        src = item["source"]
        if src == "pipe":
            self.hub.pipe.answer(item["id"], key)
        elif src == "dialog":
            self.hub.system.dialog_click(item, key)
            self._hidden_approvals.add(item["id"])
        elif src == "capture":
            self.remove_approval(item["id"])
            self._capture_action(item, key)
            return
        elif src == "meeting":
            self.remove_approval(item["id"])
            if key == "enter":
                self.set_meeting_mode(True, item["meet_key"])
            return
        elif src == "power":
            self.remove_approval(item["id"])
            if key == "lock":
                self.collapse()
                lock_workstation()
            elif key == "shutdown":
                shutdown_pc()
            return
        elif src == "toast":
            if key == "open":
                self._open_app_by_name(item["app"])
            elif key == "dismiss":
                self.hub.media.dismiss_toast(item["toast_id"])
        self.remove_approval(item["id"])

    def dismiss_approval(self, item):
        if item["source"] == "pipe":
            self.hub.pipe.answer(item["id"], "ask")  # kembalikan ke dialog aslinya
        self._hidden_approvals.add(item["id"])
        self.remove_approval(item["id"])

    def _open_app_by_name(self, name):
        n = (name or "").lower()
        for w in winsys.list_windows():
            if os.path.splitext(w["exe_name"])[0].lower() == n or n and n in w["title"].lower():
                winsys.focus_window(w["hwnd"])
                return

    # ------------------------------------------------------------ mouse
    def enterEvent(self, e):
        self.hovered = True
        self.collapse_timer.stop()
        if self.mode == self.MODE_COMPACT:
            if self.settings.get("hover_expand"):
                self.expand_timer.start()
            self._animate(fade=False)
        self._update_idle_opacity()

    def leaveEvent(self, e):
        self.hovered = False
        self.expand_timer.stop()
        if self.mode == self.MODE_COMPACT:
            self._animate(fade=False)
        elif self.settings.get("hover_expand") and self.mode in (self.MODE_EXPANDED, self.MODE_APPS):
            self.collapse_timer.start()
        self._update_idle_opacity()
        self.update()

    def mousePressEvent(self, e):
        if e.button() == Qt.RightButton:
            self._context_menu(e.globalPosition().toPoint())
            return
        if e.button() == Qt.LeftButton:
            self.expand_timer.stop()
            self.activateWindow()
            self._press = (e.position(), e.globalPosition(), QPointF(self._anchor()))
            self._drag = None
            if self.mode == self.MODE_EXPANDED and self._slider_rect.adjusted(-4, -8, 4, 8).contains(e.position()):
                self._drag = "slider"
                self._set_volume_from_x(e.position().x())
            elif self.mode == self.MODE_EXPANDED and self._bright_rect.adjusted(-4, -8, 4, 8).contains(e.position()):
                self._drag = "bright"
                self._set_brightness_from_x(e.position().x())
            elif self.mode == self.MODE_EXPANDED and self._edge_rect.adjusted(-4, -8, 4, 8).contains(e.position()):
                self._drag = "edge"
                self._set_edge_level_from_x(e.position().x())
            elif self.mode == self.MODE_EXPANDED and self._seek_rect.adjusted(-6, -9, 6, 9).contains(e.position()):
                self._drag = "seek"
                self._seek_value = self._seek_from_x(e.position().x())
                self.update()

    def mouseDoubleClickEvent(self, e):
        # klik dua kali saat island sudah digeser -> kembali ke tengah atas
        if e.button() == Qt.LeftButton and self.anchor is not None:
            self._press = None
            self.collapse()
            self.reset_position()
            return
        self.mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self._press is None:
            if self.mode in (self.MODE_EXPANDED, self.MODE_APPS, self.MODE_APPROVAL):
                self.update()  # efek hover tombol
            return
        p0, g0, a0 = self._press
        d = e.globalPosition() - g0
        if self._drag == "slider":
            self._set_volume_from_x(e.position().x())
            return
        if self._drag == "bright":
            self._set_brightness_from_x(e.position().x())
            return
        if self._drag == "edge":
            self._set_edge_level_from_x(e.position().x())
            return
        if self._drag == "seek":
            self._seek_value = self._seek_from_x(e.position().x())
            self.update()
            return
        if self._drag is None and abs(d.x()) + abs(d.y()) > 6:
            grip = p0.y() < 16
            if self.mode in (self.MODE_COMPACT, self.MODE_NOTIFY) or grip:
                self._drag = "move"
            elif self.mode == self.MODE_EXPANDED and len(self.pages) > 1 and abs(d.x()) > abs(d.y()):
                self._drag = "swipe"
            else:
                self._drag = "none"
        if self._drag == "move":
            geo = self._screen_geo()
            cx = a0.x() + d.x()
            if abs(cx - geo.center().x()) < 24:
                cx = geo.center().x()  # menempel di tengah
            self.anchor = QPointF(cx, max(geo.top(), a0.y() + d.y()))
            self._apply_geometry()
        elif self._drag == "swipe":
            self.slide_anim.stop()
            self._slide = d.x()
            self.update()

    def mouseReleaseEvent(self, e):
        if e.button() != Qt.LeftButton or self._press is None:
            return
        p0, g0, _ = self._press
        self._press = None
        drag, self._drag = self._drag, None
        if drag == "slider":
            self._flush_volume()
            return
        if drag == "bright":
            if self._edge_boost:
                self.settings.set("edge_restore", self.brightness)
            return
        if drag == "edge":
            self.settings.set("edge_level", self.settings.get("edge_level"))
            return
        if drag == "seek":
            value, self._seek_value = self._seek_value, None
            self._do_seek(value)
            return
        if drag == "move":
            a = self._anchor()
            self.settings.set("pos", [a.x(), a.y()])
            return
        if drag == "swipe":
            dx = e.globalPosition().x() - g0.x()
            if dx < -60:
                self.select_offset(+1, dx)
            elif dx > 60:
                self.select_offset(-1, dx)
            else:
                self._run_anim(self.slide_anim, dx, 0)
            return
        if drag == "none":
            return
        if self.mode in (self.MODE_COMPACT, self.MODE_NOTIFY):
            self.expand()
            return
        for name, rect in self.buttons.items():
            if rect.contains(e.position()):
                self._on_button(name)
                return

    def wheelEvent(self, e):
        d = e.angleDelta()
        delta = d.x() if abs(d.x()) > abs(d.y()) else d.y()
        if self.mode == self.MODE_APPS:
            self.apps_scroll = max(0, min(len(self.apps_list) - 8, self.apps_scroll - (1 if delta > 0 else -1)))
            self.update()
            return
        if self.mode != self.MODE_EXPANDED:
            return
        if self._seek_rect.adjusted(-40, -10, 40, 10).contains(e.position()):
            cur = self.current()  # scroll di bar posisi: maju/mundur 5 detik
            if self._seekable(cur):
                self._do_seek(max(0.0, min(cur["duration"], self._seek_pos(cur) + (5 if delta > 0 else -5))))
            return
        if self._slider_rect.adjusted(-30, -14, 40, 14).contains(e.position()):
            _, _, v, _, _ = self._volume_target()
            if v is not None:
                self._apply_volume(max(0.0, min(1.0, v + (0.02 if delta > 0 else -0.02))))
            return
        if self._bright_rect.adjusted(-30, -14, 40, 14).contains(e.position()):
            if self.brightness is not None:
                self._set_brightness(self.brightness + (0.02 if delta > 0 else -0.02))
            return
        if self._edge_rect.adjusted(-30, -14, 40, 14).contains(e.position()):
            self._set_edge_level(self.settings.get("edge_level") + (0.05 if delta > 0 else -0.05))
            self.settings.set("edge_level", self.settings.get("edge_level"))
            return
        if len(self.pages) < 2:
            return
        self._wheel_acc += delta
        if abs(self._wheel_acc) >= 120 and time.time() - self._wheel_time > 0.3:
            self.select_offset(-1 if self._wheel_acc > 0 else 1)
            self._wheel_acc = 0
            self._wheel_time = time.time()

    def _context_menu(self, pos):
        menu = QMenu()
        menu.addAction(tr("Pengaturan…"), self.open_settings.emit)
        menu.addAction(tr("Aplikasi yang berjalan"), self.open_apps)
        menu.addAction(tr("Kembalikan ke tengah atas (Ctrl+Alt+Home)"), self.reset_position)
        menu.addAction(tr("Keluar dari mode rapat") if self.meeting_mode else tr("Masuk mode rapat"),
                       lambda: self.set_meeting_mode(not self.meeting_mode))
        menu.addAction(tr("Nyalakan notifikasi") if self.quiet else tr("Matikan notifikasi"),
                       lambda: self.set_quiet(not self.quiet))
        menu.addAction(tr("Matikan lampu tepi") if self.edge_on else tr("Nyalakan lampu tepi (untuk kamera)"),
                       lambda: self.set_edge_light(not self.edge_on))
        menu.addAction(language_switch_label(), self.toggle_language)
        menu.addSeparator()
        menu.addAction(tr("Kunci layar"), lock_workstation)
        menu.addAction(tr("Matikan komputer…"), self.show_power_card)
        menu.addSeparator()
        menu.addAction(tr("Sembunyikan (Ctrl+Alt+I)"), self.hide_island)
        menu.addAction(tr("Keluar"), quit_app)
        menu.exec(pos)

    def _on_button(self, name):
        if name == "page_prev":
            return self.select_offset(-1)
        if name == "page_next":
            return self.select_offset(+1)
        if name.startswith("dot:"):
            key = name[4:]
            keys = [s["key"] for s in self.pages]
            ci = keys.index(self.selected_key) if self.selected_key in keys else 0
            if key in keys and key != self.selected_key:
                self.select_key(key, 1 if keys.index(key) > ci else -1)
            return
        if name == "bar_apps":
            return self.open_apps()
        if name == "bar_settings":
            self.collapse()
            return self.open_settings.emit()
        if name == "bar_hide":
            return self.hide_island()
        if name == "bar_close":
            return quit_app()
        if name == "bar_quiet":
            return self.set_quiet(not self.quiet)
        if name == "bar_meeting":
            return self.set_meeting_mode(not self.meeting_mode)
        if name == "bar_power":
            return self.show_power_card()
        if name in ("edge", "edge#row"):
            return self.set_edge_light(not self.edge_on)
        if name == "edge_tone":
            return self._next_edge_tone()
        if name in ("cap_shot", "cap_rec"):  # mode rapat; tidak bergantung pada pintasan yang dipilih
            self.collapse()
            QTimer.singleShot(450, lambda: self.capture.start("shot" if name == "cap_shot" else "rec"))
            return
        if name.startswith("launch:"):
            key = name[7:]
            if key == "__add__":
                self.collapse()
                return self.open_launchers.emit()
            spec = next((l for l in self.launchers if l[0] == key), None)
            if spec and "action" in spec[4]:
                self.collapse()
                # tunggu island mengecil agar tidak ikut terekam
                QTimer.singleShot(450, lambda: self.capture.start("shot" if key == "screenshot" else "rec"))
                return
            if spec:
                self.collapse()
                ok = launch_app(spec[4])
                if not ok:
                    QTimer.singleShot(500, lambda: self._notify_force(G["close"], tr("{name} tidak ditemukan").format(name=tr(spec[1])),
                                                                      "Belum terpasang di komputer ini", ORANGE))
            return
        if name == "vol_target":
            new = "app" if self.settings.get("volume_target") == "windows" else "windows"
            self.settings.set("volume_target", new)
            return self.update()
        if name == "vol_mute":
            kind, pid, _, _, _ = self._volume_target()
            if kind == "app":
                self.audio.toggle_mute(pid)
            else:
                self.audio.toggle_master_mute()
            return
        if name == "app_back":
            return self.set_mode(self.MODE_EXPANDED)
        if name.startswith("app_row:") or name.startswith("app_close:"):
            idx = int(name.split(":")[1])
            if idx < len(self.apps_list):
                w = self.apps_list[idx]
                if name.startswith("app_row:"):
                    winsys.focus_window(w["hwnd"])
                    self.collapse()
                else:
                    winsys.close_window(w["hwnd"])
                    QTimer.singleShot(700, self.refresh_apps)
            return
        if name.startswith("appr:") or name == "appr_dismiss":
            if not self.approvals:
                return
            item = self.approvals[0]
            if name == "appr_dismiss":
                return self.dismiss_approval(item)
            return self.answer_approval(item, name[5:].split("#")[0])
        cur = self.current()
        if not cur or not self.settings.is_allowed(cur["app_id"]):
            return
        if name == "mute_app":
            app = self._audio_app_for(cur)
            if app:
                self.audio.toggle_mute(app["pid"])
            return
        if name.startswith("tool_") and cur["source"] == "tool":
            return self.tools.action(cur, name)
        if name == "focus" and cur["source"] in ("audio", "gsmtc", "tool"):
            hwnd = self._find_window_for(cur)
            if hwnd:
                winsys.focus_window(hwnd)
            return
        self.hub.control(cur, name)
        if name == "play":
            cur["playing"] = not cur["playing"]
        elif name in ("mic", "cam") and cur.get(name) is not None:
            cur[name] = not cur[name]
        self.update()

    # ------------------------------------------------------------ menggambar: dasar
    def _font(self, size, weight=QFont.Normal, family="Segoe UI Variable Text"):
        key = (size, weight, family)
        f = self._fonts.get(key)
        if f is None:
            f = QFont(family)
            f.setPixelSize(int(size))
            f.setWeight(weight)
            self._fonts[key] = f
        return f

    def _icon_font(self, size):
        return self._font(int(size), QFont.Normal, self.icon_family)

    def _text(self, p, rect, text, font, color, align=Qt.AlignLeft | Qt.AlignVCenter):
        p.setFont(font)
        p.setPen(color)
        # tr(): label tetap (tombol, nama pintasan, status) ikut bahasa yang dipilih; teks lain tidak berubah
        p.drawText(rect, align, QFontMetrics(font).elidedText(tr(text or ""), Qt.ElideRight, int(rect.width())))

    def _cursor(self):
        return QPointF(self.mapFromGlobal(QCursor.pos()))

    def _button(self, p, name, rect, glyph, size, enabled=True, bg=None, slash=False, color=None,
                offset=True):
        hit = rect.translated(self._slide, 0) if offset else rect
        if enabled:
            self.buttons[name] = hit
        if bg is not None:
            p.setPen(Qt.NoPen)
            p.setBrush(bg)
            p.drawEllipse(rect)
        elif enabled and hit.contains(self._cursor()):
            p.setPen(Qt.NoPen)
            p.setBrush(self.pal["hover"])
            p.drawEllipse(rect)
        c = color or (self.pal["text"] if enabled else self.pal["faint"])
        if bg is not None and bg in (RED,):
            c = QColor(255, 255, 255)
        self._text(p, rect, glyph, self._icon_font(size), c, Qt.AlignCenter)
        if slash:
            self._slash(p, rect, c)

    def _pill_button(self, p, name, rect, label, bg, fg):
        self.buttons[name] = rect
        hover = rect.contains(self._cursor())
        p.setPen(Qt.NoPen)
        c = QColor(bg)
        if hover:
            c = c.lighter(115) if self.pal is THEMES["dark"] else c.darker(108)
        p.setBrush(c)
        p.drawRoundedRect(rect, rect.height() / 2, rect.height() / 2)
        self._text(p, rect.adjusted(8, 0, -8, 0), label, self._font(12, QFont.DemiBold), fg, Qt.AlignCenter)

    def _slash(self, p, rect, color):
        p.save()
        p.setPen(QPen(color, 2.2, Qt.SolidLine, Qt.RoundCap))
        m = rect.width() * 0.3
        p.drawLine(QPointF(rect.left() + m, rect.top() + m), QPointF(rect.right() - m, rect.bottom() - m))
        p.restore()

    def _art(self, p, rect, radius, s):
        clip = QPainterPath()
        clip.addRoundedRect(rect, radius, radius)
        p.save()
        p.setClipPath(clip, Qt.IntersectClip)
        pm = self.pixmap_for(s)
        kind = s.get("kind") if s else None
        white = QColor(255, 255, 255)
        if pm is not None:
            pm = pm.scaled(rect.size().toSize() * 2, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
            p.drawPixmap(rect, pm, QRectF(0, 0, pm.width(), pm.height()))
        elif kind in KIND_COLOR:
            p.fillPath(clip, KIND_COLOR[kind])
            c, u = rect.center(), rect.width() / 2
            if kind in MEETING_KINDS:
                self._text(p, rect, G["cam"], self._icon_font(u), white, Qt.AlignCenter)
            elif kind == "audio":
                self._text(p, rect, G["vol"], self._icon_font(u), white, Qt.AlignCenter)
            elif kind == "camera":
                self._text(p, rect, G["cam"], self._icon_font(u), white, Qt.AlignCenter)
            elif kind == "recorder":
                self._text(p, rect, G["mic"], self._icon_font(u), white, Qt.AlignCenter)
            else:
                if kind == "youtube_music":
                    p.setPen(QPen(white, max(1.5, u * 0.09)))
                    p.setBrush(Qt.NoBrush)
                    p.drawEllipse(c, u * 0.55, u * 0.55)
                p.setPen(Qt.NoPen)
                p.setBrush(white)
                p.drawPolygon(QPolygonF([QPointF(c.x() - u * 0.2, c.y() - u * 0.28),
                                         QPointF(c.x() - u * 0.2, c.y() + u * 0.28),
                                         QPointF(c.x() + u * 0.3, c.y())]))
        else:
            p.fillPath(clip, self.pal["art"])
            self._text(p, rect, G["music"], self._icon_font(rect.height() * 0.45), self.pal["dim"], Qt.AlignCenter)
        p.restore()

    def _equalizer(self, p, x, cy, height, color, playing=True, bars=4):
        t = time.time()
        p.setPen(Qt.NoPen)
        p.setBrush(color)
        for i in range(bars):
            v = 0.35 + 0.65 * abs(math.sin(t * (3.1 + i * 1.3) + i * 1.7)) if playing else 0.25
            h = max(3, height * v)
            p.drawRoundedRect(QRectF(x + i * 6, cy - h / 2, 3, h), 1.5, 1.5)

    def _battery_text(self):
        if self.battery is None:
            return ""
        return f"{int(self.battery.percent)}%"

    def _draw_battery(self, p, x, cy, with_text=True, font_size=11):
        """Ikon baterai (isi sesuai persen, hijau saat mengisi, merah saat lemah). Return lebar total."""
        bat = self.battery
        if bat is None:
            return 0
        pct = max(0.0, min(100.0, float(bat.percent)))
        w, h = 20, 10
        body = QRectF(x, cy - h / 2, w, h)
        p.save()
        p.setPen(QPen(self.pal["dim"], 1.2))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(body, 2.5, 2.5)
        p.setPen(Qt.NoPen)
        p.setBrush(self.pal["dim"])
        p.drawRoundedRect(QRectF(body.right() + 1, cy - 2, 2, 4), 1, 1)  # kutub
        color = GREEN if bat.power_plugged else (RED if pct <= 20 else self.pal["text"])
        p.setBrush(color)
        p.drawRoundedRect(QRectF(x + 2, cy - h / 2 + 2, (w - 4) * pct / 100, h - 4), 1.2, 1.2)
        if bat.power_plugged:  # petir kecil
            p.setBrush(self.pal["bg"])
            p.drawPolygon(QPolygonF([QPointF(x + 11, cy - 4.5), QPointF(x + 7.5, cy + 0.8), QPointF(x + 10, cy + 0.8),
                                     QPointF(x + 9, cy + 4.5), QPointF(x + 12.5, cy - 0.8), QPointF(x + 10, cy - 0.8)]))
        p.restore()
        total = w + 4
        if with_text:
            label = f"{int(pct)}%"
            f = self._font(font_size, QFont.DemiBold)
            tw = QFontMetrics(f).horizontalAdvance(label) + 2
            self._text(p, QRectF(x + total + 3, cy - 9, tw, 18), label, f,
                       GREEN if bat.power_plugged else self.pal["dim"])
            total += 3 + tw
        return total

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.TextAntialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.setOpacity(self._idle_opacity)
        r = QRectF(self.rect())
        radius = min(r.height() / 2, 34)
        path = QPainterPath()
        path.addRoundedRect(r.adjusted(0.5, 0.5, -0.5, -0.5), radius, radius)
        p.fillPath(path, self.pal["bg"])
        if self.pal["border"] is not None:
            p.setPen(QPen(self.pal["border"], 1))
            p.drawPath(path)
        p.setClipPath(path)
        p.setOpacity(self._idle_opacity * self._content_opacity)
        self.buttons = {}
        self._slider_rect = QRectF()
        self._seek_rect = QRectF()
        self._bright_rect = QRectF()
        self._edge_rect = QRectF()
        m = self.mode
        if m == self.MODE_EXPANDED:
            self._draw_expanded(p, r)
        elif m == self.MODE_APPS:
            self._draw_apps(p, r)
        elif m == self.MODE_APPROVAL and self.approvals:
            self._draw_approval(p, r)
        elif m == self.MODE_NOTIFY and self.notify_data:
            self._draw_notify(p, r)
        else:
            self._draw_compact(p, r)
        p.end()

    # ------------------------------------------------------------ menggambar: mode
    def _draw_compact(self, p, r):
        pad = 14 if r.height() < 36 else 16
        cur = self.current()
        if self.approvals:
            self._text(p, QRectF(pad, 0, 24, r.height()), G["shield"], self._icon_font(14), ORANGE, Qt.AlignCenter)
            self._text(p, QRectF(pad + 26, 0, r.width() - 2 * pad - 26, r.height()),
                       tr("{n} butuh persetujuan").format(n=len(self.approvals)),self._font(12, QFont.DemiBold), self.pal["text"])
            return
        if cur:
            s = r.height() - 12
            self._art(p, QRectF(pad - 4, 6, s, s), 6, cur)
            if cur["kind"] in MEETING_KINDS:
                x = r.width() - pad - 36
                for flag, glyph in ((cur.get("mic"), G["mic"]), (cur.get("cam"), G["cam"])):
                    color = self.pal["dim"] if flag is None else (GREEN if flag else RED)
                    self._text(p, QRectF(x, 0, 16, r.height()), glyph, self._icon_font(13), color, Qt.AlignCenter)
                    if flag is False:
                        self._slash(p, QRectF(x, r.height() / 2 - 8, 16, 16), color)
                    x += 20
            else:
                self._equalizer(p, r.width() - pad - 21, r.height() / 2, r.height() * 0.45, GREEN, cur["playing"])
            if self.hovered:
                self._text(p, QRectF(pad + s + 2, 0, r.width() - 2 * pad - s - 42, r.height()),
                           cur["title"], self._font(12, QFont.DemiBold), self.pal["text"])
            elif len(self.pages) > 1:
                self._text(p, QRectF(pad + s + 4, 0, 30, r.height()), f"+{len(self.pages) - 1}",
                           self._font(11, QFont.DemiBold), self.pal["dim"])
        elif self.meeting_mode:
            self._text(p, QRectF(pad, 0, 20, r.height()), G["people"], self._icon_font(13), GREEN, Qt.AlignCenter)
            if r.width() >= 120:
                self._text(p, QRectF(pad + 26, 0, r.width() - 2 * pad - 26, r.height()), "Mode rapat",
                           self._font(12, QFont.DemiBold), self.pal["text"])
        else:
            self._text(p, QRectF(pad, 0, 60, r.height()), datetime.now().strftime("%H:%M"),
                       self._font(13, QFont.DemiBold), self.pal["text"])
            if self.battery is not None:
                small = r.width() < 130  # mode ramping: ikon saja
                fs = 11 if r.height() < 30 else 12
                label_w = 0 if small else QFontMetrics(self._font(fs, QFont.DemiBold)).horizontalAdvance(
                    self._battery_text()) + 5
                self._draw_battery(p, r.width() - pad - 24 - label_w, r.height() / 2, not small, fs)

    def _draw_notify(self, p, r):
        d = self.notify_data
        pad = 12
        s = r.height() - 2 * pad + 4
        icon_rect = QRectF(pad, (r.height() - s) / 2, s, s)
        if d.get("session") is not None:
            self._art(p, icon_rect, 8, d["session"])
        else:
            self._text(p, icon_rect, d["icon"], self._icon_font(s * 0.62), d["color"], Qt.AlignCenter)
        tx = pad + s + 10
        tw = r.width() - tx - pad - 30
        if d.get("subtitle"):
            self._text(p, QRectF(tx, 8, tw, r.height() / 2 - 6), d["title"], self._font(13, QFont.DemiBold),
                       self.pal["text"])
            self._text(p, QRectF(tx, r.height() / 2, tw, r.height() / 2 - 8), d["subtitle"], self._font(12),
                       self.pal["dim"])
        else:
            self._text(p, QRectF(tx, 0, tw, r.height()), d["title"], self._font(13, QFont.DemiBold), self.pal["text"])
        self._equalizer(p, r.width() - pad - 21, r.height() / 2, 16, d["color"], d.get("session") is not None)

    def _draw_grip(self, p, r):
        p.setPen(Qt.NoPen)
        p.setBrush(self.pal["chip"])
        p.drawRoundedRect(QRectF(r.width() / 2 - 18, 6, 36, 4), 2, 2)

    def _draw_page(self, p, r, s):
        pad = 20
        art = QRectF(pad, 20, 62, 62)
        self._art(p, art, 14, s)
        tx = art.right() + 14
        tw = r.width() - tx - pad - 56
        self._text(p, QRectF(tx, 22, tw, 22), s["title"] or s["app_name"], self._font(15, QFont.DemiBold),
                   self.pal["text"])
        sub = s["artist"] or ("Dalam rapat" if s["kind"] in MEETING_KINDS else "—")
        self._text(p, QRectF(tx, 44, tw, 18), sub, self._font(13), self.pal["dim"])
        self._text(p, QRectF(tx, 63, tw, 16), s["app_name"], self._font(11), self.pal["faint"])
        self._button(p, "focus", QRectF(r.width() - pad - 54, 24, 26, 26), G["open"], 12)
        if s["kind"] not in MEETING_KINDS:
            self._equalizer(p, r.width() - pad - 21, 37, 18, GREEN, s["playing"])

        sh = self._seek_h()
        if sh:
            self._draw_seek(p, r, s, 98)
        cy, cx = 120 + sh, r.width() / 2
        if s["kind"] in MEETING_KINDS:
            desktop = s["source"] == "desktop"
            # mode rapat: 6 tombol (+ screenshot, rekam layar, lampu tepi); biasa: 3 tombol rapat + lampu tepi
            offs = (-150, -90, -30) if self.meeting_mode else (-90, -30, 30)
            if self.meeting_mode:
                self._draw_capture_buttons(p, cx, cy, (30, 90))
            self._draw_edge_button(p, cx + (150 if self.meeting_mode else 90), cy)
            for (name, glyph), dx in zip((("mic", G["mic"]), ("cam", G["cam"]), ("share", G["share"])), offs):
                state = s.get("sharing" if name == "share" else name)
                enabled = state is not None or desktop or name == "share"
                if name == "share":
                    bg = QColor(GREEN) if state else self.pal["chip"]
                    slash = False
                else:
                    bg = self.pal["chip"] if state or state is None else RED
                    slash = state is False
                self._button(p, name, QRectF(cx + dx - 24, cy - 24, 48, 48), glyph, 19, enabled=enabled,
                             bg=bg, slash=slash)
        elif s["kind"] == "camera":
            rec = s.get("recording")
            self._button(p, "tool_photo", QRectF(cx - 80 - 24, cy - 24, 48, 48), G["camera"], 20,
                         enabled=not rec, bg=self.pal["chip"])
            self._button(p, "tool_video", QRectF(cx - 24, cy - 24, 48, 48),
                         G["stop"] if rec else G["record"], 20, bg=RED if rec else self.pal["chip"],
                         color=None if rec else RED)
            self._text(p, QRectF(cx - 80 - 40, cy + 24, 80, 14), "Ambil foto", self._font(10), self.pal["dim"],
                       Qt.AlignCenter)
            self._text(p, QRectF(cx - 40, cy + 24, 80, 14), "Stop video" if rec else "Rekam video",
                       self._font(10), self.pal["dim"], Qt.AlignCenter)
            self._draw_edge_button(p, cx + 80, cy)
            self._text(p, QRectF(cx + 80 - 40, cy + 24, 80, 14), "Lampu tepi", self._font(10), self.pal["dim"],
                       Qt.AlignCenter)
        elif s["kind"] == "recorder":
            rec, paused = s.get("recording"), s.get("paused")
            self._button(p, "tool_record", QRectF(cx - 60 - 24, cy - 24, 48, 48),
                         G["stop"] if rec else G["record"], 20, bg=RED if rec else self.pal["chip"],
                         color=None if rec else RED)
            self._button(p, "tool_pause", QRectF(cx + 60 - 24, cy - 24, 48, 48),
                         G["play"] if paused else G["pause"], 20, enabled=bool(rec), bg=self.pal["chip"])
            self._text(p, QRectF(cx - 60 - 40, cy + 24, 80, 14), "Stop" if rec else "Mulai rekam",
                       self._font(10), self.pal["dim"], Qt.AlignCenter)
            self._text(p, QRectF(cx + 60 - 40, cy + 24, 80, 14), "Lanjutkan" if paused else "Jeda",
                       self._font(10), self.pal["dim"], Qt.AlignCenter)
        elif s["kind"] == "audio":
            app = self._audio_app_for(s)
            muted = bool(app and app["muted"])
            self._button(p, "mute_app", QRectF(cx - 24, cy - 24, 48, 48), G["mute"] if muted else G["vol"], 20,
                         enabled=app is not None, bg=RED if muted else self.pal["chip"])
        else:
            specs = [("prev", G["prev"], -80, 22, s["can_prev"]),
                     ("play", G["pause"] if s["playing"] else G["play"], 0, 30, s["can_play"]),
                     ("next", G["next"], 80, 22, s["can_next"])]
            for name, glyph, dx, size, enabled in specs:
                self._button(p, name, QRectF(cx + dx - 24, cy - 24, 48, 48), glyph, size, enabled)

    # ------------------------------------------------------------ bar posisi (seek)
    def _seekable(self, s):
        return bool(s and s.get("duration") and s["kind"] not in MEETING_KINDS
                    and s["kind"] not in NON_MEDIA_KINDS)

    def _seek_h(self):
        return 24 if self._seekable(self.current()) else 0

    @staticmethod
    def _seek_pos(s):
        pos = s.get("position", 0.0)
        if s.get("playing") and s.get("pos_time"):
            pos += time.time() - s["pos_time"]
        return max(0.0, min(s["duration"], pos))

    @staticmethod
    def _fmt_time(t):
        t = int(max(0, t))
        h, rem = divmod(t, 3600)
        m, sec = divmod(rem, 60)
        return f"{h}:{m:02d}:{sec:02d}" if h else f"{m}:{sec:02d}"

    def _draw_seek(self, p, r, s, y):
        pad = 20
        dur = s["duration"]
        pos = self._seek_value if self._drag == "seek" and self._seek_value is not None else self._seek_pos(s)
        f = self._font(10, QFont.DemiBold)
        lw = 44 if dur >= 3600 else 34
        self._text(p, QRectF(pad, y - 8, lw, 16), self._fmt_time(pos), f, self.pal["dim"])
        self._text(p, QRectF(r.width() - pad - lw, y - 8, lw, 16), "-" + self._fmt_time(dur - pos), f,
                   self.pal["dim"], Qt.AlignRight | Qt.AlignVCenter)
        bar = QRectF(pad + lw + 6, y - 2, r.width() - 2 * pad - 2 * lw - 12, 4)
        self._seek_rect = bar
        hover = bar.adjusted(-4, -9, 4, 9).contains(self._cursor()) or self._drag == "seek"
        if hover:
            bar = bar.adjusted(0, -1, 0, 1)
        accent = KIND_COLOR.get(s["kind"], self.pal["text"]) if s["kind"] in ("youtube", "youtube_music") \
            else (GREEN if not s.get("seek_disabled") else self.pal["dim"])
        p.setPen(Qt.NoPen)
        p.setBrush(self.pal["track"])
        p.drawRoundedRect(bar, bar.height() / 2, bar.height() / 2)
        frac = pos / dur if dur else 0
        p.setBrush(accent)
        p.drawRoundedRect(QRectF(bar.left(), bar.top(), bar.width() * frac, bar.height()),
                          bar.height() / 2, bar.height() / 2)
        p.drawEllipse(QPointF(bar.left() + bar.width() * frac, bar.center().y()), 7 if hover else 5,
                      7 if hover else 5)
        if hover and self._drag != "seek":  # waktu di posisi kursor
            cx = min(max(self._cursor().x(), bar.left()), bar.right())
            t = (cx - bar.left()) / bar.width() * dur
            self._text(p, QRectF(cx - 24, y - 20, 48, 12), self._fmt_time(t), self._font(9, QFont.DemiBold),
                       self.pal["text"], Qt.AlignCenter)

    def _seek_from_x(self, x):
        r = self._seek_rect
        cur = self.current()
        if r.width() <= 0 or not self._seekable(cur):
            return None
        return max(0.0, min(1.0, (x - r.left()) / r.width())) * cur["duration"]

    def _do_seek(self, value):
        cur = self.current()
        if value is None or not self._seekable(cur) or cur.get("seek_disabled"):
            return
        if not self.settings.is_allowed(cur["app_id"]):
            return
        self.hub.control(cur, "seek", value)
        cur["position"], cur["pos_time"] = value, time.time()  # langsung terlihat sebelum status baru datang
        self.update()

    MEETING_LABELS = (("Mikrofon", -150), ("Kamera", -90), ("Share layar", -30), ("Screenshot", 30),
                      ("Rekam layar", 90), ("Lampu tepi", 150))

    def _draw_edge_button(self, p, cx, cy):
        """Tombol lampu tepi: oranye saat menyala."""
        on = self.edge_on
        self._button(p, "edge", QRectF(cx - 24, cy - 24, 48, 48), G["bulb"], 19,
                     bg=ORANGE if on else self.pal["chip"])

    def _draw_capture_buttons(self, p, cx, cy, offsets):
        """Tombol screenshot & rekam layar (mode rapat), lewat Snipping Tool seperti pintasannya."""
        for (name, glyph), dx in zip((("cap_shot", G["camera"]), ("cap_rec", G["record"])), offsets):
            self._button(p, name, QRectF(cx + dx - 24, cy - 24, 48, 48), glyph, 19, bg=self.pal["chip"])

    def _draw_volume(self, p, r, y):
        pad = 20
        kind, pid, value, muted, label = self._volume_target()
        if value is None:
            return
        self._button(p, "vol_mute", QRectF(pad - 4, y - 14, 28, 28), G["mute"] if muted else G["vol"], 14,
                     offset=False)
        cur = self.current()
        can_switch = self._audio_app_for(cur) is not None and cur and cur["kind"] != "audio"
        chip = QRectF(pad + 28, y - 11, 78, 22)
        if can_switch:
            self._pill_button(p, "vol_target", chip, label, self.pal["chip"], self.pal["text"])
        else:
            self._text(p, chip, label, self._font(11, QFont.DemiBold), self.pal["dim"], Qt.AlignCenter)
        self._slider_rect = self._draw_slider(p, r, y, value, muted)

    def _draw_brightness(self, p, r, y):
        if self.brightness is None:
            return
        pad = 20
        self._text(p, QRectF(pad - 4, y - 14, 28, 28), G["bright"], self._icon_font(14), self.pal["text"],
                   Qt.AlignCenter)
        self._text(p, QRectF(pad + 28, y - 11, 78, 22), "Tengah" if self._edge_boost else "Kecerahan", self._font(11, QFont.DemiBold),
                   self.pal["dim"], Qt.AlignCenter)
        self._bright_rect = self._draw_slider(p, r, y, self.brightness)

    def _draw_edge_row(self, p, r, y):
        """Saat lampu tepi menyala: tombol padam, warna cahaya, dan ketebalan."""
        if not self.edge_on:
            return
        pad = 20
        self._button(p, "edge" if "edge" not in self.buttons else "edge#row", QRectF(pad - 4, y - 14, 28, 28),
                     G["bulb"], 14, color=ORANGE, offset=False)
        tone = EdgeLight.TONES.get(self.settings.get("edge_tone"), EdgeLight.TONES["neutral"])[0]
        self._pill_button(p, "edge_tone", QRectF(pad + 28, y - 11, 78, 22), tone, self.pal["chip"], self.pal["text"])
        self._edge_rect = self._draw_slider(p, r, y, self.settings.get("edge_level"))

    def _draw_slider(self, p, r, y, value, muted=False):
        """Batang + persentase, dipakai volume dan kecerahan. Return kotak batangnya."""
        pad = 20
        sx = pad + 116
        sw = r.width() - sx - pad - 40
        bar = QRectF(sx, y - 3, sw, 6)
        p.setPen(Qt.NoPen)
        p.setBrush(self.pal["track"])
        p.drawRoundedRect(bar, 3, 3)
        fill = QRectF(sx, y - 3, sw * value, 6)
        p.setBrush(self.pal["dim"] if muted else self.pal["text"])
        p.drawRoundedRect(fill, 3, 3)
        p.setBrush(self.pal["text"])
        p.drawEllipse(QPointF(sx + sw * value, y), 7, 7)
        self._text(p, QRectF(r.width() - pad - 36, y - 10, 36, 20), f"{round(value * 100)}%",
                   self._font(11, QFont.DemiBold), self.pal["dim"], Qt.AlignRight | Qt.AlignVCenter)
        return bar

    def _draw_bottom_bar(self, p, r):
        pad = 20
        y = r.height() - 40
        status = [datetime.now().strftime("%H:%M")]
        stats = []  # CPU & RAM ditumpuk 2 baris kecil agar selalu muat di samping tombol
        if self.meeting_mode:
            status.append(tr("Mode rapat"))
        elif self.quiet:
            status.append(tr("Notifikasi mati"))
        elif psutil is not None and self.settings.get("show_stats"):
            stats = [f"CPU {self.cpu:.0f}%", f"RAM {self.ram:.0f}%"]
        # kanan -> kiri. Tombol ✕ (tutup island) sengaja bukan ikon power agar tidak dikira shutdown.
        buttons = [("bar_close", G["close"], RED, "Tutup Dynamic Island"), ("bar_hide", G["hide"], None, "Sembunyikan")]
        if self.meeting_mode:
            buttons.append(("bar_meeting", G["people"], GREEN, "Keluar dari mode rapat"))
        else:
            buttons += [("bar_quiet", G["quiet"] if self.quiet else G["bell"], ORANGE if self.quiet else None,
                         "Nyalakan notifikasi" if self.quiet else "Matikan notifikasi"),
                        ("bar_meeting", G["people"], None, "Masuk mode rapat")]
            if not self.quiet:
                buttons += [("bar_settings", G["settings"], None, "Pengaturan"), ("bar_apps", G["apps"], None,
                                                                                     "Aplikasi berjalan")]
        buttons.append(("bar_power", G["power"], None, "Kunci layar / matikan komputer"))  # paling kiri, jauh dari ✕
        x = r.width() - pad - 4
        cursor = self._cursor()
        tip = None
        step = 30 if len(buttons) <= 5 else 28
        for name, glyph, color, label in buttons:
            x -= step
            rect = QRectF(x, y, 28, 28)
            self._button(p, name, rect, glyph, 13, color=color, offset=False)
            if rect.contains(cursor):
                tip = label
        # keterangan tombol menggantikan teks status saat kursor di atas tombol
        tx = pad
        if not tip and self.battery is not None:
            tx += self._draw_battery(p, pad, y + 14) + 8
        if not tip and stats:
            sf = self._font(9)
            sw = max(QFontMetrics(sf).horizontalAdvance(s) for s in stats) + 2
            avail = x - tx - 6
            tw = QFontMetrics(self._font(11)).horizontalAdvance(status[0])
            if tw + 8 + sw > avail:
                status = []  # ruang sempit: jam di island sudah tampil di tempat lain, CPU/RAM diutamakan
            sx = tx + (tw + 8 if status else 0)
            for i, s in enumerate(stats):
                self._text(p, QRectF(sx, y + 1 + i * 13, sw, 13), s, sf, self.pal["dim"])
            if not status:
                return
        if not tip:  # buang info paling belakang yang tidak muat, jangan dipotong "RA…"
            fm = QFontMetrics(self._font(11))
            while len(status) > 1 and fm.horizontalAdvance(" · ".join(status)) > x - tx - 6:
                status.pop()
        self._text(p, QRectF(tx, y, x - tx - 6, 28), tip or " · ".join(status),
                   self._font(11, QFont.DemiBold if tip else QFont.Normal),
                   self.pal["text"] if tip else self.pal["dim"])

    LAUNCH_PER_ROW = 6

    def reload_launchers(self):
        self.launchers = active_launchers(self.settings)
        if self.mode == self.MODE_EXPANDED:
            self._animate(fade=False)
        self.update()

    def _launch_items(self):
        # pintasan pilihan + tile "Tambah" di ujung
        return list(self.launchers) + [("__add__", "Tambah", "+", None, {})]

    def _launch_rows(self):
        return math.ceil(len(self._launch_items()) / self.LAUNCH_PER_ROW)

    def _draw_launchers(self, p, r, y0):
        pad = 20
        per = self.LAUNCH_PER_ROW
        step = (r.width() - 2 * pad) / per
        cursor = self._cursor()
        white = QColor(255, 255, 255)
        items = self._launch_items()
        for i, (key, label, glyph, color, _) in enumerate(items):
            row, col = divmod(i, per)
            in_row = min(per, len(items) - row * per)
            x0 = pad + (per - in_row) * step / 2  # baris terakhir di tengah
            cx = x0 + step * (col + 0.5)
            y = y0 + row * self.LAUNCH_ROW_H
            circle = QRectF(cx - 17, y, 34, 34)
            hit = QRectF(cx - step / 2, y - 2, step, self.LAUNCH_ROW_H - 4)
            self.buttons["launch:" + key] = hit
            if key == "__add__":  # tile "+": atur / tambah pintasan
                p.setPen(QPen(self.pal["faint"] if not hit.contains(cursor) else self.pal["text"], 1.4,
                              Qt.DashLine))
                p.setBrush(self.pal["hover"] if hit.contains(cursor) else Qt.NoBrush)
                p.drawEllipse(circle.adjusted(1, 1, -1, -1))
                self._text(p, circle, "+", self._font(20), self.pal["text"], Qt.AlignCenter)
                self._text(p, QRectF(cx - step / 2 - 6, y + 36, step + 12, 14), label, self._font(10),
                           self.pal["text"] if hit.contains(cursor) else self.pal["dim"], Qt.AlignCenter)
                continue
            c = QColor(color)
            if hit.contains(cursor):
                c = c.lighter(125)
            p.setPen(QPen(self.pal["chip"], 1) if key == "grok" else Qt.NoPen)
            p.setBrush(c)
            p.drawEllipse(circle)
            if not (0xE000 <= ord(glyph[0]) <= 0xF8FF):  # huruf/simbol biasa, bukan ikon font
                self._text(p, circle, glyph, self._font(16, QFont.Bold), white, Qt.AlignCenter)
            else:
                self._text(p, circle, glyph, self._icon_font(15), white, Qt.AlignCenter)
            self._text(p, QRectF(cx - step / 2 - 6, y + 36, step + 12, 14), label, self._font(10),
                       self.pal["text"] if hit.contains(cursor) else self.pal["dim"], Qt.AlignCenter)

    def _draw_expanded(self, p, r):
        pad = 20
        self._draw_grip(p, r)
        cur = self.current()
        if cur:
            p.save()
            if r.width() > 0:
                p.setOpacity(p.opacity() * max(0.0, 1 - abs(self._slide) / r.width()))
            p.translate(self._slide, 0)
            self._draw_page(p, r, cur)
            p.restore()
        elif self.meeting_mode:
            self._text(p, QRectF(pad, 22, 40, 40), G["people"], self._icon_font(26), GREEN, Qt.AlignCenter)
            self._text(p, QRectF(pad + 52, 22, r.width() - 2 * pad - 52, 24), "Mode rapat aktif",
                       self._font(16, QFont.DemiBold), self.pal["text"])
            self._text(p, QRectF(pad + 52, 46, r.width() - 2 * pad - 52, 18),
                       "Menunggu rapat Meet, Teams atau Zoom…", self._font(12), self.pal["dim"])
            self._text(p, QRectF(pad + 52, 64, r.width() - 2 * pad - 52, 16),
                       "Mati sendiri setelah rapat selesai.", self._font(11), self.pal["faint"])
            self._draw_capture_buttons(p, r.width() / 2, 120, (-64, 0))
            self._draw_edge_button(p, r.width() / 2 + 64, 120)
        else:
            now = datetime.now()
            self._text(p, QRectF(pad, 14, r.width() - 2 * pad, 56), now.strftime("%H:%M"),
                       self._font(44, QFont.DemiBold, "Segoe UI Variable Display"), self.pal["text"])
            self._text(p, QRectF(pad, 70, r.width() - 2 * pad, 22), now.strftime("%A, %d %B %Y"),
                       self._font(13), self.pal["dim"])
            self._text(p, QRectF(pad, 98, r.width() - 2 * pad, 22), "Tidak ada aplikasi yang bisa dikontrol",
                       self._font(12), self.pal["faint"])

        n = len(self.pages)
        if n > 1:
            self._button(p, "page_prev", QRectF(0, 98, 20, 44), G["left"], 11, offset=False)
            self._button(p, "page_next", QRectF(r.width() - 20, 98, 20, 44), G["right"], 11, offset=False)
        if self.meeting_mode:
            cx = r.width() / 2
            labels = (self.MEETING_LABELS if cur and cur["kind"] in MEETING_KINDS
                      else (("Screenshot", -64), ("Rekam layar", 0), ("Lampu tepi", 64)))
            for label, dx in labels:
                self._text(p, QRectF(cx + dx - 37, 147, 74, 14), label, self._font(10), self.pal["dim"],
                           Qt.AlignCenter)
            self._draw_volume(p, r, 182)  # volume tetap bisa diatur selama rapat
            self._draw_brightness(p, r, 212)
            self._draw_edge_row(p, r, 212 + self._bright_h())
            y = 198 + self._sliders_h()
        elif self.quiet:
            self._draw_brightness(p, r, 166 + self._seek_h())
            self._draw_edge_row(p, r, 166 + self._seek_h() + self._bright_h())
            y = 150 + self._seek_h() + self._sliders_h()
        else:
            sh = self._seek_h()
            self._draw_volume(p, r, 170 + sh)
            self._draw_brightness(p, r, 200 + sh)
            self._draw_edge_row(p, r, 200 + sh + self._bright_h())
            sh += self._sliders_h()
            self._draw_launchers(p, r, 194 + sh)
            y = 192 + sh + self.LAUNCH_ROW_H * self._launch_rows()

        if n > 1:
            dot, gap = 6, 7
            x0 = (r.width() - (n * dot + (n - 1) * gap)) / 2
            p.setPen(Qt.NoPen)
            for i, s in enumerate(self.pages):
                rect = QRectF(x0 + i * (dot + gap), y + 2, dot, dot)
                p.setBrush(self.pal["text"] if s["key"] == self.selected_key else self.pal["chip"])
                p.drawEllipse(rect)
                self.buttons["dot:" + s["key"]] = rect.adjusted(-4, -6, 4, 6)
        self._draw_bottom_bar(p, r)

    def _draw_apps(self, p, r):
        pad = 14
        self._draw_grip(p, r)
        self._button(p, "app_back", QRectF(pad, 16, 28, 28), G["back"], 12, offset=False)
        self._text(p, QRectF(pad + 36, 16, r.width() - 2 * pad - 36, 28),
                   tr("Aplikasi berjalan") + f" ({len(self.apps_list)})",self._font(14, QFont.DemiBold), self.pal["text"])
        y = 54
        if not self.apps_list:
            self._text(p, QRectF(pad, y, r.width() - 2 * pad, 30), "Tidak ada jendela aplikasi", self._font(12),
                       self.pal["dim"])
            return
        cursor = self._cursor()
        visible = self.apps_list[self.apps_scroll:self.apps_scroll + 8]
        for i, w in enumerate(visible):
            idx = self.apps_scroll + i
            row = QRectF(pad - 4, y, r.width() - 2 * pad + 8, 32)
            if row.contains(cursor):
                p.setPen(Qt.NoPen)
                p.setBrush(self.pal["hover"])
                p.drawRoundedRect(row, 8, 8)
            pm = self._app_icon(w["pid"])
            if pm is not None:
                p.drawPixmap(QRectF(pad + 2, y + 7, 18, 18), pm, QRectF(0, 0, pm.width(), pm.height()))
            name = os.path.splitext(w["exe_name"])[0]
            self._text(p, QRectF(pad + 28, y, r.width() - 2 * pad - 70, 32), w["title"], self._font(12),
                       self.pal["text"])
            self.buttons[f"app_row:{idx}"] = QRectF(row.left(), row.top(), row.width() - 36, row.height())
            self._button(p, f"app_close:{idx}", QRectF(r.width() - pad - 30, y + 3, 26, 26), G["close"], 10,
                         color=RED, offset=False)
            y += 34
        if len(self.apps_list) > 8:
            self._text(p, QRectF(pad, y, r.width() - 2 * pad, 10),
                       tr("scroll untuk lainnya") + f" · {self.apps_scroll + 1}-{self.apps_scroll + len(visible)}",
                       self._font(10), self.pal["faint"], Qt.AlignCenter)

    def _draw_approval(self, p, r):
        item = self.approvals[0]
        pad = 20
        self._draw_grip(p, r)
        src = item["source"]
        if src == "capture":
            glyph, color = (G["camera"] if item["kind"] == "shot" else G["video"]), GREEN
        elif src == "meeting":
            glyph, color = G["people"], GREEN
        elif src == "power":
            glyph, color = G["power"], ORANGE
        else:
            glyph, color = (G["bell"] if src == "toast" else G["shield"]), ORANGE
        self._text(p, QRectF(pad, 16, 22, 24), glyph, self._icon_font(15), color, Qt.AlignCenter)
        thumb = item.get("thumb")
        text_w = r.width() - 2 * pad
        if thumb is not None:
            thumb_r = QRectF(r.width() - pad - thumb.width(), 48, thumb.width(), thumb.height())
            clip = QPainterPath()
            clip.addRoundedRect(thumb_r, 8, 8)
            p.save()
            p.setClipPath(clip, Qt.IntersectClip)
            p.drawImage(thumb_r, thumb)
            p.restore()
            self.buttons["appr:open#thumb"] = thumb_r  # klik thumbnail = buka
            text_w -= thumb.width() + 12
        head = item["app"] + (f"  ·  1/{len(self.approvals)}" if len(self.approvals) > 1 else "")
        self._text(p, QRectF(pad + 28, 16, r.width() - 2 * pad - 60, 24), head, self._font(12, QFont.DemiBold),
                   self.pal["dim"])
        self._button(p, "appr_dismiss", QRectF(r.width() - pad - 26, 14, 28, 28), G["close"], 10, offset=False)
        self._text(p, QRectF(pad, 46, text_w, 24), item["title"], self._font(15, QFont.DemiBold),
                   self.pal["text"])
        p.setFont(self._font(12))
        p.setPen(self.pal["dim"])
        text = item.get("text") or ""
        p.drawText(QRectF(pad, 74, text_w, 76), Qt.TextWordWrap | Qt.AlignTop, tr(text)[:400])
        buttons = item.get("buttons", [])[:4]
        if not buttons:
            return
        gap = 8
        bw = (r.width() - 2 * pad - gap * (len(buttons) - 1)) / len(buttons)
        for i, (key, label) in enumerate(buttons):
            rect = QRectF(pad + i * (bw + gap), r.height() - 52, bw, 34)
            if key in ("allow", "enter"):
                bg, fg = GREEN, QColor(255, 255, 255)
            elif key in ("deny", "shutdown"):
                bg, fg = RED, QColor(255, 255, 255)
            else:
                bg, fg = self.pal["chip"], self.pal["text"]
            self._pill_button(p, "appr:" + key, rect, label, bg, fg)


# =====================================================================
# Mini app pengaturan / kontrol
# =====================================================================
def panel_style(theme):
    if theme == "light":
        c = dict(bg="#f2f2f5", card="#ffffff", text="#1c1c1e", dim="#6b6b70", btn="#e6e6ea", btnh="#dadade",
                 sec_bg="#e8f6ec", sec_bd="#9fd5ae", dis="#bbb", disbg="#f0f0f2")
    else:
        c = dict(bg="#111214", card="#1c1d20", text="#f2f2f2", dim="#9a9a9f", btn="#2a2b30", btnh="#36373d",
                 sec_bg="#0f2a18", sec_bd="#1f5a33", dis="#555", disbg="#1f2024")
    return f"""
QWidget#panel, QWidget#content, QWidget#vp {{ background: {c['bg']}; }}
QLabel {{ color: {c['text']}; font-family: 'Segoe UI Variable Text', 'Segoe UI'; font-size: 13px; }}
QLabel[dim="true"] {{ color: {c['dim']}; font-size: 12px; }}
QLabel#title {{ font-size: 22px; font-weight: 600; }}
QLabel#section {{ color: {c['dim']}; font-size: 11px; font-weight: 600; letter-spacing: 1px; margin-top: 10px; }}
QFrame[card="true"] {{ background: {c['card']}; border-radius: 12px; }}
QFrame#secure {{ background: {c['sec_bg']}; border: 1px solid {c['sec_bd']}; border-radius: 12px; }}
QCheckBox {{ color: {c['text']}; font-family: 'Segoe UI Variable Text', 'Segoe UI'; font-size: 13px; }}
QPushButton {{ background: {c['btn']}; color: {c['text']}; border: none; border-radius: 8px; padding: 8px 14px; }}
QPushButton:hover {{ background: {c['btnh']}; }}
QPushButton#danger {{ background: #3a1c1c; color: #ff8a80; }}
QToolButton {{ background: {c['btn']}; color: {c['text']}; border: none; border-radius: 16px;
              min-width: 32px; min-height: 32px; }}
QToolButton:hover {{ background: {c['btnh']}; }}
QToolButton:disabled {{ color: {c['dis']}; background: {c['disbg']}; }}
QToolButton[off="true"] {{ background: #b3261e; color: white; }}
QComboBox {{ background: {c['btn']}; color: {c['text']}; border: none; border-radius: 8px; padding: 6px 10px; }}
QComboBox QAbstractItemView {{ background: {c['card']}; color: {c['text']}; }}
QScrollArea {{ border: none; background: {c['bg']}; }}
QPushButton#primary {{ background: #0a84ff; color: white; font-weight: 600; }}
QPushButton#primary:hover {{ background: #3399ff; }}
QPushButton:disabled {{ color: {c['dis']}; background: {c['disbg']}; }}
QLineEdit {{ background: {c['card']}; color: {c['text']}; border: 1px solid {c['btn']}; border-radius: 8px;
            padding: 7px 10px; font-size: 13px; }}
QLineEdit:focus {{ border-color: #0a84ff; }}
QListWidget#picker {{ background: {c['card']}; color: {c['text']}; border: none; border-radius: 12px;
                      padding: 6px; font-size: 13px; outline: none; }}
QListWidget#picker::item {{ border-radius: 8px; padding: 2px 6px; }}
QListWidget#picker::item:hover {{ background: {c['btn']}; }}
QListWidget#picker::item:selected {{ background: {c['btnh']}; color: {c['text']}; }}
QListWidget#picker::indicator {{ width: 18px; height: 18px; }}
QListWidget#picker::indicator:unchecked {{ border: 1.5px solid {c['dim']}; border-radius: 5px; background: transparent; }}
QListWidget#picker::indicator:checked {{ border: none; image: url({CHECK_SVG}); }}
"""


CHECK_SVG = (APP_DIR / "assets" / "check.svg").as_posix()


def launcher_pixmap(item, size=28):
    """Lingkaran berwarna + ikon pintasan, untuk daftar di jendela Pilih pintasan."""
    key, label, glyph, color, _ = item
    dpr = 2
    pm = QPixmap(size * dpr, size * dpr)
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(color)
    p.drawEllipse(QRectF(0, 0, size, size))
    pua = 0xE000 <= ord(glyph[0]) <= 0xF8FF
    f = QFont(icon_family() if pua else "Segoe UI")
    f.setPixelSize(int(size * (0.45 if pua else 0.5)))
    if not pua:
        f.setBold(True)
    p.setFont(f)
    p.setPen(QColor(255, 255, 255))
    p.drawText(QRectF(0, 0, size, size), Qt.AlignCenter, glyph)
    p.end()
    return pm


class LauncherPicker(QWidget):
    """Pilih pintasan yang tampil di island, atur urutan (drag), dan tambah aplikasi web sendiri."""
    saved = Signal()
    language_requested = Signal()

    def __init__(self, settings, first_run=False):
        super().__init__()
        self.settings = settings
        self.first_run = first_run
        self.setObjectName("panel")
        self.setWindowTitle(tr("Pilih pintasan"))
        self.setWindowIcon(make_icon())
        self.resize(440, 640)
        root = QVBoxLayout(self)
        root.setContentsMargins(22, 20, 22, 18)
        root.setSpacing(10)

        title = QLabel(tr("Selamat datang! Pilih pintasan Anda") if first_run else tr("Pintasan di island"))
        title.setObjectName("title")
        title.setWordWrap(True)
        head = QHBoxLayout()
        head.addWidget(title, 1)
        lang = QPushButton(language_switch_label())
        lang.clicked.connect(self.language_requested.emit)
        head.addWidget(lang, 0, Qt.AlignTop)
        root.addLayout(head)
        root.addWidget(self._dim(tr("Centang aplikasi yang ingin muncul di island. Seret untuk mengubah urutan. "
                                 "Bisa diubah kapan saja lewat tombol + di island atau di Pengaturan.")))

        self.list = QListWidget()
        self.list.setObjectName("picker")
        self.list.setDragDropMode(QAbstractItemView.InternalMove)
        self.list.setDefaultDropAction(Qt.MoveAction)
        self.list.setIconSize(QSize(28, 28))
        self.list.setSpacing(1)
        self.list.itemChanged.connect(self._update_count)
        self.list.currentItemChanged.connect(lambda *_: self._update_remove())
        root.addWidget(self.list, 1)
        self.count = self._dim("")
        root.addWidget(self.count)

        # --- tambah aplikasi web ---
        sec = QLabel(tr("TAMBAH APLIKASI WEB"))
        sec.setObjectName("section")
        root.addWidget(sec)
        form = QHBoxLayout()
        self.in_name = QLineEdit()
        self.in_name.setPlaceholderText(tr("Nama"))
        self.in_name.setMaxLength(24)
        self.in_url = QLineEdit()
        self.in_url.setPlaceholderText(tr("Alamat web, mis. notion.so"))
        self.in_url.returnPressed.connect(self._add_custom)
        add = QPushButton(tr("Tambah"))
        add.clicked.connect(self._add_custom)
        form.addWidget(self.in_name, 2)
        form.addWidget(self.in_url, 3)
        form.addWidget(add)
        root.addLayout(form)
        self.msg = self._dim(tr("Dibuka di browser Anda. Hanya alamat http/https."))
        root.addWidget(self.msg)

        bottom = QHBoxLayout()
        self.btn_remove = QPushButton(tr("Hapus aplikasi web"))
        self.btn_remove.setObjectName("danger")
        self.btn_remove.clicked.connect(self._remove_custom)
        bottom.addWidget(self.btn_remove)
        reset = QPushButton(tr("Pakai default"))
        reset.clicked.connect(self._reset)
        bottom.addWidget(reset)
        bottom.addStretch(1)
        save = QPushButton(tr("Simpan"))
        save.setObjectName("primary")
        save.setDefault(True)
        save.clicked.connect(self._save)
        bottom.addWidget(save)
        root.addLayout(bottom)

        self.custom = [dict(c) for c in (settings.get("custom_launchers") or []) if isinstance(c, dict)]
        self._fill(settings.get("launchers"))
        self.apply_theme(settings.get("theme"))

    def _dim(self, text):
        l = QLabel(text)
        l.setProperty("dim", True)
        l.setWordWrap(True)
        return l

    def apply_theme(self, theme):
        self.setStyleSheet(panel_style(theme))

    # ---- isi daftar ----
    def _pool(self):
        pool = dict(CATALOG)
        for c in self.custom:
            pool[c["key"]] = custom_launcher(c)
        return pool

    def _fill(self, chosen):
        chosen = list(DEFAULT_LAUNCHERS if chosen is None else chosen)
        pool = self._pool()
        order = [k for k in chosen if k in pool] + [k for k in pool if k not in chosen]
        self.list.blockSignals(True)
        self.list.clear()
        for k in order:
            item = pool[k]
            extra = tr("   ·  web Anda") if k.startswith("web:") else ""
            it = QListWidgetItem(QIcon(launcher_pixmap(item)), tr(item[1]) + extra)
            it.setData(Qt.UserRole, k)
            it.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable | Qt.ItemIsUserCheckable | Qt.ItemIsDragEnabled)
            it.setCheckState(Qt.Checked if k in chosen else Qt.Unchecked)
            it.setSizeHint(QSize(0, 40))
            self.list.addItem(it)
        self.list.blockSignals(False)
        self._update_count()
        self._update_remove()

    def _keys(self, checked_only=True):
        out = []
        for i in range(self.list.count()):
            it = self.list.item(i)
            if not checked_only or it.checkState() == Qt.Checked:
                out.append(it.data(Qt.UserRole))
        return out

    def _update_count(self, *_):
        n = len(self._keys())
        over = n > MAX_LAUNCHERS
        self.count.setText(tr("{n} dipilih").format(n=n) + (
            tr(" — maksimal {m}, sisanya tidak ditampilkan") if over else tr(" (maksimal {m})")).format(m=MAX_LAUNCHERS))

    def _update_remove(self):
        it = self.list.currentItem()
        self.btn_remove.setEnabled(bool(it and str(it.data(Qt.UserRole)).startswith("web:")))

    # ---- aksi ----
    def _add_custom(self):
        url = clean_web_url(self.in_url.text())
        name = self.in_name.text().strip()
        if not url:
            self.msg.setText(tr("⚠ Alamat tidak valid. Contoh: notion.so atau https://app.example.com"))
            return
        if not name:
            import urllib.parse
            host = urllib.parse.urlsplit(url).hostname or tr("Web")
            name = host.removeprefix("www.").split(".")[0].capitalize()
        if any(c["url"] == url for c in self.custom):
            self.msg.setText(tr("Alamat itu sudah ada di daftar."))
            return
        key = "web:" + os.urandom(4).hex()
        entry = {"key": key, "label": name[:24], "url": url}
        self.custom.append(entry)
        # sisipkan tepat setelah pintasan tercentang terakhir, langsung tercentang
        pos = len(self._keys())
        it = QListWidgetItem(QIcon(launcher_pixmap(custom_launcher(entry))), entry["label"] + tr("   ·  web Anda"))
        it.setData(Qt.UserRole, key)
        it.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable | Qt.ItemIsUserCheckable | Qt.ItemIsDragEnabled)
        it.setCheckState(Qt.Checked)
        it.setSizeHint(QSize(0, 40))
        self.list.insertItem(pos, it)
        self.list.setCurrentItem(it)
        self.list.scrollToItem(it)
        self._update_count()
        self.in_name.clear()
        self.in_url.clear()
        self.msg.setText(tr("✓ {name} ditambahkan. Klik Simpan untuk menerapkan.").format(name=entry["label"]))

    def _remove_custom(self):
        it = self.list.currentItem()
        if not it or not str(it.data(Qt.UserRole)).startswith("web:"):
            return
        key = it.data(Qt.UserRole)
        self.custom = [c for c in self.custom if c["key"] != key]
        self.list.takeItem(self.list.row(it))
        self._update_count()
        self._update_remove()

    def _reset(self):
        self._fill(DEFAULT_LAUNCHERS)

    def _save(self):
        self.settings.data["custom_launchers"] = self.custom
        self.settings.set("launchers", self._keys())
        self.saved.emit()
        self.close()

    def show_picker(self):
        self.custom = [dict(c) for c in (self.settings.get("custom_launchers") or []) if isinstance(c, dict)]
        self._fill(self.settings.get("launchers"))
        self.apply_theme(self.settings.get("theme"))
        self.show()
        self.raise_()
        self.activateWindow()


class ToggleSwitch(QCheckBox):
    """Checkbox bergaya saklar iOS (pill + kenop)."""
    W, H = 38, 22

    def sizeHint(self):
        fm = QFontMetrics(self.font())
        return QSize(self.W + 10 + fm.horizontalAdvance(self.text()), max(self.H, fm.height()) + 4)

    def hitButton(self, pos):
        return self.rect().contains(pos)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        y = (self.height() - self.H) / 2
        on = self.isChecked()
        track = QColor(52, 199, 89) if on else QColor(120, 120, 128, 140)
        if not self.isEnabled():
            track.setAlpha(90)
        p.setPen(Qt.NoPen)
        p.setBrush(track)
        p.drawRoundedRect(QRectF(0, y, self.W, self.H), self.H / 2, self.H / 2)
        k = self.H - 4
        p.setBrush(QColor(255, 255, 255))
        p.drawEllipse(QRectF(self.W - k - 2 if on else 2, y + 2, k, k))
        p.setPen(self.palette().windowText().color() if self.isEnabled() else QColor(130, 130, 130))
        p.setFont(self.font())
        p.drawText(QRectF(self.W + 10, 0, self.width() - self.W - 10, self.height()),
                   Qt.AlignLeft | Qt.AlignVCenter, self.text())
        p.end()


class AppRow(QFrame):
    def __init__(self, panel, session):
        super().__init__()
        self.panel = panel
        self.session = session
        self.setProperty("card", True)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 10, 10, 10)
        info = QVBoxLayout()
        info.setSpacing(2)
        self.name = QLabel(f"<b>{session['app_name']}</b>")
        self.track = QLabel()
        self.track.setProperty("dim", True)
        info.addWidget(self.name)
        info.addWidget(self.track)
        lay.addLayout(info, 1)

        f = QFont(icon_family())
        f.setPixelSize(13)
        self.btns = {}
        kind = session["kind"]
        if kind in MEETING_KINDS:
            actions = (("mic", G["mic"]), ("cam", G["cam"]), ("share", G["share"]))
        elif kind == "audio":
            actions = (("mute_app", G["vol"]),)
        else:
            actions = (("prev", G["prev"]), ("play", G["play"]), ("next", G["next"]))
        if session["source"] in ("browser", "desktop"):
            actions += (("focus", G["open"]),)
        for action, glyph in actions:
            b = QToolButton()
            b.setText(glyph)
            b.setFont(f)
            b.clicked.connect(lambda _=False, a=action: self._act(a))
            lay.addWidget(b)
            self.btns[action] = b
        self.allow = ToggleSwitch(tr("Izinkan"))
        self.allow.setChecked(panel.settings.is_allowed(session["app_id"]))
        self.allow.toggled.connect(self._on_allow)
        lay.addWidget(self.allow)
        self.update_session(session)

    def _act(self, action):
        if action == "mute_app":
            self.panel.audio.toggle_mute(self.session["pid"])
        else:
            self.panel.hub.control(self.session, action)

    def _on_allow(self, checked):
        self.panel.settings.set_allowed(self.session["app_id"], checked)
        self.panel.sync_allow()
        self.panel.island.refresh_active()

    def update_session(self, s):
        self.session = s
        allowed = self.panel.settings.is_allowed(s["app_id"])
        if self.allow.isChecked() != allowed:
            self.allow.blockSignals(True)
            self.allow.setChecked(allowed)
            self.allow.blockSignals(False)
        fm = QFontMetrics(self.track.font())
        if s["kind"] in MEETING_KINDS:
            def st(v, on, off):
                return "?" if v is None else (on if v else off)
            on_, off_ = tr("nyala"), tr("mati")
            text = (f"Mic {st(s.get('mic'), on_, off_)} · {tr('Kamera')} {st(s.get('cam'), on_, off_)}"
                    f" · Share {st(s.get('sharing'), tr('aktif'), tr('tidak'))} · {s['title']}")
        elif s["kind"] == "audio":
            text = tr("Sedang memutar suara")
        else:
            text = (s["title"] or tr("(tanpa judul)")) + (f" — {s['artist']}" if s["artist"] else "")
            text = (tr("▶ diputar · ") if s["playing"] else tr("⏸ dijeda · ")) + text
        self.track.setText(fm.elidedText(text, Qt.ElideRight, 230))
        for name, b in self.btns.items():
            enabled = allowed
            if name in ("prev", "play", "next"):
                enabled = enabled and s.get("can_" + name, True)
            if name in ("mic", "cam"):
                enabled = enabled and (s.get(name) is not None or s["source"] == "desktop")
                off = s.get(name) is False
                if b.property("off") != off:
                    b.setProperty("off", off)
                    b.style().unpolish(b)
                    b.style().polish(b)
            b.setEnabled(bool(enabled))
        if "play" in self.btns:
            self.btns["play"].setText(G["pause"] if s["playing"] else G["play"])


class ControlPanel(QWidget):
    theme_changed = Signal(str)
    open_launchers = Signal()

    def __init__(self, settings, hub, island, audio):
        super().__init__()
        self.settings, self.hub, self.island, self.audio = settings, hub, island, audio
        self.setObjectName("panel")
        self.setWindowTitle(tr("Pengaturan"))
        self.setWindowIcon(make_icon())
        self.resize(580, 800)
        self.rows = {}

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.viewport().setObjectName("vp")
        content = QWidget()
        content.setObjectName("content")
        scroll.setWidget(content)
        outer.addWidget(scroll, 1)
        root = QVBoxLayout(content)
        root.setContentsMargins(22, 20, 22, 12)
        root.setSpacing(8)

        title = QLabel(tr("Dynamic Island"))
        title.setObjectName("title")
        head = QHBoxLayout()
        head.addWidget(title)
        head.addStretch(1)
        self.btn_lang = QPushButton(language_switch_label())
        self.btn_lang.setObjectName("lang")
        self.btn_lang.clicked.connect(island.toggle_language)
        head.addWidget(self.btn_lang)
        root.addLayout(head)

        secure = QFrame()
        secure.setObjectName("secure")
        sl = QVBoxLayout(secure)
        sl.setContentsMargins(14, 12, 14, 12)
        sl.addWidget(QLabel(tr("🔒 <b>Mode offline aktif</b>")))
        desc = self._dim(tr("Aplikasi berjalan 100% lokal. Tidak ada koneksi internet; setiap upaya koneksi keluar "
                         "dari aplikasi ini otomatis diblokir. Kontrol hanya dikirim ke aplikasi/tab yang Anda izinkan."))
        sl.addWidget(desc)
        self.guard_label = self._dim("")
        sl.addWidget(self.guard_label)
        root.addWidget(secure)

        # --- tampilan & perilaku ---
        root.addWidget(self._section(tr("TAMPILAN & PERILAKU")))
        card, cl = self._card()
        self.cb_autostart = ToggleSwitch(tr("Jalan otomatis saat Windows dinyalakan"))
        self.cb_autostart.setChecked(is_autostart_enabled())
        self.cb_autostart.toggled.connect(self._on_autostart)
        cl.addWidget(self.cb_autostart)
        self.autostart_note = self._dim("")
        cl.addWidget(self.autostart_note)
        self.cb_light = ToggleSwitch(tr("Tema cerah (putih)"))
        self.cb_light.setChecked(settings.get("theme") == "light")
        self.cb_light.toggled.connect(lambda v: self._set_theme("light" if v else "dark"))
        cl.addWidget(self.cb_light)
        self.cb_quiet = ToggleSwitch(tr("Matikan notifikasi (island hanya untuk play/pause, sembunyikan & tutup)"))
        self.cb_quiet.setChecked(bool(settings.get("quiet_mode")))
        self.cb_quiet.toggled.connect(island.set_quiet)
        island.quiet_changed.connect(self._sync_quiet)
        cl.addWidget(self.cb_quiet)
        for key, label in (("hover_expand", tr("Membesar otomatis saat kursor di atas island")),
                           ("dim_when_inactive", tr("Transparan 50% saat aplikasi lain aktif")),
                           ("show_stats", tr("Tampilkan CPU / RAM")),
                           ("notify_media", tr("Notifikasi saat lagu berganti")),
                           ("notify_battery", tr("Notifikasi charger dan baterai lemah"))):
            cl.addWidget(self._toggle(key, label))
        pick_btn = QPushButton(tr("Atur pintasan aplikasi…"))
        pick_btn.clicked.connect(self.open_launchers.emit)
        prow = QHBoxLayout()
        prow.addWidget(pick_btn)
        prow.addWidget(self._dim(tr("Pilih aplikasi di island & tambah aplikasi web sendiri")), 1)
        cl.addLayout(prow)
        row = QHBoxLayout()
        center_btn = QPushButton(tr("Kembalikan island ke tengah atas"))
        center_btn.clicked.connect(island.reset_position)
        row.addWidget(center_btn)
        self.btn_shortcut = QPushButton()
        self.btn_shortcut.clicked.connect(self._toggle_shortcuts)
        row.addWidget(self.btn_shortcut)
        row.addStretch(1)
        cl.addLayout(row)
        cl.addWidget(self._dim(tr("Geser island dengan drag untuk memindahkan. Ctrl+Alt+Home atau klik dua kali island = kembali ke tengah atas. Ctrl+Alt+I = tampilkan/sembunyikan.")))
        root.addWidget(card)

        # --- approval ---
        root.addWidget(self._section(tr("PERSETUJUAN (APPROVAL)")))
        card, cl = self._card()
        cl.addWidget(self._toggle("dialogs", tr("Dialog konfirmasi aplikasi lain (mis. 'Simpan? Ya/Tidak')"),
                                  lambda v: setattr(self.hub.system, "dialogs_enabled", v and not island.quiet)))
        trow = QHBoxLayout()
        trow.addWidget(QLabel(tr("Notifikasi Windows:")))
        self.toast_combo = QComboBox()
        for value, label in (("approval", tr("Hanya yang butuh persetujuan")), ("all", tr("Semua aplikasi")),
                             ("off", tr("Mati"))):
            self.toast_combo.addItem(label, value)
        self.toast_combo.setCurrentIndex(max(0, self.toast_combo.findData(settings.get("toast_mode"))))
        self.toast_combo.currentIndexChanged.connect(self._on_toast_mode)
        trow.addWidget(self.toast_combo)
        trow.addStretch(1)
        cl.addLayout(trow)
        cl.addWidget(self._dim(tr("Notifikasi Windows (Claude, Grok, Teams, dll.) bisa dibaca dan ditampilkan, "
                               "tapi tombol di dalam notifikasi tidak bisa ditekan dari luar — island "
                               "menyediakan 'Buka aplikasi' dan 'Tutup notifikasi'.") if TOAST_API else
                               tr("Paket notifikasi Windows belum terpasang (jalankan install.bat).")))
        self.claude_status = QLabel()
        cl.addWidget(self.claude_status)
        self.claude_desc = self._dim(tr("Claude Code: izinkan/tolak permintaan izin langsung dari island. Jika island "
                                     "mati, tidak dijawab 110 detik, atau dipilih 'Tanya di aplikasi', dialog normal "
                                     "Claude Code tetap muncul. Tidak pernah mengizinkan otomatis."))
        cl.addWidget(self.claude_desc)
        crow = QHBoxLayout()
        self.btn_claude = QPushButton()
        self.btn_claude.clicked.connect(self._toggle_claude_hook)
        crow.addWidget(self.btn_claude)
        crow.addStretch(1)
        cl.addLayout(crow)
        root.addWidget(card)

        # --- browser ---
        root.addWidget(self._section(tr("TAB CHROME / EDGE (YOUTUBE, YT MUSIC, MEET, TEAMS, ZOOM)")))
        card, cl = self._card()
        self.browser_status = QLabel()
        cl.addWidget(self.browser_status)
        steps = self._dim(
            tr("1. Klik <b>Pasang integrasi</b>. 2. Buka <b>chrome://extensions</b> (atau edge://extensions), "
            "aktifkan <b>Developer mode</b>. 3. <b>Load unpacked</b> → pilih folder <b>chrome_extension</b> "
            "(jika sudah pernah: klik ikon ↻ reload pada ekstensi). 4. Muat ulang tab yang sudah terbuka.<br>"
            "Share screen: berhenti share bisa langsung; mulai share akan membawa tab ke depan karena "
            "browser mewajibkan Anda sendiri memilih layar."))
        cl.addWidget(steps)
        brow = QHBoxLayout()
        self.btn_integration = QPushButton()
        self.btn_integration.clicked.connect(self._toggle_integration)
        brow.addWidget(self.btn_integration)
        open_btn = QPushButton(tr("Buka folder ekstensi"))
        open_btn.clicked.connect(lambda: os.startfile(str(EXTENSION_DIR)))
        brow.addWidget(open_btn)
        brow.addStretch(1)
        cl.addLayout(brow)
        cl.addWidget(self._toggle("desktop_meetings", tr("Kontrol aplikasi Teams & Zoom desktop (mic, kamera, share)"),
                                  lambda v: setattr(self.hub.system, "meetings_enabled", v and not island.quiet)))
        cl.addWidget(self._toggle("meeting_prompt", tr("Tawarkan mode rapat saat rapat dimulai "
                                                    "(island hanya berisi kontrol rapat)")))
        meet_row = QHBoxLayout()
        self.btn_meeting = QPushButton()
        self.btn_meeting.clicked.connect(lambda: (island.set_meeting_mode(not island.meeting_mode),
                                                  self._update_status()))
        meet_row.addWidget(self.btn_meeting)
        meet_row.addStretch(1)
        cl.addLayout(meet_row)
        root.addWidget(card)

        # --- daftar ---
        root.addWidget(self._section(tr("APLIKASI & TAB YANG BISA DIKONTROL")))
        self.empty = self._dim(tr("Belum ada yang terdeteksi. Putar lagu/video, buka rapat, atau jalankan aplikasi "
                               "yang mengeluarkan suara."))
        root.addWidget(self.empty)
        self.rows_layout = QVBoxLayout()
        self.rows_layout.setSpacing(8)
        root.addLayout(self.rows_layout)
        root.addStretch(1)

        bottom = QHBoxLayout()
        bottom.setContentsMargins(22, 8, 22, 14)
        path_lbl = self._dim(f"Data: {CONFIG_DIR}")
        path_lbl.setTextInteractionFlags(Qt.TextSelectableByMouse)
        bottom.addWidget(path_lbl, 1)
        self.btn_toggle = QPushButton()
        self.btn_toggle.clicked.connect(island.toggle_visible)
        bottom.addWidget(self.btn_toggle)
        quit_btn = QPushButton(tr("Keluar"))
        quit_btn.setObjectName("danger")
        quit_btn.clicked.connect(quit_app)
        bottom.addWidget(quit_btn)
        outer.addLayout(bottom)

        island.visibility_changed.connect(self._on_island_visibility)  # metode, bukan lambda: aman saat panel dibuat ulang
        hub.sessions_changed.connect(self.on_sessions)
        self.status_timer = QTimer(self, interval=1500, timeout=self._update_status)
        self.apply_theme(settings.get("theme"))
        self._update_status()

    def _on_island_visibility(self, _visible):
        self._update_status()

    # ---- helper widget ----
    def _dim(self, text):
        lbl = QLabel(text)
        lbl.setWordWrap(True)
        lbl.setProperty("dim", True)
        return lbl

    def _section(self, text):
        lbl = QLabel(text)
        lbl.setObjectName("section")
        return lbl

    def _card(self):
        card = QFrame()
        card.setProperty("card", True)
        cl = QVBoxLayout(card)
        cl.setContentsMargins(14, 12, 14, 12)
        cl.setSpacing(10)
        return card, cl

    def _toggle(self, key, label, extra=None):
        cb = ToggleSwitch(label)
        cb.setChecked(bool(self.settings.get(key)))

        def changed(v):
            self.settings.set(key, v)
            if extra:
                extra(v)
            self.island._update_idle_opacity()
            self.island.update()
        cb.toggled.connect(changed)
        return cb

    # ---- aksi ----
    def apply_theme(self, theme):
        self.setStyleSheet(panel_style(theme))
        pal = self.palette()
        pal.setColor(pal.ColorRole.WindowText, QColor("#1c1c1e" if theme == "light" else "#f2f2f2"))
        for w in self.findChildren(ToggleSwitch):
            w.setPalette(pal)
            w.update()

    def _set_theme(self, theme):
        self.settings.set("theme", theme)
        self.island.set_theme(theme)
        self.apply_theme(theme)
        self.theme_changed.emit(theme)

    def _on_toast_mode(self, idx):
        mode = self.toast_combo.itemData(idx)
        self.settings.set("toast_mode", mode)
        self.hub.media.toast_enabled = mode != "off"

    def _update_status(self):
        txt = tr("Upaya koneksi keluar yang diblokir: {n}").format(n=NetGuard.blocked)
        if NetGuard.last:
            txt += tr("  (terakhir: {x})").format(x=NetGuard.last)
        self.guard_label.setText(txt)
        on = is_autostart_enabled()
        if self.cb_autostart.isChecked() != on:
            self.cb_autostart.blockSignals(True)
            self.cb_autostart.setChecked(on)
            self.cb_autostart.blockSignals(False)
        self.autostart_note.setVisible(on and not autostart_points_here())
        self.autostart_note.setText(tr("⚠ Autostart masih mengarah ke lokasi lama. Matikan lalu nyalakan lagi."))
        installed = is_browser_integration_installed()
        self.btn_integration.setText(tr("Hapus integrasi") if installed else tr("Pasang integrasi"))
        if self.hub.pipe.browser_connected:
            n = sum(1 for s in self.hub.sessions if s["source"] == "browser")
            self.browser_status.setText(tr("🟢 Ekstensi terhubung — {n} tab terdeteksi").format(n=n))
        elif installed:
            self.browser_status.setText(tr("🟡 Integrasi terpasang, menunggu ekstensi dimuat di browser"))
        else:
            self.browser_status.setText(tr("⚪ Belum dipasang"))
        hook = is_claude_hook_installed()
        # fitur opsional: hanya tampil jika claude_approval_hook.py ada (atau sudah terpasang, agar bisa dilepas)
        available = (APP_DIR / HOOK_MARK).exists() or hook
        for w in (self.claude_status, self.claude_desc, self.btn_claude):
            w.setVisible(available)
        self.claude_status.setText(tr("🟢 Approval Claude Code terpasang") if hook else tr("⚪ Approval Claude Code belum dipasang"))
        self.btn_claude.setText(tr("Hapus dari Claude Code") if hook else tr("Pasang ke Claude Code"))
        self.btn_toggle.setText(tr("Sembunyikan island") if self.island.isVisible() else tr("Tampilkan island"))
        self.btn_meeting.setText(tr("Keluar dari mode rapat") if self.island.meeting_mode else tr("Masuk mode rapat sekarang"))
        self.btn_shortcut.setText((tr("Hapus shortcut Desktop & Start") if shortcuts_installed()
                                   else tr("Buat shortcut di Desktop & Start Menu")).replace("&", "&&"))  # & = tanda pintasan Qt

    def _sync_quiet(self, on):
        if self.cb_quiet.isChecked() != on:
            self.cb_quiet.blockSignals(True)
            self.cb_quiet.setChecked(on)
            self.cb_quiet.blockSignals(False)

    def _toggle_shortcuts(self):
        try:
            if shortcuts_installed():
                uninstall_shortcuts()
            else:
                install_shortcuts()
        except Exception as e:
            QMessageBox.warning(self, tr("Shortcut"), tr("Gagal membuat shortcut:") + f"\n{e}")
        self._update_status()

    def _toggle_claude_hook(self):
        try:
            if is_claude_hook_installed():
                uninstall_claude_hook()
            else:
                if QMessageBox.question(
                        self, tr("Approval Claude Code"),
                        tr("Menambahkan hook 'PermissionRequest' ke:\n{path}\n\n"
                           "Cadangan file lama disimpan di sebelahnya (.bak-dynamicisland). Lanjutkan?"
                           ).format(path=CLAUDE_SETTINGS)
                ) != QMessageBox.Yes:
                    return
                install_claude_hook()
        except Exception as e:
            QMessageBox.warning(self, tr("Approval Claude Code"), tr("Gagal (file tidak diubah):") + f"\n{e}")
        self._update_status()

    def _toggle_integration(self):
        try:
            if is_browser_integration_installed():
                uninstall_browser_integration()
            else:
                install_browser_integration()
        except OSError as e:
            QMessageBox.warning(self, tr("Integrasi browser"), tr("Gagal:") + f"\n{e}")
        self._update_status()

    def _on_autostart(self, enabled):
        try:
            set_autostart(enabled)
        except OSError as e:
            QMessageBox.warning(self, tr("Autostart"), tr("Gagal mengubah autostart:") + f"\n{e}")
        self._update_status()

    def sync_allow(self):
        for row in self.rows.values():
            row.update_session(row.session)

    def on_sessions(self, sessions):
        if not self.isVisible():
            return  # hemat CPU: hanya diperbarui saat jendela terbuka
        seen = set()
        for s in sessions:
            seen.add(s["key"])
            row = self.rows.get(s["key"])
            if row is not None and row.session["kind"] != s["kind"]:
                self.rows.pop(s["key"]).deleteLater()
                row = None
            if row is None:
                row = AppRow(self, s)
                self.rows[s["key"]] = row
                self.rows_layout.addWidget(row)
                row.allow.setPalette(self.cb_light.palette())
            else:
                row.update_session(s)
        for key in list(self.rows):
            if key not in seen:
                self.rows.pop(key).deleteLater()
        self.empty.setVisible(not self.rows)

    def show_panel(self):
        self.status_timer.start()
        self.audio.interval = 1.5
        self.show()
        self.on_sessions(self.hub.sessions)
        self._update_status()
        self.raise_()
        self.activateWindow()

    def closeEvent(self, e):
        if QUITTING:
            e.accept()
            return
        e.ignore()
        self.status_timer.stop()
        self.hide()  # tutup jendela = sembunyikan, aplikasi tetap jalan di tray


class AppWindows:
    """Pengaturan + jendela pintasan. Dibuat ulang saat bahasa diganti agar semua teksnya ikut berganti."""

    def __init__(self, settings, hub, island, audio, first_run=False):
        self.settings, self.hub, self.island, self.audio = settings, hub, island, audio
        self._build(first_run)
        island.open_settings.connect(lambda: self.panel.show_panel())
        island.open_launchers.connect(lambda: self.picker.show_picker())
        island.language_changed.connect(lambda _code: self.rebuild())

    def _build(self, first_run):
        self.panel = ControlPanel(self.settings, self.hub, self.island, self.audio)
        self.picker = LauncherPicker(self.settings, first_run=first_run)
        self.picker.saved.connect(self.island.reload_launchers)
        self.picker.language_requested.connect(self.island.toggle_language)
        self.panel.open_launchers.connect(self.picker.show_picker)
        self.panel.theme_changed.connect(self.picker.apply_theme)

    def rebuild(self):
        old_panel, old_picker = self.panel, self.picker
        panel_open, picker_open = old_panel.isVisible(), old_picker.isVisible()
        self._build(old_picker.first_run and picker_open)
        if panel_open:
            self.panel.show_panel()
            self.panel.setGeometry(old_panel.geometry())
        if picker_open:  # pilihan yang belum disimpan tetap terbawa
            self.picker.show_picker()
            self.picker.custom = old_picker.custom
            self.picker._fill(old_picker._keys())
            self.picker.setGeometry(old_picker.geometry())
        for w in (old_panel, old_picker):
            old_panel.status_timer.stop()
            w.hide()
            w.deleteLater()


# =====================================================================
# Tray, hotkey, single instance, main
# =====================================================================
APP_ICON_ICO = APP_DIR / "assets" / "icon.ico"
APP_ICON_PNG = APP_DIR / "assets" / "icon.png"
_icon_cache = []


def make_icon():
    if _icon_cache:
        return _icon_cache[0]
    for f in (APP_ICON_ICO, APP_ICON_PNG):
        if f.exists():
            icon = QIcon(str(f))
            if not icon.isNull():
                _icon_cache.append(icon)
                return icon
    pm = QPixmap(32, 32)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setBrush(QColor(15, 15, 15))
    p.setPen(QColor(255, 255, 255, 140))
    p.drawRoundedRect(QRectF(2, 10, 28, 12), 6, 6)
    p.setBrush(GREEN)
    p.setPen(Qt.NoPen)
    p.drawEllipse(QRectF(21, 13.5, 5, 5))
    p.end()
    return QIcon(pm)


def _show_message_id():
    suffix = os.environ.get("DYNAMIC_ISLAND_PIPE_SUFFIX", "")
    return ctypes.windll.user32.RegisterWindowMessageW(f"{APP_NAME}_Show{suffix}")


def _quit_message_id():
    suffix = os.environ.get("DYNAMIC_ISLAND_PIPE_SUFFIX", "")
    return ctypes.windll.user32.RegisterWindowMessageW(f"{APP_NAME}_Quit{suffix}")


def stop_running_instance(timeout=6.0):
    """Minta island yang sedang berjalan (user ini) untuk keluar. Dipakai installer/uninstaller."""
    suffix = os.environ.get("DYNAMIC_ISLAND_PIPE_SUFFIX", "")
    name = f"Local\\{APP_NAME}_SingleInstance{suffix}"
    k32 = ctypes.windll.kernel32
    k32.OpenMutexW.restype = ctypes.c_void_p
    deadline = time.time() + timeout
    sent = False
    while time.time() < deadline:
        h = k32.OpenMutexW(0x00100000, False, name)  # SYNCHRONIZE
        if not h:
            return True
        k32.CloseHandle(ctypes.c_void_p(h))
        if not sent:
            ctypes.windll.user32.PostMessageW(0xFFFF, _quit_message_id(), 0, 0)
            sent = True
        time.sleep(0.3)
    return False


def set_shortcut_app_id(lnk_path, app_id=None):
    """Beri shortcut ID aplikasi yang sama dengan island, agar ikon yang di-pin di taskbar menyatu."""
    import comtypes
    from comtypes import GUID, IUnknown, COMMETHOD, HRESULT
    from ctypes import POINTER, Structure, byref, c_ulong, c_ushort, c_void_p, c_wchar_p

    class PROPERTYKEY(Structure):
        _fields_ = [("fmtid", GUID), ("pid", c_ulong)]

    class PROPVARIANT(Structure):
        _fields_ = [("vt", c_ushort), ("r1", c_ushort), ("r2", c_ushort), ("r3", c_ushort),
                    ("val", c_void_p), ("pad", c_void_p)]

    class IPropertyStore(IUnknown):
        _iid_ = GUID("{886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99}")
        _methods_ = [
            COMMETHOD([], HRESULT, "GetCount", (["out"], POINTER(c_ulong))),
            COMMETHOD([], HRESULT, "GetAt", (["in"], c_ulong), (["out"], POINTER(PROPERTYKEY))),
            COMMETHOD([], HRESULT, "GetValue", (["in"], POINTER(PROPERTYKEY)), (["out"], POINTER(PROPVARIANT))),
            COMMETHOD([], HRESULT, "SetValue", (["in"], POINTER(PROPERTYKEY)), (["in"], POINTER(PROPVARIANT))),
            COMMETHOD([], HRESULT, "Commit"),
        ]

    try:
        comtypes.CoInitialize()
    except OSError:
        pass
    store = POINTER(IPropertyStore)()
    ctypes.windll.shell32.SHGetPropertyStoreFromParsingName(
        c_wchar_p(str(lnk_path)), None, 2, byref(IPropertyStore._iid_), byref(store))  # GPS_READWRITE
    key = PROPERTYKEY(GUID("{9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3}"), 5)  # PKEY_AppUserModel_ID
    text = ctypes.create_unicode_buffer(app_id or APP_USER_MODEL_ID)
    value = PROPVARIANT(31, 0, 0, 0, ctypes.cast(text, c_void_p), None)  # VT_LPWSTR
    store.SetValue(byref(key), byref(value))
    store.Commit()


class HotkeyFilter(QAbstractNativeEventFilter):
    """Ctrl+Alt+I, dan pesan 'tampilkan' dari shortcut yang dibuka saat island sudah berjalan."""

    def __init__(self, callback, show_callback=None, center_callback=None):
        super().__init__()
        self.callback = callback
        self.center_callback = center_callback
        self.show_callback = show_callback
        self.show_msg = _show_message_id()
        self.quit_msg = _quit_message_id()
        self._last_show = 0.0

    def nativeEventFilter(self, event_type, message):
        if bytes(event_type) == b"windows_generic_MSG":
            msg = ctypes.wintypes.MSG.from_address(int(message))
            if msg.message == winsys.WM_HOTKEY and msg.wParam == HOTKEY_ID:
                QTimer.singleShot(0, self.callback)
                return True, 0
            if msg.message == winsys.WM_HOTKEY and msg.wParam == HOTKEY_CENTER_ID and self.center_callback:
                QTimer.singleShot(0, self.center_callback)
                return True, 0
            if self.quit_msg and msg.message == self.quit_msg and self.show_callback:
                QTimer.singleShot(0, quit_app)  # dari installer/uninstaller
                return True, 0
            if self.show_callback and self.show_msg and msg.message == self.show_msg:
                if time.time() - self._last_show > 1:  # broadcast tiba di beberapa jendela sekaligus
                    self._last_show = time.time()
                    QTimer.singleShot(0, self.show_callback)
                return True, 0
        return False, 0


def acquire_single_instance():
    kernel32 = ctypes.windll.kernel32
    suffix = os.environ.get("DYNAMIC_ISLAND_PIPE_SUFFIX", "")
    handle = kernel32.CreateMutexW(None, False, f"Local\\{APP_NAME}_SingleInstance{suffix}")
    if kernel32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
        return None
    return handle


def cli_install():
    """Dipanggil install.bat: buat shortcut Desktop & Start Menu (aplikasi tidak dijalankan)."""
    install_shortcuts()
    for p in shortcut_paths():
        print(("  [OK] " if p.exists() else "  [GAGAL] ") + str(p))
    return 0


def cli_uninstall():
    """Dipanggil uninstall.bat: hapus semua yang pernah didaftarkan aplikasi ini di Windows."""
    steps = [("Menutup Dynamic Island yang sedang berjalan", stop_running_instance),
             ("Menghapus shortcut Desktop & Start Menu", uninstall_shortcuts),
             ("Mematikan jalan otomatis saat Windows menyala", lambda: set_autostart(False)),
             ("Menghapus integrasi Chrome/Edge", uninstall_browser_integration),
             ("Menghapus hook approval dari Claude Code",
              lambda: is_claude_hook_installed() and uninstall_claude_hook())]
    for label, fn in steps:
        try:
            fn()
            print("  [OK] " + label)
        except Exception as e:
            print(f"  [LEWATI] {label}: {e}")
    return 0


def main():
    try:  # ikon & grup taskbar sendiri (bukan ikon Python)
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_USER_MODEL_ID)
    except Exception:
        pass
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationDisplayName("Dynamic Island")
    app.setWindowIcon(make_icon())
    if "--install" in sys.argv:
        return cli_install()
    if "--uninstall" in sys.argv:
        return cli_uninstall()
    if "--stop" in sys.argv:
        return 0 if stop_running_instance() else 1

    mutex = acquire_single_instance()
    if mutex is None:
        # sudah berjalan -> minta instance yang ada menampilkan island & pengaturannya
        ctypes.windll.user32.PostMessageW(0xFFFF, _show_message_id(), 0, 0)  # HWND_BROADCAST
        return 0

    bridge_key()
    if not os.environ.get("DYNAMIC_ISLAND_PIPE_SUFFIX"):  # instance uji tidak menyentuh registry
        repair_browser_integration()
    settings = Settings()
    if settings.first_run:
        # simpan default sekarang; kalau jendela pilihan ditutup tanpa Simpan, default tetap dipakai
        settings.data["language"] = system_language()  # instalasi baru: ikut bahasa Windows
        set_language(settings.data["language"])
        settings.set("launchers", list(DEFAULT_LAUNCHERS))
    audio = winsys.AudioWorker()
    hub = SessionHub(audio)
    hub.system.dialogs_enabled = bool(settings.get("dialogs"))
    hub.system.meetings_enabled = bool(settings.get("desktop_meetings"))
    hub.media.toast_enabled = settings.get("toast_mode") != "off"
    if settings.get("quiet_mode"):
        hub.system.dialogs_enabled = hub.system.meetings_enabled = hub.media.toast_enabled = False
    island = DynamicIsland(settings, hub, audio)
    windows = AppWindows(settings, hub, island, audio, first_run=settings.first_run)

    tray = QSystemTrayIcon(make_icon(), app)
    menu = QMenu()
    act_vis = QAction(menu, triggered=island.toggle_visible)
    act_settings = QAction(menu, triggered=lambda: windows.panel.show_panel())
    act_center = QAction(menu, triggered=island.reset_position)
    act_lang = QAction(menu, triggered=island.toggle_language)
    act_quit = QAction(menu, triggered=quit_app)
    for a in (act_vis, act_settings, act_center, act_lang, None, act_quit):
        menu.addAction(a) if a else menu.addSeparator()
    tray.setContextMenu(menu)

    def tray_texts(*_):
        tray.setToolTip(tr("Dynamic Island (offline) — Ctrl+Alt+I"))
        act_vis.setText(tr("Sembunyikan island") if island.isVisible() else tr("Tampilkan island"))
        act_settings.setText(tr("Pengaturan…"))
        act_center.setText(tr("Kembalikan ke tengah atas"))
        act_lang.setText(language_switch_label())
        act_quit.setText(tr("Keluar"))
    tray_texts()
    island.language_changed.connect(tray_texts)

    def on_tray(reason):
        if reason == QSystemTrayIcon.Trigger:
            if not island.isVisible():
                island.toggle_visible()
            else:
                windows.panel.show_panel()
    tray.activated.connect(on_tray)

    def on_visibility(visible):
        tray_texts()
        if not visible:
            tray.showMessage(tr("Dynamic Island disembunyikan"),
                             tr("Klik ikon ini atau tekan Ctrl+Alt+I untuk menampilkan lagi."),
                             QSystemTrayIcon.Information, 3000)
    island.visibility_changed.connect(on_visibility)
    tray.show()

    def bring_up():
        if not island.isVisible():
            island.toggle_visible()
        windows.panel.show_panel()

    def recenter():
        if not island.isVisible():
            island.toggle_visible()
        island.reset_position()

    hotkey = HotkeyFilter(island.toggle_visible, bring_up, recenter)
    app.installNativeEventFilter(hotkey)
    winsys.register_hotkey(HOTKEY_ID, 0x49)  # Ctrl+Alt+I
    winsys.register_hotkey(HOTKEY_CENTER_ID, 0x24)  # Ctrl+Alt+Home

    island.show()
    audio.start()
    island.bright.start()
    app.aboutToQuit.connect(lambda: (island._end_boost(quitting=True), island.edge.turn_off()))
    hub.start()
    if settings.first_run:
        # pertama kali dibuka setelah instalasi: pilih pintasan dulu
        QTimer.singleShot(600, lambda: windows.picker.show_picker())
    elif "--startup" not in sys.argv:
        windows.panel.show_panel()

    rc = app.exec()
    winsys.unregister_hotkey(HOTKEY_ID)
    winsys.unregister_hotkey(HOTKEY_CENTER_ID)
    hub.stop()
    tray.hide()
    sys.stdout and sys.stdout.flush()
    # thread latar (COM/WinRT/pipe) bisa menahan proses saat Python berhenti -> keluar langsung
    os._exit(rc)


if __name__ == "__main__":
    sys.exit(main())
