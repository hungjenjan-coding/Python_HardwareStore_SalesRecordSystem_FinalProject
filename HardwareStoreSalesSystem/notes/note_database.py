"""
note_database.py —— app/database.py（資料庫層）的小抄

【範圍】database.py 用到的東西：
        sqlite3（雖然是 Python 內建，但這份檔案的核心就是它，所以完整收錄）、
        SQL 語法（CREATE / SELECT / INSERT / UPDATE / DELETE / JOIN / 子查詢…）、
        以及 database.py 提供給外面呼叫的每個函式（輸入、輸出、狀態字串）。
        （Company / Item / Quote 這些 class 在 models.py，這裡只講它們怎麼跟資料列互相轉換。）

【怎麼讀】每一段是：形狀（中文是要你替換的部分）→ 說明 → 例（專案真實的一行）。 → 代表「回傳」。
        整份只有註解，可以用 Ctrl+F 搜關鍵字（例如 "commit"、"rowcount"、"LIKE"、"ALTER TABLE"）。

【目錄】
    1. 這一層在做什麼、回傳值的約定
    2. sqlite3 基本形狀（連線 → 執行 → 提交 → 關閉）
         2-A 骨架   2-B 取得查詢結果   2-C 參數 ?   2-D 交易：commit / rollback   2-E 例外   2-F 外鍵
    3. SQL 語法速查
    4. 8 張資料表地圖（欄位、關係）
    5. 資料列 ↔ 物件（Company(*row)）
    6. 動態組 SQL（可選的條件）
    7. 本檔案反覆出現的寫法（模式）
    8. 對外函式字典（輸入、輸出、狀態字串）
    9. 組合食譜：想加功能時怎麼拼（新欄位、新表、新查詢、新寫入）
   10. 常見錯誤與解法
"""

# =====================================================================================
# 1. 這一層在做什麼、回傳值的約定
# =====================================================================================
#   UI 頁面（add_page 等）─呼叫→ database.py 的函式 ─sqlite3→ shop.db（一個檔案）
#   規則：外面的人只呼叫 database.py 的函式，不寫 SQL；SQL 只出現在 database.py 裡。
#         database.py 不能 import 任何 app.ui 的東西（import 方向：ui → database → models，不能繞圈）。
#
#   【回傳值的約定（全部函式一致）】
#     寫入類（新增 / 修改 / 刪除）→ 回傳「狀態字串」，不丟例外給外面：
#         "Success"         成功
#         "IntegrityError"  違反資料庫限制（編號重複、必填欄位是 None、外鍵擋住、CHECK 不符）
#         "NotFound"        要修改 / 刪除的東西不存在
#         "AlreadyQueued"   （只有 enqueue_xxx）已經在待印佇列裡，不重複加入
#     查詢類：單筆查不到 → None；多筆查不到 → 空 list []
#   外面的接法：  status = db.add_xxx(...);  if status == "Success": ... elif status == "IntegrityError": ...
#   （IntegrityError 可能是很多原因，分不出是哪一種，所以 UI 送出前最好先自己檢查。）


