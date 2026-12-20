"""
Hook Claude Code "PermissionRequest" -> tampilkan permintaan izin di Dynamic Island.

Alur:
  Claude Code akan menampilkan dialog izin  ->  hook ini dijalankan
  -> hook mengirim ringkasan ke Dynamic Island lewat named pipe lokal (dikunci kunci rahasia)
  -> Anda klik Izinkan / Tolak / Tanya di aplikasi di island
  -> hook mengembalikan keputusan ke Claude Code.

Aman secara default: jika island tidak berjalan, tidak dijawab dalam batas waktu,
atau Anda memilih "Tanya di aplikasi", hook TIDAK mengeluarkan keputusan apa pun,
sehingga dialog izin normal Claude Code tetap muncul. Tidak pernah otomatis mengizinkan.
Tidak memakai jaringan (named pipe Windows).
"""
import os
import re
import sys
import json
import uuid
from pathlib import Path
from multiprocessing.connection import Client

CONFIG_DIR = Path(os.environ.get("APPDATA", str(Path.home()))) / "DynamicIsland"
KEY_FILE = CONFIG_DIR / "bridge.key"
PIPE_NAME = r"\\.\pipe\DynamicIsland-" + re.sub(r"\W", "_", os.environ.get("USERNAME", "user")) + os.environ.get("DYNAMIC_ISLAND_PIPE_SUFFIX", "")
WAIT_SECONDS = 110  # di bawah timeout hook (120 dtk) di settings.json
MAX_MSG = 1_000_000


def summarize(tool, inp):
    if not isinstance(inp, dict):
        return ""
    for key in ("command", "file_path", "path", "url", "pattern", "query", "description", "prompt"):
        v = inp.get(key)
        if isinstance(v, str) and v.strip():
            return v.strip()[:500]
    try:
        return json.dumps(inp, ensure_ascii=False)[:500]
    except Exception:
        return ""


def main():
    try:
        data = json.loads(sys.stdin.read() or "{}")
    except Exception:
        return
    tool = str(data.get("tool_name") or "alat")
    detail = summarize(tool, data.get("tool_input"))
    cwd = str(data.get("cwd") or "")
    if cwd:
        detail = f"{detail}\n\nFolder: {cwd}" if detail else f"Folder: {cwd}"
    req_id = uuid.uuid4().hex

    try:
        conn = Client(PIPE_NAME, family="AF_PIPE", authkey=KEY_FILE.read_bytes())
    except Exception:
        return  # island tidak berjalan -> dialog normal Claude Code
    try:
        conn.send_bytes(json.dumps({
            "type": "approval_request", "id": req_id, "app": "Claude Code",
            "title": f"Izinkan {tool}?", "detail": detail,
        }).encode("utf-8"))
        if not conn.poll(WAIT_SECONDS):
            return
        reply = json.loads(conn.recv_bytes(MAX_MSG).decode("utf-8"))
    except Exception:
        return
    finally:
        try:
            conn.close()
        except Exception:
            pass

    if not isinstance(reply, dict) or reply.get("id") != req_id:
        return
    decision = reply.get("decision")
    if decision == "allow":
        out = {"behavior": "allow"}
    elif decision == "deny":
        out = {"behavior": "deny", "message": "Ditolak oleh pengguna lewat Dynamic Island."}
    else:
        return  # "Tanya di aplikasi" -> dialog normal
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PermissionRequest", "decision": out}}))


if __name__ == "__main__":
    main()
