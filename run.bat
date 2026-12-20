@echo off
rem Menjalankan Dynamic Island tanpa jendela konsol. (Biasanya cukup lewat shortcut Desktop/Start.)
cd /d "%~dp0"
if exist ".venv\Scripts\pythonw.exe" (
    start "" ".venv\Scripts\pythonw.exe" dynamic_island.py
) else (
    echo Jalankan install.bat terlebih dahulu.
    pause
)