# =====================================================================================
# 2. sqlite3 基本形狀
# =====================================================================================
# import sqlite3                      # 標準函式庫，不用 pip 安裝
#
# ---------- 2-A 骨架（本專案每個函式都長這樣） ----------
#   conn = sqlite3.connect(資料庫檔案路徑)     # 開連線；檔案不存在會自動建立
#   try:
#       conn.execute("SQL 語句", (參數1, 參數2))   # 執行一句 SQL（參數見 2-C）
#       conn.commit()                              # 把寫入真正存檔（只有 INSERT/UPDATE/DELETE 需要；純 SELECT 不用）
#       return 結果
#   except sqlite3.IntegrityError:                 # 違反限制（見 2-E）
#       conn.rollback()                            # 取消這次還沒 commit 的寫入
#       return "IntegrityError"
#   finally:
#       conn.close()                               # 不管成功失敗，一定關連線（finally 一定會執行）
#   例：get_connection() 回傳 sqlite3.connect(DB_PATH)（並打開外鍵），每個函式開頭 conn = get_connection()。
#   為什麼用 try/finally：中途出錯也會 close，不會留著鎖住 shop.db。
#   一個函式 = 開一條連線 → 做完 → 關掉；不要把 conn 存起來長期使用，也不要在函式之間傳（除了 _內部函式 為了同一個交易而傳）。
#
# ---------- 2-B 取得查詢結果 ----------
#   cur = conn.execute("SELECT ...", 參數)        # execute 回傳「游標」cursor
#   row  = cur.fetchone()                          # → 一列（tuple），沒有符合的 → None
#   rows = cur.fetchall()                          # → 所有列（list of tuple），沒有 → []
#   連著寫：  conn.execute("SELECT ...", 參數).fetchone()
#   一列長這樣：  ("2-3", "某某五金", "台北市…", "100", 0)  ← 順序 = SELECT 後面欄位的順序
#   取單一值：  conn.execute("SELECT COUNT(*) FROM item_catalog").fetchone()[0]     # [0] = 第一欄
#   一列只有一欄時，常見：  [row[0] for row in rows]       → 把 [("鋸片",), ("立銑刀",)] 變成 ["鋸片", "立銑刀"]
#   例：row = conn.execute("SELECT ... WHERE company_id = ?", (company_id,)).fetchone()
#       if row is None: return None
#
#   寫入後的資訊（也在游標上）：
#       cur.rowcount       這句 UPDATE / DELETE「影響了幾列」。0 = 沒找到人（UPDATE/DELETE 找不到不會報錯！要自己判斷）
#                          例：if cur.rowcount == 0: return "NotFound"
#       cur.lastrowid      剛 INSERT 那列自動產生的 id（AUTOINCREMENT 的值）。例：order_id = cur.lastrowid
#
# ---------- 2-C 參數 ? ----------
#   形狀：  conn.execute("... WHERE 欄位 = ?", (值,))          # ? 是「佔位符」，值放在第二個參數的 tuple 裡
#           conn.execute("INSERT INTO 表 (欄1, 欄2) VALUES (?, ?)", (值1, 值2))
#   一律用 ? 傳值，絕對不要把值用 f-string / + 拼進 SQL 字串，否則：
#       ① 值裡有引號就爆炸  ② 被人塞 SQL 指令（SQL injection）
#   ⚠ 只有一個參數時，tuple 一定要有逗號：  (company_id,)  ← 逗號不能少，
#     少了就變成單純的括號 (company_id) = 一個字串，會被當成一個字元一個字元的參數，
#     出現  ProgrammingError: Incorrect number of bindings supplied。
#   參數 None → 寫進資料庫變 NULL（空值）；讀出來 NULL 又變回 None。
#   一次寫很多筆：
#       conn.executemany("UPDATE ... WHERE queue_id = ?", [(1,), (2,), (3,)])    # 第二個參數是「tuple 的 list」
#       例：[(qid,) for qid in queue_ids]     # 把 [1,2,3] 變成 [(1,),(2,),(3,)]
#
# ---------- 2-D 交易：commit / rollback ----------
#   寫入（INSERT / UPDATE / DELETE）之後，sqlite3 會自動開一個「交易」，把這之後的寫入先暫存，
#   直到 commit() 才一起真正寫進檔案；rollback() 或沒 commit 就 close() = 全部作廢。
#   用途：「多個動作要嘛全成功、要嘛全沒做」。
#   例：add_quote   = 寫單頭 + 寫所有品項 → 最後才 conn.commit()，中途出錯整張單都不會留下半截。
#       update_quote = 改單頭 + 刪舊品項 + 寫新品項 → 最後才 commit。
#       delete_company = 刪請款單佇列 + 刪標籤佇列 + 刪公司 → 公司刪不掉（IntegrityError）就 rollback，前面刪的佇列也回來。
#       mark_labels_printed = 標記已印 + 更新貼紙位置 → 同一次 commit，不會只成功一半。
#   規則：只在「整件事做完」才 commit；中途 return 離開前要先 rollback（例如 NotFound）。
#   純 SELECT 不需要 commit。
#
# ---------- 2-E 例外 ----------
#   sqlite3.IntegrityError     違反表格的限制：PRIMARY KEY 重複、NOT NULL 給了 None、
#                              CHECK 不符（settle_day 不在 0~31）、FOREIGN KEY 找不到對象。
#                              → 本專案統一 catch 起來，回傳 "IntegrityError" 字串。
#   其他常見（沒有被 catch，會直接爆出來讓你看到）：
#       sqlite3.OperationalError   SQL 寫錯、表或欄位不存在（例如舊 shop.db 沒有新欄位）、資料庫被鎖住
#       sqlite3.ProgrammingError   參數數量不對、用了已關閉的連線
#
# ---------- 2-F 外鍵 ----------
#   conn.execute("PRAGMA foreign_keys = ON")
#   SQLite 預設不檢查外鍵，而且「每一條連線」都要自己打開，所以放在 get_connection() 裡。
#   打開後：
#       - 寫 sales_orders 時 company_id 必須在 companies 裡（否則 IntegrityError）
#       - 還有子資料指著它的父資料不能刪（刪公司會被「還有銷貨單」擋下；刪單頭要先刪品項）


