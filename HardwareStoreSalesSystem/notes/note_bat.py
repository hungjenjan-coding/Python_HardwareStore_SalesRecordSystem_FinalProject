"""
note_bat.py —— 安裝 / 啟動 / 更新 腳本的小抄
    start.bat、setup.bat、update.bat（+ update.ps1）、merge/合併.bat，以及 macOS 的 setup.command、start.command、update.command（三個都放在 scripts/）

【範圍】這幾個腳本用到的 Windows 批次檔（.bat）語法、PowerShell（.ps1）語法、macOS shell（.command）語法，
        加上「更新器怎麼搬資料夾」「local/ 放什麼」「第一次部署給舅舅怎麼做」「出錯怎麼查」。
        給舅舅看的純操作步驟在 ../使用說明.txt（那份只有步驟，沒有語法）。
        Python 程式本身（app/ 底下）不在這裡，看 note_overview.py。

【怎麼讀】同 note_ui.py：
        形狀：換成你自己的名字就能用的寫法（中文是要你替換的部分）
        說明：這行在幹嘛
        例  ：專案裡真實的一行
        註解裡的 → 代表「結果」。
        整份檔案只有註解，不會被執行，可以直接用 Ctrl+F 搜關鍵字（例如 "errorlevel"、"%~dp0"、"Move-Item"）。

【目錄】
     1. 檔案地圖：每個腳本是誰、什麼時候跑
     2. .bat 的骨架：@echo off、rem、編碼與換行
     3. 路徑：cd /d "%~dp0"、%~f0、結尾反斜線的坑
     4. 變數與判斷：set、%PY%、if defined
     5. 成功還是失敗：errorlevel、&&、||、&、>nul 2>nul
     6. 流程控制：goto、:標籤、( ) 區塊、exit /b、pause、echo
     7. 找 Python、裝套件：py -3、python、winget、pip
     8. start.bat 從頭走一遍
     9. update.bat：為什麼要拆成 .bat + .ps1
    10. update.ps1：PowerShell 語法對照
    11. 更新流程細節：搬動順序、保留什麼、失敗還原、測試開關
    12. local/ 與 local_config.json
    13. 第一次部署到舅舅電腦
    14. macOS 的 .command 對照
    15. 被系統擋住時（Windows 安全性、macOS 隔離）
    16. 常見錯誤與解法
    17. 改這些腳本之前的檢查清單
"""

# =====================================================================================
# 1. 檔案地圖：每個腳本是誰、什麼時候跑
# =====================================================================================
#   HardwareStoreSalesSystem/
#   ├─ setup.bat        新電腦跑一次：找 Python（沒有就用 winget 裝）→ pip install -r requirements.txt
#   ├─ start.bat        每天用：確認 Python 和套件都在 → python main.py → 當掉時留住視窗
#   ├─ update.bat       你叫舅舅更新時才按：只負責「複製 scripts\update.ps1 到暫存再執行」（第 9 節）
#   ├─ scripts/update.ps1   更新的真正邏輯（PowerShell；第 10、11 節）
#                         不用跟 main.py 同級：程式資料夾是 update.bat 用 -AppDir 傳進去的，所以只有 update.bat 要在 main.py 旁邊
#   ├─ 使用說明.txt     給舅舅看：哪個 bat 幹嘛、怎麼操作
#   ├─ scripts/*.command  macOS 版的 setup / start / update（舅舅用 Windows，所以放在 scripts/；Mac 要用時複製出來，第 14 節）
#   ├─ merge/合併.bat   合併兩台電腦的 shop.db（和 start.bat 一樣先找 Python，再跑 merge.py；小抄 note_merge.py）
#   ├─ local/           這台電腦自己的資料（第 12 節）           ← 不進 git，更新時整個保留
#   └─ previous/        update 時產生的「上一版完整備份」          ← 不進 git，下次更新會被覆蓋
#
#   誰會被更新蓋掉：local/ 以外的所有東西（包含這些 bat 和這份小抄）。
#   所以改腳本 = 改 repo 裡的檔，推上 main，舅舅下次按更新就拿到；不要去他電腦上手改。

# =====================================================================================
# 2. .bat 的骨架：@echo off、rem、編碼與換行
# =====================================================================================
# 【形狀】
#   @echo off
#   rem 註解（rem 後面整行都是註解）
#   指令…
#
# 【說明】
#   @echo off      關掉「每一行指令先印出來再執行」的功能；開頭的 @ 是連 echo off 這行自己也不印。
#                  不寫的話視窗會被一堆路徑和指令洗版。每個 bat 第一行都是它。
#   rem 文字        註解。也有人用 ::，但 :: 在 ( ) 區塊裡會出問題，這個專案一律用 rem。
#
# 【兩個硬規定】（start.bat 開頭註解也寫了）
#   1. 整個 .bat 只能有英文（純 ASCII）。
#      原因：cmd 用「系統碼頁」讀 .bat，繁體中文 Windows 是 Big5；檔案如果存成 UTF-8，
#            裡面的中文會被讀成亂碼，亂碼裡的字元可能被當成指令執行，
#            畫面上就會出現  'xxx' is not recognized as an internal or external command。
#      所以 bat 裡的註解、echo 出來的提示全部用英文。
#      （合併說明、使用說明這種 .txt 是給人看的，不會被執行，可以寫中文。）
#   2. 換行要是 CRLF（\r\n）。.gitattributes 的  *.bat text eol=crlf  會在 git 存取時處理，
#      但「直接在編輯器新建 / 用工具寫入」的檔案要自己確認，否則 :標籤 和 goto 可能找不到。
#      檢查：  file update.bat   → 要顯示  with CRLF line terminators
#
# 【例】start.bat 第 1 行 @echo off，之後一大段 rem 說明「為什麼要純英文」。

