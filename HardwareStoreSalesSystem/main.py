# 程式入口：在這個檔案所在的資料夾執行 `python main.py`
#
# HardwareStoreSalesSystem/
# ├── main.py
# ├── shop.db                  ← 第一次執行時自動建立
# ├── requirements.txt
# ├── assets/                  ← 圖片、icon
# └── app/
#     ├── __init__.py
#     ├── paths.py
#     ├── models.py
#     ├── database.py
#     ├── printing/            ← 列印
#     └── ui/                  ← 每個視窗一組 .py + .ui
#         └── main_window.py   ← 主視窗（MainWindow）

import os
import sys

from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QApplication

from app.database import init_db
from app.paths import asset_path
from p_SalesRecord.Python_HardwareStore_SalesRecordSystem_FinalProject.HardwareStoreSalesSystem.app.ui.main_windowt import MyApp
from p_SalesRecord.Python_HardwareStore_SalesRecordSystem_FinalProject.HardwareStoreSalesSystem.app.ui.main_windowt import build_fallback_ui


def main():
    # 先確保資料表存在，視窗一打開就可以直接讀資料
    init_db()

    qt_app = QApplication([])

    icon_file = asset_path("icon.ico")
    if os.path.exists(icon_file):
        qt_app.setWindowIcon(QIcon(icon_file))

    ##test
    #window = MyApp(build_fallback_ui())

    #actual
    window = MyApp(qt_app)

    window.show()
    try:
        sys.exit(qt_app.exec())
    except SystemExit:
        print('window closed')


if __name__ == "__main__":
    main()


# ============================================================
# 目前還缺什麼（做完這些，python main.py 才跑得起來）
# ============================================================
#
# [必要] 1. app/database.py
#    main.py 第 23 行要 import 它，現在 app/ 裡還沒有這個檔案。
#    來源：SQLite_1/database.py（建表、新增、查詢）+ SQLite_2/d.py（修改、刪除）合併成一個。
#    搬進來時要改：
#      - 刪掉 sys.path.append(...) 那行，改成  from app.models import Company, Item, Quote
#      - 刪掉自己的 DB_PATH，改成  from app.paths import DB_PATH
#      - d.py 只是片段，沒有 import sqlite3，也沒有 get_connection，合併後才有
#
# [必要] 2. app/ui/main_window.py 和 app/ui/main_window.ui
#    main.py 第 25 行要 import MainWindow，現在 app/ui/ 裡只有 __init__.py。
#    .ui 在 Qt Designer 畫，.py 裡寫 class MainWindow(QMainWindow)，
#    用 uic.loadUi(ui_path("main_window.ui"), self) 載入，按鈕的處理函式寫在同一個 class。
#
# [選擇] 3. assets/icon.ico
#    沒有的話視窗用預設圖示，main.py 已經判斷過，不會當掉。
#    參考資料裡有一個可以先拿來用：reference/參考資料/l_pyqt6/icon.ico
#
# [之後] 4. app/printing/ 的內容
#    資料夾和 __init__.py 有了，但 function.py 還沒搬進來，main.py 也還沒用到。
#    等列印功能要接進視窗時再處理。
#
# [之後] 5. 輸入輸出規格第 3 節（函式規範）還沒定案
#    database.py 各函式的名稱、輸入、輸出要先跟組員講好，UI 那邊才知道怎麼呼叫。
#
# [之後] 6. 還沒驗證的事
#    - 整合後在這個資料夾執行 python main.py，確認視窗能開、資料能存進 shop.db
#    - 找一台沒有 Python 的電腦，完整跑一次 setup.bat -> start.bat