# =====================================================================================
# 3. SQL 語法速查（本檔案用到的）
# =====================================================================================
# SQL 關鍵字大小寫不拘，慣例大寫；字串在 Python 裡用 " " 包，SQL 內的文字值用單引號 ' '。
# 一句 SQL 太長時，Python 用相鄰字串自動接起來：  "SELECT ... " "FROM ..."（中間不用加號，注意空格）
# 多行用三引號 """ ... """。 SQL 的註解是 --（到行尾）。
#
# 【建表】
#   CREATE TABLE IF NOT EXISTS 表名 (        -- IF NOT EXISTS：已經有就跳過，所以 init_db 可以每次開程式都跑
#       欄位名   型別   限制,
#       ...
#       FOREIGN KEY (欄位) REFERENCES 父表(父欄位)
#   )
#   型別：  TEXT 文字（日期也存成 'YYYY-MM-DD' 文字）｜ INTEGER 整數 ｜ REAL 小數
#   限制：  PRIMARY KEY               主鍵：不重複、用來認人（公司編號、品名）
#           PRIMARY KEY AUTOINCREMENT 整數主鍵自動編號（INTEGER 才能用；單號 order_id）
#           NOT NULL                  不准空（寫 None 會 IntegrityError）。⚠ TEXT 主鍵要自己加 NOT NULL，SQLite 預設允許空
#           DEFAULT 值                沒給就用這個值
#           CHECK (條件)              自訂檢查，例如  CHECK (settle_day BETWEEN 0 AND 31)
#                                     CHECK (source IN ('加工', '庫存'))   ← NULL 通過（NULL 代表「不適用」）
#                                     CHECK (amount > 0)
#
# 【查】
#   SELECT 欄1, 欄2 FROM 表 WHERE 條件 ORDER BY 欄 [DESC] LIMIT 數量
#   SELECT *                            全部欄位（本專案不用，因為欄位順序要跟物件參數順序對得起來，所以明寫欄位名）
#   WHERE 欄 = ?   >=   <=   AND   OR   IS NULL   IS NOT NULL   IN (a, b, c)   BETWEEN a AND b
#   ORDER BY order_date, order_id       先依日期，同日期再依單號（由小到大；加 DESC 反過來）
#   ORDER BY item_id DESC LIMIT 1       取「最新的一筆」（編號最大）
#   COUNT(*)                            有幾列
#   SELECT 1 FROM ... WHERE ...         只想知道「有沒有」，不在乎內容 → fetchone() 是 None 就是沒有
#   COALESCE(欄位, "")                  欄位是 NULL 就換成 ""（例：COALESCE(note, '')）
#   LIKE '%字%'                         「包含」：% = 任意多個字、_ = 任意一個字
#   LIKE ? ESCAPE '\'                   指定 \ 是跳脫字元：想比對真的 % 或 _ 時，前面加 \（見第 6 節）
#   datetime('now', 'localtime')        現在的「本地」日期時間文字，例如 '2026-12-11 15:30:45'（不加 localtime 是 UTC）
#
# 【子查詢（在 SQL 裡再放一個 SELECT）】
#   WHERE company_id IN (SELECT company_id FROM sales_orders WHERE ...)      「在那份名單裡」
#   SELECT ..., (SELECT name FROM companies WHERE companies.company_id = sales_orders.company_id)
#                                                                           把公司名稱當成一個欄位順便帶出來
#   寫成 表名.欄名 是為了在子查詢裡分辨兩張表的同名欄位。
#
# 【JOIN（把兩張表照關聯接起來）】
#   SELECT q.queue_id, c.name FROM label_queue q JOIN companies c ON q.company_id = c.company_id WHERE ...
#   q、c 是別名（表名後面空一格直接寫）；ON 後面是「怎麼對應」。
#   例：get_pending_labels 一次拿到佇列編號 + 公司資料。
#
# 【寫】
#   INSERT INTO 表 (欄1, 欄2) VALUES (?, ?)                 新增一列（欄位名和值的順序要一一對應）
#   UPDATE 表 SET 欄1 = ?, 欄2 = ? WHERE 條件                修改（⚠ 一定要有 WHERE，不然全表都被改）
#   DELETE FROM 表 WHERE 條件                                刪除（⚠ 一定要有 WHERE）
#   INSERT OR REPLACE INTO 表 (key, value) VALUES (?, ?)     主鍵已存在就覆蓋，沒有就新增（settings 表用它，等於「設定值」）
#
# 【改表結構】
#   ALTER TABLE 表 ADD COLUMN 欄位 型別                      舊資料庫加欄位（舊資料列該欄位是 NULL）
#   ⚠ CREATE TABLE IF NOT EXISTS 對「已存在的表」什麼都不做，所以改了欄位定義，舊的 shop.db 不會自己變（見第 9 節）。


