# 程式入口：在這個檔案所在的資料夾執行 `python main.py`
#
# HardwareStoreSalesSystem/
# ├── main.py
# ├── requirements.txt
# ├── start.bat / setup.bat / update.bat   ← 雙擊啟動 / 新電腦安裝 / 更新（update.bat 會呼叫 scripts/update.ps1）
# ├── scripts/update.ps1       ← update.bat 呼叫的更新程式（不用跟 main.py 同級，只有 update.bat 要）
# ├── 使用說明.txt             ← 給舅舅看的操作說明
# ├── local/                   ← 這台電腦自己的資料（不進 git，update.bat 更新時整個保留）
# │   ├── shop.db              ← 第一次執行時自動建立
# │   ├── backup/              ← 資料庫備份（app/backup.py，開程式時自動備份，保留 7 天）
# │   └── local_config.json    ← 本機設定（可有可無，範例見 local_config.example.json）
# ├── merge/                   ← 合併兩台電腦的 shop.db（合併.bat、merge.py）
# ├── notes/                   ← 開發用小抄；macOS 用的 setup / start / update.command 也放這裡
#                                （Mac 要用時複製到 main.py 旁邊）
# └── app/
#     ├── assets/              ← 圖片、icon、模板
#     ├── __init__.py
#     ├── paths.py             ← 所有路徑都從這拿
#     ├── models.py
#     ├── database.py
#     ├── print.py             ← 請款單、地址標籤
#     ├── backup.py            ← 開程式時備份資料庫
#     └── ui/                  ← 三個分頁共用一個 userinterface.ui，每頁一個 .py
#         ├── mainwindow.py    ← 主視窗（MyApp）
#         └── add_page.py、search_page.py、company_page.py、source_dialog.py、scaling.py

import os
import sys

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QApplication

from app.backup import backup_database
from app.database import init_db
from app.paths import asset_path
from app.ui.mainwindow import MyApp

# 在我的電腦上的main的位置
# C:\Users\hzlio\Desktop\p_SalesRecord\Python_HardwareStore_SalesRecordSystem_FinalProject\HardwareStoreSalesSystem

def main():
    print('main.py main()')
    # 開程式前先備份資料庫（保留 7 天），要在 init_db 之前，備份到的才是還沒動過的樣子
    backup_database()

    # 先確保資料表存在，視窗一打開就可以直接讀資料
    init_db()

    # 強制亮色：Windows 開深色模式時，Qt 會跟著變暗，字會很難看清楚
    # 這個 flag 要在 QApplication 建立之前加（Qt 6.5+ 才有 colorScheme API）
    sys.argv.append("-platform")
    sys.argv.append("windows:darkmode=0")
    qt_app = QApplication(sys.argv)
    qt_app.setStyle("Fusion")
    try:
        qt_app.styleHints().setColorScheme(Qt.ColorScheme.Light)
    except AttributeError:
        pass

    icon_file = asset_path("icon.ico")
    if os.path.exists(icon_file):
        qt_app.setWindowIcon(QIcon(icon_file))

    
    window = MyApp()
    window.show()
    try:
        sys.exit(qt_app.exec())
    except SystemExit:
        print('window closed')


if __name__ == "__main__":
    main()


