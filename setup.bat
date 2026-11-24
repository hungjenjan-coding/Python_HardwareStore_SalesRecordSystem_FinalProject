@echo off
chcp 65001 >nul
cd /d "%~dp0"

rem 第一次使用請先點兩下這個檔案：檢查 Python、沒有就自動安裝，再安裝需要的套件。
rem 之後只要點兩下 start.bat 就好，不用再執行這個檔案。

py -3 --version >nul 2>nul
if not errorlevel 1 goto have_python

echo 找不到 Python，開始自動安裝。
echo 過程中如果跳出「是否允許變更」的視窗，請按「是」。
echo.
winget install -e --id Python.Python.3.12 --silent --accept-package-agreements --accept-source-agreements
if errorlevel 1 goto install_failed

echo.
echo Python 安裝完成。
echo 請關閉這個視窗，然後再點兩下 setup.bat 一次，完成後續的套件安裝。
pause
exit /b 0

:install_failed
echo.
echo 自動安裝 Python 失敗。
echo 請到 python.org 的下載頁面手動安裝，安裝時務必勾選 Add python.exe to PATH，
echo 裝好之後再點兩下 setup.bat。
pause
exit /b 1

:have_python
echo 正在安裝需要的套件，請稍候...
echo.
py -3 -m pip install -r requirements.txt
if errorlevel 1 goto pip_failed

echo.
echo 設定完成！之後只要點兩下 start.bat 就可以開啟程式。
pause
exit /b 0

:pip_failed
echo.
echo 套件安裝失敗，請確認電腦有連上網路，再重新點兩下 setup.bat。
pause
exit /b 1