# =====================================================================================
# 4. 8 張資料表地圖
# =====================================================================================
#   companies（公司）          company_id(文字主鍵，如 "2-3")、name(必填)、address、zip_code、
#                              settle_day(0~31，0=月底，預設 0)
#   sales_orders（銷貨單單頭）  order_id(自動編號)、company_id(→companies)、order_date('YYYY-MM-DD')
#   order_items（單裡的品項）   item_id(自動編號)、order_id(→sales_orders)、item_name、
#                              outer_diameter/thickness/angle/inner_diameter(小數，可空)、teeth(整數，可空)、
#                              quantity(預設 1)、unit_price、amount(整數)、note、
#                              source('加工'/'庫存'/NULL；稅金、運費是 NULL)
#   item_catalog（常用品名）    item_name(主鍵)      給下拉選單用
#   label_queue（待印標籤）     queue_id、company_id(→companies)、created_at、printed_at（NULL = 還沒印）
#   invoice_queue（待印請款單） queue_id、company_id(→companies)、start_date、end_date、created_at、printed_at
#   payments（收款紀錄）        payment_id、company_id(→companies)、pay_date、amount(>0)、note
#                              （目前只建表，還沒有對應的 Python 函式）
#   settings（雜項設定）        key(主鍵)、value        目前只有 'next_label_cell'（貼紙下一個空格）
#
#   關聯圖（箭頭 = 「屬於」，子表的欄位指向父表；父表資料不能在還有子表指著時被刪）：
#       companies ◄── sales_orders ◄── order_items
#           ▲   ▲
#           │   └── label_queue / invoice_queue / payments
#   所以「刪除」的順序是 子表 → 父表：品項 → 單頭 → （公司）。
#
#   【佇列表的共同做法】printed_at 是 NULL 代表「還在排隊」，印完用 UPDATE 填上時間。
#   找待印的：  WHERE printed_at IS NULL ORDER BY queue_id（先加入先印）。
#   不重複加入：先 SELECT 1 ... WHERE 同公司 AND printed_at IS NULL，有就回傳 "AlreadyQueued"。
#   請款單佇列只存「公司 + 日期範圍」不存金額，印的時候才現算，所以中途改單，印出來的是最新的。


