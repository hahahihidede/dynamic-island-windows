<p align="center">
  <img src="docs/hero.png" alt="Dynamic Island for Windows" width="100%">
</p>

<p align="center">
  <b>An iPhone-style Dynamic Island for Windows 10/11</b>: control music, videos, online meetings, screenshots
  and approvals from a small island at the top of your screen.<br>
  <sub>100% local · no internet connection of its own · lightweight (≈ 0.4% CPU, ≈ 60 MB RAM)</sub>
</p>

<p align="center">
  🇬🇧 <b>English</b> · 🇮🇩 <a href="README.md">Bahasa Indonesia</a>
</p>

<p align="center">
  <img alt="Windows 10/11" src="https://img.shields.io/badge/Windows-10%20%7C%2011-0078D6?logo=windows&logoColor=white">
  <img alt="Python 3.10+" src="https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white">
  <img alt="Offline" src="https://img.shields.io/badge/internet-not%20used-2ea44f">
  <img alt="MIT License" src="https://img.shields.io/badge/license-MIT-blue">
</p>

---

## Contents

- [Features](#-features)
- [Installation (3 steps)](#-installation-3-steps)
- [How to use](#-how-to-use)
- [YouTube, YT Music, Meet, Teams & Zoom tab controls](#-youtube-yt-music-meet-teams--zoom-tab-controls-optional)
- [Security & privacy](#-security--privacy)
- [Troubleshooting](#-troubleshooting)
- [Uninstall](#-uninstall)

## ✨ Features

> The app speaks **English and Bahasa Indonesia**. A new install follows your Windows language, and you can switch any time with the 🌐 button. Most screenshots below show the Indonesian UI.

| | |
|---|---|
| <img src="docs/english.png" width="380"> | **🎵 Control any media**: YouTube, YouTube Music, Spotify, VLC, Windows Media Player and any other app that appears in the Windows media controls. Play/pause, next/previous, album art and a **seek bar**: click or drag to jump anywhere, scroll to skip 5 seconds back or forward. |
| <img src="docs/meet.png" width="380"> | **🎥 Online meetings**: Google Meet, Microsoft Teams and Zoom (web and desktop apps). Turn your mic, camera and screen share on or off without switching windows. Several apps at once? Swipe left/right between pages. |
| <img src="docs/meeting.png" width="380"> | **👥 Meeting mode**: when Meet, Teams or Zoom starts, the island asks *“Switch to meeting mode?”*. If you say yes, the island shows only **mic, camera, screen share, screenshot, screen record, volume and brightness** controls, with no shortcuts or distracting notifications. It turns itself off after the meeting ends, and you can also turn it on manually any time. |
| <img src="docs/approval.png" width="380"> | **✅ Approvals in one place**: app confirmation dialogs ("Save? Yes/No") and Windows notifications (Teams, WhatsApp, Grok, etc.) appear on the island. Answer them or open the app without hunting for its window. |
| <img src="docs/picker.png" width="380"> | **🚀 Your own shortcuts**: choose which apps appear on the island the first time it opens, reorder them, and add **your own web apps** (Notion, Trello, Jira, etc.) with the **+** button. |
| <img src="docs/light.png" width="380"> | **🌗 Dark & light themes**, Windows/per-app volume, **screen brightness**, battery indicator, clock, CPU & RAM, a list of running apps (which you can close from the island), plus a **notifications off** mode when you need focus. |

**Also included:**

- 💡 **Edge light**: the edges of your screen light up like a ring light, so your face is clearer on camera in meetings or in the Camera app. Adjustable color and width, and clicks still pass through to the app behind it.
- 📸 **Screenshots & screen recording** with the built-in Windows Snipping Tool. When done, **Copy / Open / Folder** buttons appear.
- 🎙️ **Camera & Sound Recorder**: take photos, record video, start/pause/stop voice recordings right from the island.
- 🌐 **English & Bahasa Indonesia**: switch with one click from Settings, the shortcuts window, the island's right-click menu or the tray icon.
- 🖱️ The island can be **dragged** anywhere, automatically **shrinks & turns transparent** while you work in other apps, and can **start with Windows** (optional).

## 📦 Installation (3 steps)

> **Requires:** Windows 10 (1903+) or Windows 11. If Python 3.10+ isn't installed, the installer offers to install it for you.

1. **Download**: click the green **Code → Download ZIP** button above, then extract it. Or:
   ```powershell
   git clone https://github.com/hahahihidede/dynamic-island-windows.git
   ```
2. **Install**: open the folder and double-click **`install.bat`**.
   The installer creates a separate Python environment (`.venv`), downloads the required libraries (the only step that uses the internet), then creates a **Dynamic Island** shortcut on your Desktop and in the Start Menu.
3. **Choose shortcuts**: Dynamic Island opens and asks which apps you want to show. Tick them, reorder them, click **Save**. Done! 🎉

> 💡 **Pin to the taskbar:** press Start → type *Dynamic Island* → right-click → **Pin to taskbar**.
> 💡 **Start with Windows:** open Settings → turn on *Start automatically with Windows*.
> 💡 **Language:** click **🌐 English / 🌐 Bahasa Indonesia** at the top right of Settings.

## 🧭 How to use

The island sits at the top center of your screen. Nothing playing → it shows the clock & battery. Media playing → it shows the cover art and an equalizer.

### Gestures & buttons

| Action | Result |
|---|---|
| **Click** the island (or hover, if enabled) | Opens the control panel |
| **Click outside** the island | The island shrinks back |
| **Drag** the island | Moves it |
| **Double-click** a moved island | Back to top center |
| **‹ › arrows** or **scroll** over the controls | Switch between apps (music, meetings, camera, …) |
| **Click / drag the red bar** | Jump to a position in the video/song · scroll on the bar = ±5 seconds |
| **Right-click** the island | Menu: settings, running apps, move to center, meeting mode, notifications, edge light, language, lock screen, shut down, hide, quit |

| Shortcut | Action |
|---|---|
| <kbd>Ctrl</kbd> + <kbd>Alt</kbd> + <kbd>I</kbd> | Show / hide the island |
| <kbd>Ctrl</kbd> + <kbd>Alt</kbd> + <kbd>Home</kbd> | Move the island back to top center |

### Bottom row of the panel

`🔋 battery · clock · CPU · RAM` followed by buttons: **☰** running apps · **⚙** settings · **👥** meeting mode · **🔔** notifications on/off · **👁** hide · **✕** quit. On the far left, **⏻** lets you **lock the screen or shut down the computer** (always asks first).

### App shortcuts

- Click an icon to open its app. If it's already open (for example a WhatsApp Web tab), the island **switches to it** instead of opening a duplicate.
- Click **+ Add** to choose other shortcuts or add a web app: enter a name and an address (e.g. `notion.so`).
- Built-in shortcuts: YT Music, YouTube, WhatsApp, Gmail, Outlook, Teams, Gemini, Claude, Grok, Notepad, Camera, Voice recorder, Screenshot, Screen record.

### Screenshots & screen recording

- **Screenshot** → the island shrinks, then select an area as usual. The result appears on the island with **Copy / Open / Folder** buttons.
- **Screen record** → opens the Snipping Tool recorder. After you press Stop, the video appears on the island.

### Meeting mode 👥

- **Automatic:** when a Meet/Teams/Zoom meeting is detected, the island asks *“Switch to meeting mode?”*: choose **Meeting mode** or **No**. It asks only once per meeting and the question disappears after 40 seconds.
- **Manual:** click the **👥** icon in the bottom row, right-click the island → *Enter meeting mode*, or use Settings.
- In meeting mode the island shows only **Microphone · Camera · Share screen · Screenshot · Screen record · Edge light** and **volume** and **brightness** sliders. Screenshot & screen record are available even if you didn't pick those shortcuts. Media notifications and notification cards are hidden.
- Meeting mode turns off by itself about 15 seconds after the meeting ends. Click the green **👥** to leave earlier.
- Don't want to be asked? Turn off *Offer meeting mode when a meeting starts* in Settings.

### Edge light 💡

- Click **💡 Edge light** on a meeting page, in meeting mode or on the Camera page. You can also right-click the island → *Turn on edge light*.
- While it's on, a settings row appears: click **Cool / Neutral / Warm** to change the light color, and drag the slider to make the frame wider.
- Maximized apps shrink to fit inside the frame so nothing is covered, and fill the screen again when you turn the light off. Windows that aren't maximized and full-screen apps (F11, video) don't adjust.
- Only the edges get bright: the light goes to full automatically while the center stays at its original brightness. The brightness slider becomes **Center** and only affects the center. Your screen brightness goes back to normal when you turn the light off.
- With more than one monitor, or a screen whose brightness can't be controlled, the frame still appears but is only as bright as the screen currently is.
- Move the pointer to the edge of the screen and the light dims for a moment so you can see what's behind it.
- The light doesn't appear in screenshots or screen sharing (Windows 10 version 2004 or later), and turns off by itself about 15 seconds after the meeting ends or Camera is closed.

### Changing the language 🌐

Click **🌐 English** at the top right of Settings (or right-click the island → 🌐). All text switches immediately, no restart needed. Click **🌐 Bahasa Indonesia** to switch back.

### "Notifications off" mode 🔕

Click the bell icon. The island only shows play/pause controls plus the hide/close buttons. No approvals, notifications or dialog scanning.

## 🌐 YouTube, YT Music, Meet, Teams & Zoom tab controls (optional)

Media in Chrome/Edge can already be played/paused without this step. This small extension adds per-tab controls (mic/camera/share for web meetings, a more accurate video position, several tabs at once):

1. Open the island's **Settings** → *Chrome / Edge tabs* section → click **Install integration**.
2. Open `chrome://extensions` (or `edge://extensions`) → turn on **Developer mode**.
3. Click **Load unpacked** → choose the **`chrome_extension`** folder inside the project folder.
4. Reload tabs that are already open.

The extension is only active on YouTube, YouTube Music, Google Meet, Microsoft Teams and Zoom, and only talks to the app on your own computer (*native messaging*). There is no server.

## 🔒 Security & privacy

- **No internet connection of its own.** While running, the island blocks every outgoing network connection from its process ([`netguard.py`](netguard.py)). Only local communication (127.0.0.1 / named pipe) is allowed. Opening websites from shortcuts is handed to your browser.
- **Reads & controls only the apps you allow.** Any app can be blocked in Settings → *Controllable apps & tabs*.
- **Your data stays on your computer.** Settings are stored in `%APPDATA%\DynamicIsland`. No accounts, telemetry or analytics.
- **Safe web shortcuts.** Only `http://` / `https://` addresses are accepted, so shortcuts can't be used to run local programs or files.
- **No admin needed.** Everything registered (shortcuts, autostart, browser integration) is for your user only and is removed again by `uninstall.bat`.
- The internet is used **once**, by `install.bat`, to download Python libraries from PyPI.

## 🛠 Troubleshooting

<details>
<summary><b>Media doesn't show on the island</b></summary>

Make sure the app appears in the Windows media controls (the volume button on the taskbar). Then check Settings → *Controllable apps & tabs*: the app must not be blocked.
</details>

<details>
<summary><b>The island blocks clicks on browser tabs</b></summary>

Drag the island somewhere else, or hide it for a while with <kbd>Ctrl</kbd>+<kbd>Alt</kbd>+<kbd>I</kbd>. While you work in other apps, the island shrinks automatically.
</details>

<details>
<summary><b>The seek bar doesn't appear</b></summary>

The bar only appears if the app reports a duration. For YouTube/YT Music, install the browser extension (see above) or reload it in `chrome://extensions` after an update.
</details>

<details>
<summary><b>Meeting controls don't appear</b></summary>

Make sure the browser extension is loaded and enabled in `chrome://extensions`, then open Settings: the *Chrome / Edge tabs* section should say the extension is connected. If it isn't, click **Remove integration** then **Install integration**, and reload the meeting tab.
</details>

<details>
<summary><b>install.bat fails</b></summary>

Check your internet connection, then run `install.bat` again. If Python isn't detected, install it from <a href="https://www.python.org/downloads/">python.org</a> and tick *Add python.exe to PATH*.
</details>

<details>
<summary><b>Separate taskbar icon / Desktop still shows the old icon</b></summary>

Re-pin from the Start Menu (not from the running window). For the Desktop icon: right-click the Desktop → Refresh.
</details>

## 🧹 Uninstall

Double-click **`uninstall.bat`**. The island closes, then the shortcuts, autostart and browser integration are removed. You can also choose to delete your settings. After that you can delete the project folder. Remove the browser extension manually from `chrome://extensions`.

## 🗂 Project structure

```
dynamic_island.py        main app: island, settings panel, shortcut picker
sources.py               data sources: Windows media, notifications, browser tabs, meeting apps
winsys.py                Windows helpers: volume, brightness, windows, hotkeys, UI Automation
i18n.py                  English UI text (Bahasa Indonesia / English)
netguard.py              internet connection blocker (loaded first)
chrome_host.py           local bridge between the browser extension and the island (native messaging)
chrome_extension/        Chrome/Edge extension (optional)
install.bat / uninstall.bat / run.bat
```

## 📄 License

[MIT](LICENSE). Free to use, modify and share. Dynamic Island is a feature name owned by Apple. This project is not affiliated with Apple or Microsoft.
