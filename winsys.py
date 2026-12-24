"""
Bantuan Win32 untuk Dynamic Island (semuanya lokal, tanpa jaringan, tanpa hook global):
  - jendela aktif & status tombol mouse
  - daftar aplikasi yang sedang berjalan, fokus & tutup jendela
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

try:
    import psutil
except ImportError:
    psutil = None

user32 = ctypes.WinDLL("user32", use_last_error=True)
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
user32.IsWindow.argtypes = [wintypes.HWND]
user32.IsWindowEnabled.argtypes = [wintypes.HWND]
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


def exclude_from_capture(hwnd):
    """Sembunyikan jendela dari screenshot, rekaman & share layar (Windows 10 2004+)."""
    user32.SetWindowDisplayAffinity.argtypes = [wintypes.HWND, wintypes.DWORD]
    return bool(user32.SetWindowDisplayAffinity(hwnd, 0x11))  # WDA_EXCLUDEFROMCAPTURE


class _AppBarData(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("hWnd", wintypes.HWND), ("uCallbackMessage", wintypes.UINT),
                ("uEdge", wintypes.UINT), ("rc", wintypes.RECT), ("lParam", wintypes.LPARAM)]


class _MonitorInfo(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT), ("rcWork", wintypes.RECT),
                ("dwFlags", wintypes.DWORD)]


class EdgeReserve:
    """Pesan ruang di keempat pinggir layar (AppBar, cara resmi yang dipakai taskbar) supaya jendela yang
    di-maximize menyesuaikan diri ke bagian dalam. Dilepas -> jendela kembali memenuhi layar."""
    NEW, REMOVE, QUERYPOS, SETPOS = 0, 1, 2, 3
    LEFT, TOP, RIGHT, BOTTOM = 0, 1, 2, 3

    def __init__(self):
        self.bars = {}      # sisi -> hwnd (jendela kecil tak terlihat, hanya sebagai pemegang tempat)
        self._shell = ctypes.WinDLL("shell32").SHAppBarMessage
        self._shell.argtypes = [wintypes.DWORD, ctypes.POINTER(_AppBarData)]
        self._shell.restype = ctypes.c_size_t
        user32.CreateWindowExW.argtypes = [wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
                                           ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.HWND,
                                           wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID]
        user32.CreateWindowExW.restype = wintypes.HWND
        user32.DestroyWindow.argtypes = [wintypes.HWND]
        user32.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
        user32.MonitorFromWindow.restype = wintypes.HMONITOR
        user32.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.POINTER(_MonitorInfo)]

    @staticmethod
    def monitor_rects(hwnd):
        """(layar, area kerja) monitor tempat hwnd berada, piksel fisik: (kiri, atas, kanan, bawah)."""
        info = _MonitorInfo(cbSize=ctypes.sizeof(_MonitorInfo))
        user32.GetMonitorInfoW(user32.MonitorFromWindow(hwnd, 2), ctypes.byref(info))
        return tuple((r.left, r.top, r.right, r.bottom) for r in (info.rcMonitor, info.rcWork))

    def _data(self, edge, hwnd):
        return _AppBarData(cbSize=ctypes.sizeof(_AppBarData), hWnd=hwnd, uCallbackMessage=0x8000 + 77, uEdge=edge)

    def reserve(self, monitor, size):
        """Pesan / ubah tebal ruang di semua sisi `monitor` (piksel fisik)."""
        for edge in (self.TOP, self.BOTTOM, self.LEFT, self.RIGHT):
            if edge not in self.bars:
                hwnd = user32.CreateWindowExW(0x08000080, "Static", None, 0x80000000, 0, 0, 1, 1, None, None, None, None)
                if not hwnd:
                    continue
                if not self._shell(self.NEW, ctypes.byref(self._data(edge, hwnd))):
                    user32.DestroyWindow(hwnd)
                    continue
                self.bars[edge] = hwnd
            d = self._data(edge, self.bars[edge])

            def trim():
                if edge == self.TOP:
                    d.rc.bottom = d.rc.top + size
                elif edge == self.BOTTOM:
                    d.rc.top = d.rc.bottom - size
                elif edge == self.LEFT:
                    d.rc.right = d.rc.left + size
                else:
                    d.rc.left = d.rc.right - size
            d.rc = wintypes.RECT(*monitor)
            trim()
            self._shell(self.QUERYPOS, ctypes.byref(d))  # Windows menggeser jika sisi itu ditempati taskbar
            trim()
            self._shell(self.SETPOS, ctypes.byref(d))

    def release(self):
        for edge, hwnd in self.bars.items():
            self._shell(self.REMOVE, ctypes.byref(self._data(edge, hwnd)))
            user32.DestroyWindow(hwnd)
        self.bars = {}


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
        self._stop = False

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

    def refresh(self):
        self.q.put(None)

    def stop(self, value):
        """Setel nilai terakhir lalu tunggu benar-benar diterapkan (dipakai saat aplikasi keluar)."""
        if self._thread is not None:
            self._stop = True
            self.set(value)
            self._thread.join(3)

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
            if self._stop and value is not None and self.q.empty():
                return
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
