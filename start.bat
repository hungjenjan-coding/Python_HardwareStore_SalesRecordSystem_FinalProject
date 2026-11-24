@echo off
chcp 65001 >nul
cd /d "%~dp0"

rem 日常使用：點兩下這個檔案就會開啟程式。
rem 第一次使用請先執行 setup.bat。

py -3 -c "import PyQt6" >nul 2>nul
if errorlevel 1 goto not_ready

py -3 main.py
if errorlevel 1 pause
exit /b

:not_ready
echo 還沒完成第一次設定。
echo 請先點兩下 setup.bat，完成之後再點兩下 start.bat。
pause
