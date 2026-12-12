"""
資料庫層：所有跟 SQLite 講話的函式都在這裡，外面的人只要呼叫函式，不用寫 SQL。
函式清單和用法見 app/函式簽名.py。

回傳值的約定（全部函式一致）：
    寫入類（新增 / 修改 / 刪除）回傳字串：
        "Success"         成功
        "IntegrityError"  違反資料庫限制（編號重複、必填欄位是 None、外鍵擋住…）
        "NotFound"        要修改 / 刪除的東西不存在
    查詢類：單筆查不到回傳 None，多筆查不到回傳空 list

幾個特別的欄位：
    companies.settle_day   每月幾號結算（1~31），0（MONTH_END）代表月底；對應 Company.settle_day
    order_items.source     這一項是加工還是庫存（SOURCE_PROCESS / SOURCE_STOCK），
                           稅金、運費存 NULL；對應 Item.source，給之後的數據分析用
    payments               收款紀錄（哪家公司、哪天、收了多少），用來算還欠多少

表結構改了（多了欄位）的話，舊的 shop.db 不會自己變，要刪掉讓 init_db() 重建，或手動 ALTER TABLE。

單獨執行：在 HardwareStoreSalesSystem/ 底下  python -m app.database  → 建表
"""

import sqlite3
from app.models import Company, Item, Quote
from app.paths import DB_PATH

# 公司的結算日期存 0 代表月底（每個月天數不同，不能直接存 31）
MONTH_END = 0

# 品項的來源（order_items.source）：加工 / 庫存；稅金、運費這種不算的存 None（NULL）
SOURCE_PROCESS = "加工"
SOURCE_STOCK = "庫存"

# 店裡常用的品名（組長整理的清單），第一次建資料庫時先放進下拉選單
# 「銑」音同「顯」，但店裡都念「洗」
DEFAULT_CATALOG_ITEMS = (
    "高速鋼鋸片", "鎢鋼鋸片", "鋼丸鋸", "立銑刀", "丸刀",
    "焊刃側銑刀", "磨利", "運費", "稅金",
)


# ============================================================
# 連線 / 建表
# ============================================================

def get_connection():
    """
    開啟資料庫連線（已開啟外鍵檢查）。
    輸出: sqlite3 連線物件，用完要記得 close()
    """
    print('database.py get_connection()')
    conn = sqlite3.connect(DB_PATH)
    # SQLite 預設不檢查外鍵，每個連線都要自己打開
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    """
    建立專案需要的 8 張表。表已經存在就跳過，所以重複執行也沒關係。
    品名清單是空的時候（第一次建表），會順便放入 DEFAULT_CATALOG_ITEMS。
    """
    print('database.py init_db()')
    conn = get_connection()
    try:
        _create_tables(conn)
        _fill_default_catalog(conn)
        conn.commit()
    finally:
        conn.close()


