"""
Bantuan Win32 untuk Dynamic Island (semuanya lokal, tanpa jaringan, tanpa hook global):
  - jendela aktif & status tombol mouse
  - daftar aplikasi yang sedang berjalan, fokus & tutup jendela
  - pratinjau jendela (PrintWindow) -> QImage kecil
  - kirim shortcut keyboard ke jendela tertentu
  - UI Automation: membaca/menekan tombol mic/kamera/share di Teams & Zoom desktop
  - AudioWorker: volume Windows + volume per aplikasi (Core Audio / pycaw)
  - BrightnessWorker: kecerahan layar laptop (WMI) atau monitor eksternal (DDC/CI)
"""
import os
import re
import time
import queue
import ctypes
import threading
from ctypes import wintypes

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QImage

try:
    import psutil
except ImportError:
    psutil = None

user32 = ctypes.WinDLL("user32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32")
dwmapi = ctypes.WinDLL("dwmapi")
kernel32 = ctypes.WinDLL("kernel32")

user32.GetForegroundWindow.restype = wintypes.HWND
user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user32.IsWindowVisible.argtypes = [wintypes.HWND]
user32.IsIconic.argtypes = [wintypes.HWND]
user32.GetWindow.argtypes = [wintypes.HWND, ctypes.c_uint]
user32.GetWindow.restype = wintypes.HWND
user32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
user32.PostMessageW.argtypes = [wintypes.HWND, ctypes.c_uint, wintypes.WPARAM, wintypes.LPARAM]
user32.SetForegroundWindow.argtypes = [wintypes.HWND]
user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
user32.PrintWindow.argtypes = [wintypes.HWND, wintypes.HDC, ctypes.c_uint]
user32.GetDC.argtypes = [wintypes.HWND]
user32.GetDC.restype = wintypes.HDC
user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
user32.IsWindow.argtypes = [wintypes.HWND]
user32.IsWindowEnabled.argtypes = [wintypes.HWND]
gdi32.CreateCompatibleDC.argtypes = [wintypes.HDC]
gdi32.CreateCompatibleDC.restype = wintypes.HDC
gdi32.CreateCompatibleBitmap.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int]
gdi32.CreateCompatibleBitmap.restype = wintypes.HBITMAP
gdi32.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
gdi32.SelectObject.restype = wintypes.HGDIOBJ
gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
gdi32.DeleteDC.argtypes = [wintypes.HDC]
gdi32.SetStretchBltMode.argtypes = [wintypes.HDC, ctypes.c_int]
gdi32.StretchBlt.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                             wintypes.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.DWORD]
gdi32.GetDIBits.argtypes = [wintypes.HDC, wintypes.HBITMAP, ctypes.c_uint, ctypes.c_uint,
                            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint]
dwmapi.DwmGetWindowAttribute.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]

WM_CLOSE = 0x0010
GW_OWNER = 4
GWL_EXSTYLE = -20
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_NOACTIVATE = 0x08000000
DWMWA_CLOAKED = 14
SW_RESTORE = 9
SHELL_CLASSES = {"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd"}
OWN_PID = os.getpid()

# ---------------------------------------------------------------- dasar


def window_pid(hwnd):
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return pid.value


def window_title(hwnd):
    n = user32.GetWindowTextLengthW(hwnd)
    if n <= 0:
        return ""
    buf = ctypes.create_unicode_buffer(n + 1)
    user32.GetWindowTextW(hwnd, buf, n + 1)
    return buf.value


def window_class(hwnd):
    buf = ctypes.create_unicode_buffer(128)
    user32.GetClassNameW(hwnd, buf, 128)
    return buf.value


def foreground_window():
    return user32.GetForegroundWindow() or 0


def foreground_is_other_app():
    hwnd = foreground_window()
    if not hwnd:
        return False
    if window_pid(hwnd) == OWN_PID:
        return False
    return window_class(hwnd) not in SHELL_CLASSES


def foreground_is_own():
    hwnd = foreground_window()
    return bool(hwnd) and window_pid(hwnd) == OWN_PID


def mouse_buttons_down():
    return any(user32.GetAsyncKeyState(vk) & 0x8000 for vk in (0x01, 0x02, 0x04))


_name_cache = {}


def process_name(pid):
    name = _name_cache.get(pid)
    if name is None:
        try:
            name = psutil.Process(pid).name() if psutil else ""
        except Exception:
            name = ""
        if len(_name_cache) > 500:
            _name_cache.clear()
        _name_cache[pid] = name
    return name


