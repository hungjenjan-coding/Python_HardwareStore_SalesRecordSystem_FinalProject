import os

# 專案最外層（main.py 所在的資料夾）的絕對路徑
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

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
