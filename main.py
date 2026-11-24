# ============================================================
# 最終交付的資料夾結構（整個資料夾交給別人，執行 python main.py 即可）
#
# HardwareStoreSalesSystem/
# ├── main.py                  ← 程式入口，只有這個檔案需要手動執行
# ├── shop.db                  ← 資料庫，第一次執行時自動建立
# ├── requirements.txt         ← 需要安裝的套件（如 PyQt6）
# ├── assets/                  ← 圖片、icon 等資源
# │   ├── icon.ico
# │   └── logo.png
# └── app/                     ← 所有程式碼，是一個 package（要有 __init__.py）
#     ├── __init__.py
#     ├── paths.py             ← 路徑統一從這裡拿
#     ├── models.py            ← Company / Item / Quote
#     ├── database.py          ← SQLite 存取
#     ├── printing/
#     │   ├── __init__.py
#     │   └── function.py      ← 列印
#     └── ui/
#         ├── __init__.py
#         └── main_window.py   ← PyQt6 視窗
#
# 注意：models.py、database.py 等目前還沒搬進 app/，
# 搬完之後下面的範例才跑得起來。
# ============================================================

# 規則：app 裡的檔案互相 import，一律從 "app." 開頭寫，不要用 sys.path.append
from app.database import init_db, add_company, get_all_companies
from app.models import Company
from app.paths import asset_path


def main():
    # 1. 啟動時先確保資料表存在（已存在會自動跳過，重複執行沒關係）
    init_db()

    # 2. 呼叫資料庫函式，跟平常寫 Python 一樣
    add_company(Company("2-3", "某某工業社", "台北市...", "100"))
    for c in get_all_companies():
        print(c.company_id, c.name)

    # 3. 要用圖片時，用 asset_path() 拿絕對路徑，
    #    不管別人在哪個資料夾下執行 main.py 都找得到
    print(asset_path("icon.ico"))

    # 4. 之後 PyQt6 視窗也是在這裡啟動，大概長這樣：
    #    from PyQt6.QtWidgets import QApplication
    #    from app.ui.main_window import MainWindow
    #    app = QApplication(sys.argv)
    #    window = MainWindow()
    #    window.show()
    #    sys.exit(app.exec())


# 只有直接執行 main.py 才會跑 main()，被別的檔案 import 時不會自動執行
if __name__ == "__main__":
    main()