def process_exe(pid):
    try:
        return psutil.Process(pid).exe() if psutil else ""
    except Exception:
        return ""


# ---------------------------------------------------------------- daftar jendela

def _is_cloaked(hwnd):
    val = wintypes.DWORD()
    if dwmapi.DwmGetWindowAttribute(hwnd, DWMWA_CLOAKED, ctypes.byref(val), ctypes.sizeof(val)) == 0:
        return val.value != 0
    return False


def list_windows(include_own=False):
    """Jendela aplikasi yang terlihat (seperti di taskbar)."""
    result = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def cb(hwnd, _):
        if not user32.IsWindowVisible(hwnd) or user32.GetWindow(hwnd, GW_OWNER):
            return True
        ex = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        if ex & WS_EX_TOOLWINDOW or ex & WS_EX_NOACTIVATE:
            return True
        title = window_title(hwnd)
        if not title or _is_cloaked(hwnd):
            return True
        cls = window_class(hwnd)
        if cls in SHELL_CLASSES:
            return True
        pid = window_pid(hwnd)
        if pid == OWN_PID and not include_own:
            return True
        result.append({"hwnd": int(hwnd), "pid": pid, "title": title, "cls": cls,
                       "exe_name": process_name(pid)})
        return True

    user32.EnumWindows(cb, 0)
    return result


def all_windows_of(names):
    """Semua jendela top-level terlihat (termasuk tool window) milik proses dengan nama tertentu."""
    names = {n.lower() for n in names}
    result = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def cb(hwnd, _):
        if user32.IsWindowVisible(hwnd):
            pid = window_pid(hwnd)
            if process_name(pid).lower() in names:
                result.append({"hwnd": int(hwnd), "pid": pid, "title": window_title(hwnd),
                               "cls": window_class(hwnd), "exe_name": process_name(pid)})
        return True

    user32.EnumWindows(cb, 0)
    return result


def focus_window(hwnd):
    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, SW_RESTORE)
    # trik ALT agar Windows mengizinkan pindah fokus dari proses latar
    user32.keybd_event(0x12, 0, 0, 0)
    ok = bool(user32.SetForegroundWindow(hwnd))
    user32.keybd_event(0x12, 0, 2, 0)
    return ok


def close_window(hwnd):
    """Tutup secara normal (seperti klik X). Aplikasi tetap bisa menanyakan 'simpan?'."""
    return bool(user32.PostMessageW(hwnd, WM_CLOSE, 0, 0))


def window_rect(hwnd):
    r = wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(r))
    return r.left, r.top, r.right - r.left, r.bottom - r.top


# ---------------------------------------------------------------- dialog konfirmasi aplikasi lain

BM_CLICK = 0x00F5
BS_TYPEMASK = 0x0F


def list_dialogs():
    """Dialog standar Windows (#32770) milik aplikasi lain yang sedang terbuka."""
    result = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def cb(hwnd, _):
        if user32.IsWindowVisible(hwnd) and window_class(hwnd) == "#32770":
            pid = window_pid(hwnd)
            if pid != OWN_PID:
                result.append({"hwnd": int(hwnd), "pid": pid, "title": window_title(hwnd),
                               "exe_name": process_name(pid)})
        return True

    user32.EnumWindows(cb, 0)
    return result


def dialog_content(hwnd):
    """(teks, [(hwnd_tombol, label)]) dari kontrol Win32 di dalam dialog."""
    texts, buttons = [], []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def cb(child, _):
        if not user32.IsWindowVisible(child):
            return True
        cls = window_class(child)
        text = window_title(child).replace("&", "").strip()
        if not text:
            return True
        if cls == "Static":
            texts.append(text)
        elif cls == "Button":
            style = user32.GetWindowLongW(child, -16)
            if (style & BS_TYPEMASK) in (0, 1) and user32.IsWindowEnabled(child):  # push button
                buttons.append((int(child), text))
        return True

    user32.EnumChildWindows(hwnd, cb, 0)
    return "\n".join(texts), buttons


def click_button(btn_hwnd):
    return bool(user32.PostMessageW(btn_hwnd, BM_CLICK, 0, 0))


# ---------------------------------------------------------------- pratinjau jendela

class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [("biSize", wintypes.DWORD), ("biWidth", ctypes.c_long), ("biHeight", ctypes.c_long),
                ("biPlanes", wintypes.WORD), ("biBitCount", wintypes.WORD),
                ("biCompression", wintypes.DWORD), ("biSizeImage", wintypes.DWORD),
                ("biXPelsPerMeter", ctypes.c_long), ("biYPelsPerMeter", ctypes.c_long),
                ("biClrUsed", wintypes.DWORD), ("biClrImportant", wintypes.DWORD)]