def _create_tables(conn):
    """init_db 用的：實際下 CREATE TABLE。拆出來是為了讓 init_db 能用 try/finally 確保連線關閉。"""
    print('database.py _create_tables()')
    # company_id 是舅舅自己給的編號（如 "2-3"）
    # 加 NOT NULL 是因為 SQLite 的非整數主鍵預設允許空值
    conn.execute("""
        CREATE TABLE IF NOT EXISTS companies (
            company_id TEXT PRIMARY KEY NOT NULL,
            name       TEXT NOT NULL,
            address    TEXT,
            zip_code   TEXT,
            -- 每月幾號結算（1~31），0 = 月底；請款單照這個切會計週期
            settle_day INTEGER NOT NULL DEFAULT 0 CHECK (settle_day BETWEEN 0 AND 31)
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

    # 單裡的每一個品項；品名含「稅」的那一列代表這張單的稅額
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
            -- 數量、金額都是整數（台幣不會有小數）
            quantity       INTEGER NOT NULL DEFAULT 1,
            unit_price     INTEGER NOT NULL,
            amount         INTEGER NOT NULL,
            note           TEXT,
            -- 加工 / 庫存（給數據分析用）；NULL = 不算（稅金、運費）
            source         TEXT CHECK (source IN ('加工', '庫存')),
            FOREIGN KEY (order_id) REFERENCES sales_orders(order_id)
        )
    """)

    # 常用品名清單，給下拉選單用
    conn.execute("""
        CREATE TABLE IF NOT EXISTS item_catalog (
            item_name TEXT PRIMARY KEY NOT NULL
        )
    """)

    # 待印標籤佇列：printed_at 是 NULL 代表還沒印
    conn.execute("""
        CREATE TABLE IF NOT EXISTS label_queue (
            queue_id   INTEGER PRIMARY KEY AUTOINCREMENT,
            company_id TEXT NOT NULL,
            created_at TEXT NOT NULL,
            printed_at TEXT,
            FOREIGN KEY (company_id) REFERENCES companies(company_id)
        )
    """)

    # 待印請款單佇列：搜尋頁按「匯出請款單」先放進來，累積後一次合併印在 A4 上
    # 只存公司和日期範圍，印的時候才去算金額，中間改了單印出來的也是最新的
    # printed_at 是 NULL 代表還沒印
    conn.execute("""
        CREATE TABLE IF NOT EXISTS invoice_queue (
            queue_id   INTEGER PRIMARY KEY AUTOINCREMENT,
            company_id TEXT NOT NULL,
            start_date TEXT NOT NULL,  -- 'YYYY-MM-DD'
            end_date   TEXT NOT NULL,  -- 'YYYY-MM-DD'
            created_at TEXT NOT NULL,
            printed_at TEXT,
            FOREIGN KEY (company_id) REFERENCES companies(company_id)
        )
    """)

    # 收款紀錄：公司付了多少錢。欠款 = 銷貨單金額總和 - 收款總和
    # 金額一定是正的；退款或打錯就刪掉那筆紀錄重記
    conn.execute("""
        CREATE TABLE IF NOT EXISTS payments (
            payment_id INTEGER PRIMARY KEY AUTOINCREMENT,
            company_id TEXT NOT NULL,
            pay_date   TEXT NOT NULL,  -- 'YYYY-MM-DD'
            amount     INTEGER NOT NULL CHECK (amount > 0),
            note       TEXT,
            FOREIGN KEY (company_id) REFERENCES companies(company_id)
        )
    """)

    # 雜項設定（目前只有貼紙下一個空格 next_label_cell）
    conn.execute("""
        CREATE TABLE IF NOT EXISTS settings (
            key   TEXT PRIMARY KEY NOT NULL,
            value TEXT
        )
    """)


def _fill_default_catalog(conn):
    """
    init_db 用的：品名清單是空的才放入預設品名。
    只在空的時候放，是因為 init_db 每次開程式都會跑，
    不這樣判斷的話，舅舅之後從清單拿掉的品名下次開程式又會跑回來。
    """
    print('database.py _fill_default_catalog()')
    count = conn.execute("SELECT COUNT(*) FROM item_catalog").fetchone()[0]
    if count == 0:
        conn.executemany(
            "INSERT INTO item_catalog (item_name) VALUES (?)",
            [(name,) for name in DEFAULT_CATALOG_ITEMS]
        )


# ============================================================
# 公司
# ============================================================

# 查公司時要拿的欄位，順序跟 Company.__init__ 的參數一樣，查出來的一列可以直接 Company(*row)
_COMPANY_COLUMNS = "company_id, name, address, zip_code, settle_day"


def add_company(company):
    """
    新增一家公司。
    輸入: Company 物件
    輸出: "Success"；編號已經存在、或編號/名稱是 None、
          或 settle_day 不在 0~31 回傳 "IntegrityError"
          （這幾種都是 IntegrityError 分不出來，UI 送出前最好先檢查）
    """
    print('database.py add_company()')
    conn = get_connection()
    try:
        conn.execute(
            "INSERT INTO companies (company_id, name, address, zip_code, settle_day) "
            "VALUES (?, ?, ?, ?, ?)",
            (company.company_id, company.name, company.address, company.zip_code,
             company.settle_day)
        )
        conn.commit()
        return "Success"
    except (sqlite3.IntegrityError, OverflowError):   # OverflowError：整數超過 SQLite 上限（約 9.2×10^18）
        return "IntegrityError"
    finally:
        conn.close()


