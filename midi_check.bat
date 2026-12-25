@echo off
setlocal
cd /d "%~dp0"
set "PY=python"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
"%PY%" -c "import mido, rtmidi" >nul 2>nul
if errorlevel 1 (
  "%PY%" -m pip install -r requirements-midi.txt
  if errorlevel 1 (
    echo Could not install MIDI dependencies. Check Python and pip.
    exit /b 1
  )
)
"%PY%" midi_check.py %*
exit /b %errorlevel%
