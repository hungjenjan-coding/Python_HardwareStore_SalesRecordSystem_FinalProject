# 注意：這是舊版。正式版已經和 SQLite_2/d.py 合併成 HardwareStoreSalesSystem/app/database.py，
# 之後要改資料庫函式請改那一份，這個檔案只留著當紀錄。

import os
import sys
import sqlite3

_HERE = os.path.dirname(os.path.abspath(__file__))

# models.py 目前放在 reference/ 資料夾，先把那裡加進搜尋路徑才 import 得到
# 之後組長如果把 models.py 移到別的地方，改這一行就好
sys.path.append(os.path.join(_HERE, "..", "reference"))
from models import Company, Item, Quote

# 固定放在這個檔案旁邊，不管從哪個資料夾執行都是同一個資料庫
DB_PATH = os.path.join(_HERE, "shop.db")

# 店裡常用的品名（組長整理的清單），第一次建資料庫時先放進下拉選單
# 「銑」音同「顯」，但店裡都念「洗」
DEFAULT_CATALOG_ITEMS = (
    "高速鋼鋸片", "鎢鋼鋸片", "鋼丸鋸", "立銑刀", "丸刀",
    "焊刃側銑刀", "磨利", "運費", "稅金",
)


def get_connection():
    """
    開啟資料庫連線。
    輸出: sqlite3 連線物件，用完要記得 close()
    """
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    """
    建立專案需要的 4 張表。表已經存在就跳過，所以重複執行也沒關係。
    品名清單是空的時候（第一次建表），會順便放入 DEFAULT_CATALOG_ITEMS。
    """
    conn = get_connection()
    try:
        _create_tables(conn)
        _fill_default_catalog(conn)
        conn.commit()
    finally:
        conn.close()


def _create_tables(conn):
    """init_db 用的：實際下 CREATE TABLE。拆出來是為了讓 init_db 能用 try/finally 確保連線關閉。"""
    # company_id 是舅舅自己給的編號（如 "2-3"）
    # 加 NOT NULL 是因為 SQLite 的非整數主鍵預設允許空值
    conn.execute("""
        CREATE TABLE IF NOT EXISTS companies (
            company_id TEXT PRIMARY KEY NOT NULL,
            name       TEXT NOT NULL,
            address    TEXT,
            zip_code   TEXT
        )
    """)

    # 每一張銷貨單的表頭：哪家公司、哪一天
    conn.execute("""
        CREATE TABLE IF NOT EXISTS sales_orders (
            order_id   INTEGER PRIMARY KEY AUTOINCREMENT,
            company_id TEXT NOT NULL,
            order_date TEXT NOT NULL,  -- 'YYYY-MM-DD'
            FOREIGN KEY (company_id) REFERENCES companies(company_id)
        )
    """)

    # 單裡的每一個品項；item_name 為 '稅' 的那一列代表這張單的稅額
    conn.execute("""
        CREATE TABLE IF NOT EXISTS order_items (
            item_id        INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id       INTEGER NOT NULL,
            item_name      TEXT NOT NULL,
            outer_diameter REAL,     -- 外徑
            thickness      REAL,     -- 厚度
            angle          REAL,     -- 角度
            inner_diameter REAL,     -- 內徑
            teeth          INTEGER,  -- 齒數
            quantity       INTEGER NOT NULL DEFAULT 1,
            unit_price     INTEGER NOT NULL,
            amount         INTEGER NOT NULL,
            note           TEXT,
            FOREIGN KEY (order_id) REFERENCES sales_orders(order_id)
        )
    """)

    # 常用品名清單，給下拉選單用
    conn.execute("""
        CREATE TABLE IF NOT EXISTS item_catalog (
            item_name TEXT PRIMARY KEY NOT NULL
        )
    """)


def _fill_default_catalog(conn):
    """
    init_db 用的：品名清單是空的才放入預設品名。
    只在空的時候放，是因為 init_db 每次開程式都會跑，
    不這樣判斷的話，舅舅之後從清單拿掉的品名下次開程式又會跑回來。
    """
    count = conn.execute("SELECT COUNT(*) FROM item_catalog").fetchone()[0]
    if count == 0:
        conn.executemany(
            "INSERT INTO item_catalog (item_name) VALUES (?)",
            [(name,) for name in DEFAULT_CATALOG_ITEMS]
        )

