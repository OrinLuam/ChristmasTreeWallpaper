@echo off
setlocal
cd /d "%~dp0"
if exist ".gesture-venv\Scripts\python.exe" goto install
python -c "import sys, struct; assert (3,10) <= sys.version_info[:2] <= (3,12) and struct.calcsize('P') == 8" >nul 2>&1
if errorlevel 1 (
    py -3.11 -m venv .gesture-venv
) else (
    python -m venv .gesture-venv
)
if errorlevel 1 goto failed

:install
set "TREE_GESTURE_PY=.gesture-venv\Scripts\python.exe"
"%TREE_GESTURE_PY%" -m pip --version >nul 2>&1
if errorlevel 1 (
    echo Repairing pip in the gesture environment...
    "%TREE_GESTURE_PY%" -m ensurepip --upgrade
    if errorlevel 1 goto failed
)
"%TREE_GESTURE_PY%" -m pip install --disable-pip-version-check --timeout 10 --retries 1 -r "%~dp0requirements-gestures.txt"
if errorlevel 1 goto failed
"%TREE_GESTURE_PY%" -B "%~dp0wallpaper.py" --prepare-model
if errorlevel 1 goto failed
"%TREE_GESTURE_PY%" -c "import cv2, mediapipe; assert hasattr(mediapipe.tasks.vision, 'HandLandmarker')"
if errorlevel 1 goto failed
echo Gestures are ready. Start Preview.cmd or Start-Wallpaper.cmd again.
pause
exit /b 0

:failed
echo.
echo Gesture setup failed. Check Python 3.11 x64, Internet access and README.md.
echo You can still use keyboard controls in Preview.cmd and Start-Wallpaper.cmd.
pause
exit /b 1