# =====================================================================================
# 3. 路徑：cd /d "%~dp0"、%~f0、結尾反斜線的坑
# =====================================================================================
# 【形狀】
#   cd /d "%~dp0"
#
# 【說明】
#   %0          這個 bat 自己（照你打的樣子）。雙擊時是完整路徑。
#   %~dp0       這個 bat 所在的「磁碟機 + 資料夾」，結尾一定有反斜線，例如 C:\apps\HardwareStoreSalesSystem\
#   %~f0        這個 bat 自己的完整路徑（含檔名）
#   %~n0 / %~x0  不含副檔名的檔名 / 只有副檔名
#   cd /d       /d 讓它「連磁碟機一起換」；不加的話，bat 在 D 槽、目前在 C 槽，cd 不會真的換過去。
#   為什麼要有這行：雙擊、從捷徑、「以系統管理員執行」開的時候，「目前資料夾」不一定是 bat 所在的資料夾
#                  （系統管理員模式常常是 C:\Windows\System32），後面的 main.py、requirements.txt 就找不到。
#   路徑一定要加雙引號：資料夾名稱有空格 / 中文時才不會被切開。
#
# 【結尾反斜線的坑】
#   "%~dp0" 展開成  "C:\apps\xxx\"  ，最後的  \"  會被某些程式（PowerShell 的 -File 參數）當成「跳脫的引號」，
#   整個參數就爛掉。所以要把路徑交給別的程式時，寫成  "%~dp0."  （多一個點）→ "C:\apps\xxx\."
#   例：update.bat   … -AppDir "%~dp0." %*      （update.ps1 開頭再用 TrimEnd('\') 清掉）

# =====================================================================================
# 4. 變數與判斷：set、%PY%、if defined
# =====================================================================================
# 【形狀】
#   set "變數名=值"                 設定。整個 變數名=值 包在引號裡，值後面不會意外多出空白。
#   set "變數名="                   清空（等於刪掉這個變數）
#   %變數名%                       取值（用到的地方才展開）
#   if defined 變數名 指令          變數有值才做
#   if not defined 變數名 指令      變數沒值才做
#
# 【例】start.bat / setup.bat 找 Python
#   set "PY="
#   py -3 --version >nul 2>nul && set "PY=py -3"
#   if not defined PY (python --version >nul 2>nul && set "PY=python")
#   if not defined PY goto not_ready
#   %PY% main.py
#   → PY 可能是 "py -3"（兩個字）或 "python"。用的時候寫 %PY% 不要加引號，加了會被當成一個叫 "py -3" 的程式。
#   → 先試 py -3 再試 python 的原因：有些電腦只有其中一種（py 是 python.org 安裝版附的啟動器）。
#
# 【環境變數】系統本來就有的變數，用法同上：
#   %TEMP%   使用者的暫存資料夾（update.bat 用它放 hw_update.ps1）
#   %~dp0    不是環境變數，是「參數展開」（第 3 節）
#   %*       這個 bat 收到的「所有參數」原封不動（update.bat 用它把 -Yes -NoPause 之類的測試開關轉給 update.ps1）

# =====================================================================================
# 5. 成功還是失敗：errorlevel、&&、||、&、>nul 2>nul
# =====================================================================================
# 【errorlevel】每個程式結束時都留下一個數字（結束碼）：0 = 成功，其他 = 失敗。
#   if errorlevel 1 goto 標籤     「結束碼 >= 1」就跳（注意是「大於等於」，不是「等於」）
#   %errorlevel%                   精確的數字（要印出來或比較時用）
#   例：%PY% -c "import PyQt6, docx, docxtpl" >nul 2>nul
#       if errorlevel 1 goto not_ready        → import 失敗（套件沒裝）就跳去提示「先跑 setup.bat」
#   例：%PY% main.py
#       if errorlevel 1 pause                 → 程式當掉（結束碼不是 0）才暫停，讓你看得到錯誤訊息
#
# 【重新導向】把輸出丟掉，不然版本號之類的字會印在視窗上
#   >nul        把「正常輸出」丟掉
#   2>nul       把「錯誤輸出」丟掉
#   >nul 2>nul  兩個都丟
#   例：python --version >nul 2>nul     → 只想知道「有沒有這個程式」（看結束碼），不想看它印什麼
#
# 【串接】
#   A && B     A 成功（結束碼 0）才做 B       例：py -3 --version >nul 2>nul && set "PY=py -3"
#   A || B     A 失敗才做 B
#   A & B      不管 A 結果，接著做 B           例：powershell … & exit /b
#   注意：&& 和 || 看的是「最後一個指令」的結束碼；set 指令本身永遠成功。

