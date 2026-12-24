<p align="center">
  <img src="docs/hero.png" alt="Dynamic Island untuk Windows" width="100%">
</p>

<p align="center">
  <b>Dynamic Island ala iPhone untuk Windows 10/11</b> — kontrol musik, video, rapat online, screenshot,
  dan approval langsung dari pulau kecil di atas layar.<br>
  <sub>100% lokal · tidak punya koneksi internet sendiri · ringan (± 0,4% CPU, ± 60 MB RAM)</sub>
</p>

<p align="center">
  🇮🇩 <b>Bahasa Indonesia</b> · 🇬🇧 <a href="README.en.md"><b>English</b></a>
</p>

<p align="center">
  <img alt="Windows 10/11" src="https://img.shields.io/badge/Windows-10%20%7C%2011-0078D6?logo=windows&logoColor=white">
  <img alt="Python 3.10+" src="https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white">
  <img alt="Offline" src="https://img.shields.io/badge/internet-tidak%20dipakai-2ea44f">
  <img alt="Lisensi MIT" src="https://img.shields.io/badge/lisensi-MIT-blue">
</p>

---

## Daftar isi

- [Fitur](#-fitur)
- [Instalasi (3 langkah)](#-instalasi-3-langkah)
- [Cara pakai](#-cara-pakai)
- [Kontrol tab YouTube, YT Music, Meet, Teams & Zoom](#-kontrol-tab-youtube-yt-music-meet-teams--zoom-opsional)
- [Keamanan & privasi](#-keamanan--privasi)
- [Masalah umum](#-masalah-umum)
- [Uninstall](#-uninstall)

## ✨ Fitur

| | |
|---|---|
| <img src="docs/media.png" width="380"> | **🎵 Kontrol media apa pun** — YouTube, YouTube Music, Spotify, VLC, Windows Media Player, dan aplikasi lain yang tampil di kontrol media Windows. Play/pause, lagu berikutnya/sebelumnya, cover album, dan **bar posisi**: klik atau geser untuk lompat ke bagian mana pun, scroll untuk maju/mundur 5 detik. |
| <img src="docs/meet.png" width="380"> | **🎥 Rapat online** — Google Meet, Microsoft Teams, dan Zoom (web maupun aplikasi desktop): nyalakan/matikan mic, kamera, dan share screen tanpa pindah jendela. Beberapa aplikasi sekaligus? Geser kiri/kanan antar halaman. |
| <img src="docs/meeting.png" width="380"> | **👥 Mode rapat** — saat Meet, Teams, atau Zoom dimulai, island menawarkan *“Masuk mode rapat?”*. Jika ya, island hanya berisi kontrol **mic, kamera, share layar, screenshot, rekam layar, volume, dan kecerahan**: tanpa pintasan atau notifikasi yang mengganggu. Mode ini mati sendiri setelah rapat selesai, atau bisa dinyalakan manual kapan saja. |
| <img src="docs/english.png" width="380"> | **🌐 Bahasa Indonesia & English** — ganti bahasa dengan satu klik lewat tombol 🌐 di Pengaturan, jendela pintasan, klik kanan island, atau ikon tray. Instalasi baru otomatis mengikuti bahasa Windows. |
| <img src="docs/approval.png" width="380"> | **✅ Approval di satu tempat** — dialog konfirmasi aplikasi ("Simpan? Ya/Tidak") dan notifikasi Windows (Teams, WhatsApp, Grok, dll.) muncul di island. Jawab atau buka aplikasinya tanpa mencari jendelanya. |
| <img src="docs/picker.png" width="380"> | **🚀 Pintasan pilihan Anda** — pilih aplikasi yang tampil di island saat pertama dibuka, ubah urutannya, dan tambahkan **aplikasi web sendiri** (Notion, Trello, Jira, dll.) lewat tombol **+**. |
| <img src="docs/light.png" width="380"> | **🌗 Tema gelap & cerah**, volume Windows/per aplikasi, **kecerahan layar**, indikator baterai, jam, CPU & RAM, daftar aplikasi yang berjalan (bisa ditutup dari island), plus mode **notifikasi mati** saat butuh fokus. |

**Juga ada:**

- 💡 **Lampu tepi**: pinggir layar menyala terang seperti ring light, supaya wajah lebih jelas di kamera saat rapat atau membuka Kamera. Warna dan tebalnya bisa diatur, klik tetap tembus ke aplikasi di baliknya.
- 📸 **Screenshot & rekam layar** pakai Snipping Tool bawaan Windows. Setelah selesai muncul tombol **Salin / Buka / Folder**.
- 🎙️ **Kamera & Perekam Suara**: ambil foto, rekam video, mulai/jeda/stop rekaman suara langsung dari island.
- 🖱️ Island bisa **digeser** ke mana saja, otomatis **mengecil & transparan** saat Anda bekerja di aplikasi lain, dan **jalan otomatis** saat Windows menyala (opsional).

## 📦 Instalasi (3 langkah)

> **Butuh:** Windows 10 (1903+) atau Windows 11. Python 3.10+ akan ditawarkan untuk dipasang otomatis jika belum ada.

1. **Download** — klik tombol hijau **Code → Download ZIP** di atas, lalu ekstrak. Atau:
   ```powershell
   git clone https://github.com/hahahihidede/dynamic-island-windows.git
   ```
2. **Install** — buka foldernya, klik dua kali **`install.bat`**.
   Installer membuat lingkungan Python terpisah (`.venv`), mengunduh library yang dibutuhkan (satu-satunya langkah yang memakai internet), lalu membuat shortcut **Dynamic Island** di Desktop dan Start Menu.
3. **Pilih pintasan** — Dynamic Island terbuka dan menanyakan aplikasi mana yang ingin Anda tampilkan. Centang, atur urutan, klik **Simpan**. Selesai! 🎉

> 💡 **Pin ke taskbar:** tekan Start → ketik *Dynamic Island* → klik kanan → **Pin to taskbar**.
> 💡 **Jalan otomatis saat Windows menyala:** buka Pengaturan → aktifkan *Jalan otomatis saat Windows dinyalakan*.

## 🧭 Cara pakai

Island berada di tengah atas layar. Tidak ada yang diputar → menampilkan jam & baterai. Ada media → menampilkan cover dan equalizer.

### Gerakan & tombol

| Aksi | Hasil |
|---|---|
| **Klik** island (atau arahkan kursor, jika diaktifkan) | Membuka panel kontrol |
| **Klik di luar** island | Island mengecil kembali |
| **Drag** island | Memindahkan posisi |
| **Klik dua kali** island yang sudah digeser | Kembali ke tengah atas |
| **Panah ‹ ›** atau **scroll** di area kontrol | Pindah antar aplikasi (musik, rapat, kamera, …) |
| **Klik / geser bar merah** | Lompat ke posisi video/lagu · scroll di bar = ±5 detik |
| **Klik kanan** island | Menu: pengaturan, daftar aplikasi, kembalikan ke tengah, mode rapat, notifikasi, lampu tepi, ganti bahasa, kunci layar, matikan komputer, sembunyikan, keluar |

| Shortcut | Fungsi |
|---|---|
| <kbd>Ctrl</kbd> + <kbd>Alt</kbd> + <kbd>I</kbd> | Tampilkan / sembunyikan island |
| <kbd>Ctrl</kbd> + <kbd>Alt</kbd> + <kbd>Home</kbd> | Kembalikan island ke tengah atas |

### Baris bawah panel

`🔋 baterai · jam · CPU · RAM` lalu tombol: **☰** aplikasi yang berjalan · **⚙** pengaturan · **👥** mode rapat · **🔔** notifikasi nyala/mati · **👁** sembunyikan · **✕** keluar. Paling kiri ada **⏻** untuk **kunci layar atau matikan komputer** (selalu dikonfirmasi dulu).

### Pintasan aplikasi

- Klik ikon untuk membuka aplikasinya. Jika sudah terbuka (misalnya tab WhatsApp Web), island **memindahkan fokus** ke sana, bukan membuka duplikat.
- Klik **+ Tambah** untuk memilih pintasan lain atau menambah aplikasi web: isi nama dan alamat (contoh `notion.so`).
- Pintasan bawaan: YT Music, YouTube, WhatsApp, Gmail, Outlook, Teams, Gemini, Claude, Grok, Notepad, Kamera, Rekam suara, Screenshot, Rekam layar.

### Screenshot & rekam layar

- **Screenshot** → island mengecil, lalu pilih area seperti biasa. Hasil muncul di island dengan tombol **Salin / Buka / Folder**.
- **Rekam layar** → membuka perekam Snipping Tool. Setelah Anda menekan Stop, video muncul di island.

### Mode rapat 👥

- **Otomatis:** saat rapat Meet/Teams/Zoom terdeteksi, island bertanya *“Masuk mode rapat?”*: pilih **Mode rapat** atau **Tidak**. Pertanyaan hanya muncul sekali per rapat dan hilang sendiri setelah 40 detik.
- **Manual:** klik ikon **👥** di baris bawah, klik kanan island → *Masuk mode rapat*, atau lewat Pengaturan.
- Selama mode rapat, island hanya menampilkan **Mikrofon · Kamera · Share layar · Screenshot · Rekam layar · Lampu tepi** dan slider **volume** serta **kecerahan**. Screenshot & rekam layar tetap tersedia walaupun pintasannya tidak dipilih. Notifikasi media dan kartu notifikasi tidak muncul.
- Mode rapat mati sendiri ±15 detik setelah rapat berakhir. Klik **👥** hijau untuk keluar lebih cepat.
- Tidak ingin ditawari? Matikan *Tawarkan mode rapat saat rapat dimulai* di Pengaturan.

### Lampu tepi 💡

- Klik tombol **💡 Lampu tepi** di halaman rapat, mode rapat, atau halaman Kamera. Bisa juga lewat klik kanan island → *Nyalakan lampu tepi*.
- Saat menyala muncul baris pengaturan: klik **Putih / Netral / Hangat** untuk mengganti warna cahaya, geser slider untuk menebalkan bingkainya.
- Aplikasi yang di-maximize otomatis mengecil ke dalam bingkai sehingga isinya tidak tertutup, lalu kembali memenuhi layar saat lampu dimatikan. Jendela yang tidak di-maximize dan aplikasi layar penuh (F11, video) tidak ikut menyesuaikan.
- Hanya pinggir layar yang terang: cahayanya otomatis penuh, sedangkan bagian tengah tetap di kecerahan semula. Slider kecerahan berubah menjadi **Tengah** dan hanya mengatur bagian tengah. Kecerahan layar kembali seperti semula saat lampu dimatikan.
- Dengan lebih dari satu monitor, atau layar yang kecerahannya tidak bisa diatur, bingkainya tetap tampil tetapi seterang kecerahan layar saat itu.
- Arahkan kursor ke pinggir layar dan lampunya meredup sebentar, supaya isi di baliknya terlihat.
- Lampu tidak ikut tampil di screenshot atau share layar (Windows 10 versi 2004 ke atas), dan padam sendiri ±15 detik setelah rapat selesai atau Kamera ditutup.

### Ganti bahasa 🌐

Klik tombol **🌐 English** di pojok kanan atas Pengaturan (atau klik kanan island → 🌐). Semua teks langsung berganti tanpa restart. Klik **🌐 Bahasa Indonesia** untuk kembali.

### Mode "notifikasi mati" 🔕

Klik ikon lonceng. Island hanya menampilkan kontrol play/pause serta tombol sembunyikan/tutup. Tidak ada approval, notifikasi, atau pemindaian dialog.

## 🌐 Kontrol tab YouTube, YT Music, Meet, Teams & Zoom (opsional)

Media di Chrome/Edge sudah bisa di-play/pause tanpa langkah ini. Ekstensi kecil ini menambahkan kontrol per tab (mic/kamera/share untuk rapat web, posisi video yang lebih akurat, beberapa tab sekaligus):

1. Buka **Pengaturan** island → bagian *Tab Chrome / Edge* → klik **Pasang integrasi**.
2. Buka `chrome://extensions` (atau `edge://extensions`) → aktifkan **Developer mode**.
3. Klik **Load unpacked** → pilih folder **`chrome_extension`** di dalam folder proyek.
4. Muat ulang tab yang sudah terbuka.

Ekstensi hanya aktif di situs YouTube, YouTube Music, Google Meet, Microsoft Teams, dan Zoom, dan hanya berbicara dengan aplikasi di komputer Anda sendiri (*native messaging*). Tidak ada server.

## 🔒 Keamanan & privasi

- **Tanpa koneksi internet sendiri.** Saat berjalan, island memblokir setiap koneksi jaringan keluar dari prosesnya ([`netguard.py`](netguard.py)). Hanya komunikasi lokal (127.0.0.1 / named pipe) yang diizinkan. Membuka situs dari pintasan diserahkan ke browser Anda.
- **Hanya membaca & mengontrol aplikasi yang Anda izinkan.** Setiap aplikasi bisa diblokir dari Pengaturan → *Aplikasi & tab yang bisa dikontrol*.
- **Data tetap di komputer Anda.** Pengaturan disimpan di `%APPDATA%\DynamicIsland`. Tidak ada akun, telemetri, atau analitik.
- **Pintasan web aman.** Hanya alamat `http://` / `https://` yang diterima, jadi pintasan tidak bisa dipakai untuk menjalankan program atau file lokal.
- **Tidak perlu admin.** Semua yang didaftarkan (shortcut, jalan otomatis, integrasi browser) hanya untuk user Anda dan dihapus lagi oleh `uninstall.bat`.
- Internet hanya dipakai **sekali** oleh `install.bat` untuk mengunduh library Python dari PyPI.

## 🛠 Masalah umum

<details>
<summary><b>Media tidak muncul di island</b></summary>

Pastikan aplikasinya tampil di kontrol media Windows (tombol volume di taskbar). Lalu cek Pengaturan → *Aplikasi & tab yang bisa dikontrol*: aplikasinya tidak boleh diblokir.
</details>

<details>
<summary><b>Island menghalangi klik di tab browser</b></summary>

Geser island ke posisi lain (drag), atau sembunyikan sementara dengan <kbd>Ctrl</kbd>+<kbd>Alt</kbd>+<kbd>I</kbd>. Saat Anda bekerja di aplikasi lain, island otomatis mengecil.
</details>

<details>
<summary><b>Bar posisi tidak muncul</b></summary>

Bar hanya muncul jika aplikasinya memberi tahu durasi. Untuk YouTube/YT Music, pasang ekstensi browser (lihat di atas) atau muat ulang ekstensinya di `chrome://extensions` setelah update.
</details>

<details>
<summary><b>Kontrol rapat tidak muncul</b></summary>

Pastikan ekstensi browser sudah dimuat dan aktif di `chrome://extensions`, lalu buka Pengaturan: bagian *Tab Chrome / Edge* harus menyebut ekstensi terhubung. Jika belum, klik **Hapus integrasi** lalu **Pasang integrasi**, dan muat ulang tab rapat.
</details>

<details>
<summary><b>install.bat gagal</b></summary>

Periksa koneksi internet, lalu jalankan `install.bat` lagi. Jika Python tidak terdeteksi, pasang dari <a href="https://www.python.org/downloads/">python.org</a> dan centang *Add python.exe to PATH*.
</details>

<details>
<summary><b>Ikon di taskbar terpisah / Desktop masih ikon lama</b></summary>

Pin ulang dari Start Menu (bukan dari jendela yang berjalan). Untuk ikon Desktop: klik kanan Desktop → Refresh.
</details>

## 🧹 Uninstall

Klik dua kali **`uninstall.bat`**. Island ditutup, lalu shortcut, jalan otomatis, dan integrasi browser dihapus. Anda juga bisa memilih untuk menghapus pengaturan. Setelah itu folder proyek boleh dihapus. Ekstensi browser dihapus manual dari `chrome://extensions`.

## 🗂 Struktur proyek

```
dynamic_island.py        aplikasi utama: island, panel pengaturan, jendela pilih pintasan
sources.py               sumber data: media Windows, notifikasi, tab browser, aplikasi rapat
winsys.py                fungsi Windows: volume, kecerahan, jendela, hotkey, UI Automation
i18n.py                  teks bahasa Inggris (tampilan Bahasa Indonesia / English)
netguard.py              pemblokir koneksi internet (dimuat paling awal)
chrome_host.py           jembatan lokal ekstensi browser ↔ island (native messaging)
chrome_extension/        ekstensi Chrome/Edge (opsional)
install.bat / uninstall.bat / run.bat
```

## 📄 Lisensi

[MIT](LICENSE). Bebas dipakai, diubah, dan dibagikan. Dynamic Island adalah nama fitur milik Apple. Proyek ini tidak berafiliasi dengan Apple maupun Microsoft.
