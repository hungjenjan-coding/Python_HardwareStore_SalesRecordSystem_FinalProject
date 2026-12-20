import json
import os

# 專案最外層（main.py 所在的資料夾）的絕對路徑
# dirname是拿掉路徑的最後一段
# abspath是計算此檔案的絕對路徑
# 所以BASE_DIR是此檔案的上兩層，也就是C:xxxx\\xxx\\x\\HardwareStoreSalesSystem
# 如果這個檔案要動層次，這行要改
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# join的作用是連結路徑的字串，並自動判斷連接字元是哪個
# 因為apple系統是C:xxx/xxx/xx，microsoft是C:xxxx\\xx\\xx\\xx

# 程式本體用的靜態資源（圖片、icon、Word 模板）：app/assets/，進 git，更新時會被新版蓋掉
ASSETS_DIR = os.path.join(BASE_DIR, "app", "assets")
UI_DIR = os.path.join(BASE_DIR, "app", "ui")
INVOICE_TEMPLATE_DIR = os.path.join(ASSETS_DIR, "請款單模板.docx")
LABEL_TEMPLATE_DIR = os.path.join(ASSETS_DIR, "標籤模板.docx")

# 「這台電腦自己的資料」全部放 local/：資料庫、備份、本機設定。
# 不進 git；update.bat 更新時整個 local/ 會原封不動留下來。
# 新增任何使用者自己的資料檔，一律放進 local/，這樣更新器不用改。
LOCAL_DIR = os.path.join(BASE_DIR, "local")
DB_PATH = os.path.join(LOCAL_DIR, "shop.db")
BACKUP_DIR = os.path.join(LOCAL_DIR, "backup")   # 資料庫備份（app/backup.py 用），資料夾第一次備份時才建
LOCAL_CONFIG_PATH = os.path.join(LOCAL_DIR, "local_config.json")

# sqlite 只會建檔案，不會建資料夾，所以 local/ 要先確保存在
os.makedirs(LOCAL_DIR, exist_ok=True)

# ============================================================
# 本機設定檔 local/local_config.json（不進 git，update.bat 更新時會保留）
# 「只有這台電腦才需要」的設定寫在這裡，不要去改程式碼，不然更新後會被蓋掉。
# 沒有這個檔、或檔案壞掉，就全部用下面的預設值。範例見 local_config.example.json。
#
# 目前支援的欄位：
#   "export_dir"：Word 輸出資料夾。可寫 "~/Desktop"（~ 會換成目前使用者的資料夾，
#                 所以換電腦、換使用者名稱也不用改），也可寫 %USERPROFILE% 之類的環境變數。
# ============================================================
DEFAULT_EXPORT_DIR = os.path.join(os.path.expanduser("~"), "Documents", "HardwareStore匯出")


def _load_local_config():
    """讀 local_config.json。輸出: dict；檔案不存在或格式壞掉都回傳空 dict（用預設值）。"""
    try:
        with open(LOCAL_CONFIG_PATH, encoding="utf-8-sig") as f:   # utf-8-sig：容許記事本存檔帶的 BOM
            data = json.load(f)
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as e:
        print("local_config.json 讀取失敗，改用預設值：", e)
        return {}
    return data if isinstance(data, dict) else {}


def _resolve_dir(value, default):
    """
    把設定檔裡的資料夾字串變成可用的路徑，並確保資料夾存在。
    設定值空白、或建不起來（例如換電腦後那個路徑不存在）就退回 default。
    """
    if isinstance(value, str) and value.strip():
        path = os.path.expandvars(os.path.expanduser(value.strip()))
        try:
            os.makedirs(path, exist_ok=True)
            print('local_config.json 的資料夾成功使用')
            return path
        except OSError as e:
            print("local_config.json 的資料夾無法使用，改用預設值：", path, e)
    os.makedirs(default, exist_ok=True)
    return default


_LOCAL_CONFIG = _load_local_config()

# 確保export位置存在（設定檔沒寫或不能用就用預設的「文件\HardwareStore匯出」）
EXPORT_DIR = _resolve_dir(_LOCAL_CONFIG.get("export_dir"), DEFAULT_EXPORT_DIR)