# =====================================================================================
# 6. 流程控制：goto、:標籤、( ) 區塊、exit /b、pause、echo
# =====================================================================================
# 【goto 與標籤】bat 沒有函式，用「跳到某個標籤」組出流程
#   goto 標籤名
#   :標籤名           冒號開頭的一行就是標籤
#   例：setup.bat 的骨架
#       if defined PY goto have_python      → 找到 Python 就跳過「安裝 Python」那段
#       …（安裝 Python 的段落，最後 exit /b）…
#       :have_python
#       …（裝套件）…
#   重點：每一段的結尾都要有  exit /b  或 goto，不然會「掉進」下一個標籤的內容繼續跑。
#   update.bat 的 :copy_failed 也是這樣放在最後一行 exit /b 的後面，正常流程碰不到它。
#
# 【( ) 區塊】多行指令包成一組
#   if not defined PY (
#       echo Python was not found.
#       pause
#       exit /b 1
#   )
#   ⚠ 區塊裡面的文字如果有 ( ) 要小心：echo 的文字含右括號會提早結束區塊。bat 的提示盡量不要用括號。
#
# 【離開】
#   exit /b          結束「這個 bat」，保留目前的結束碼。/b 很重要：沒有 /b 會連整個 cmd 視窗一起關掉。
#   exit /b 1        結束並回傳 1（失敗）。
#
# 【顯示 / 暫停】
#   echo 文字        印一行。  echo.  印空行。
#   pause            印「請按任意鍵繼續」並等著。雙擊開的 bat 一結束視窗就會關，看不到訊息，
#                    所以「出錯的路徑」一定要有 pause（成功的路徑通常不用）。
#   例：start.bat 正常 → 程式關掉就一起關；程式當掉 → if errorlevel 1 pause。

# =====================================================================================
# 7. 找 Python、裝套件：py -3、python、winget、pip
# =====================================================================================
#   py -3 --version        用 Windows 的 Python 啟動器查 3.x 版本（沒裝啟動器會失敗，所以才要退而求其次）
#   python --version       直接找 PATH 裡的 python
#   %PY% -m pip install -r requirements.txt
#                          用「這個」Python 的 pip 裝清單裡的套件。用 -m pip 比直接打 pip 可靠，
#                          因為保證裝到的是同一個 Python（電腦上有多個 Python 時 pip 可能是別人的）。
#   winget install -e --id Python.Python.3.12 --silent --accept-package-agreements --accept-source-agreements
#                          Windows 10/11 內建的安裝工具。
#                          -e 完全比對 id；--silent 不跳安裝畫面；兩個 --accept 跳過同意條款的詢問。
#                          會跳「要允許這個 App 變更你的裝置嗎」（UAC），舅舅要按「是」。
#   裝完 Python 要「關掉視窗再開一次」：新裝的 Python 要新開的視窗才讀得到（PATH 在視窗開啟時才載入）。
#   setup.bat 就是這樣：裝完 Python 提示「請關掉視窗，再按一次 setup.bat」然後 exit。
#   requirements.txt 裡的版本寫 >=，所以 pip install 在已經裝過時只會檢查，不會重裝，可以放心每次更新都跑。

# =====================================================================================
# 8. start.bat 從頭走一遍
# =====================================================================================
#   @echo off
#   cd /d "%~dp0"                                         ← 切到 bat 所在資料夾（第 3 節）
#   set "PY="                                             ← 找 Python（第 4 節）
#   py -3 --version >nul 2>nul && set "PY=py -3"
#   if not defined PY (python --version >nul 2>nul && set "PY=python")
#   if not defined PY goto not_ready                      ← 找不到 → 提示先 setup
#   %PY% -c "import PyQt6, docx, docxtpl" >nul 2>nul      ← 用 python -c 試著 import，確認套件有裝
#   if errorlevel 1 goto not_ready
#   %PY% main.py                                          ← 開程式；這行會一直等到視窗關掉才往下
#   if errorlevel 1 pause                                 ← 當掉才留視窗
#   exit /b                                               ← 正常結束；沒有這行會掉進下面的 :not_ready
#   :not_ready
#   echo Setup has not been completed yet. …
#   pause
#   → 套件新增時（requirements.txt 多一個）：start.bat 的 import 檢查那行也要加上對應的模組名稱，
#     否則缺套件時不會被擋在「請先 setup」，而是在 main.py 裡才爆。

