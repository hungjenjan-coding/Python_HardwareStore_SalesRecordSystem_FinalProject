"""
SQLite_1/database.py 的函式簽名（給組員查用，只有介面、沒有實作）

真正要呼叫時請 import database.py，不要 import 這個檔案：
    from database import init_db, add_company, get_quote, ...

傳進傳出的物件（Company / Item / Quote）定義在 reference/models.py。
寫入類函式統一回傳字串："Success" 或 "IntegrityError"。
查詢類函式查不到時：單筆回傳 None，多筆回傳空 list。
查出來的 Quote 都會帶好 quote.company_name（公司名稱），不用再自己 get_company。
"""

import sqlite3
from typing import Optional

from models import Company, Item, Quote  # reference/models.py


# ---------- 連線 / 建表 ----------

def get_connection() -> sqlite3.Connection:
    """開啟資料庫連線（已開啟外鍵檢查）。用完要自己 close()。"""
    ...


def init_db() -> None:
    """
    建立 4 張表；表已存在就跳過，重複執行沒關係。程式一開始呼叫一次。
    品名清單是空的時候（第一次建表）會放入預設常用品名：
    高速鋼鋸片、鎢鋼鋸片、鋼丸鋸、立銑刀、丸刀、焊刃側銑刀、磨利、運費、稅金
    """
    ...


# ---------- 新增 ----------

def add_company(company: Company) -> str:
    """
    新增一家公司。
    回傳 "Success"；公司編號已存在、或編號/名稱是 None 回傳 "IntegrityError"
    （兩種分不出來，UI 送出前最好先檢查名稱有沒有填）
    """
    ...


def add_quote(quote: Quote) -> str:
    """
    新增一張銷貨單（含 quote.items 裡所有 Item）。
    單號 order_id 由資料庫自動產生，建 Quote 時不用給（留 None）；就算給了也會被忽略。
    回傳 "Success"，並自動把 quote.order_id 和每個 item.item_id 填上；
    公司編號不存在、或必填欄位是 None 時回傳 "IntegrityError"，整張單都不會寫入
    """
    ...


def add_catalog_item(item_name: str) -> str:
    """
    新增一個常用品名（下拉選單用），如 "HSS 鋸片"。
    回傳 "Success"；品名已存在回傳 "IntegrityError"
    """
    ...


# ---------- 查詢 ----------

def get_company(company_id: str) -> Optional[Company]:
    """用編號查一家公司，如 get_company("2-3")。查不到回傳 None"""
    ...


def get_all_companies() -> list[Company]:
    """列出所有公司，照編號字串排序（"10-1" 會排在 "2-3" 前面）"""
    ...


def get_quote(order_id: int) -> Optional[Quote]:
    """
    用單號查一張銷貨單，items 裡已裝好 Item 物件，company_name 已帶好。查不到回傳 None
    單號是自動產生的，通常從 add_quote 後的 quote.order_id
    或 get_quotes_by_company 查到的結果拿，不是讓使用者自己編
    """
    ...


def get_quotes_by_company(company_id: str,
                          start_date: Optional[str] = None,
                          end_date: Optional[str] = None) -> list[Quote]:
    """
    查某家公司的所有銷貨單，照日期由舊到新。
    start_date / end_date 格式 'YYYY-MM-DD'，含頭尾；不給就是不限
    """
    ...


def get_quotes_by_date(start_date: Optional[str] = None,
                       end_date: Optional[str] = None) -> list[Quote]:
    """
    查所有公司在某段期間的銷貨單，照日期由舊到新。
    start_date / end_date 格式 'YYYY-MM-DD'，含頭尾；兩個都不給 = 全部的單
    """
    ...


def get_quotes_by_item(item_name: str,
                       start_date: Optional[str] = None,
                       end_date: Optional[str] = None) -> list[Quote]:
    """
    查有賣過某個品名的銷貨單，照日期由舊到新，可限定日期範圍（含頭尾）。
    品名只要「包含」輸入的字就算：打 "鋸片" 會找到 "HSS 鋸片"、"鎢鋼鋸片"；英文不分大小寫。
    注意：每張單的 items 是整張單的所有品項，不只符合的那一項，介面要自己挑出來顯示
    """
    ...


def get_catalog_items() -> list[str]:
    """列出所有常用品名字串，可直接丟進下拉選單（依字元編碼排序，中文不照筆畫）"""
    ...


# ---------- 用法範例 ----------
#
# init_db()
# add_company(Company("2-3", "某某工業社", "台北市...", "100"))   # -> "Success"
#
# q = Quote("2-3", "2026-11-18", [Item("六角螺帽", 10, 5, 50)])
# add_quote(q)            # -> "Success"
# print(q.order_id)       # 存完之後就有單號了
#
# get_quote(q.order_id).items[0].amount                     # -> 50
# get_quotes_by_company("2-3", "2026-11-01", "2026-11-30")  # -> [Quote, ...]
# get_quotes_by_date("2026-11-01", "2026-11-30")            # -> 這個月所有公司的單
# get_quotes_by_item("鋸片")                                # -> 所有賣過鋸片的單
