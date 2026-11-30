@echo off
setlocal DisableDelayedExpansion
chcp 65001 >nul
set "PYTHONUTF8=1"
cd /d "%~dp0"
if not exist start.bat if exist "..\start.bat" cd ..
if not exist start.bat goto wrongdir
if not exist tools\clear_mock_notes.py goto update
set "study_py=%USERPROFILE%\.rokey-study\venv\Scripts\python.exe"
if defined STUDY_VENV set "study_py=%STUDY_VENV%\Scripts\python.exe"
if not exist "%study_py%" if exist "%LOCALAPPDATA%\ROKEY\Python\3.14.10\python.exe" set "study_py=%LOCALAPPDATA%\ROKEY\Python\3.14.10\python.exe"
if exist "%study_py%" (
    "%study_py%" -m tools.clear_mock_notes
) else (
    py -3 -m tools.clear_mock_notes
)
goto finish
:wrongdir
echo Place this file in the study folder next to start.bat.
goto finish
:update
echo Update the study app first, then run this file again.
:finish
pause
