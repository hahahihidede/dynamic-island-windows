"""
Penjaga jaringan: di-import PALING AWAL oleh dynamic_island.py.

Setiap upaya koneksi ke luar komputer (internet / LAN / DNS) dari proses ini
langsung ditolak. Hanya loopback (127.0.0.1 / ::1 / localhost) yang diizinkan,
karena dipakai internal oleh asyncio Python.
"""
import socket as _socket_mod
import ipaddress as _ipaddress


class NetGuard:
    blocked = 0
    last = ""


def _is_local_host(host):
    if isinstance(host, bytes):
        host = host.decode(errors="ignore")
    if not isinstance(host, str):
        return False
    h = host.strip("[]").split("%")[0].lower()
    if h == "localhost":
        return True
    try:
        return _ipaddress.ip_address(h).is_loopback
    except ValueError:
        return False


def _block(what, host):
    NetGuard.blocked += 1
    NetGuard.last = f"{what} -> {host}"


def _guard(address, action):
    if isinstance(address, tuple) and address:
        host = address[0]
        if not _is_local_host(host):
            _block(action, host)
            raise PermissionError(f"[Mode offline] {action} ke {host} diblokir")


_OriginalSocket = _socket_mod.socket


class _GuardedSocket(_OriginalSocket):
    def connect(self, address):
        _guard(address, "connect")
        return super().connect(address)

    def connect_ex(self, address):
        _guard(address, "connect")
        return super().connect_ex(address)

    def bind(self, address):
        _guard(address, "bind")
        return super().bind(address)

    def sendto(self, data, *args):
        _guard(args[-1], "sendto")
        return super().sendto(data, *args)

    # sendmsg hanya dijaga jika platform memilikinya (Windows tidak). Menambahkannya
    # tanpa syarat membuat asyncio salah mendeteksi fitur dan crash.
    if hasattr(_OriginalSocket, "sendmsg"):
        def sendmsg(self, buffers, ancdata=(), flags=0, address=None):
            if address is not None:
                _guard(address, "sendmsg")
                return super().sendmsg(buffers, ancdata, flags, address)
            return super().sendmsg(buffers, ancdata, flags)


_original_getaddrinfo = _socket_mod.getaddrinfo
_original_gethostbyname = _socket_mod.gethostbyname


def _guarded_getaddrinfo(host, *args, **kwargs):
    if host is not None and not _is_local_host(host):
        _block("DNS", host)
        raise _socket_mod.gaierror(f"[Mode offline] resolusi DNS {host} diblokir")
    return _original_getaddrinfo(host, *args, **kwargs)


def _guarded_gethostbyname(host):
    if not _is_local_host(host):
        _block("DNS", host)
        raise _socket_mod.gaierror(f"[Mode offline] resolusi DNS {host} diblokir")
    return _original_gethostbyname(host)


def install():
    """Pasang penjaga (aman dipanggil berkali-kali)."""
    # socket.create_connection / socketpair / dll. memakai nama-nama ini dari modul
    # socket, jadi semuanya otomatis ikut terjaga.
    _socket_mod.socket = _GuardedSocket
    _socket_mod.getaddrinfo = _guarded_getaddrinfo
    _socket_mod.gethostbyname = _guarded_gethostbyname


install()