# =====================================================================================
# 9. update.bat：為什麼要拆成 .bat + .ps1
# =====================================================================================
# 【為什麼不全寫在 bat】下載、解壓縮、搬資料夾、失敗還原，bat 寫起來又長又容易錯；PowerShell 內建這些功能。
# 【為什麼不直接雙擊 .ps1】Windows 預設雙擊 .ps1 只是用記事本打開，而且預設不准執行腳本；
#                          所以用 bat 當「雙擊入口」，由它去呼叫 PowerShell。
#
# 【update.bat 全部內容就三件事】
#   copy /y "%~dp0scripts\update.ps1" "%TEMP%\hw_update.ps1" >nul ① 先把 scripts\update.ps1 複製到暫存資料夾
#   if errorlevel 1 goto copy_failed                              ② 複製失敗（找不到 scripts\update.ps1）就提示
#   powershell -NoProfile -ExecutionPolicy Bypass -File "%TEMP%\hw_update.ps1" -AppDir "%~dp0." %* & exit /b
#                                                                 ③ 從暫存那份執行
#   copy /y            /y = 目標檔已存在就直接覆蓋，不要問。
#   powershell         呼叫 Windows PowerShell 5.1。
#   -NoProfile         不載入使用者的 PowerShell 設定檔（避免別人電腦上的設定干擾，也比較快）
#   -ExecutionPolicy Bypass   只對「這一次」放行執行腳本，不會改系統設定
#   -File 路徑         執行這個 .ps1
#   -AppDir "%~dp0."   傳給 update.ps1 的參數：程式資料夾在哪（結尾用 . 的原因見第 3 節）
#   %*                 把 update.bat 收到的其他參數接著傳下去（測試開關用，第 11 節）
#
# 【為什麼要複製到 %TEMP% 再跑】更新會把「資料夾裡所有東西」搬走，包含 update.bat 和 update.ps1 自己。
#   cmd 讀 bat 是「執行一行才去檔案裡讀下一行」，bat 被搬走後再讀下一行就會出錯；
#   所以：① ps1 從暫存那份跑（原本那份被搬走也不影響）；
#         ② 最後一行把  & exit /b  寫在同一行 —— 整行在 powershell 開始之前就已經讀進記憶體，
#            powershell 結束後直接執行 exit /b，不需要再去讀已經被搬走的檔案。
#   → 因此：update.bat 的「最後一個指令那行」不要拆成多行、不要在它後面再加指令。
#   :copy_failed 放在那行的後面，正常流程跑到 exit /b 就結束，不會碰到它。

# =====================================================================================
# 10. update.ps1：PowerShell 語法對照
# =====================================================================================
# 【怎麼拿來測】PowerShell 指令 → 開 PowerShell 視窗直接貼；$變數 只在同一個視窗 / 腳本裡有效。
#
#   語法                                   說明                                    例（update.ps1 裡）
#   -------------------------------------  --------------------------------------  ---------------------------------
#   param([string]$X, [switch]$Y)          腳本參數；[switch] 是「有寫就是真」      -AppDir、-Yes、-NoPause
#   $ErrorActionPreference = 'Stop'        出錯就丟例外（不然會印紅字繼續往下跑）  整份腳本開頭
#   try { } catch { } finally { }          例外處理；finally 一定會跑               外層 catch 印錯誤、finally 清暫存
#   throw / throw "訊息"                   丟例外；catch 裡單獨寫 throw = 原樣再丟  還原完舊版後再丟，讓外層結束
#   Join-Path $a 'b'                       組路徑（自動處理反斜線）                 Join-Path $AppDir 'local\shop.db'
#   Test-Path -LiteralPath $p              檔案 / 資料夾存在嗎                      if (Test-Path -LiteralPath $prev)
#   Resolve-Path -LiteralPath $p           轉成完整路徑                             (Resolve-Path $AppDir).Path.TrimEnd('\')
#   Get-ChildItem -LiteralPath $d -Force   列出裡面的東西；-Force 連隱藏檔也列      foreach ($item in Get-ChildItem …)
#   Get-ChildItem … -Directory             只列資料夾
#   Move-Item / Copy-Item / Remove-Item    搬 / 複製 / 刪；-Recurse 含子資料夾；-Force 覆蓋唯讀、隱藏
#   New-Item -ItemType Directory -Path $p  建資料夾（| Out-Null 把它的輸出丟掉）
#   Invoke-WebRequest -Uri … -OutFile …    下載（簡單版）。-UseBasicParsing：不依賴 IE 引擎。
#                                          但它顯示進度條會慢到不行，關掉進度條又看不到進度，所以更新器改成：
#   [Net.HttpWebRequest]::Create($url)     自己開連線 → GetResponse() → GetResponseStream().Read() 一段一段讀，
#                                          邊讀邊寫檔、邊用  `r（回到行首）重畫同一行：[####------] 35%  0.9 / 2.6 MB
#                                          （Save-WithProgress；伺服器沒說總大小時只顯示「Downloaded 1.3 MB」，GitHub 常常這樣）
#                                          Timeout / ReadWriteTimeout 各 30 秒：斷線或卡住不會永遠等下去
#   Expand-Archive -LiteralPath z -DestinationPath d -Force   解壓縮 zip
#   [IO.File]::Open($p,'Open','ReadWrite','None')   試著「獨佔」開檔；失敗 = 有別的程式在用 → 判斷程式還開著
#   Read-Host '提示'                       等使用者輸入一行（按 Enter 也算）
#   Write-Host '文字' -ForegroundColor Red 印有顏色的字
#   -match '^[Yy]'                         正規表示式比對（開頭是 Y 或 y）
#   [guid]::NewGuid().ToString('N')        產生不重複的字串（暫存資料夾名稱用）
#   exit 1                                 結束腳本並回傳結束碼
#   $LASTEXITCODE                          上一個「外部程式」（py、python、pip）的結束碼（同 bat 的 errorlevel）
#   & $指令 @參數陣列                      執行存在變數裡的指令；@ 把陣列展開成多個參數   & $py[0] @pipArgs
#   Get-Command py -ErrorAction SilentlyContinue   這個指令存在嗎（不存在時不要噴紅字）
#   *> $null                               把所有輸出（含錯誤）丟掉
#
# 【為什麼用 -LiteralPath 而不是 -Path】-Path 會把 [ ]、* 當萬用字元；-LiteralPath 完全照字面。
#   路徑裡剛好有中括號（例如使用者資料夾）時才不會找不到。
#
# 【三個大坑】
#   1. update.ps1 要純 ASCII。Windows PowerShell 5.1 讀「沒有 BOM 的 .ps1」會用系統碼頁（Big5），
#      中文會亂碼甚至讓腳本語法壞掉。畫面上的提示全用英文。
#   2. 外部程式（pip、python）會把一般訊息寫到「錯誤輸出」；在 $ErrorActionPreference='Stop' 下，
#      這會被當成錯誤直接中止。所以 update.ps1 在呼叫它們之前先改成 'Continue'，跑完再改回 'Stop'，
#      並用 $LASTEXITCODE 判斷成敗。
#   3. 下載要先 [Net.ServicePointManager]::SecurityProtocol = Tls12，舊版 Windows 預設的協定 GitHub 已不接受。
#   4. $ProgressPreference = 'SilentlyContinue' 要保留：它是關掉 PowerShell 內建進度條（Expand-Archive 等）用的，
#      自己畫的下載進度條不受影響。

