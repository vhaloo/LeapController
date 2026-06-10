@echo off
title LeapController - Leap Motion Mouse Controller
echo ============================================================
echo   LeapController - Gesture-Based Mouse Control
echo ============================================================
echo.

set "LEAPSDK_INSTALL_LOCATION=C:\Program Files (x86)\Steam\steamapps\common\Ultraleap Gemini\LeapSDK"

:: Try the user's existing venv first, then a local one
if exist "C:\Users\Vhaloo\venv\Scripts\python.exe" (
    set "PYTHON=C:\Users\Vhaloo\venv\Scripts\python.exe"
) else if exist ".venv\Scripts\python.exe" (
    set "PYTHON=.venv\Scripts\python.exe"
) else (
    set "PYTHON=python"
)

echo Using Python: %PYTHON%
echo LeapSDK: %LEAPSDK_INSTALL_LOCATION%
echo.

"%PYTHON%" -m src.main %*

if errorlevel 1 (
    echo.
    echo [ERROR] LeapController exited with an error.
    echo Make sure:
    echo   1. Ultraleap Tracking Service is running
    echo   2. Leap Motion Controller is connected
    echo   3. Python dependencies are installed (pip install -r requirements.txt)
    echo.
)
pause
