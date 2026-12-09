@echo off
rem ============================================================
rem setup.bat - run this once on a new computer.
rem Installs Python if it is missing, then the packages listed in
rem requirements.txt. After that, use start.bat to open the program.
rem
rem Keep this file pure ASCII (English only), see the note in start.bat.
rem ============================================================

cd /d "%~dp0"

rem ---------- Step 1: find Python ----------
rem Try the "py -3" launcher first, then plain "python".
set "PY="
py -3 --version >nul 2>nul && set "PY=py -3"
if not defined PY (python --version >nul 2>nul && set "PY=python")
if defined PY goto have_python

rem ---------- No Python: install it with winget ----------
echo Python was not found. Installing Python 3.12...
echo If Windows asks "Do you want to allow this app to make changes", click Yes.
echo.
winget install -e --id Python.Python.3.12 --silent --accept-package-agreements --accept-source-agreements
if errorlevel 1 goto install_failed

echo.
echo Python is installed.
echo Please close this window and double-click setup.bat again to install the packages.
echo (A newly installed Python is only visible in a new window.)
pause
exit /b 0

:install_failed
echo.
echo Automatic Python installation failed.
echo Please install Python from python.org and check "Add python.exe to PATH",
echo then double-click setup.bat again.
pause
exit /b 1

rem ---------- Step 2: install the packages ----------
:have_python
echo Installing packages, please wait...
echo.
%PY% -m pip install -r requirements.txt
if errorlevel 1 goto pip_failed

echo.
echo Setup complete. From now on, just double-click start.bat to open the program.
pause
exit /b 0

:pip_failed
echo.
echo Package installation failed. Check the internet connection and run setup.bat again.
pause
exit /b 1