# =====================================================================================
# 5. 資料列 ↔ 物件
# =====================================================================================
#   【資料列 → 物件】（查詢）
#       _COMPANY_COLUMNS = "company_id, name, address, zip_code, settle_day"      # 欄位順序 = Company.__init__ 參數順序
#       row = conn.execute("SELECT " + _COMPANY_COLUMNS + " FROM companies WHERE ...").fetchone()
#       company = Company(*row)                    # *row：把 tuple 拆成一個個位置參數 = Company(row[0], row[1], ...)
#       list：  [Company(*row) for row in rows]
#       前提：SELECT 的欄位順序必須「完全等於」建構子參數順序，多一欄少一欄都會 TypeError。
#       例：Item(*row) 的 SELECT 順序 = item_name, quantity, unit_price, amount, outer_diameter, thickness, angle,
#           inner_diameter, teeth, note, item_id, source（見 _get_items），跟 Item.__init__ 一樣。
#       ⚠ 所以 models.py 的 Item 加欄位（例如 source）時，database.py 的 SELECT 與 INSERT 兩處也要同步改。
#   【物件 → 資料列】（寫入）
#       conn.execute("INSERT INTO ... VALUES (?, ?, ?)", (company.company_id, company.name, company.address))
#       物件的屬性逐一放進 tuple，順序跟 SQL 的欄位順序對應。
#   【存完把 id 補回物件】
#       quote.order_id = cur.lastrowid；每個 item.item_id 也補上（確定 commit 成功「之後」才補，失敗時物件保持原樣）。
#   【組合：一張 Quote = 單頭一列 + 品項多列】
#       get_quote：先查單頭一列（含公司名稱）→ 再 _get_items 查品項 → Quote(公司編號, 日期, 公司名稱, items, 單號)


# =====================================================================================
# 6. 動態組 SQL（條件可有可無）
# =====================================================================================
#   形狀（_fetch_quotes）：
#       sql = "SELECT ... FROM sales_orders WHERE " + where        # where：寫死的條件字串
#       params = list(params)
#       if start_date is not None:
#           sql += " AND order_date >= ?"
#           params.append(start_date)
#       if end_date is not None:
#           sql += " AND order_date <= ?"
#           params.append(end_date)
#       sql += " ORDER BY order_date, order_id"
#       conn.execute(sql, params).fetchall()                        # 參數也可以是 list
#   原則：「SQL 的結構」可以用字串拼（只拼程式裡寫死的字串），「使用者輸入的值」一律走 ? 參數。
#   WHERE 1 = 1：永遠成立的條件，當作起點，後面的條件就可以一律寫  AND ...，不用判斷是不是第一個。
#   日期用 'YYYY-MM-DD' 文字，月日有補 0，所以文字比大小 = 日期先後；>= 和 <= 含頭尾。
#
#   【LIKE 跳脫】使用者輸入的品名可能含 % 或 _（LIKE 的萬用字元），要先加上跳脫：
#       escaped = item_name.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
#       where = "order_id IN (SELECT order_id FROM order_items WHERE item_name LIKE ? ESCAPE '\\')"
#       參數：  "%" + escaped + "%"          → 前後加 %，變成「包含」
#       （Python 字串裡 "\\" 是一個反斜線字元）


