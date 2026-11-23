import os

# 專案最外層（main.py 所在的資料夾）的絕對路徑
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

ASSETS_DIR = os.path.join(BASE_DIR, "assets")
DB_PATH = os.path.join(BASE_DIR, "shop.db")


def asset_path(filename):
    """
    取得 assets/ 裡某個資源檔的絕對路徑。
    輸入: 檔名，如 "icon.ico"
    輸出: 絕對路徑字串
    """
    return os.path.join(ASSETS_DIR, filename)