# =====================================================================================
# 11. 更新流程細節：搬動順序、保留什麼、失敗還原、測試開關
# =====================================================================================
# 【順序】（update.ps1 裡有同樣的編號註解）
#   0. 檢查：main.py 在不在（確認 bat 放對資料夾）→ 問 (Y/N) → 試著獨佔 local\shop.db（程式還開著就停）
#      ⚠ 如果 local\shop.db 根本不存在：警告並再問一次 Continue anyway? (Y/N)，預設不繼續。
#        原因：資料庫放錯位置（例如第一次部署漏了、合併完留在 merge\）時，更新會把它搬進 previous\ 不放回來，
#        新版啟動會建一個全新的空資料庫，看起來像資料全沒了；再更新一次 previous\ 被刪，原本那份就永久消失。
#        全新電腦（從沒開過程式）本來就沒有 shop.db，回答 Y 即可。
#   1. 下載 zip 到暫存、解壓到暫存；找到 <repo>-main\HardwareStoreSalesSystem\（要有 main.py）
#      並確認新版有 update.bat、scripts\update.ps1（沒有就拒絕，免得舅舅之後再也不能更新）
#   2. 刪掉舊的 previous\，建一個新的空的
#   3. 把資料夾裡「除了 previous 以外的所有東西」Move-Item 進 previous\（同磁碟的搬移是改名，很快）
#   4. 把新版（暫存裡那個資料夾的內容）Copy-Item 到外面
#   5. 把 previous\local 複製回外面的 local（$KeepDirs，現在只有 'local'）
#   6. pip install -r requirements.txt（失敗只警告，不還原：程式檔已經更新成功）
#   結果：外面 = 你的最新版 + 他的 local；previous\ = 更新前完整的一份（不會巢狀，只留一代）。
#
# 【失敗還原】步驟 3~5 包在 try 裡，用 $phase 記錄做到哪：
#   $phase = 'move'  → 還在搬舊檔：把已搬進 previous 的東西搬回來
#   $phase = 'copy'  → 已經開始放新檔：先把外面（previous 以外）全部清掉，再把 previous 的東西搬回來
#   最後刪掉 previous、再 throw 讓外層印「Update did not finish」。
#   代價：還原後，「更新前就存在的舊 previous」已經在步驟 2 被刪了，不會回來（只留一代的取捨）。
#   步驟 0~2 失敗（沒網路、zip 壞掉、程式沒關）→ 什麼都還沒動，直接停。
#
# 【測試開關】（正常雙擊不會用到）
#   -ZipPath 檔案   不下載，用本機的 zip（zip 裡要有 <任意名>\HardwareStoreSalesSystem\ 的結構）
#   -ZipUrl 網址    改從這個網址下載（測進度條用：在假資料夾旁開  python -m http.server，慢慢送檔案就看得到）
#   -Yes            不問 (Y/N)        -NoPause   結束時不等 Enter        -SkipPip   不跑 pip
#   -AllowNoDb      local\shop.db 不存在時也不問（-Yes 不會跳過那一問，因為它是保護資料用的；Mac 版是 --allow-no-db）
#   【怎麼測】絕對不要對正式資料夾測。複製一份到別處當「假舅舅電腦」，再執行：
#       cmd /c "C:\假資料夾\update.bat -ZipPath C:\x\new.zip -Yes -NoPause -SkipPip"
#     （cmd 找不到目前資料夾裡的 bat 時，用完整路徑或 .\update.bat）
#     檢查：local 內容還在、previous 有舊版、stale 檔案不在外面、previous 沒有巢狀。
#     失敗路徑也要測：用 [IO.File]::Open 鎖住 local\shop.db（應拒絕）、鎖住 app\paths.py（應還原）。
#   zip 的做法：把 HardwareStoreSalesSystem 複製到 <某資料夾>\Repo-main\ 下，再用 python 的 zipfile 壓
#     （zipfile 對中文檔名會設 UTF-8 旗標，和 GitHub 的 zip 一樣，Expand-Archive 才讀得到中文模板檔名）。
#
# 【還沒實測過的】從 GitHub 真的下載那一步。第一次推上 main 後，在自己電腦跑一次 update.bat 確認。

