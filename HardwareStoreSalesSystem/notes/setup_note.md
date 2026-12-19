windows 安全管理擋，-> 設定 -> windows security -> virus and threat protection -> manage access -> exclusion -> add -> desired folder

MACos系統擋，開啟「終端機」（Terminal）。
輸入下面這段，最後留一個空格，先不要按 Enter：
xattr -d com.apple.quarantine
把你的 .command 檔案從 Finder 拖進終端機視窗，路徑會自動填上。
按 Enter。
再輸入下面這段，一樣拖入檔案後按 Enter：
chmod +x
現在雙擊 .command 檔案，應該就能執行了。

要下載最新的python

==================== 更新（update.bat）====================
給使用者（舅舅）：要更新時，先關掉程式，雙擊 update.bat（需要網路），照畫面按 Y，跑完再開 start.bat。平常不要按。

它做的事（邏輯在 update.ps1；update.bat 會先複製一份到暫存再執行，因為更新時這兩個檔自己也會被換掉）：
1. 從 GitHub 下載 main 分支的 ZIP（所以「推上 main」= 「下次他按更新就拿到」，沒要更新的東西別推）
2. 刪掉舊的 previous\，把資料夾裡「所有東西」搬進 previous\（previous 永遠只有上一版，不會巢狀）
3. 把新版整包放到外面（外面 = 你的最新版）
4. 把他自己的資料（整個 local\：shop.db、backup\、local_config.json）從 previous\ 複製回外面
5. pip install -r requirements.txt
中途失敗會自動還原舊版（但舊的 previous 此時已被刪掉）。
新版 ZIP 裡沒有 update.bat / update.ps1 的話會拒絕更新，避免他之後再也不能更新。

注意：
- 只有 local\ 會保留。以後新增任何「使用者自己的資料」都放進 local\（路徑從 app/paths.py 拿），更新器就不用改。
- merge\ 不在保留範圍：要合併時，合併完要把產生的 shop.db 拿出來放進 local\ 之後才能按更新（merge\ 裡放的 .db 更新時會被搬進 previous\）。
- update.bat / update.ps1 要維持純英文（ASCII）；update.bat 要維持 CRLF（.gitattributes 已設定）。
- 他電腦上若有人手改程式碼，更新後會被蓋掉（舊版在 previous\ 可以對照）。「只有這台電腦才需要」的設定請寫在 local_config.json。

==================== 本機設定 local_config.json ====================
放在 local\ 資料夾（local\local_config.json），不進 git、更新時會保留。沒有這個檔就用預設值。範例見 local_config.example.json。
目前只有一個欄位：
  "export_dir"：Word 輸出資料夾。預設是「文件\HardwareStore匯出」。
                可寫 "~/Desktop"（~ 會換成目前使用者的資料夾，換電腦、換使用者名稱都不用改），
                也可寫 %USERPROFILE% 這類環境變數。路徑不能用（例如換電腦後磁碟機不存在）會自動退回預設值。
                注意：桌面如果被 OneDrive 接管，真正的桌面是 ~/OneDrive/Desktop，要寫那個。
要加新的本機設定：在 app/paths.py 的 _LOCAL_CONFIG.get("欄位名") 讀，並在這裡補說明。

==================== 第一次部署到舅舅電腦 ====================
他現在的版本沒有 update.bat，所以第一次要手動：
1. 先看他現在手改了什麼（目前只知道 Word 輸出改到桌面）
2. 整個資料夾換成新版
3. 把他舊的 shop.db 放進新版的 local\shop.db，舊的 assets\backup\ 放進 local\backup\；再建 local\local_config.json，內容 {"export_dir": "~/Desktop"}
之後就能用 update.bat 更新。
