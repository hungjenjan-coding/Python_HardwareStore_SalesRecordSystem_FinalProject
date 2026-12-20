"""
list_companies.py —— 在黑視窗印出 shop.db 裡所有公司的：編號、名稱、地址、結算日

用法（平常雙擊 list_companies.bat 就好）：
    python scripts/list_companies.py              讀 local/shop.db
    python scripts/list_companies.py 某個.db      讀指定的資料庫（測試用）

純唯讀：用 SQLite 的 mode=ro 開啟，就算程式寫錯也寫不進去，不會改到資料庫。
只用 Python 標準函式庫，不需要先執行 setup.bat。
"""

import sqlite3
import sys
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent                      # scripts/
DEFAULT_DB = HERE.parent / "local" / "shop.db"              # 跟 app/paths.py 的 DB_PATH 同一個位置

HEADERS = ("公司編號", "公司名稱", "地址", "結算日")


def settle_text(day):
    """settle_day 轉成人看得懂的文字：0 = 月底，其他 = 每月幾號。"""
    if day == 0:
        return "月底"
    return f"每月{day}號"


def display_width(s):
    """字串在黑視窗佔幾格：中日韓全形字佔 2 格，其他佔 1 格（為了讓欄位對齊）。"""
    return sum(2 if unicodedata.east_asian_width(c) in ("W", "F") else 1 for c in s)


def pad(s, width):
    """在字串右邊補空白到 width 格寬（用顯示寬度算，不是字數）。"""
    return s + " " * (width - display_width(s))


def load_companies(db_path):
    """
    唯讀讀出所有公司。
    輸出: [(company_id, name, address, settle_day), ...]，依公司編號排序。
    """
    # 用 URI 的 mode=ro 唯讀開啟；as_uri() 會幫路徑裡的中文、空白做編碼
    conn = sqlite3.connect(db_path.as_uri() + "?mode=ro", uri=True)
    try:
        return conn.execute(
            "SELECT company_id, name, address, settle_day FROM companies"
        ).fetchall()
    finally:
        conn.close()


def natural_key(company_id):
    """
    編號排序用：'2-3' 排在 '2-10' 前面（照數字比，不是照字元比）。
    編號裡的數字段轉成 int，非數字的部分維持文字。
    """
    parts = []
    for chunk in str(company_id).replace("-", " - ").split():
        parts.append((0, int(chunk), "") if chunk.isdigit() else (1, 0, chunk))
    return parts


def main():
    # 黑視窗的編碼萬一不是 UTF-8，無法顯示的字改印 ?，不要整個程式當掉
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")

    db_path = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else DEFAULT_DB

    if not db_path.is_file():
        print(f"找不到資料庫：{db_path}")
        print("請先開過一次主程式（會自動建立 local/shop.db），或把路徑當參數傳進來。")
        return 1

    try:
        rows = load_companies(db_path)
    except sqlite3.Error as e:
        print(f"讀取資料庫失敗：{e}")
        return 1

    print(f"資料庫：{db_path}（唯讀）")
    if not rows:
        print("目前沒有任何公司資料。")
        return 0

    rows.sort(key=lambda r: natural_key(r[0]))
    table = [(str(cid), name or "", addr or "", settle_text(day)) for cid, name, addr, day in rows]

    # 每一欄的寬度 = 該欄最寬的那一格
    widths = [max(display_width(line[i]) for line in [HEADERS] + table) for i in range(len(HEADERS))]

    def fmt(line):
        return "  ".join(pad(cell, w) for cell, w in zip(line, widths)).rstrip()

    print()
    print(fmt(HEADERS))
    print("-" * (sum(widths) + 2 * (len(widths) - 1)))
    for line in table:
        print(fmt(line))
    print()
    print(f"共 {len(table)} 家公司")
    return 0


if __name__ == "__main__":
    code = main()
    input("\n按 Enter 關閉視窗...")      # 雙擊執行時讓視窗停著，不然一閃就關了
    sys.exit(code)
