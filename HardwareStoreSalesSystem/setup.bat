@echo off
rem ============================================================
rem setup.bat：第一次使用請先點兩下這個檔案
rem 做的事：檢查有沒有 Python，沒有就自動安裝，再安裝需要的套件。
rem 之後只要點兩下 start.bat 就好，不用再執行這個檔案。
rem
rem 【bat 基本觀念】
rem  - bat 檔就是「把要在黑色視窗打的指令，一行一行寫進檔案，點兩下自動照順序執行」
rem  - 以 rem 開頭的行是註解，電腦會跳過，只給人看
rem  - 說明文字裡的百分號和大於符號，我用全形字寫，是因為半形的在 rem 裡可能出狀況，
rem    實際的指令裡是半形
rem ============================================================

rem 第一行的 @echo off：不要把每一行指令本身印在畫面上，畫面比較乾淨。
rem 開頭的 @ 是「連 echo off 這行自己也不要印」。
rem 它一定要放在整個檔案的第一行，不然它上面的行會被印出來。

rem chcp 65001：把黑視窗的文字編碼改成 UTF-8，這樣中文才不會變亂碼。
rem 後面的「＞nul」是把這個指令印出來的訊息丟掉，不顯示。nul 就是黑洞。
chcp 65001 >nul

rem cd /d：切換資料夾。/d 是連磁碟機（例如 C 槽換 D 槽）也一起切過去。
rem 「％~dp0」是 bat 的特殊寫法，意思是「這個 bat 檔所在的資料夾」。
rem 這樣不管對方把整個資料夾放在哪裡、從哪裡點，都會先切到正確的位置。
cd /d "%~dp0"

rem ---------- 第 1 步：檢查電腦有沒有 Python ----------

rem py 是 Python 附的啟動器，-3 代表用第 3 版，--version 是只印出版本號。
rem 這行不是真的要看版本，而是「試試看 py 指令能不能用」。
rem 「＞nul 2＞nul」是把正常訊息和錯誤訊息都丟掉，不要在畫面上顯示。
py -3 --version >nul 2>nul

rem errorlevel 是「上一個指令的結果代碼」：0 代表成功，其他數字代表失敗。
rem if not errorlevel 1 的意思是「結果不是失敗」，也就是 Python 存在。
rem goto 是「直接跳到下面某個標籤（以冒號開頭的行）繼續執行」。
if not errorlevel 1 goto have_python

rem ---------- 沒有 Python：自動安裝 ----------

rem echo 是「在畫面上印出一行字」。
echo 找不到 Python，開始自動安裝。
echo 過程中如果跳出「是否允許變更」的視窗，請按「是」。

rem 單獨一個 echo. 是印出一行空白，讓畫面有間隔。
echo.

rem winget 是 Windows 內建的安裝工具，下面這行是叫它安裝 Python 3.12。
rem   -e                          完全符合名稱才安裝，避免裝錯別的東西
rem   --id Python.Python.3.12     要裝的東西的代號
rem   --silent                    安靜安裝，不跳安裝精靈
rem   --accept-...-agreements     自動同意授權條款，不然它會停下來問
winget install -e --id Python.Python.3.12 --silent --accept-package-agreements --accept-source-agreements

rem 安裝失敗就跳去 install_failed 那段。
if errorlevel 1 goto install_failed

echo.
echo Python 安裝完成。
echo 請關閉這個視窗，然後再點兩下 setup.bat 一次，完成後續的套件安裝。
echo （剛裝好的 Python，要重新開一個新視窗才找得到）

rem pause：停住，顯示「請按任意鍵繼續」，這樣視窗不會一閃就關掉。
pause

rem exit /b 0：結束這個 bat。0 代表正常結束。
exit /b 0

rem ---------- 標籤：自動安裝失敗時跳到這裡 ----------
rem 以冒號開頭的行叫「標籤」，本身不執行任何東西，只是給 goto 當跳轉的目標。
:install_failed
echo.
echo 自動安裝 Python 失敗。
echo 請到 python.org 的下載頁面手動安裝，安裝時務必勾選 Add python.exe to PATH，
echo 裝好之後再點兩下 setup.bat。
pause
rem exit /b 1：結束，1 代表是失敗結束。
exit /b 1

rem ---------- 標籤：有 Python 時跳到這裡 ----------
:have_python

rem ---------- 第 2 步：安裝需要的套件 ----------
echo 正在安裝需要的套件，請稍候...
echo.

rem py -3 -m pip install -r requirements.txt 的意思：
rem   -m pip                    執行 Python 內建的 pip（安裝套件的工具）
rem   install                   安裝
rem   -r requirements.txt       照 requirements.txt 這個清單裡列的套件一次全部安裝
py -3 -m pip install -r requirements.txt

rem 套件安裝失敗（例如沒有網路）就跳去 pip_failed。
if errorlevel 1 goto pip_failed

echo.
echo 設定完成！之後只要點兩下 start.bat 就可以開啟程式。
pause
exit /b 0

rem ---------- 標籤：套件安裝失敗時跳到這裡 ----------
:pip_failed
echo.
echo 套件安裝失敗，請確認電腦有連上網路，再重新點兩下 setup.bat。
pause
exit /b 1