# =====================================================================================
# 7. 本檔案反覆出現的寫法（模式）
# =====================================================================================
# 【模式 A：查單筆】
#   conn = get_connection()
#   try:
#       row = conn.execute("SELECT 欄位們 FROM 表 WHERE 主鍵 = ?", (值,)).fetchone()
#       return 物件(*row) if row else None
#   finally:
#       conn.close()
#
# 【模式 B：查多筆】
#   try:
#       rows = conn.execute("SELECT 欄位們 FROM 表 [WHERE ...] ORDER BY ...").fetchall()
#       return [物件(*row) for row in rows]
#   finally: conn.close()
#
# 【模式 C：新增】
#   try:
#       conn.execute("INSERT INTO 表 (欄1, 欄2) VALUES (?, ?)", (值1, 值2))
#       conn.commit()
#       return "Success"
#   except sqlite3.IntegrityError:
#       return "IntegrityError"
#   finally: conn.close()
#
# 【模式 D：修改 / 刪除（要判斷找不找得到）】
#   try:
#       cur = conn.execute("UPDATE 表 SET 欄 = ? WHERE 主鍵 = ?", (新值, 主鍵值))     # 或 DELETE FROM ...
#       conn.commit()
#       if cur.rowcount == 0:
#           return "NotFound"
#       return "Success"
#   except sqlite3.IntegrityError:
#       conn.rollback()
#       return "IntegrityError"
#   finally: conn.close()
#
# 【模式 E：多步驟一起成功（交易）】add_quote
#   cur = conn.execute("INSERT INTO sales_orders (...) VALUES (?, ?)", (...))
#   order_id = cur.lastrowid                          # 拿到剛產生的單號，給子表用
#   item_ids = _insert_items(conn, order_id, quote.items)   # 內部函式：只寫入、不 commit（把 conn 傳進去，同一個交易）
#   conn.commit()                                     # 全部成功才存
#   except sqlite3.IntegrityError: conn.rollback(); return "IntegrityError"
#
# 【模式 F：改整張單 = 刪舊重寫】update_quote
#   UPDATE 單頭 → DELETE 舊品項 → INSERT 新品項 → commit。
#   好處：品項變多變少、順序改變都不用逐項比對；代價：item_id 會換新的（作廢舊的）。
#
# 【模式 G：先「找看看有沒有」再加（避免重複）】enqueue_xxx
#   exists = conn.execute("SELECT 1 FROM 表 WHERE ... AND printed_at IS NULL", (...)).fetchone()
#   if exists: return "AlreadyQueued"
#
# 【模式 H：只在空的時候放預設值】_fill_default_catalog
#   count = conn.execute("SELECT COUNT(*) FROM item_catalog").fetchone()[0]
#   if count == 0: conn.executemany("INSERT ... VALUES (?)", [(name,) for name in DEFAULT_CATALOG_ITEMS])
#   （init_db 每次開程式都跑，不判斷的話，使用者刪掉的預設品名下次又冒出來。）
#
# 【模式 I：內部輔助函式用底線開頭】_insert_items、_get_items、_build_quote、_fetch_quotes…
#   「不給外面用」的慣例；需要共用同一條連線 / 同一個交易時，把 conn 傳進去。