def asset_path(filename):
    """
    取得 app/assets/ 裡某個資源檔的絕對路徑。
    輸入: 檔名，如 "icon.ico"
    輸出: 絕對路徑字串
    """
    print('paths.py asset_path()')
    return os.path.join(ASSETS_DIR, filename)


def ui_path(filename):
    """
    取得 app/ui/ 裡某個 .ui 檔的絕對路徑。
    輸入: 檔名，如 "userinterface.ui"
    輸出: 絕對路徑字串
    """
    print('paths.py ui_path()')
    return os.path.join(UI_DIR, filename)


# ============================================================
# 給組員：自己的程式放進 app/ 之後，要怎麼改才能整合、才跑得起來
# ============================================================
#
# 1. 檔案放哪裡
#    資料庫函式   -> app/database.py
#    class        -> app/models.py（Company / Item / Quote，已經在了）
#    視窗         -> app/ui/ 底下，每個視窗一組 xxx.py + xxx.ui
#    列印         -> app/print.py
#    圖片、icon   -> app/assets/
#    新增子資料夾時，裡面一定要放一個空的 __init__.py，不然 import 不到。
#    資料夾和檔名用英文，不要有空格或 -，也不要跟內建套件同名（例如 sqlite3.py）。
#
# 2. import 一律從 app. 開頭，並且刪掉所有 sys.path.append / sys.path.insert
#      舊：sys.path.append(os.path.join(_HERE, "..", "reference"))
#          from models import Company, Item, Quote
#      新：from app.models import Company, Item, Quote
#      別的檔案也一樣：from app.database import add_company
#                      from app.ui.mainwindow import MyApp
#
# 3. 路徑一律從 paths.py 拿，不要自己寫 "shop.db"、".\\icon.ico" 這種相對路徑
#    （相對路徑會看「在哪個資料夾執行」，換個地方執行就找不到檔案）
#      舊：DB_PATH = os.path.join(_HERE, "shop.db")
#      新：from app.paths import DB_PATH
#
#      舊：UIPATH = ".\\practice.ui"
#          uic.loadUi(UIPATH, self)
#      新：from app.paths import ui_path
#          uic.loadUi(ui_path("userinterface.ui"), self)
#
#      舊：ICONPATH = ".\\icon.ico"
#      新：from app.paths import asset_path
#          QIcon(asset_path("icon.ico"))
#
# 4. 不要在檔案最外層放會直接執行的東西
#    QApplication 只在 main.py 建立一次，視窗檔裡只定義 class，不要自己建 QApplication、
#    不要在最外層 init_db() 或 print()。測試用的程式請包在 if __name__ == "__main__": 裡，
#    這樣被別的檔案 import 時不會自動跑。
#
# 5. 單獨測試自己的檔案，改成在最外層資料夾（main.py 旁邊）用 -m 的方式執行
#      對：python -m app.database
#      錯：cd app 再 python database.py
#    因為 from app.models ... 要從最外層才找得到 app，從 app 資料夾裡面執行會報
#    ModuleNotFoundError。
#
# 6. import 的方向不要繞圈：ui -> database -> models
#    database.py 不要 import 任何 app.ui 的東西，不然會互相 import、當掉。
#
# 7. 整合後的最終測試：在最外層資料夾執行 python main.py，視窗能開、能存資料才算完成。
#
# ============================================================
# 補充：為什麼 import 要這樣寫
# ============================================================
#
# A. from app.models import ... 的 app 是從「入口檔所在的資料夾」開始找的，
#    跟 database.py 自己放在哪、是誰 import 它都沒有關係。
#    python main.py 時，起點是最外層資料夾，所以 app/ 裡每個檔案互相 import，
#    都從 app. 開頭寫，寫法一致。
#    寫成 from models import ... 的話，起點裡沒有 models.py，會找不到。
#
# B. 不要用相對 import（from .models import ...）。
#    它的 . 代表「跟我同一個 package」，Python 要知道檔案屬於哪個 package 才看得懂。
#    被 import 進來或用 python -m app.xxx 執行時沒問題；
#    但用 python app/xxx.py 直接執行（包含在 VS Code 按 Run），檔案不屬於任何 package，
#    會報 ImportError: attempted relative import with no known parent package。
#    所以統一用 app.xxx 絕對寫法，執行方式也統一：python main.py 或 python -m app.xxx。
