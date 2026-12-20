@echo off
setlocal EnableExtensions
title Dynamic Island - Uninstall
cd /d "%~dp0"

echo ==========================================================
echo   Dynamic Island - Uninstall
echo ==========================================================
choice /C YN /M " Hapus Dynamic Island dari komputer ini"
if errorlevel 2 exit /b 0
echo.

set "PY=.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=python"
"%PY%" dynamic_island.py --uninstall

echo.
choice /C YN /M " Hapus juga pengaturan Anda (%APPDATA%\DynamicIsland)"
if errorlevel 2 goto :keepdata
rmdir /s /q "%APPDATA%\DynamicIsland" 2>nul
echo   [OK] Pengaturan dihapus
:keepdata

if exist ".venv" (
    rmdir /s /q ".venv"
    echo   [OK] Library Python ^(.venv^) dihapus
)

echo.
echo  Selesai. Folder ini sekarang boleh Anda hapus.
echo  Jika ekstensi browser pernah dipasang, hapus juga dari chrome://extensions
echo  dan unpin ikon taskbar bila ada.
pause