# =====================================================================================
# 12. local/ 與 local_config.json
# =====================================================================================
#   local/
#   ├─ shop.db              資料庫（paths.DB_PATH）
#   ├─ backup/              開程式時自動備份，保留 7 天（paths.BACKUP_DIR，app/backup.py）
#   └─ local_config.json    「只有這台電腦才要的設定」（paths.LOCAL_CONFIG_PATH；可有可無）
#
# 【原則】任何「使用者自己的資料」都放進 local/，路徑一律從 app/paths.py 拿；
#         這樣 update.ps1 的保留清單永遠只有 'local'，不用跟著改。
#         直接改程式碼來適應某台電腦 = 下次更新就被蓋掉，要改成寫進 local_config.json。
#
# 【local_config.json 形狀】（範例：local_config.example.json，在程式資料夾最外層）
#   {
#     "export_dir": "~/Desktop"
#   }
#   "export_dir"   Word 輸出資料夾。預設「文件\HardwareStore匯出」。
#                  ~ 換成目前使用者的資料夾 → 換電腦、換使用者名稱都不用改；也可用 %USERPROFILE% 這類環境變數。
#                  路徑不能用（例如換電腦後那個磁碟機不存在）→ 自動退回預設，不會讓程式打不開。
#                  ⚠ 桌面被 OneDrive 接管的電腦，真正的桌面是 ~/OneDrive/Desktop。
#   檔案壞掉（JSON 格式錯誤）→ 印一行訊息，全部用預設值。
#
# 【新增一個本機設定】
#   1. app/paths.py：  某設定 = _resolve_dir(_LOCAL_CONFIG.get("欄位名"), 預設值)   （路徑類）
#                      或直接 _LOCAL_CONFIG.get("欄位名", 預設值)                    （其他類）
#   2. local_config.example.json 補上欄位和範例值
#   3. 這一節補一行說明
#
# 【merge/ 不在保留範圍】
#   merge/（合併.bat + merge.py，運作方式看 note_merge.py）是「程式」，更新時會被換掉；
#   裡面如果放著 .db（要合併的兩個檔、合併出來的 shop.db），會被搬進 previous\，外面的 merge\ 會是乾淨的。
#   → 規則（你要跟舅舅講）：合併完，把新的 shop.db 拿出來放進 local\，之後才能按更新。
#     （merge.py 跑完的提示、merge/合併說明.txt、使用說明.txt 都已經這樣寫）
#   → 想讓工作檔在更新時也安全：把 merge.py 的工作資料夾改成 local\merge\。

# =====================================================================================
# 13. 第一次部署到舅舅電腦
# =====================================================================================
# 他現在的版本沒有 update.bat、資料也還不在 local\，所以第一次要手動：
#   1. 先看他現在手改了什麼（目前只知道 Word 輸出改到桌面；改 paths.py 的 EXPORT_DIR）
#   2. 關掉程式，把他整個舊資料夾改名備份（例如 HardwareStoreSalesSystem_舊），不要刪
#   3. 把新版整個資料夾放到原本的位置
#   4. 建 local\：舊的 shop.db → local\shop.db；舊的 assets\backup\ → local\backup\
#      （漏了的話，之後按更新會跳「local\shop.db was not found」警告擋你，見第 11 節）
#   5. 建 local\local_config.json，內容  {"export_dir": "~/Desktop"}
#   6. 雙擊 start.bat 開開看：資料都在？（公司、查詢頁）；印一張請款單，確認輸出到桌面
#   7. 把 使用說明.txt 的內容講一遍給他聽
#   之後就能用 update.bat 更新。
# 要叫他更新時：你先確定要給他的版本已經 push 到 GitHub 的 main（下載來源是 main 分支的 zip）。

