"""
Bahasa tampilan Dynamic Island: Indonesia (id) atau Inggris (en).

Teks sumber di kode ditulis dalam bahasa Indonesia; tr() mengembalikan padanan bahasa Inggris
bila bahasa "en" dipilih. Teks yang tidak ada di kamus (judul lagu, nama aplikasi, dll.) dibiarkan apa adanya.
Murni lokal: tidak ada layanan terjemahan online.
"""
import ctypes

LANGUAGES = {"id": "Bahasa Indonesia", "en": "English"}
_lang = "id"


def set_language(code):
    global _lang
    _lang = code if code in LANGUAGES else "id"


def language():
    return _lang


def system_language():
    """'id' bila Windows berbahasa Indonesia, selain itu 'en'."""
    try:
        return "id" if ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF == 0x21 else "en"
    except Exception:
        return "id"


def tr(text):
    if _lang == "id" or not text:
        return text
    return EN.get(text, text)


EN = {
    # ---- island: tombol, status, kartu ----
    "Mode rapat": "Meeting mode",
    "Mode rapat aktif": "Meeting mode on",
    "Mode rapat selesai": "Meeting mode ended",
    "Rapat sudah berakhir": "The meeting has ended",
    "Rapat terdeteksi. Masuk mode rapat?": "Meeting detected. Switch to meeting mode?",
    "Island hanya menampilkan kontrol rapat (mic, kamera, share), screenshot, rekam layar dan volume sampai rapat selesai.":
        "The island shows only meeting controls (mic, camera, share), screenshot, screen record and volume until the meeting ends.",
    "Tidak": "No",
    "Masuk mode rapat": "Enter meeting mode",
    "Keluar dari mode rapat": "Exit meeting mode",
    "Masuk mode rapat sekarang": "Enter meeting mode now",
    "Menunggu rapat Meet, Teams atau Zoom…": "Waiting for a Meet, Teams or Zoom meeting…",
    "Kontrol mic, kamera dan share muncul di sini begitu rapat dimulai. "
    "Mode ini mati sendiri setelah rapat selesai.":
        "Mic, camera and share controls appear here as soon as the meeting starts. "
        "This mode turns itself off after the meeting ends.",
    "Kunci layar / matikan komputer": "Lock screen / shut down",
    "Kunci atau matikan komputer?": "Lock or shut down the computer?",
    "Simpan pekerjaan Anda dulu sebelum mematikan komputer.": "Save your work before shutting down the computer.",
    "Kunci layar": "Lock screen",
    "Matikan": "Shut down",
    "Batal": "Cancel",
    "Matikan komputer…": "Shut down computer…",
    "Mati sendiri setelah rapat selesai.":"Turns off by itself after the meeting ends.",
    "Dalam rapat": "In a meeting",
    "Mikrofon": "Microphone",
    "Kamera": "Camera",
    "Share layar": "Share screen",
    "Mengisi daya": "Charging",
    "Charger dicabut": "Charger unplugged",
    "Baterai lemah": "Low battery",
    "Aplikasi": "App",
    "Kecerahan": "Brightness",
    "Lampu tepi": "Edge light",
    "Tengah": "Center",
    "Putih": "Cool",
    "Netral": "Neutral",
    "Hangat": "Warm",
    "Matikan lampu tepi": "Turn off edge light",
    "Nyalakan lampu tepi (untuk kamera)": "Turn on edge light (for the camera)",
    "Screenshot tersimpan": "Screenshot saved",
    "Rekaman tersimpan": "Recording saved",
    "Salin": "Copy",
    "Buka": "Open",
    "Folder": "Folder",
    "Disalin ke clipboard": "Copied to clipboard",
    "Buka aplikasi": "Open app",
    "Tutup notifikasi": "Dismiss",
    "Pengaturan…": "Settings…",
    "Pengaturan": "Settings",
    "Aplikasi yang berjalan": "Running apps",
    "Aplikasi berjalan": "Running apps",
    "Kembalikan ke tengah atas (Ctrl+Alt+Home)": "Move back to top center (Ctrl+Alt+Home)",
    "Kembalikan ke tengah atas": "Move back to top center",
    "Nyalakan notifikasi": "Turn notifications on",
    "Matikan notifikasi": "Turn notifications off",
    "Notifikasi mati": "Notifications off",
    "Sembunyikan (Ctrl+Alt+I)": "Hide (Ctrl+Alt+I)",
    "Sembunyikan": "Hide",
    "Keluar": "Quit",
    "Tutup Dynamic Island": "Close Dynamic Island",
    "{name} tidak ditemukan": "{name} not found",
    "Belum terpasang di komputer ini": "Not installed on this computer",
    "{n} butuh persetujuan": "{n} need approval",
    "Ambil foto": "Take photo",
    "Stop video": "Stop video",
    "Rekam video": "Record video",
    "Stop": "Stop",
    "Mulai rekam": "Start recording",
    "Lanjutkan": "Resume",
    "Jeda": "Pause",
    "Tambah": "Add",
    "Tidak ada aplikasi yang bisa dikontrol": "No controllable apps",
    "Tidak ada jendela aplikasi": "No app windows",
    "scroll untuk lainnya": "scroll for more",
    "Bahasa: English": "Language: Bahasa Indonesia",
    # pintasan (nama bawaan)
    "Rekam suara": "Voice recorder",
    "Rekam layar": "Screen record",
    # Kamera / Perekam Suara Windows
    "Kamera Windows": "Windows Camera",
    "● Merekam video": "● Recording video",
    "Mode foto": "Photo mode",
    "Mode video": "Video mode",
    "Perekam Suara": "Sound Recorder",
    "Perekam Suara Windows": "Windows Sound Recorder",
    "⏸ Dijeda": "⏸ Paused",
    "● Merekam": "● Recording",
    "Siap merekam": "Ready to record",
    # sumber (sources.py)
    "Izinkan": "Allow",
    "Tolak": "Deny",
    "Tanya di aplikasi": "Ask in app",
    "Zoom (aplikasi)": "Zoom (app)",
    "Microsoft Teams (aplikasi)": "Microsoft Teams (app)",
    "Sedang memutar suara": "Playing audio",

    # ---- jendela pilih pintasan ----
    "Pilih pintasan": "Choose shortcuts",
    "Selamat datang! Pilih pintasan Anda": "Welcome! Choose your shortcuts",
    "Pintasan di island": "Island shortcuts",
    "Centang aplikasi yang ingin muncul di island. Seret untuk mengubah urutan. "
    "Bisa diubah kapan saja lewat tombol + di island atau di Pengaturan.":
        "Tick the apps you want on the island. Drag to reorder. "
        "You can change this any time with the + button on the island or in Settings.",
    "TAMBAH APLIKASI WEB": "ADD A WEB APP",
    "Nama": "Name",
    "Alamat web, mis. notion.so": "Web address, e.g. notion.so",
    "Dibuka di browser Anda. Hanya alamat http/https.": "Opens in your browser. http/https addresses only.",
    "Hapus aplikasi web": "Remove web app",
    "Pakai default": "Use defaults",
    "Simpan": "Save",
    "   ·  web Anda": "   ·  your web app",
    "⚠ Alamat tidak valid. Contoh: notion.so atau https://app.example.com":
        "⚠ Invalid address. Example: notion.so or https://app.example.com",
    "Web": "Web",
    "Alamat itu sudah ada di daftar.": "That address is already in the list.",
    "{n} dipilih": "{n} selected",
    " — maksimal {m}, sisanya tidak ditampilkan": " — maximum {m}, the rest are not shown",
    " (maksimal {m})": " (maximum {m})",
    "✓ {name} ditambahkan. Klik Simpan untuk menerapkan.": "✓ {name} added. Click Save to apply.",

    # ---- Pengaturan ----
    "Dynamic Island": "Dynamic Island",
    "🔒 <b>Mode offline aktif</b>": "🔒 <b>Offline mode on</b>",
    "Aplikasi berjalan 100% lokal. Tidak ada koneksi internet; setiap upaya koneksi keluar "
    "dari aplikasi ini otomatis diblokir. Kontrol hanya dikirim ke aplikasi/tab yang Anda izinkan.":
        "The app runs 100% locally. No internet connection; any outgoing connection attempt "
        "from this app is blocked automatically. Controls only go to apps/tabs you allow.",
    "Upaya koneksi keluar yang diblokir: {n}": "Outgoing connection attempts blocked: {n}",
    "  (terakhir: {x})": "  (last: {x})",
    "TAMPILAN & PERILAKU": "APPEARANCE & BEHAVIOR",
    "Jalan otomatis saat Windows dinyalakan": "Start automatically with Windows",
    "Tema cerah (putih)": "Light theme (white)",
    "Matikan notifikasi (island hanya untuk play/pause, sembunyikan & tutup)":
        "Turn notifications off (island only for play/pause, hide & close)",
    "Membesar otomatis saat kursor di atas island": "Expand automatically when the cursor is over the island",
    "Transparan 50% saat aplikasi lain aktif": "50% transparent while another app is active",
    "Tampilkan CPU / RAM": "Show CPU / RAM",
    "Notifikasi saat lagu berganti": "Notify when the song changes",
    "Notifikasi charger dan baterai lemah": "Charger and low battery notifications",
    "Atur pintasan aplikasi…": "Manage app shortcuts…",
    "Pilih aplikasi di island & tambah aplikasi web sendiri": "Choose island apps & add your own web apps",
    "Kembalikan island ke tengah atas": "Move island back to top center",
    "Geser island dengan drag untuk memindahkan. Ctrl+Alt+Home atau klik dua kali island = kembali ke tengah atas. "
    "Ctrl+Alt+I = tampilkan/sembunyikan.":
        "Drag the island to move it. Ctrl+Alt+Home or double-click the island = back to top center. "
        "Ctrl+Alt+I = show/hide.",
    "Geser island dengan drag untuk memindahkan. Ctrl+Alt+Home atau klik dua kali island = kembali ke tengah atas. Ctrl+Alt+I = tampilkan/sembunyikan.":
        "Drag the island to move it. Ctrl+Alt+Home or double-click the island = back to top center. "
        "Ctrl+Alt+I = show/hide.",
    "PERSETUJUAN (APPROVAL)": "APPROVALS",
    "Dialog konfirmasi aplikasi lain (mis. 'Simpan? Ya/Tidak')":
        "Confirmation dialogs from other apps (e.g. 'Save? Yes/No')",
    "Notifikasi Windows:": "Windows notifications:",
    "Hanya yang butuh persetujuan": "Only those needing approval",
    "Semua aplikasi": "All apps",
    "Mati": "Off",
    "Notifikasi Windows (Claude, Grok, Teams, dll.) bisa dibaca dan ditampilkan, "
    "tapi tombol di dalam notifikasi tidak bisa ditekan dari luar — island "
    "menyediakan 'Buka aplikasi' dan 'Tutup notifikasi'.":
        "Windows notifications (Claude, Grok, Teams, etc.) can be read and shown, "
        "but buttons inside a notification can't be pressed from outside — the island "
        "offers 'Open app' and 'Dismiss' instead.",
    "Paket notifikasi Windows belum terpasang (jalankan install.bat).":
        "The Windows notification package isn't installed (run install.bat).",
    "Claude Code: izinkan/tolak permintaan izin langsung dari island. Jika island "
    "mati, tidak dijawab 110 detik, atau dipilih 'Tanya di aplikasi', dialog normal "
    "Claude Code tetap muncul. Tidak pernah mengizinkan otomatis.":
        "Claude Code: allow/deny permission requests right from the island. If the island "
        "is off, there's no answer within 110 seconds, or 'Ask in app' is chosen, Claude Code's "
        "normal dialog still appears. Never allows automatically.",
    "TAB CHROME / EDGE (YOUTUBE, YT MUSIC, MEET, TEAMS, ZOOM)": "CHROME / EDGE TABS (YOUTUBE, YT MUSIC, MEET, TEAMS, ZOOM)",
    "1. Klik <b>Pasang integrasi</b>. 2. Buka <b>chrome://extensions</b> (atau edge://extensions), "
    "aktifkan <b>Developer mode</b>. 3. <b>Load unpacked</b> → pilih folder <b>chrome_extension</b> "
    "(jika sudah pernah: klik ikon ↻ reload pada ekstensi). 4. Muat ulang tab yang sudah terbuka.<br>"
    "Share screen: berhenti share bisa langsung; mulai share akan membawa tab ke depan karena "
    "browser mewajibkan Anda sendiri memilih layar.":
        "1. Click <b>Install integration</b>. 2. Open <b>chrome://extensions</b> (or edge://extensions) "
        "and turn on <b>Developer mode</b>. 3. <b>Load unpacked</b> → choose the <b>chrome_extension</b> folder "
        "(if already loaded: click the ↻ reload icon on the extension). 4. Reload tabs that are already open.<br>"
        "Screen share: stopping works directly; starting brings the tab to the front because "
        "the browser requires you to pick the screen yourself.",
    "Buka folder ekstensi": "Open extension folder",
    "Kontrol aplikasi Teams & Zoom desktop (mic, kamera, share)":
        "Control the Teams & Zoom desktop apps (mic, camera, share)",
    "Tawarkan mode rapat saat rapat dimulai (island hanya berisi kontrol rapat)":
        "Offer meeting mode when a meeting starts (island shows only meeting controls)",
    "APLIKASI & TAB YANG BISA DIKONTROL": "CONTROLLABLE APPS & TABS",
    "Belum ada yang terdeteksi. Putar lagu/video, buka rapat, atau jalankan aplikasi "
    "yang mengeluarkan suara.":
        "Nothing detected yet. Play a song/video, open a meeting, or run an app that plays sound.",
    "nyala": "on",
    "mati": "off",
    "aktif": "on",
    "tidak": "no",
    "(tanpa judul)": "(untitled)",
    "▶ diputar · ": "▶ playing · ",
    "⏸ dijeda · ": "⏸ paused · ",
    "⚠ Autostart masih mengarah ke lokasi lama. Matikan lalu nyalakan lagi.":
        "⚠ Autostart still points to an old location. Turn it off and on again.",
    "Hapus integrasi": "Remove integration",
    "Pasang integrasi": "Install integration",
    "🟢 Ekstensi terhubung — {n} tab terdeteksi": "🟢 Extension connected — {n} tabs detected",
    "🟡 Integrasi terpasang, menunggu ekstensi dimuat di browser":
        "🟡 Integration installed, waiting for the extension to load in the browser",
    "⚪ Belum dipasang": "⚪ Not installed",
    "🟢 Approval Claude Code terpasang": "🟢 Claude Code approvals installed",
    "⚪ Approval Claude Code belum dipasang": "⚪ Claude Code approvals not installed",
    "Hapus dari Claude Code": "Remove from Claude Code",
    "Pasang ke Claude Code": "Install into Claude Code",
    "Sembunyikan island": "Hide island",
    "Tampilkan island": "Show island",
    "Hapus shortcut Desktop & Start": "Remove Desktop & Start shortcuts",
    "Buat shortcut di Desktop & Start Menu": "Create Desktop & Start Menu shortcuts",
    "Shortcut": "Shortcut",
    "Gagal membuat shortcut:": "Couldn't create the shortcut:",
    "Approval Claude Code": "Claude Code approvals",
    "Menambahkan hook 'PermissionRequest' ke:\n{path}\n\n"
    "Cadangan file lama disimpan di sebelahnya (.bak-dynamicisland). Lanjutkan?":
        "Adding a 'PermissionRequest' hook to:\n{path}\n\n"
        "A backup of the old file is saved next to it (.bak-dynamicisland). Continue?",
    "Gagal (file tidak diubah):": "Failed (file not changed):",
    "Integrasi browser": "Browser integration",
    "Gagal:": "Failed:",
    "Autostart": "Autostart",
    "Gagal mengubah autostart:": "Couldn't change autostart:",
    "BAHASA": "LANGUAGE",

    # ---- ikon tray ----
    "Dynamic Island (offline) — Ctrl+Alt+I": "Dynamic Island (offline) — Ctrl+Alt+I",
    "Dynamic Island disembunyikan": "Dynamic Island hidden",
    "Klik ikon ini atau tekan Ctrl+Alt+I untuk menampilkan lagi.":
        "Click this icon or press Ctrl+Alt+I to show it again.",
}
