@echo off
setlocal
cd /d "%~dp0"
if exist ".gesture-venv\Scripts\python.exe" (
    ".gesture-venv\Scripts\python.exe" -c "import PIL, numpy, cv2, mediapipe" >nul 2>&1
    if not errorlevel 1 (
        set "TREE_PY=.gesture-venv\Scripts\python.exe"
        goto launch
    )
)
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -c "import PIL, numpy" >nul 2>&1
    if not errorlevel 1 (
        set "TREE_PY=.venv\Scripts\python.exe"
        goto launch
    )
)
python -c "import sys; assert sys.version_info >= (3, 10); import PIL, numpy" >nul 2>&1
if not errorlevel 1 (
    set "TREE_PY=python"
    goto launch
)
py -3.11 -c "import PIL, numpy" >nul 2>&1
if not errorlevel 1 (
    set "TREE_PY=py -3.11"
    goto launch
)

echo Installing wallpaper dependencies in a local virtual environment...
python -c "import sys; assert sys.version_info >= (3, 10)" >nul 2>&1
if errorlevel 1 (
    py -3.11 -m venv .venv
) else (
    python -m venv .venv
)
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check --timeout 10 --retries 1 "Pillow>=10,<13" "numpy>=1.26,<3"
if errorlevel 1 goto failed
set "TREE_PY=.venv\Scripts\python.exe"

:launch
%TREE_PY% -B "%~dp0wallpaper.py" %*
if errorlevel 1 goto failed
exit /b 0

:failed
echo.
echo Wallpaper could not start. See README.md and the error above.
pause
exit /b 1