# =====================================================================================
# 8. 對外函式字典（輸入、輸出、狀態字串）
# =====================================================================================
# 常數：MONTH_END = 0（月底）、SOURCE_PROCESS = "加工"、SOURCE_STOCK = "庫存"、
#       DEFAULT_CATALOG_ITEMS（預設常用品名）。日期一律 'YYYY-MM-DD' 字串。
#
# ---- 連線 / 建表 ----
#   get_connection()              → sqlite3 連線（已開外鍵），用完要 close()
#   init_db()                     → None   建 8 張表（已存在就跳過）+ 品名清單是空的就放預設品名。main.py 啟動時呼叫
#
# ---- 公司 ----
#   add_company(Company)                  → "Success" / "IntegrityError"（編號重複、編號或名稱是 None、settle_day 超出 0~31）
#   get_company(公司編號)                  → Company / None
#   get_all_companies()                   → [Company]（照編號文字排序："10-1" 排在 "2-3" 前面）
#   get_companies_with_quotes(開始=None, 結束=None) → [Company]   該期間有銷貨單的公司
#   update_company(Company)               → "Success" / "NotFound" / "IntegrityError"   （編號不能改，用來找人）
#   delete_company(公司編號)               → "Success" / "NotFound" / "IntegrityError"
#                                            還有銷貨單 / 收款紀錄 → 擋下來（IntegrityError）；兩個佇列會跟著刪（刪失敗會還原）
#   get_settle_day(公司編號)               → 1~31 / 0(月底) / None（公司不存在）
#   set_settle_day(公司編號, 1~31 或 0)    → "Success" / "NotFound" / "IntegrityError"
#
# ---- 銷貨單 ----
#   add_quote(Quote)                      → "Success"（補上 quote.order_id、每個 item.item_id）/ "IntegrityError"（整張都不寫入）
#   update_quote(Quote)                   → "Success" / "NotFound"（order_id 是 None 或單號不存在）/ "IntegrityError"（維持修改前）
#   delete_quote(單號)                     → "Success" / "NotFound"        連品項一起刪
#   get_quote(單號)                        → Quote（items 是 Item list，company_name 已帶入）/ None
#   get_quotes_by_company(公司編號, 開始=None, 結束=None) → [Quote]   日期由舊到新
#   get_quotes_by_date(開始=None, 結束=None)              → [Quote]   兩個都不給 = 全部
#   get_quotes_by_item(品名關鍵字, 開始=None, 結束=None)  → [Quote]   「包含」比對；單裡所有品項都會回傳（不只符合的那一項）
#   get_last_source(品名)                  → "加工" / "庫存" / None   該品名最近一次標記的分類（給分類視窗當預設）
#
# ---- 常用品名 ----
#   add_catalog_item(品名)                 → "Success" / "IntegrityError"（已存在或 None）
#   delete_catalog_item(品名)              → "Success" / "NotFound"        只影響下拉選單，不改已存的單
#   get_catalog_items()                   → [品名字串]（照字元編碼排序，中文不會照筆畫）
#
# ---- 標籤佇列（地址貼紙） ----
#   enqueue_label(公司編號)                → "Success" / "AlreadyQueued" / "IntegrityError"（公司不存在）
#   get_pending_labels()                  → [(queue_id, Company)]
#   get_next_label_cell()                 → int 0~11（貼紙下一個空格；沒設定過 = 0）
#   set_next_label_cell(格)               → None    換新貼紙時設 0
#   mark_labels_printed([queue_id], 下一格) → None   標記已印 + 更新下一格（同一次 commit）
#
# ---- 請款單佇列 ----
#   enqueue_invoice(公司編號, 開始, 結束)  → "Success" / "AlreadyQueued" / "IntegrityError"
#   get_pending_invoices()                → [(queue_id, company_id, start_date, end_date)]   （tuple，不是物件）
#   mark_invoices_printed([queue_id])     → None


