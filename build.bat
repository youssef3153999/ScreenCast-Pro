@echo off
echo ============================================
echo   ScreenCast Pro - Build to .EXE
echo ============================================
echo.

:: Check Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python not found. Please install Python from https://python.org
    pause
    exit /b 1
)

:: Install PyInstaller if needed
echo [1/3] Checking PyInstaller...
pip show pyinstaller >nul 2>&1
if errorlevel 1 (
    echo Installing PyInstaller...
    pip install pyinstaller
)

echo [2/3] Building EXE...
pyinstaller --onefile --windowed --name "ScreenCastPro" --icon=NONE main.py

echo.
echo [3/3] Done!
echo.
echo Your EXE is in the "dist" folder: dist\ScreenCastPro.exe
echo You can copy that single file to any Windows PC.
echo.
pause