def capture_window(hwnd, max_w=520, max_h=300):
    """Ambil gambar jendela (walau tertutup jendela lain) dan perkecil. Tidak disimpan ke mana pun."""
    if not hwnd or not user32.IsWindow(hwnd) or user32.IsIconic(hwnd):
        return None
    _, _, w, h = window_rect(hwnd)
    if w < 50 or h < 50 or w > 10000 or h > 10000:
        return None
    scale = min(max_w / w, max_h / h, 1.0)
    tw, th = max(1, int(w * scale)), max(1, int(h * scale))
    screen = user32.GetDC(0)
    full_dc = gdi32.CreateCompatibleDC(screen)
    small_dc = gdi32.CreateCompatibleDC(screen)
    full_bmp = gdi32.CreateCompatibleBitmap(screen, w, h)
    small_bmp = gdi32.CreateCompatibleBitmap(screen, tw, th)
    old1 = gdi32.SelectObject(full_dc, full_bmp)
    old2 = gdi32.SelectObject(small_dc, small_bmp)
    try:
        if not user32.PrintWindow(hwnd, full_dc, 2):  # PW_RENDERFULLCONTENT
            return None
        gdi32.SetStretchBltMode(small_dc, 4)  # HALFTONE
        gdi32.StretchBlt(small_dc, 0, 0, tw, th, full_dc, 0, 0, w, h, 0x00CC0020)
        bih = BITMAPINFOHEADER()
        bih.biSize = ctypes.sizeof(BITMAPINFOHEADER)
        bih.biWidth, bih.biHeight, bih.biPlanes, bih.biBitCount = tw, -th, 1, 32
        buf = ctypes.create_string_buffer(tw * th * 4)
        gdi32.SelectObject(small_dc, old2)
        if not gdi32.GetDIBits(small_dc, small_bmp, 0, th, buf, ctypes.byref(bih), 0):
            return None
        img = QImage(buf.raw, tw, th, tw * 4, QImage.Format_RGB32).copy()
        if img.isNull():
            return None
        return img
    finally:
        gdi32.SelectObject(full_dc, old1)
        gdi32.DeleteObject(full_bmp)
        gdi32.DeleteObject(small_bmp)
        gdi32.DeleteDC(full_dc)
        gdi32.DeleteDC(small_dc)
        user32.ReleaseDC(0, screen)


# ---------------------------------------------------------------- shortcut keyboard

VK = {"ctrl": 0x11, "shift": 0x10, "alt": 0x12}


def send_shortcut(hwnd, combo):
    """Fokuskan jendela lalu tekan shortcut, mis. 'alt+a' atau 'ctrl+shift+m'."""
    keys = combo.lower().split("+")
    codes = [VK[k] if k in VK else ord(k.upper()) for k in keys]
    focus_window(hwnd)
    time.sleep(0.12)
    for c in codes:
        user32.keybd_event(c, 0, 0, 0)
    for c in reversed(codes):
        user32.keybd_event(c, 0, 2, 0)


# ---------------------------------------------------------------- UI Automation (Teams/Zoom desktop)

_uia_local = threading.local()


def _com_init():
    """Siapkan COM di thread ini (abaikan jika sudah disiapkan comtypes)."""
    try:
        import comtypes
        comtypes.CoInitializeEx(comtypes.COINIT_MULTITHREADED)
    except Exception:
        pass


def _uia():
    if getattr(_uia_local, "obj", None) is None:
        import comtypes.client
        _com_init()
        mod = comtypes.client.GetModule("UIAutomationCore.dll")
        _uia_local.mod = mod
        _uia_local.obj = comtypes.client.CreateObject(mod.CUIAutomation, interface=mod.IUIAutomation)
    return _uia_local.obj, _uia_local.mod


def uia_buttons(hwnd, limit=400):
    """[(nama, elemen)] tombol di jendela hwnd."""
    uia, mod = _uia()
    root = uia.ElementFromHandle(hwnd)
    cond = uia.CreatePropertyCondition(30003, 50000)  # ControlType == Button
    arr = root.FindAll(4, cond)  # TreeScope_Descendants
    out = []
    for i in range(min(arr.Length, limit)):
        el = arr.GetElement(i)
        try:
            name = el.CurrentName or ""
        except Exception:
            continue
        if name:
            out.append((name, el))
    return out


