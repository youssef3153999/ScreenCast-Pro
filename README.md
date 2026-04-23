# ScreenCast Pro

Automatically play videos on multiple screens — built for restaurants, shops, and digital signage.

---

## Requirements (for running from source)
- Windows 7 / 10 / 11
- Python 3.8+
- VLC Media Player installed (https://www.videolan.org)

## How to Run (from source)
```
python main.py
```

## How to Build the .EXE
1. Open a terminal in this folder
2. Run: `build.bat`
3. Find your EXE at `dist\ScreenCastPro.exe`

The EXE works on any Windows PC — no Python or installation needed.
VLC must still be installed on the target machine.

---

## How to Use
1. Launch ScreenCastPro.exe
2. For each screen you want to use, click **Browse Video** and pick your video file
3. Select which physical screen to display it on from the dropdown
4. Toggle **Loop** and **Fullscreen** as needed
5. Click **▶ Start Playing**
6. Click **⏹ Stop All** to stop everything

Settings are saved automatically so you don't need to reconfigure every time.