def add_company(company):
    """
    新增一家公司。
    輸入: Company 物件
    輸出: 成功回傳 "Success"；編號已經存在、或編號/名稱是 None 回傳 "IntegrityError"
          （兩種都是 IntegrityError 分不出來，UI 送出前最好先檢查名稱有沒有填）
    """
    conn = get_connection()
    try:
        conn.execute(
            "INSERT INTO companies (company_id, name, address, zip_code) VALUES (?, ?, ?, ?)",
            (company.company_id, company.name, company.address, company.zip_code)
        )
        conn.commit()
        return "Success"
    except sqlite3.IntegrityError:
        return "IntegrityError"
    finally:
        conn.close()


def add_quote(quote):
    """
    新增一張銷貨單（含裡面所有品項）。
    輸入: Quote 物件，items 裡放 Item 物件
    輸出: 成功回傳 "Success"，並把 quote.order_id 和每個 item.item_id 補上；
          公司編號不存在、或必填欄位是 None 時回傳 "IntegrityError"，整張單都不會寫入
    """
    conn = get_connection()
    try:
        cur = conn.execute(
            "INSERT INTO sales_orders (company_id, order_date) VALUES (?, ?)",
            (quote.company_id, quote.order_date)
        )
        order_id = cur.lastrowid

        item_ids = []
        for item in quote.items:
            cur = conn.execute(
                """INSERT INTO order_items
                   (order_id, item_name, outer_diameter, thickness, angle,
                    inner_diameter, teeth, quantity, unit_price, amount, note)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (order_id, item.item_name, item.outer_diameter, item.thickness,
                 item.angle, item.inner_diameter, item.teeth, item.quantity,
                 item.unit_price, item.amount, item.note)
            )
            item_ids.append(cur.lastrowid)

        # 全部寫完才 commit，中途出錯就整張單都不寫
        conn.commit()

        # 確定成功之後才把 id 填回物件，失敗時物件維持原樣
        quote.order_id = order_id
        for item, item_id in zip(quote.items, item_ids):
            item.item_id = item_id
        return "Success"
    except sqlite3.IntegrityError:
        conn.rollback()
        return "IntegrityError"
    finally:
        conn.close()


def add_catalog_item(item_name):
    """
    新增一個常用品名（給下拉選單用）。
    輸入: 品名字串，如 "HSS 鋸片"
    輸出: 成功回傳 "Success"；品名已經存在回傳 "IntegrityError"
    """
    conn = get_connection()
    try:
        conn.execute(
            "INSERT INTO item_catalog (item_name) VALUES (?)",
            (item_name,)   # 逗號不能少，不然會被當成一個一個字元
        )
        conn.commit()
        return "Success"
    except sqlite3.IntegrityError:
        return "IntegrityError"
    finally:
        conn.close()


# ---------- 查詢 ----------

def get_company(company_id):
    """
    用編號查一家公司。
    輸入: 公司編號字串，如 "2-3"
    輸出: Company 物件；查不到回傳 None
    """
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT company_id, name, address, zip_code FROM companies WHERE company_id = ?",
            (company_id,)
        ).fetchone()
        if row is None:
            return None
        return Company(*row)
    finally:
        conn.close()


def get_all_companies():
    """
    列出所有公司（照編號排序）。
    輸出: Company 物件的 list；沒有資料就是空 list
    """
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT company_id, name, address, zip_code FROM companies ORDER BY company_id"
        ).fetchall()
        return [Company(*row) for row in rows]
    finally:
        conn.close()


def _get_items(conn, order_id):
    """內部用：讀出某張單的所有品項，照輸入順序排。"""
    rows = conn.execute(
        """SELECT item_name, quantity, unit_price, amount,
                  outer_diameter, thickness, angle, inner_diameter, teeth,
                  COALESCE(note, ''), item_id
           FROM order_items WHERE order_id = ? ORDER BY item_id""",
        (order_id,)
    ).fetchall()
    # 欄位順序跟 Item.__init__ 的參數順序一樣，所以可以直接 *row 展開
    # note 沒填時資料庫是 NULL，用 COALESCE 換成 ""，跟 Item 的預設值一致
    return [Item(*row) for row in rows]


# 查銷貨單時要拿的欄位；公司名稱用子查詢順便帶出來，
# 不用 JOIN 是因為 _fetch_quotes 的 where 條件直接寫 company_id，JOIN 之後會不知道是哪張表的
_QUOTE_COLUMNS = ("company_id, order_date, order_id, "
                  "(SELECT name FROM companies WHERE companies.company_id = sales_orders.company_id)")


def _build_quote(conn, row):
    """內部用：把 _QUOTE_COLUMNS 查出來的一列加上品項，組成 Quote 物件（含公司名稱）。"""
    company_id, order_date, order_id, company_name = row
    quote = Quote(company_id, order_date, _get_items(conn, order_id), order_id)
    # 用設定屬性的方式補公司名稱，舊版 reference/models.py 的 Quote 沒有 company_name 參數也能用
    quote.company_name = company_name
    return quote


def get_quote(order_id):
    """
    用單號查一張銷貨單（含所有品項）。
    輸入: 單號 (int)
    輸出: Quote 物件，items 裡是 Item 物件，company_name 會帶好公司名稱；查不到回傳 None
    """
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT " + _QUOTE_COLUMNS + " FROM sales_orders WHERE order_id = ?",
            (order_id,)
        ).fetchone()
        if row is None:
            return None
        return _build_quote(conn, row)
    finally:
        conn.close()


def _fetch_quotes(where, params, start_date=None, end_date=None):
    """
    內部用：照條件撈出銷貨單，加上日期範圍，照日期由舊到新排好，組成 Quote list。
    where 是 WHERE 後面的條件字串，params 是對應的值。
    """
    sql = "SELECT " + _QUOTE_COLUMNS + " FROM sales_orders WHERE " + where
    params = list(params)
    # 日期是 'YYYY-MM-DD' 字串，字串比大小剛好等於日期先後
    if start_date is not None:
        sql += " AND order_date >= ?"
        params.append(start_date)
    if end_date is not None:
        sql += " AND order_date <= ?"
        params.append(end_date)
    sql += " ORDER BY order_date, order_id"

    conn = get_connection()
    try:
        rows = conn.execute(sql, params).fetchall()
        return [_build_quote(conn, row) for row in rows]
    finally:
        conn.close()


def get_quotes_by_company(company_id, start_date=None, end_date=None):
    """
    查某家公司的所有銷貨單，可以限定日期範圍（含頭尾）。
    輸入: 公司編號；start_date / end_date 是 'YYYY-MM-DD'，不給就是不限
    輸出: Quote 物件的 list，照日期由舊到新；沒有資料就是空 list
    """
    return _fetch_quotes("company_id = ?", [company_id], start_date, end_date)


def get_quotes_by_date(start_date=None, end_date=None):
    """
    查所有公司在某段期間的銷貨單（含頭尾）。
    輸入: start_date / end_date 是 'YYYY-MM-DD'，不給就是不限；兩個都不給 = 全部的單
    輸出: Quote 物件的 list，照日期由舊到新；沒有資料就是空 list
    """
    return _fetch_quotes("1 = 1", [], start_date, end_date)


def get_quotes_by_item(item_name, start_date=None, end_date=None):
    """
    查有賣過某個品名的銷貨單，可以限定日期範圍（含頭尾）。
    品名只要「包含」輸入的字就算，例如打 "鋸片" 會找到 "HSS 鋸片"。
    輸入: 品名（部分也可以）；start_date / end_date 是 'YYYY-MM-DD'，不給就是不限
    輸出: Quote 物件的 list，照日期由舊到新；每張單的 items 是整張單的所有品項，
          不只符合的那一項（介面要自己挑出來顯示）；沒有資料就是空 list
    """
    # % 和 _ 在 LIKE 裡是萬用字元，先跳脫掉，品名裡真的有這兩個字元時才不會亂配
    escaped = item_name.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    where = ("order_id IN (SELECT order_id FROM order_items "
             "WHERE item_name LIKE ? ESCAPE '\\')")
    return _fetch_quotes(where, ["%" + escaped + "%"], start_date, end_date)


def get_catalog_items():
    """
    列出所有常用品名（給下拉選單用，照字元編碼排序，中文不會照筆畫）。
    輸出: 品名字串的 list
    """
    conn = get_connection()
    try:
        rows = conn.execute("SELECT item_name FROM item_catalog ORDER BY item_name").fetchall()
        return [row[0] for row in rows]
    finally:
        conn.close()


if __name__ == "__main__":
    conn = get_connection()
    print("連線成功", conn)
    conn.close()

    init_db()
    print("建表完成")