# 程式入口：在這個檔案所在的資料夾執行 `python main.py`
#
# HardwareStoreSalesSystem/
# ├── main.py
# ├── requirements.txt
# ├── start.bat / setup.bat / update.bat   ← 雙擊啟動 / 新電腦安裝 / 更新
# ├── local/                   ← 這台電腦自己的資料（不進 git，update.bat 更新時整個保留）
# │   ├── shop.db              ← 第一次執行時自動建立
# │   ├── backup/              ← 資料庫備份（app/backup.py，開程式時自動備份，保留 7 天）
# │   └── local_config.json    ← 本機設定（可有可無，範例見 local_config.example.json）
# └── app/
#     ├── assets/              ← 圖片、icon、模板
#     ├── __init__.py
#     ├── paths.py
#     ├── models.py
#     ├── database.py
#     ├── printing/            ← 列印
#     └── ui/                  ← 每個視窗一組 .py + .ui
#         └── main_window.py   ← 主視窗（MainWindow）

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