# =====================================================================================
# 14. macOS 的 .command 對照
# =====================================================================================
#   bat                         .command（bash）
#   --------------------------  -----------------------------------------------------------
#   @echo off                   #!/bin/bash                    第一行指定用 bash 執行
#   rem 註解                    # 註解
#   cd /d "%~dp0"               cd "$(dirname "$0")" || exit 1   $0 = 這個檔；dirname = 取資料夾；|| 失敗就離開
#   set "PY=python"             PY="python3"                   （= 兩邊不能有空格）
#   %PY%                        "$PY"                          變數用 $ 取，建議加引號
#   if defined PY               if [ -n "$PY" ]   /   if [ -z "$PY" ]（空的）
#   if errorlevel 1             if [ $? -ne 0 ]   或   code=$?  再比較        $? = 上一個指令的結束碼
#   >nul 2>nul                  >/dev/null 2>&1
#   pause                       read -n 1 -s -r -p "…"        等按任意鍵（定義成函式 pause 重複用）
#   exit /b 1                   exit 1
#   winget install              brew install python@3.12       （要先有 Homebrew）
#   py -3 / python              python3 / python               macOS 通常只有 python3
#   Python 套件                 python3 -m venv .venv 建專用環境，之後都用 .venv/bin/python
#                               （新版 Homebrew Python 不准裝到系統層，所以一定要 venv）
#   command -v brew             有沒有這個指令（相當於 bat 的 where / 試著執行）
#   換行                        .command 要 LF（不要 CRLF），而且要有執行權限（chmod +x）
#   舅舅用不到 .command；它是給用 Mac 的組員。
#
# 【.command 放在 scripts/，Mac 要用要自己拿出來】三個檔平常放 scripts/，不佔最外層：
#   scripts/setup.command   scripts/start.command   scripts/update.command
#   在 Mac 上用的步驟：
#     1. 把這三個檔「複製」到 main.py 旁邊（跟 setup.bat 同一層，不是 notes/ 裡面）
#     2. 終端機：chmod +x setup.command start.command update.command
#        （git 裡已經設成可執行；但從 zip 解壓、或帶隔離屬性時可能掉，見第 15 節）
#     3. 雙擊 setup.command（把套件裝進 .venv）→ 之後雙擊 start.command 開程式
#     4. 要更新：雙擊 update.command
#   放錯位置沒關係：每個 .command 一開始會檢查 main.py 是不是在同一層，不在就提示「請複製到 main.py 旁邊」並結束。
#
# 【update.command 和 update.bat + update.ps1 的差別】流程一樣（下載 zip → 整個搬進 previous → 放新版 → local 複製回來），
#   差在 Mac 特有的三件事：
#   1. 不搬 .venv：setup.command 建的 venv 綁著原本的絕對路徑，搬走就壞了，所以搬動時跳過 .venv（和 previous）。
#   2. 更新後把 .command 放回 main.py 旁邊：新版的 .command 只在 scripts/，不放回去的話，更新完最外層就沒有它們了。
#      規則：舊的最外層有哪些 .command，就從新版 scripts/ 複製同名的出來；scripts/ 沒有同名的才用舊的。
#   3. 「程式還開著嗎」：Mac 沒有 Windows 那種檔案鎖（搬得動，但之後寫入會寫到被搬走的舊檔），
#      所以用 pgrep + lsof 找「工作資料夾就是這個資料夾的 main.py」。
#   其他：下載用 curl -#（自己會畫進度條）；解壓縮優先用 ditto（中文檔名才正確），沒有才用 unzip；
#         一開始先複製自己到暫存再執行（bash 邊讀邊跑，檔案中途被搬走會出錯）；
#         測試開關：--zip 檔案  --zip-url 網址  --yes  --no-pause  --skip-pip  --allow-no-db。
#   ⚠ 沒在真的 Mac 上跑過。我在 Windows 的 Git Bash 用假資料夾測過：缺 scripts/update.command 時拒絕、中途失敗還原、
#     成功更新、連續更新兩次、.venv 不動、.command 放回外面。
#     只有 Mac 上才有的 ditto、pgrep、lsof、chmod、中文檔名解壓沒測到；第一次在 Mac 上跑要看著輸出。
#   改了 update.ps1 的流程 → update.command 要同步改（兩邊邏輯一樣，檔頭註解也互相指著對方）。

# =====================================================================================
# 15. 被系統擋住時
# =====================================================================================
# 【Windows 安全性擋掉 bat / 程式】
#   設定 → Windows 安全性 → 病毒與威脅防護 → 管理設定 → 排除項目 → 新增排除項目 → 選程式資料夾
#   （英文介面：Settings → Windows Security → Virus & threat protection → Manage settings → Exclusions）
#   update.ps1 會從網路下載檔案再覆蓋程式資料夾，防毒軟體有可能因此攔截（這是推測，沒在實機遇過）；
#   真的被擋的話，把程式資料夾加進排除項目就能解。
#
# 【macOS 擋掉 .command（來自網路的檔案會被「隔離」）】
#   1. 開「終端機」（Terminal）
#   2. 輸入  xattr -d com.apple.quarantine   最後留一個空格，先不要按 Enter
#   3. 把 .command 檔從 Finder 拖進終端機視窗，路徑會自動填上，按 Enter
#   4. 輸入  chmod +x   一樣空格結尾，拖入檔案，按 Enter
#   5. 現在雙擊 .command 就能執行
#
# 【要最新的 Python】python.org 下載；安裝時勾「Add python.exe to PATH」。
#   setup.bat 用 winget 裝的是 3.12；winget 不能用（舊版 Windows 10）時會提示去 python.org 手動裝。