def get_company(company_id):
    """
    用編號查一家公司（給「打公司編號 → 顯示公司名稱」用）。
    輸入: 公司編號字串，如 "2-3"
    輸出: Company 物件（含 company.settle_day）；查不到回傳 None
    """
    print('database.py get_company()')
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT " + _COMPANY_COLUMNS + " FROM companies WHERE company_id = ?",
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
    輸出: Company 物件的 list（含 settle_day）；沒有資料就是空 list
    注意: 編號是文字，"10-1" 會排在 "2-3" 前面（照字元比）
    """
    print('database.py get_all_companies()')
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT " + _COMPANY_COLUMNS + " FROM companies ORDER BY company_id"
        ).fetchall()
        return [Company(*row) for row in rows]
    finally:
        conn.close()


def get_companies_with_quotes(start_date=None, end_date=None):
    """
    列出在某段期間有銷貨單的公司（給「一次印這個月所有請款單 / 信封」用）。
    輸入: start_date / end_date 是 'YYYY-MM-DD'（含頭尾），不給就是不限
    輸出: Company 物件的 list，照編號排序；沒有就是空 list
    """
    print('database.py get_companies_with_quotes()')
    sql = ("SELECT " + _COMPANY_COLUMNS + " FROM companies "
           "WHERE company_id IN (SELECT company_id FROM sales_orders WHERE 1 = 1")
    params = []
    if start_date is not None:
        sql += " AND order_date >= ?"
        params.append(start_date)
    if end_date is not None:
        sql += " AND order_date <= ?"
        params.append(end_date)
    sql += ") ORDER BY company_id"

    conn = get_connection()
    try:
        return [Company(*row) for row in conn.execute(sql, params).fetchall()]
    finally:
        conn.close()


def update_company(company):
    """
    修改一家公司的資料（名稱、地址、郵遞區號、結算日期）。
    編號 company_id 不能改，因為銷貨單都是用它指向公司。
    輸入: Company 物件（company_id 用來找人，其他欄位是新的值）
    輸出: "Success"；編號不存在回傳 "NotFound"；
          name 是 None、settle_day 不在 0~31 等違反限制回傳 "IntegrityError"
    """
    print('database.py update_company()')
    conn = get_connection()
    try:
        cur = conn.execute(
            "UPDATE companies SET name = ?, address = ?, zip_code = ?, settle_day = ? "
            "WHERE company_id = ?",
            (company.name, company.address, company.zip_code, company.settle_day,
             company.company_id)
        )
        conn.commit()
        # UPDATE 找不到人不會報錯，只會 rowcount = 0，要自己判斷
        if cur.rowcount == 0:
            return "NotFound"
        return "Success"
    except (sqlite3.IntegrityError, OverflowError):   # OverflowError：整數超過 SQLite 上限（約 9.2×10^18）
        conn.rollback()
        return "IntegrityError"
    finally:
        conn.close()


def delete_company(company_id):
    """
    刪除一家公司。
    已經有銷貨單或收款紀錄的公司不能刪（外鍵會擋），避免會計資料憑空消失。
    請款單佇列、地址標籤佇列只是列印用的紀錄，會跟著公司一起刪掉，不會擋住
    （不然印過請款單的公司，就算單都刪光了也永遠刪不掉）。
    輸入: 公司編號字串
    輸出: "Success"；編號不存在回傳 "NotFound"；
          這家公司底下還有銷貨單 / 收款紀錄回傳 "IntegrityError"（佇列也不會被刪）
    """
    print('database.py delete_company()')
    conn = get_connection()
    try:
        # 三個 DELETE 在同一個交易裡：公司刪不掉的話，前面刪的佇列也會 rollback 回來
        conn.execute("DELETE FROM invoice_queue WHERE company_id = ?", (company_id,))
        conn.execute("DELETE FROM label_queue WHERE company_id = ?", (company_id,))
        cur = conn.execute("DELETE FROM companies WHERE company_id = ?", (company_id,))
        if cur.rowcount == 0:
            conn.rollback()
            return "NotFound"
        conn.commit()
        return "Success"
    except (sqlite3.IntegrityError, OverflowError):   # OverflowError：整數超過 SQLite 上限（約 9.2×10^18）
        # PRAGMA foreign_keys = ON 的效果：還有銷貨單 / 收款紀錄指著這家公司就會進到這裡
        conn.rollback()
        return "IntegrityError"
    finally:
        conn.close()


def get_settle_day(company_id):
    """
    查一家公司的結算日期。
    輸入: 公司編號
    輸出: 1~31（每月幾號），MONTH_END（0）代表月底；公司不存在回傳 None
    """
    print('database.py get_settle_day()')
    conn = get_connection()
    try:
        row = conn.execute("SELECT settle_day FROM companies WHERE company_id = ?",
                           (company_id,)).fetchone()
        return row[0] if row else None
    finally:
        conn.close()


def set_settle_day(company_id, settle_day):
    """
    只改一家公司的結算日期。
    輸入: 公司編號；settle_day 是 1~31，或 MONTH_END（0）代表月底
    輸出: "Success"；公司不存在回傳 "NotFound"；不在 0~31 或是 None 回傳 "IntegrityError"
    """
    print('database.py set_settle_day()')
    conn = get_connection()
    try:
        cur = conn.execute("UPDATE companies SET settle_day = ? WHERE company_id = ?",
                           (settle_day, company_id))
        conn.commit()
        if cur.rowcount == 0:
            return "NotFound"
        return "Success"
    except (sqlite3.IntegrityError, OverflowError):   # OverflowError：整數超過 SQLite 上限（約 9.2×10^18）
        conn.rollback()
        return "IntegrityError"
    finally:
        conn.close()


# ============================================================
# 銷貨單
# ============================================================

def add_quote(quote):
    """
    新增一張銷貨單（含裡面所有品項）。
    單號 order_id 由資料庫自動產生，建 Quote 時不用給（留 None）；就算給了也會被忽略。
    輸入: Quote 物件，items 裡放 Item 物件
    輸出: "Success"，並把 quote.order_id 和每個 item.item_id 補上；
          公司編號不存在、或必填欄位是 None 時回傳 "IntegrityError"，整張單都不會寫入
    """
    print('database.py add_quote()')
    conn = get_connection()
    try:
        cur = conn.execute(
            "INSERT INTO sales_orders (company_id, order_date) VALUES (?, ?)",
            (quote.company_id, quote.order_date)
        )
        order_id = cur.lastrowid
        item_ids = _insert_items(conn, order_id, quote.items)

        # 全部寫完才 commit，中途出錯就整張單都不寫
        conn.commit()

        # 確定成功之後才把 id 填回物件，失敗時物件維持原樣
        quote.order_id = order_id
        for item, item_id in zip(quote.items, item_ids):
            item.item_id = item_id
        return "Success"
    except (sqlite3.IntegrityError, OverflowError):   # OverflowError：整數超過 SQLite 上限（約 9.2×10^18）
        conn.rollback()
        return "IntegrityError"
    finally:
        conn.close()


def update_quote(quote):
    """
    修改一張已存在的銷貨單（公司、日期、所有品項）。
    做法：更新單頭 → 刪掉舊品項 → 重新寫入新品項。
    這樣品項變多、變少、順序改變都不用逐項比對。
    輸入: Quote 物件，quote.order_id 必須是已存在的單號
    輸出: "Success"，並把每個 item.item_id 換成新的；
          order_id 是 None 或單號不存在回傳 "NotFound"；
          公司編號不存在、必填欄位是 None 回傳 "IntegrityError"
          （失敗時整張單維持修改前的樣子）
    """
    print('database.py update_quote()')
    # 還沒存過的單沒有單號，沒東西可以改
    if quote.order_id is None:
        return "NotFound"

    conn = get_connection()
    try:
        cur = conn.execute(
            "UPDATE sales_orders SET company_id = ?, order_date = ? WHERE order_id = ?",
            (quote.company_id, quote.order_date, quote.order_id)
        )
        if cur.rowcount == 0:
            conn.rollback()
            return "NotFound"

        conn.execute("DELETE FROM order_items WHERE order_id = ?", (quote.order_id,))
        item_ids = _insert_items(conn, quote.order_id, quote.items)

        # 全部成功才 commit，中途出錯就整個還原
        conn.commit()

        # 確定成功之後才更新物件上的 item_id（舊的 id 已經作廢）
        for item, item_id in zip(quote.items, item_ids):
            item.item_id = item_id
        return "Success"
    except (sqlite3.IntegrityError, OverflowError):   # OverflowError：整數超過 SQLite 上限（約 9.2×10^18）
        conn.rollback()
        return "IntegrityError"
    finally:
        conn.close()


def delete_quote(order_id):
    """
    刪除一張銷貨單（連同裡面所有品項）。
    輸入: 單號 (int)
    輸出: "Success"；單號不存在回傳 "NotFound"
    """
    print('database.py delete_quote()')
    conn = get_connection()
    try:
        # 順序很重要：先刪子表（品項），再刪父表（單頭），不然外鍵會擋
        conn.execute("DELETE FROM order_items WHERE order_id = ?", (order_id,))
        cur = conn.execute("DELETE FROM sales_orders WHERE order_id = ?", (order_id,))
        # 兩個 DELETE 在同一個交易裡，最後才一起 commit
        conn.commit()
        if cur.rowcount == 0:
            return "NotFound"
        return "Success"
    except (sqlite3.IntegrityError, OverflowError):   # OverflowError：整數超過 SQLite 上限（約 9.2×10^18）
        conn.rollback()
        return "IntegrityError"
    finally:
        conn.close()


def _insert_items(conn, order_id, items):
    """
    內部用：把一串 Item 寫進 order_items，不 commit（由呼叫的函式決定何時 commit）。
    輸出: 每個品項新產生的 item_id 組成的 list，順序跟 items 一樣
    """
    print('database.py _insert_items()')
    item_ids = []
    for item in items:
        cur = conn.execute(
            """INSERT INTO order_items
               (order_id, item_name, outer_diameter, thickness, angle,
                inner_diameter, teeth, quantity, unit_price, amount, note, source)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (order_id, item.item_name, item.outer_diameter, item.thickness,
             item.angle, item.inner_diameter, item.teeth, item.quantity,
             item.unit_price, item.amount, item.note, item.source)
        )
        item_ids.append(cur.lastrowid)
    return item_ids


