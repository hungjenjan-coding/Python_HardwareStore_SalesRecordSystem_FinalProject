import os
import sqlite3


# 固定放在這個檔案旁邊，不管從哪個資料夾執行都是同一個資料庫
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "shop.db")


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
    """
    conn = get_connection()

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

    conn.close()

def add_company(company):
    """
    新增一家公司。
    輸入: Company 物件
    輸出: 成功回傳 "Success"；編號已經存在回傳 "IntegrityError"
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


if __name__ == "__main__":
    conn = get_connection()
    print("連線成功", conn)
    conn.close()

    init_db()
    print("建表完成")