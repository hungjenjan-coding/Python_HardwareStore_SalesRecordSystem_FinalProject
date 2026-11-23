import sqlite3
import os

#### caution, executing this file deletes "testing.db" 
#### make sure no important is save in it
os.remove("testing.db")

conn = sqlite3.connect("testing.db")
cur = conn.cursor()

## set all four tables
cur.execute(
    '''CREATE TABLE companies (
        company_id TEXT PRIMARY KEY,   -- 舅舅自訂的編號，如 "2-3"
        name       TEXT NOT NULL,
        address    TEXT,
        zip_code   TEXT
    );'''
)

cur.execute('''
    CREATE TABLE sales_orders (
        order_id   INTEGER PRIMARY KEY AUTOINCREMENT,  -- 系統自動產生的單號
        company_id TEXT NOT NULL,
        order_date TEXT NOT NULL,      -- 'YYYY-MM-DD'
        FOREIGN KEY (company_id) REFERENCES companies(company_id)
    );
''')

cur.execute('''
    CREATE TABLE order_items (
        item_id    INTEGER PRIMARY KEY AUTOINCREMENT,
        order_id   INTEGER NOT NULL,
        item_name  TEXT NOT NULL,
        outer_diameter REAL,   -- 外徑
        thickness      REAL,   -- 厚度
        angle          REAL,   -- 角度
        inner_diameter REAL,   -- 內徑
        teeth          INTEGER,-- 齒數
        quantity   INTEGER NOT NULL DEFAULT 1,
        unit_price INTEGER NOT NULL,
        amount     INTEGER NOT NULL,
        note       TEXT,
        FOREIGN KEY (order_id) REFERENCES sales_orders(order_id)
    );
''')

cur.execute('''
    CREATE TABLE item_catalog (
        item_name TEXT PRIMARY KEY
    );
''')

conn.commit()

## set a few data


cur.execute(
    "INSERT INTO companies (company_id,name,address,zip_code) VALUES (?, ?, ?, ?)",
    ("1-1","全能", "台北市台北區台北街1-1號", 111)
)

cur.execute(
    "INSERT INTO sales_orders (company_id,order_date) VALUES (?, ?)",
    ("1-1","2114-10-29")
)

cur.execute(
    '''INSERT INTO order_items (order_id,item_name,
                              outer_diameter,quantity,
                              unit_price,amount
                              ) VALUES (?, ?, ?, ?, ?, ?)''',
    (1,"1-1","HSS 鋸片",150,2,300)
)
cur.execute(
    '''INSERT INTO order_items (order_id,item_name,
                              outer_diameter,quantity,
                              unit_price,amount
                              ) VALUES (?, ?, ?, ?, ?, ?)''',
    (1,"1-1","丸刀",150,2,300)
)
## python expect a tuple as input, if not ',',
#  it will take text as tuple, and treat each character as an input
cur.execute(
    "INSERT INTO item_catalog (item_name) VALUES (?)",
    ("HSS 鋸片",)
)
cur.execute(
    "INSERT INTO item_catalog (item_name) VALUES (?)",
    ("丸刀",)
)

conn.commit()

#### type(row)=tuple =(xxx, xxx, ...)
#### if text is wanted, use row[0]
cur.execute("SELECT * FROM companies")
for row in cur.fetchall(): # for row in cur: 也可以
    print(row)
cur.execute("SELECT * FROM sales_orders")
for row in cur.fetchall(): # for row in cur: 也可以
    print(row)
cur.execute("SELECT * FROM order_items")
for row in cur.fetchall(): # for row in cur: 也可以
    print(row)
    

cur.execute("SELECT * FROM item_catalog")
for row in cur.fetchall(): # for row in cur: 也可以
    print(row)

conn.close()