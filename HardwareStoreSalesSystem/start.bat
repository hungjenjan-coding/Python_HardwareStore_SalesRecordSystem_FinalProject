@echo off
rem ============================================================
rem start.bat：日常使用，點兩下這個檔案就會開啟程式
rem 第一次使用請先執行 setup.bat。
rem
rem 【bat 基本觀念】
rem  - bat 檔就是「把要在黑色視窗打的指令，一行一行寫進檔案，點兩下自動照順序執行」
rem  - 以 rem 開頭的行是註解，電腦會跳過，只給人看
rem  - 說明文字裡的百分號和大於符號，我用全形字寫，是因為半形的在 rem 裡可能出狀況，
rem    實際的指令裡是半形
rem  - 各個指令（echo、goto、errorlevel…）的詳細說明寫在 setup.bat 裡，這裡只講重點
rem ============================================================

rem 第一行的 @echo off 是「不要把每一行指令本身印在畫面上」，一定要放在檔案第一行。

rem 把黑視窗的文字編碼改成 UTF-8，中文才不會亂碼。
chcp 65001 >nul

rem 切換到這個 bat 檔所在的資料夾（「％~dp0」就是這個意思），
rem 這樣不管從哪裡點，都找得到旁邊的 main.py。
cd /d "%~dp0"

rem ---------- 檢查第一次設定有沒有做過 ----------

rem py -3 -c "import PyQt6"：叫 Python 執行一行程式，內容是「載入 PyQt6」。
rem   -c   後面接的字串就是要執行的程式碼
rem 載入成功代表 PyQt6 已經裝好；失敗代表還沒跑過 setup.bat。
rem 結果丟掉不顯示，我們只在意成功或失敗。
py -3 -c "import PyQt6" >nul 2>nul

rem 失敗（errorlevel 1 以上）就跳到下面 not_ready 那段，提醒先做設定。
if errorlevel 1 goto not_ready

rem ---------- 開啟主程式 ----------

rem 執行 main.py。這行會一直等到程式視窗關掉才會往下走。
py -3 main.py

rem 如果程式是出錯結束的（結果代碼不是 0），就 pause 停住，
rem 讓使用者看得到黑視窗裡的錯誤訊息。正常關閉就直接結束，視窗自動消失。
if errorlevel 1 pause

rem exit /b：結束這個 bat。後面還有別的段落，必須在這裡先結束，
rem 不然會繼續往下跑到 not_ready 的提示。
exit /b

rem ---------- 標籤：還沒做過第一次設定時跳到這裡 ----------
rem 以冒號開頭的行叫「標籤」，不執行任何東西，只是給 goto 當跳轉的目標。
:not_ready
echo 還沒完成第一次設定。
echo 請先點兩下 setup.bat，完成之後再點兩下 start.bat。

rem pause：停住等使用者按任意鍵，視窗才不會一閃就關掉。
pause