# =====================================================================================
# 9. 組合食譜：想加功能時怎麼拼
# =====================================================================================
# ---- 食譜 A：新增一個「查詢」函式 ----
#   def get_xxx(參數):
#       """說明：輸入 / 輸出 / 查不到回傳什麼"""
#       conn = get_connection()
#       try:
#           rows = conn.execute("SELECT 欄位們 FROM 表 WHERE 欄 = ? ORDER BY 欄", (參數,)).fetchall()
#           return [物件(*row) for row in rows]
#       finally:
#           conn.close()
#   記得：回傳型別跟別的函式一致（單筆 None / 多筆 []）；欄位順序跟物件建構子對齊。
#
# ---- 食譜 B：新增一個「寫入」函式 ----  照模式 C（新增）或 D（修改/刪除），別忘了 commit 與 close、
#            回傳狀態字串，並在 docstring 寫清楚每種狀態字串代表什麼。
#
# ---- 食譜 C：給 order_items 加一個欄位（例：discount）----
#   1. 建表：_create_tables 裡 order_items 加   discount INTEGER,
#   2. 舊資料庫（已有的 shop.db）不會自己多欄位，二選一：
#        a) 刪掉 shop.db 讓 init_db 重建（會失去資料，只適合測試）
#        b) 手動跑一次：  ALTER TABLE order_items ADD COLUMN discount INTEGER
#           （可寫成  sqlite3.connect(DB_PATH).execute("ALTER TABLE ...")  一次性腳本，或用 DB Browser for SQLite）
#      ⚠ 改 shop.db 之前先備份（app/backup.py 開程式時有自動備份，assets/backup/）。
#   3. models.py：Item.__init__ 加參數 discount=None，放在「最後面」（有預設值的參數要在後面），並 self.discount = discount
#   4. database.py 三處同步：
#        _insert_items：欄位清單、VALUES 的 ? 數量、參數 tuple 各加一個
#        _get_items：SELECT 欄位清單最後加 discount（順序要跟 Item.__init__ 一樣）
#   5. UI 若要輸入 / 顯示，再改對應頁面（見 note_ui.py）
#
# ---- 食譜 D：新增一張表（例：付款功能）----
#   1. _create_tables 加一段 conn.execute("""CREATE TABLE IF NOT EXISTS ... """)
#      （payments 表其實已經建好了：只差 add_payment / get_payments / delete_payment 這幾個函式，照食譜 A、B 寫）
#   2. 有外鍵就寫 FOREIGN KEY ... REFERENCES；子表資料要先刪才能刪父表
#   3. 只加新表不用刪舊資料庫：CREATE TABLE IF NOT EXISTS 下次開程式會自動建
#
# ---- 食譜 E：想暫時看資料庫裡有什麼 ----
#   python -c "import sqlite3; c=sqlite3.connect('shop.db'); print(c.execute('SELECT * FROM companies').fetchall())"
#   （在 HardwareStoreSalesSystem/ 底下執行）；或用免費的 DB Browser for SQLite 直接打開 shop.db 看、改。
#
# ---- 食譜 F：測試資料庫函式不想弄髒真實資料 ----
#   sqlite3.connect(":memory:") 是只存在記憶體的臨時資料庫，關閉就消失，適合隨手試 SQL；
#   要測 database.py 的函式，可以另外複製一份 shop.db 試，或看 testdata/。


# =====================================================================================
# 10. 常見錯誤與解法
# =====================================================================================
# 錯誤訊息 / 現象                                     原因                                       解法
# ProgrammingError: Incorrect number of bindings      ? 數量跟參數數量不符；或單一參數忘了逗號    (值,) 要有逗號；數 ? 與參數個數
# OperationalError: no such table / no such column    舊 shop.db 沒有新表 / 新欄位                食譜 C：ALTER TABLE 或重建
# OperationalError: database is locked                有連線沒關（沒 close）或別的程式正開著       一律 try/finally close；關掉 DB Browser
# IntegrityError（新增公司）                          編號已存在 / 編號或名稱是 None / settle_day 超出  UI 先檢查必填
# IntegrityError（刪除公司）                          還有銷貨單或收款紀錄指著它                   先刪那些資料（UI 會顯示說明）
# IntegrityError（刪除單）                            先刪父表（單頭）再刪子表（品項）              順序：品項 → 單頭
# TypeError: __init__() takes ... positional args     Item(*row) 的 SELECT 欄位數 ≠ 建構子參數     SELECT 欄位、models 參數、INSERT 三處同步
# 修改 / 刪除後說成功，其實什麼都沒改                  UPDATE/DELETE 找不到列也不報錯               看 cur.rowcount == 0 → "NotFound"
# 存檔後重開，資料不見                                 忘了 conn.commit()                           寫入後一定 commit
# 一半成功一半失敗（資料殘缺）                         多個寫入沒放在同一個 commit 前                 全部做完才 commit；失敗 rollback
# 查詢結果的欄位對錯位（名稱跑到地址）                 SELECT 欄位順序跟物件參數順序不一致            明寫欄位名，順序跟建構子對齊，不要用 SELECT *
# 品名含 % 或 _ 查到不相干的單                         LIKE 的萬用字元沒跳脫                        用第 6 節的 replace + ESCAPE
# 中文品名排序不照筆畫                                 ORDER BY 是依字元編碼                        已知限制（程式註解有寫），要照筆畫須在 Python 端另外排
# 日期查不到邊界那天                                   日期格式不是補 0 的 'YYYY-MM-DD'             統一用 QDate.toString("yyyy-MM-dd")