# ---------- 查詢銷貨單 ----------

# 查銷貨單時要拿的欄位；公司名稱用子查詢順便帶出來，
# 不用 JOIN 是因為 _fetch_quotes 的 where 條件直接寫 company_id，JOIN 之後會不知道是哪張表的
_QUOTE_COLUMNS = ("company_id, order_date, order_id, "
                  "(SELECT name FROM companies WHERE companies.company_id = sales_orders.company_id)")


def _get_items(conn, order_id):
    """內部用：讀出某張單的所有品項，照輸入順序排。"""
    print('database.py _get_items()')
    rows = conn.execute(
        """SELECT item_name, quantity, unit_price, amount,
                  outer_diameter, thickness, angle, inner_diameter, teeth,
                  COALESCE(note, ''), item_id, source
           FROM order_items WHERE order_id = ? ORDER BY item_id""",
        (order_id,)
    ).fetchall()
    # 欄位順序跟 Item.__init__ 的參數順序一樣，所以可以直接 *row 展開
    # note 沒填時資料庫是 NULL，用 COALESCE 換成 ""，跟 Item 的預設值一致
    return [Item(*row) for row in rows]


def _build_quote(conn, row):
    """內部用：把 _QUOTE_COLUMNS 查出來的一列加上品項，組成 Quote 物件（含公司名稱）。"""
    print('database.py _build_quote()')
    company_id, order_date, order_id, company_name = row
    quote = Quote(company_id, order_date,company_name, _get_items(conn, order_id), order_id)
    return quote


