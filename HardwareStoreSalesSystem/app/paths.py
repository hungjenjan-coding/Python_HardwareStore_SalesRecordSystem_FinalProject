import os

# 專案最外層（main.py 所在的資料夾）的絕對路徑
# dirname是拿掉路徑的最後一段
# abspath是計算此檔案的絕對路徑
# 所以BASE_DIR是此檔案的上兩層，也就是C:xxxx\\xxx\\x\\HardwareStoreSalesSystem
# 如果這個檔案要動層次，這行要改
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# join的作用是連結路徑的字串，並自動判斷連接字元是哪個
# 因為apple系統是C:xxx/xxx/xx，microsoft是C:xxxx\\xx\\xx\\xx

ASSETS_DIR = os.path.join(BASE_DIR, "assets")
UI_DIR = os.path.join(BASE_DIR, "app", "ui")
DB_PATH = os.path.join(BASE_DIR, "shop.db")


def asset_path(filename):
    """
    取得 assets/ 裡某個資源檔的絕對路徑。
    輸入: 檔名，如 "icon.ico"
    輸出: 絕對路徑字串
    """
    return os.path.join(ASSETS_DIR, filename)


def ui_path(filename):
    """
    取得 app/ui/ 裡某個 .ui 檔的絕對路徑。
    輸入: 檔名，如 "main_window.ui"
    輸出: 絕對路徑字串
    """
    return os.path.join(UI_DIR, filename)