# =====================================================================================
# 16. 常見錯誤與解法
# =====================================================================================
# 畫面 / 症狀                                           原因                              解法
# ---------------------------------------------------  --------------------------------  ---------------------------------
# 'xxx' is not recognized as an internal or external   bat 裡有中文（UTF-8）被 Big5 讀成   bat 全部改成英文、純 ASCII
#   command（xxx 是一段怪字）                           亂碼，亂碼被當成指令
# 雙擊後視窗一閃就關                                    少了 pause，錯誤訊息看不到        在 cmd 裡執行 bat 看訊息；
#                                                                                         出錯分支加 pause
# 'update.bat' is not recognized（在 cmd 裡手動測）      cmd 不從目前資料夾找程式          用完整路徑或 .\update.bat
# goto 找不到標籤 / 指令怪怪的                          bat 是 LF 換行                    轉成 CRLF（第 2 節）
# Python was not found / 套件沒裝                       新裝的 Python 要新開視窗          關掉視窗，再按一次 setup.bat
# shop.db is in use. Please close the program first     程式還開著，shop.db 被佔用        關掉程式，再按 update.bat
# WARNING: local\shop.db was not found.                  資料庫不在 local\ 裡             回答 N，去找 shop.db 在哪、放進 local\；
#                                                                                       全新電腦才回答 Y
# Update did not finish: Access to the path … is denied 資料夾裡有檔案被佔用（可能是程式、   關掉相關視窗再試；已自動還原，
#                                                       開著的資料夾視窗、防毒掃描）        可以安心重按
# Update did not finish: … (下載相關)                   沒網路 / GitHub 暫時連不上         連上網路再試
# 剛推上 main 就更新，拿到舊版                            GitHub 的 zip 有幾分鐘快取        等幾分鐘再按
# The new version has no update.bat …                    推上 main 的版本漏了更新器         補上 update.bat / update.ps1 再推
# 更新後 Word 輸出路徑變回預設                           local_config.json 沒在 local\      放到 local\local_config.json
# 更新後程式打不開                                       新版本身有 bug                     手動還原：關程式 → 刪掉外面
#                                                                                         除 previous 以外的東西 → 把 previous\
#                                                                                         裡面全部搬回外面
# 合併後按更新，merge\ 裡的檔案不見了                    merge\ 會被搬進 previous\          去 previous\merge\ 拿回來

# =====================================================================================
# 17. 改這些腳本之前的檢查清單
# =====================================================================================
#   □ .bat / .ps1 裡有沒有中文？（只能 ASCII）    檢查：  grep -nP '[^\x00-\x7F]' update.bat scripts/update.ps1
#   □ .bat 是 CRLF 嗎？                           檢查：  file update.bat
#   □ update.bat 的最後一個指令還是「單獨一行 + & exit /b」嗎？（第 9 節）
#   □ 新增的使用者資料是不是放進 local\ 了？（不是的話更新會被蓋掉）
#   □ requirements.txt 新增套件 → start.bat 的 import 檢查有沒有同步加？
#   □ 新版一定要帶 update.bat、scripts/update.ps1 一起推（update.ps1 會檢查，缺了拒絕更新）
#   □ 想改 update.ps1 的位置 / 檔名 → 同時改 update.bat 的 copy 那行、update.ps1 的 $must 檢查；
#     而且舅舅電腦裝了更新器之後就不能再搬了：當次更新跑的是他電腦上的舊更新器，它會去新版 zip 的
#     「舊位置」找 update.ps1，找不到就拒絕更新，只能到現場手動換一次（資料夾結構同理，見下一條）。
#   □ 在「假舅舅電腦」跑過成功 + 失敗還原（第 11 節）？
#   □ 改了 update.ps1 的流程 → scripts/update.command 有沒有同步？（第 14 節）
#   □ .command 是 LF 嗎？git 裡是可執行嗎？  檢查：  git ls-files -s scripts/*.command  → 要顯示 100755
#     （.gitattributes 已設 *.command text eol=lf；新增 .command 要自己 git update-index --chmod=+x）
#   □ 推上 main？（舅舅下次按更新就拿到；沒要給他的改動先別推）
#   □ 如果改了 local\ 以外的資料夾結構 → 舅舅電腦上舊的 update.ps1 要能看懂新的 zip：
#     update.ps1 現在寫死「zip 裡找 <任意資料夾>\HardwareStoreSalesSystem\（要有 main.py）」，
#     改了這個結構 = 他那邊的舊更新器會失敗，只能再手動部署一次。
