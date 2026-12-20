"""
Native messaging host untuk ekstensi "Dynamic Island Bridge".

Dijalankan oleh Chrome/Edge sendiri. Tugasnya hanya meneruskan pesan:
  ekstensi  <-- stdin/stdout -->  host ini  <-- named pipe lokal (+ kunci rahasia) -->  Dynamic Island

Tidak memakai jaringan sama sekali (named pipe Windows, bukan socket).
Pesan dikirim sebagai JSON (bukan pickle) dan perintah divalidasi dengan daftar putih.
"""
import os
import re
import sys
import json
import time
import struct
import threading
from pathlib import Path
from multiprocessing.connection import Client

CONFIG_DIR = Path(os.environ.get("APPDATA", str(Path.home()))) / "DynamicIsland"
KEY_FILE = CONFIG_DIR / "bridge.key"
PIPE_NAME = r"\\.\pipe\DynamicIsland-" + re.sub(r"\W", "_", os.environ.get("USERNAME", "user")) + os.environ.get("DYNAMIC_ISLAND_PIPE_SUFFIX", "")
ALLOWED_ACTIONS = {"play", "next", "prev", "mic", "cam", "share", "focus", "seek"}
MAX_MSG = 1_000_000

stdin, stdout = sys.stdin.buffer, sys.stdout.buffer
out_lock = threading.Lock()
state = {"conn": None}


def send_to_browser(obj):
    data = json.dumps(obj).encode("utf-8")
    with out_lock:
        stdout.write(struct.pack("<I", len(data)))
        stdout.write(data)
        stdout.flush()


def read_from_browser():
    header = stdin.read(4)
    if len(header) < 4:
        return None
    (n,) = struct.unpack("<I", header)
    if n > MAX_MSG:
        return None
    return json.loads(stdin.read(n).decode("utf-8"))


def pipe_loop():
    while True:
        if state["conn"] is None:
            try:
                conn = Client(PIPE_NAME, family="AF_PIPE", authkey=KEY_FILE.read_bytes())
                conn.send_bytes(json.dumps({"type": "hello", "role": "browser"}).encode("utf-8"))
                state["conn"] = conn
                send_to_browser({"type": "status", "connected": True})
            except Exception:
                time.sleep(2)
                continue
        try:
            msg = json.loads(state["conn"].recv_bytes(MAX_MSG).decode("utf-8"))
            if (isinstance(msg, dict) and msg.get("type") == "cmd"
                    and msg.get("action") in ALLOWED_ACTIONS and isinstance(msg.get("tabId"), int)):
                out = {"type": "cmd", "tabId": msg["tabId"], "action": msg["action"]}
                if msg["action"] == "seek":
                    v = msg.get("value")
                    if not isinstance(v, (int, float)) or isinstance(v, bool) or not (0 <= v < 86400):
                        continue  # nilai seek harus angka detik yang wajar
                    out["value"] = float(v)
                send_to_browser(out)
        except Exception:
            try:
                state["conn"].close()
            except Exception:
                pass
            state["conn"] = None
            send_to_browser({"type": "status", "connected": False})
            time.sleep(1)


def main():
    threading.Thread(target=pipe_loop, daemon=True).start()
    while True:
        try:
            msg = read_from_browser()
        except Exception:
            break
        if msg is None:
            break  # Chrome menutup koneksi
        conn = state["conn"]
        if conn is not None and isinstance(msg, dict) and msg.get("type") == "tabs":
            try:
                conn.send_bytes(json.dumps(msg).encode("utf-8"))
            except Exception:
                pass


if __name__ == "__main__":
    main()
