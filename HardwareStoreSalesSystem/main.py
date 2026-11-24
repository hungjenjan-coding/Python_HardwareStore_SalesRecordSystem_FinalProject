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
from app.ui.main_window import MainWindow


def main():
    # 先確保資料表存在，視窗一打開就可以直接讀資料
    init_db()

    qt_app = QApplication(sys.argv)

    icon_file = asset_path("icon.ico")
    if os.path.exists(icon_file):
        qt_app.setWindowIcon(QIcon(icon_file))

    window = MainWindow()
    window.show()

    sys.exit(qt_app.exec())


if __name__ == "__main__":
    main()