def uia_press(el):
    uia, mod = _uia()
    for pid, iface in ((10000, mod.IUIAutomationInvokePattern), (10015, mod.IUIAutomationTogglePattern)):
        try:
            pat = el.GetCurrentPattern(pid)
            if pat:
                p = pat.QueryInterface(iface)
                (p.Invoke if pid == 10000 else p.Toggle)()
                return True
        except Exception:
            continue
    return False


# ---------------------------------------------------------------- Volume (Core Audio)

class AudioWorker(QObject):
    """Semua panggilan COM audio dijalankan di satu thread khusus."""
    updated = Signal(dict)

    def __init__(self):
        super().__init__()
        self.q = queue.Queue()
        self.interval = 3.0  # detik; diperkecil saat island terbuka
        self.available = True
        self._thread = None

    def start(self):
        if self._thread is None:
            self._thread = threading.Thread(target=self._run, daemon=True)
            self._thread.start()

    def set_volume(self, pid, value):
        self.q.put(("app", pid, value))

    def set_master(self, value):
        self.q.put(("master", None, value))

    def toggle_mute(self, pid):
        self.q.put(("mute", pid, None))

    def toggle_master_mute(self):
        self.q.put(("master_mute", None, None))

    def refresh(self):
        self.q.put(("refresh", None, None))

    def _run(self):
        _com_init()
        try:
            from pycaw.pycaw import AudioUtilities
        except Exception:
            self.available = False
            return
        endpoint = None
        last = 0.0
        while True:
            try:
                cmd = self.q.get(timeout=0.5)
            except queue.Empty:
                cmd = None
            try:
                if endpoint is None:
                    endpoint = AudioUtilities.GetSpeakers().EndpointVolume
                sessions = None
                if cmd:
                    kind, pid, value = cmd
                    if kind == "master":
                        endpoint.SetMasterVolumeLevelScalar(max(0.0, min(1.0, value)), None)
                    elif kind == "master_mute":
                        endpoint.SetMute(0 if endpoint.GetMute() else 1, None)
                    elif kind in ("app", "mute"):
                        sessions = AudioUtilities.GetAllSessions()
                        for s in sessions:
                            if s.ProcessId == pid:
                                v = s.SimpleAudioVolume
                                if kind == "app":
                                    v.SetMasterVolume(max(0.0, min(1.0, value)), None)
                                else:
                                    v.SetMute(0 if v.GetMute() else 1, None)
                if cmd or time.time() - last > self.interval:
                    last = time.time()
                    sessions = AudioUtilities.GetAllSessions()
                    apps = []
                    for s in sessions:
                        if not s.ProcessId or s.ProcessId == OWN_PID:
                            continue
                        v = s.SimpleAudioVolume
                        apps.append({"pid": s.ProcessId, "name": process_name(s.ProcessId),
                                     "active": s.State == 1, "volume": float(v.GetMasterVolume()),
                                     "muted": bool(v.GetMute())})
                    self.updated.emit({
                        "master": float(endpoint.GetMasterVolumeLevelScalar()),
                        "master_muted": bool(endpoint.GetMute()),
                        "apps": apps,
                    })
            except Exception:
                endpoint = None  # perangkat audio berganti -> ambil ulang
                time.sleep(1)


# ---------------------------------------------------------------- Kecerahan layar

class _PhysicalMonitor(ctypes.Structure):
    _fields_ = [("handle", wintypes.HANDLE), ("description", wintypes.WCHAR * 128)]


class _WmiBrightness:
    """Layar bawaan laptop, lewat WMI lokal (root\\wmi)."""

    def __init__(self):
        import comtypes.client
        self.wmi = comtypes.client.CoGetObject("winmgmts:\\\\.\\root\\wmi", dynamic=True)

    def _first(self, cls):
        for item in self.wmi.ExecQuery(f"SELECT * FROM {cls} WHERE Active=TRUE"):
            return item
        return None

    def get(self):
        item = self._first("WmiMonitorBrightness")
        return None if item is None else item.Properties_.Item("CurrentBrightness").Value / 100

    def set(self, value):
        item = self._first("WmiMonitorBrightnessMethods")
        args = item.Methods_.Item("WmiSetBrightness").InParameters.SpawnInstance_()
        args.Properties_.Item("Timeout").Value = 0
        args.Properties_.Item("Brightness").Value = round(value * 100)
        item.ExecMethod_("WmiSetBrightness", args)


