@echo off
rem ============================================================
rem update.bat - double-click this file to update the program.
rem Needs an internet connection. Close the program before updating.
rem
rem The update replaces every file in this folder, including this one,
rem so the real work (scripts\update.ps1) is run from a temp copy.
rem The last line must stay a single line: cmd has already read it
rem before this file is moved away, so nothing is read from it afterwards.
rem
rem Keep this file pure ASCII (English only), see the note in start.bat.
rem ============================================================

copy /y "%~dp0scripts\update.ps1" "%TEMP%\hw_update.ps1" >nul
if errorlevel 1 goto copy_failed

powershell -NoProfile -ExecutionPolicy Bypass -File "%TEMP%\hw_update.ps1" -AppDir "%~dp0." %* & exit /b

:copy_failed
echo Could not find scripts\update.ps1 next to update.bat.
pause