def get_quote(order_id):
    """
    用單號查一張銷貨單（含所有品項）。
    輸入: 單號 (int)
    輸出: Quote 物件，items 裡是 Item 物件，company_name 會帶好公司名稱；查不到回傳 None
    """
    print('database.py get_quote()')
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
    where 是 WHERE 後面的條件字串（只能是程式裡寫死的字串），params 是對應的值。
    """
    print('database.py _fetch_quotes()')
    sql = "SELECT " + _QUOTE_COLUMNS + " FROM sales_orders WHERE " + where
    params = list(params)
    # 日期是 'YYYY-MM-DD' 字串，月日有補 0，字串比大小剛好等於日期先後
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
    print('database.py get_quotes_by_company()')
    return _fetch_quotes("company_id = ?", [company_id], start_date, end_date)


def get_quotes_by_date(start_date=None, end_date=None):
    """
    查所有公司在某段期間的銷貨單（含頭尾）。
    輸入: start_date / end_date 是 'YYYY-MM-DD'，不給就是不限；兩個都不給 = 全部的單
    輸出: Quote 物件的 list，照日期由舊到新；沒有資料就是空 list
    """
    print('database.py get_quotes_by_date()')
    return _fetch_quotes("1 = 1", [], start_date, end_date)


def get_quotes_by_item(item_name, start_date=None, end_date=None):
    """
    查有賣過某個品名的銷貨單，可以限定日期範圍（含頭尾）。
    品名只要「包含」輸入的字就算，例如打 "鋸片" 會找到 "高速鋼鋸片"。
    輸入: 品名（部分也可以）；start_date / end_date 是 'YYYY-MM-DD'，不給就是不限
    輸出: Quote 物件的 list，照日期由舊到新；每張單的 items 是整張單的所有品項，
          不只符合的那一項（介面要自己挑出來顯示）；沒有資料就是空 list
    """
    print('database.py get_quotes_by_item()')
    # % 和 _ 在 LIKE 裡是萬用字元，先跳脫掉，品名裡真的有這兩個字元時才不會亂配
    escaped = item_name.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    where = ("order_id IN (SELECT order_id FROM order_items "
             "WHERE item_name LIKE ? ESCAPE '\\')")
    return _fetch_quotes(where, ["%" + escaped + "%"], start_date, end_date)


def get_last_source(item_name):
    """
    查同一個品名最近一次標記的來源（給「加工 / 庫存」視窗當預設值）。
    輸入: 品名
    輸出: "加工" / "庫存"；這個品名從來沒標記過回傳 None
    """
    print('database.py get_last_source()')
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT source FROM order_items WHERE item_name = ? AND source IS NOT NULL "
            "ORDER BY item_id DESC LIMIT 1",
            (item_name,)
        ).fetchone()
        return row[0] if row else None
    finally:
        conn.close()


# ============================================================
# 常用品名（下拉選單）
# ============================================================

def add_catalog_item(item_name):
    """
    新增一個常用品名（給下拉選單用）。
    輸入: 品名字串，如 "高速鋼鋸片"
    輸出: "Success"；品名已經存在或是 None 回傳 "IntegrityError"
    """
    print('database.py add_catalog_item()')
    conn = get_connection()
    try:
        conn.execute(
            "INSERT INTO item_catalog (item_name) VALUES (?)",
            (item_name,)   # 逗號不能少，不然會被當成一個一個字元
        )
        conn.commit()
        return "Success"
    except (sqlite3.IntegrityError, OverflowError):   # OverflowError：整數超過 SQLite 上限（約 9.2×10^18）
        return "IntegrityError"
    finally:
        conn.close()


def delete_catalog_item(item_name):
    """
    從常用品名清單拿掉一個品名。只影響下拉選單，已經存在銷貨單裡的品項不會被改。
    輸入: 品名字串
    輸出: "Success"；清單裡本來就沒有回傳 "NotFound"
    """
    print('database.py delete_catalog_item()')
    conn = get_connection()
    try:
        cur = conn.execute("DELETE FROM item_catalog WHERE item_name = ?", (item_name,))
        conn.commit()
        if cur.rowcount == 0:
            return "NotFound"
        return "Success"
    finally:
        conn.close()


def get_catalog_items():
    """
    列出所有常用品名（給下拉選單用，照字元編碼排序，中文不會照筆畫）。
    輸出: 品名字串的 list
    """
    print('database.py get_catalog_items()')
    conn = get_connection()
    try:
        rows = conn.execute("SELECT item_name FROM item_catalog ORDER BY item_name").fetchall()
        return [row[0] for row in rows]
    finally:
        conn.close()


# ---------- 標籤佇列 ----------

def enqueue_label(company_id):
    """
    把一家公司加進待印標籤佇列（請款單審核通過時呼叫）。
    輸入: 公司編號
    輸出: "Success"；已經在佇列裡等著印回傳 "AlreadyQueued"（不重複加入）；
          公司編號不存在回傳 "IntegrityError"
    """
    print('database.py enqueue_label()')
    conn = get_connection()
    try:
        exists = conn.execute(
            "SELECT 1 FROM label_queue WHERE company_id = ? AND printed_at IS NULL",
            (company_id,)
        ).fetchone()
        if exists:
            return "AlreadyQueued"
        conn.execute(
            "INSERT INTO label_queue (company_id, created_at) VALUES (?, datetime('now', 'localtime'))",
            (company_id,)
        )
        conn.commit()
        return "Success"
    except (sqlite3.IntegrityError, OverflowError):   # OverflowError：整數超過 SQLite 上限（約 9.2×10^18）
        return "IntegrityError"
    finally:
        conn.close()


def get_pending_labels():
    """
    列出還沒印的標籤（照加入順序）。
    輸出: (queue_id, Company) 的 list；沒有就是空 list
    """
    print('database.py get_pending_labels()')
    conn = get_connection()
    try:
        rows = conn.execute(
            """SELECT q.queue_id, c.company_id, c.name, c.address, c.zip_code, c.settle_day
               FROM label_queue q JOIN companies c ON q.company_id = c.company_id
               WHERE q.printed_at IS NULL
               ORDER BY q.queue_id"""
        ).fetchall()
        return [(row[0], Company(*row[1:])) for row in rows]
    finally:
        conn.close()


def get_next_label_cell():
    """
    貼紙下一個空格的位置（0~11，由左到右、由上到下）。沒設定過就是 0。
    """
    print('database.py get_next_label_cell()')
    conn = get_connection()
    try:
        row = conn.execute("SELECT value FROM settings WHERE key = 'next_label_cell'").fetchone()
        return int(row[0]) if row else 0
    finally:
        conn.close()


def set_next_label_cell(cell):
    """
    設定貼紙下一個空格（換新的一張貼紙時設為 0）。
    """
    print('database.py set_next_label_cell()')
    conn = get_connection()
    try:
        conn.execute(
            "INSERT OR REPLACE INTO settings (key, value) VALUES ('next_label_cell', ?)",
            (str(cell),)
        )
        conn.commit()
    finally:
        conn.close()


def mark_labels_printed(queue_ids, next_cell):
    """
    把一批標籤標記為已印，並更新貼紙下一個空格。兩件事一起寫入，避免只成功一半。
    輸入: queue_id 的 list；印完後的下一個空格（0~11）
    """
    print('database.py mark_labels_printed()')
    conn = get_connection()
    try:
        conn.executemany(
            "UPDATE label_queue SET printed_at = datetime('now', 'localtime') WHERE queue_id = ?",
            [(qid,) for qid in queue_ids]
        )
        conn.execute(
            "INSERT OR REPLACE INTO settings (key, value) VALUES ('next_label_cell', ?)",
            (str(next_cell),)
        )
        conn.commit()
    finally:
        conn.close()



# ---------- 請款單佇列 ----------

def enqueue_invoice(company_id, start_date, end_date):
    """
    把一張請款單（哪家公司、哪段日期）加進待印佇列。
    輸入: 公司編號；start_date / end_date 是 'YYYY-MM-DD'（含頭尾）
    輸出: "Success"；同一家公司、同樣日期已經在佇列裡等著印回傳 "AlreadyQueued"（不重複加入）；
          公司編號不存在回傳 "IntegrityError"
    """
    print('database.py enqueue_invoice()')
    conn = get_connection()
    try:
        exists = conn.execute(
            "SELECT 1 FROM invoice_queue WHERE company_id = ? AND start_date = ? "
            "AND end_date = ? AND printed_at IS NULL",
            (company_id, start_date, end_date)
        ).fetchone()
        if exists:
            return "AlreadyQueued"
        conn.execute(
            "INSERT INTO invoice_queue (company_id, start_date, end_date, created_at) "
            "VALUES (?, ?, ?, datetime('now', 'localtime'))",
            (company_id, start_date, end_date)
        )
        conn.commit()
        return "Success"
    except (sqlite3.IntegrityError, OverflowError):   # OverflowError：整數超過 SQLite 上限（約 9.2×10^18）
        return "IntegrityError"
    finally:
        conn.close()


def get_pending_invoices():
    """
    列出還沒印的請款單（照加入順序）。
    輸出: (queue_id, company_id, start_date, end_date) 的 list；沒有就是空 list
    """
    print('database.py get_pending_invoices()')
    conn = get_connection()
    try:
        return conn.execute(
            "SELECT queue_id, company_id, start_date, end_date FROM invoice_queue "
            "WHERE printed_at IS NULL ORDER BY queue_id"
        ).fetchall()
    finally:
        conn.close()


def mark_invoices_printed(queue_ids):
    """把一批請款單標記為已印。輸入: queue_id 的 list"""
    print('database.py mark_invoices_printed()')
    conn = get_connection()
    try:
        conn.executemany(
            "UPDATE invoice_queue SET printed_at = datetime('now', 'localtime') WHERE queue_id = ?",
            [(qid,) for qid in queue_ids]
        )
        conn.commit()
    finally:
        conn.close()



if __name__ == "__main__":
    init_db()
    print("建表完成：", DB_PATH)
