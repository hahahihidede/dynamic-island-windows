@echo off
setlocal EnableExtensions
title Dynamic Island - Installer
cd /d "%~dp0"

echo ==========================================================
echo   Dynamic Island untuk Windows - Installer
echo ==========================================================
echo  Installer ini mengunduh library Python yang dibutuhkan.
echo  Ini SATU-SATUNYA langkah yang butuh internet; setelah
echo  terpasang, aplikasi berjalan sepenuhnya offline.
echo.

set "PY="
call :findpy
if defined PY goto :havepy

echo  Python 3.10 atau lebih baru tidak ditemukan.
where winget >nul 2>nul
if errorlevel 1 (
    echo  Pasang Python dari https://www.python.org/downloads/
    echo  ^(centang "Add python.exe to PATH"^), lalu jalankan installer ini lagi.
    pause
    exit /b 1
)
choice /C YN /M " Pasang Python 3.12 sekarang lewat winget (hanya untuk user ini)"
if errorlevel 2 exit /b 1
winget install -e --id Python.Python.3.12 --scope user --accept-package-agreements --accept-source-agreements
call :findpy
if not defined PY (
    echo  Python sudah dipasang tapi belum terdeteksi. Tutup jendela ini lalu jalankan install.bat lagi.
    pause
    exit /b 1
)

:havepy
echo  Python: %PY%
echo.
echo [1/4] Menutup Dynamic Island yang sedang berjalan (jika ada)...
if exist ".venv\Scripts\python.exe" ".venv\Scripts\python.exe" dynamic_island.py --stop >nul 2>nul

echo [2/4] Menyiapkan lingkungan Python terpisah (.venv)...
if not exist ".venv\Scripts\python.exe" (
    "%PY%" -m venv .venv
    if errorlevel 1 goto :fail
)

echo [3/4] Mengunduh library (PySide6, pycaw, winrt, ...). Mohon tunggu...
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q --upgrade pip >nul 2>nul
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 goto :fail

echo [4/4] Membuat shortcut di Desktop dan Start Menu...
".venv\Scripts\python.exe" dynamic_island.py --install
if errorlevel 1 goto :fail

echo.
echo ==========================================================
echo   Selesai! Dynamic Island sedang dibuka.
echo   Berikutnya cukup buka "Dynamic Island" dari Desktop/Start.
echo   Pin ke taskbar: Start ^> ketik Dynamic Island ^> klik kanan ^> Pin to taskbar
echo ==========================================================
start "" ".venv\Scripts\pythonw.exe" dynamic_island.py
pause
exit /b 0

:fail
echo.
echo  [GAGAL] Instalasi tidak selesai. Periksa koneksi internet lalu jalankan install.bat lagi.
pause
exit /b 1

:findpy
rem 1) py launcher
for /f "delims=" %%i in ('py -3 -c "import sys; print(sys.executable * (sys.version_info >= (3, 10)))" 2^>nul') do set "PY=%%i"
if defined PY exit /b 0
rem 2) python di PATH (abaikan alias Microsoft Store yang tidak berfungsi)
for /f "delims=" %%i in ('python -c "import sys; print(sys.executable * (sys.version_info >= (3, 10)))" 2^>nul') do set "PY=%%i"
if defined PY exit /b 0
rem 3) lokasi bawaan installer python.org / winget
for %%v in (313 312 311 310) do (
    if not defined PY if exist "%LOCALAPPDATA%\Programs\Python\Python%%v\python.exe" set "PY=%LOCALAPPDATA%\Programs\Python\Python%%v\python.exe"
)
exit /b 0