class _DdcBrightness:
    """Monitor eksternal, lewat DDC/CI (dxva2). Semua monitor yang mendukung diatur bersama."""

    def __init__(self):
        self.dll = ctypes.WinDLL("dxva2")
        for name in ("GetMonitorBrightness", "SetMonitorBrightness"):
            getattr(self.dll, name).restype = wintypes.BOOL
        self.dll.GetMonitorBrightness.argtypes = [wintypes.HANDLE] + [ctypes.POINTER(wintypes.DWORD)] * 3
        self.dll.SetMonitorBrightness.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        self.dll.GetNumberOfPhysicalMonitorsFromHMONITOR.argtypes = [wintypes.HMONITOR,
                                                                     ctypes.POINTER(wintypes.DWORD)]
        self.dll.GetPhysicalMonitorsFromHMONITOR.argtypes = [wintypes.HMONITOR, wintypes.DWORD, ctypes.c_void_p]
        self.dll.DestroyPhysicalMonitors.argtypes = [wintypes.DWORD, ctypes.c_void_p]

    def _each(self, fn):
        """Jalankan fn(handle, min, kini, maks) untuk tiap monitor yang mendukung DDC/CI."""
        screens = []

        @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HMONITOR, wintypes.HDC, ctypes.c_void_p, wintypes.LPARAM)
        def cb(hmon, _dc, _rect, _data):
            screens.append(hmon)
            return True

        user32.EnumDisplayMonitors(None, None, cb, 0)
        out = []
        for hmon in screens:
            n = wintypes.DWORD()
            if not self.dll.GetNumberOfPhysicalMonitorsFromHMONITOR(hmon, ctypes.byref(n)) or not n.value:
                continue
            arr = (_PhysicalMonitor * n.value)()
            if not self.dll.GetPhysicalMonitorsFromHMONITOR(hmon, n.value, arr):
                continue
            try:
                for m in arr:
                    lo, cur, hi = wintypes.DWORD(), wintypes.DWORD(), wintypes.DWORD()
                    if self.dll.GetMonitorBrightness(m.handle, ctypes.byref(lo), ctypes.byref(cur),
                                                     ctypes.byref(hi)) and hi.value > lo.value:
                        out.append(fn(m.handle, lo.value, cur.value, hi.value))
            finally:
                self.dll.DestroyPhysicalMonitors(n.value, arr)
        return out

    def get(self):
        values = self._each(lambda h, lo, cur, hi: (cur - lo) / (hi - lo))
        return values[0] if values else None

    def set(self, value):
        self._each(lambda h, lo, cur, hi: self.dll.SetMonitorBrightness(h, round(lo + (hi - lo) * value)))


class BrightnessWorker(QObject):
    """Baca/atur kecerahan di thread sendiri (WMI & DDC bisa lambat). Nilai 0..1, None = tidak didukung."""
    updated = Signal(object)
    MIN = 0.01  # jangan sampai layar gelap total

    def __init__(self):
        super().__init__()
        self.q = queue.Queue()
        self.active = False  # True saat island terbuka: nilai dibaca berkala
        self._thread = None

    def start(self):
        if self._thread is None:
            self._thread = threading.Thread(target=self._run, daemon=True)
            self._thread.start()

    def set_active(self, on):
        if on != self.active:
            self.active = on
            self.q.put(None)  # bangunkan thread & baca ulang

    def set(self, value):
        self.q.put(max(self.MIN, min(1.0, value)))

    def _run(self):
        _com_init()
        backend, value = None, None
        while True:
            try:
                if value is not None and backend is not None:
                    backend.set(value)
                else:
                    current = backend.get() if backend is not None else None
                    if current is None:  # belum ada, atau layar berganti (mis. dock) -> cari lagi
                        backend, current = self._find()
                    self.updated.emit(current)
            except Exception:
                backend = None
            try:
                value = self.q.get(timeout=3.0 if self.active else None)
                while value is not None and not self.q.empty():
                    value = self.q.get_nowait() or value  # saat digeser cepat, cukup nilai terakhir
            except queue.Empty:
                value = None

    @staticmethod
    def _find():
        for cls in (_WmiBrightness, _DdcBrightness):
            try:
                backend = cls()
                current = backend.get()
                if current is not None:
                    return backend, current
            except Exception:
                continue
        return None, None


# ---------------------------------------------------------------- hotkey global (RegisterHotKey)

MOD_ALT, MOD_CONTROL, MOD_NOREPEAT = 0x1, 0x2, 0x4000
WM_HOTKEY = 0x0312


def register_hotkey(hotkey_id, vk, mods=MOD_CONTROL | MOD_ALT):
    return bool(user32.RegisterHotKey(None, hotkey_id, mods | MOD_NOREPEAT, vk))


def unregister_hotkey(hotkey_id):
    user32.UnregisterHotKey(None, hotkey_id)
