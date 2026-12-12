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
