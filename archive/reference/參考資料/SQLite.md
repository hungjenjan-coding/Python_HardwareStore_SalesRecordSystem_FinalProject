# SQLite 筆記

SQLite 是單檔案資料庫，副檔名是`.db`，。

## 1. 開啟/建立資料庫（在終端機執行）

```bash
sqlite3 accounting.db
```

執行後提示符會變成 `sqlite>`，之後輸入的內容都是在這個互動模式裡對該資料庫操作，不是原本的 shell。

離開互動模式回到終端機：

```bash
.quit
```

## 2. 基本 SQL 操作（在 sqlite> 裡輸入）

```sql 建立新表
CREATE TABLE transactions ( -- 建立一個叫transacrions的表格
  id INTEGER PRIMARY KEY AUTOINCREMENT, -- PRIMARY KEY每筆資料的身分證，不可能重複AUTOINCREMENT，代表會自動加一，從一開始
  date TEXT NOT NULL,-- 變數名稱 型別 不可是空白
  category TEXT,-- 變數名稱 型別
  amount REAL,
  note TEXT
);
```

```sql
-- 這樣是sql的註解
INSERT INTO transactions (date, category, amount, note)--新增到某表(項目,項目,項目)
VALUES ('2026-11-15', '餐飲', -120.5, '午餐'); --依序填入(1,2,3)
```

```sql
SELECT * FROM transactions; --顯示 *=所有 在 某表的
```

## 3. 常用 CLI 內建指令（以 `.` 開頭，不是 SQL）

```bash
.tables                -- 列出所有表
.schema transactions   -- 看表結構(建立新表的時候的所有輸入，以及後面新增的 )
.mode column           -- 讓輸出好讀一點(只是設定 之後要加SELECT * FROM transactions;)
.headers on             -- 顯示欄位名稱(只是設定 之後要加SELECT * FROM transactions;)
.quit                   -- 離開
```

## 4. 從程式操作（實際專案常用方式）

Python 內建 `sqlite3` 模組，不需額外安裝：

```python
import sqlite3

conn = sqlite3.connect("accounting.db")
cur = conn.cursor()

cur.execute("""
    CREATE TABLE IF NOT EXISTS transactions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        date TEXT NOT NULL,
        category TEXT,
        amount REAL,
        note TEXT
    )
""")

cur.execute(
    "INSERT INTO transactions (date, category, amount, note) VALUES (?, ?, ?, ?)",
    ("2026-11-15", "餐飲", -120.5, "午餐")
)
conn.commit()
# commit 之後改動才會被寫入檔案
# select 可以不用commit
# 可以全部execute完再一次commit


cur.execute("SELECT * FROM transactions")
for row in cur.fetchall(): # for row in cur: 也可以
    print(row)

conn.close()
```

## 5. GUI 工具（可選）

**DB Browser for SQLite**（免費）：用滑鼠瀏覽/編輯資料庫內容，比 CLI 直觀，適合臨時查看資料。

## 6. 每個操作對檔案的實際影響

| 操作                                            | 對檔案的影響                                                                                                                                                                                                   |
| ----------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `sqlite3 accounting.db`（沒輸入任何東西就離開） | **不會建立檔案**                                                                                                                                                                                               |
| `CREATE TABLE ...`                              | 檔案第一次真正被建立，大小通常直接跳到 4KB 的倍數（因為 SQLite 用「頁」管理資料，就算只存表結構也要佔好幾頁）；同時建立隱藏系統表 `sqlite_master`（記錄有哪些表）、`sqlite_sequence`（因為用了 AUTOINCREMENT） |
| `INSERT INTO ...`                               | 資料被塞進該表所在的頁裡；資料量小時檔案大小可能完全不變（原本配置的頁還有空間）                                                                                                                               |
| `SELECT * FROM ...`                             | **完全不影響檔案**，純讀取                                                                                                                                                                                     |
| `DELETE FROM ...`                               | 資料標記為刪除，但**檔案通常不會變小**——SQLite 把空間留著準備重複使用，除非執行 `VACUUM` 才會真正壓縮檔案                                                                                                      |
| `.quit`                                         | 單純離開互動模式，跟檔案無關                                                                                                                                                                                   |

檔案本身**不是文字檔**，開頭固定是 16 bytes 的簽名：

```
53 51 4c 69 74 65 20 66 6f 72 6d 61 74 20 33 00   →  "SQLite format 3."
```

之後全部是二進位格式，用文字編輯器打開只會看到亂碼，必須透過 `sqlite3` 或程式語言的套件才能正確解讀。

## 7. 記帳常用 SQL 速查（Python）

### fetchone() — 只拿一筆

```python
cur.execute("SELECT * FROM transactions WHERE id = 1")
row = cur.fetchone()   # 只拿一筆，沒找到會是 None
print(row)
```

### WHERE — 篩選條件

```python
cur.execute("SELECT * FROM transactions WHERE category = ?", ("餐飲",))
cur.execute("SELECT * FROM transactions WHERE date >= ? AND date <= ?", ("2026-11-01", "2026-11-30"))
```

> 永遠用 `?` 加參數的方式帶值，不要用字串拼接（像 `f"... WHERE category = '{category}'"`），不然容易有 SQL injection 風險。

### ORDER BY — 排序

```python
cur.execute("SELECT * FROM transactions ORDER BY date DESC")   # 日期新到舊 or ASC
```

### 加總、統計（記帳核心功能）

```python
cur.execute("SELECT SUM(amount) FROM transactions")
total = cur.fetchone()[0]
print("總支出:", total)

# 按分類加總
cur.execute("SELECT category, SUM(amount) FROM transactions GROUP BY category")
for row in cur.fetchall():
    print(row)   # ('餐飲', -450.5), ('交通', -120.0) ...
```

### UPDATE — 修改一筆資料

```python
cur.execute("UPDATE transactions SET amount = ? WHERE id = ?", (-200, 1))
conn.commit()
```

### DELETE — 刪除一筆

```python
cur.execute("DELETE FROM transactions WHERE id = ?", (1,))
conn.commit()
```

### row_factory — 用欄位名稱取值（強烈建議）

預設 `row` 是 `(1, '2026-11-15', '餐飲', -120.5, '午餐')`，要用 index 猜哪個是哪個欄位很麻煩。設定 `row_factory` 後可以用欄位名稱取值：

```python
conn.row_factory = sqlite3.Row
cur = conn.cursor()
cur.execute("SELECT * FROM transactions")
for row in cur.fetchall():
    print(row["date"], row["category"], row["amount"])
```

### try / except 搭配 rollback() — 多步驟操作要能整個撤銷

如果一次要做多個操作，中途出錯要整個撤銷，避免存入「做一半」的髒資料：

```python
try:
    cur.execute("INSERT INTO transactions (...) VALUES (...)")
    cur.execute("UPDATE accounts SET balance = balance - ? WHERE id = ?", (amount, account_id))
    conn.commit()
except Exception as e:
    conn.rollback()
    print("出錯了，已撤銷:", e)
```

### 8. SQL語序的邏輯

SQL 的設計理念比較像你在跟資料庫下指令、描述你要的結果，而不是寫一套「步驟」。你可以把它想成是倒著問一個問題：

「我要的結果，是從這些表（FROM/JOIN）裡，符合這些條件的（WHERE），依照這個方式分組（GROUP BY）之後，顯示這些欄位（SELECT），用這個順序排（ORDER BY）。」

所以寫的順序是照著「人類習慣先說要什麼」（SELECT 放最前面），但資料庫處理的順序是照著「邏輯上必須先做什麼才能做下一步」
