@echo off
rem ============================================================
rem start.bat - double-click this file to open the program.
rem First time on a new computer: run setup.bat first.
rem
rem Keep this file pure ASCII (English only). The Windows console reads
rem .bat files in the system code page (Big5 on Traditional Chinese
rem Windows), so Chinese text saved as UTF-8 gets misread and parts of
rem comments are executed as commands ("is not recognized ...").
rem ============================================================

rem Go to the folder this .bat file is in, so main.py is found
rem no matter where the file was double-clicked from.
cd /d "%~dp0"

rem Find Python: try the "py -3" launcher first, then plain "python".
rem Some computers only have one of the two.
set "PY="
py -3 --version >nul 2>nul && set "PY=py -3"
if not defined PY (python --version >nul 2>nul && set "PY=python")
if not defined PY goto not_ready

rem Check that the packages are installed (setup.bat installs them).
%PY% -c "import PyQt6, docx, docxtpl" >nul 2>nul
if errorlevel 1 goto not_ready

rem Run the program. This line waits until the window is closed.
%PY% main.py

rem If the program crashed (exit code not 0), keep the console open
rem so the error message can be read.
if errorlevel 1 pause
exit /b

:not_ready
echo Setup has not been completed yet.
echo Please double-click setup.bat first, then double-click start.bat again.
pause
