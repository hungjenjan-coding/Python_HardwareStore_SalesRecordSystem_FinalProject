"""
函式簽名檔：database.py、print.py、label.py 對外的函式（給組員查用，只有介面、沒有實作）

這個檔案只是說明書，不要 import 它。真正要呼叫時：
    from app.database import init_db, add_company, get_quote, ...
    from app.print import print_invoice, approve_invoice
    from app.label import print_pending_labels
傳進傳出的物件（Company / Item / Quote / AllQuotesCurrentPeriod）定義在 app/models.py。
型別標註只是說明用，真正的程式碼裡沒有寫。底線開頭的內部函式（_create_tables 之類）不列在這裡。

database.py 寫入類函式（新增/修改/刪除）統一回傳字串：
    "Success"         成功
    "IntegrityError"  違反限制（編號重複、必填欄位是 None、外鍵擋住…）
    "NotFound"        要修改/刪除的東西不存在
    "AlreadyQueued"   只有 enqueue_label 會有：這家公司已經在待印佇列裡
查詢類函式查不到時：單筆回傳 None，多筆回傳空 list。
查出來的 Quote 都會帶好 quote.company_name（公司名稱），不用再自己 get_company。

整體流程（請款單與標籤）：
    print_invoice(...)        產生請款單，人工檢查
    approve_invoice(id)       審核通過，加進待印標籤佇列（內部呼叫 enqueue_label）
    print_pending_labels()    累積後批次印標籤（內部呼叫 get_pending_labels / mark_labels_printed）
"""

from __future__ import annotations

import sqlite3
from datetime import datetime
from typing import Optional

from app.models import AllQuotesCurrentPeriod, Company, Item, Quote


# ============================================================
# database.py
# ============================================================

# ---------- 連線 / 建表 ----------

def get_connection() -> sqlite3.Connection:
    """開啟資料庫連線（已開啟外鍵檢查）。用完要自己 close()。"""
    ...


def init_db() -> None:
    """
    建立資料表；表已存在就跳過，重複執行沒關係。程式一開始呼叫一次（main.py 已經呼叫了）。
    品名清單是空的時候（第一次建表）會放入預設常用品名：
    高速鋼鋸片、鎢鋼鋸片、鋼丸鋸、立銑刀、丸刀、焊刃側銑刀、磨利、運費、稅金
    """
    ...


# ---------- 公司 ----------

def add_company(company: Company) -> str:
    """
    新增一家公司。
    回傳 "Success"；公司編號已存在、或編號/名稱是 None 回傳 "IntegrityError"
    （兩種分不出來，UI 送出前最好先檢查名稱有沒有填）
    """
    ...


def get_company(company_id: str) -> Optional[Company]:
    """用編號查一家公司，如 get_company("2-3")。查不到回傳 None"""
    ...


def get_all_companies() -> list[Company]:
    """列出所有公司，照編號字串排序（"10-1" 會排在 "2-3" 前面）"""
    ...


def get_companies_with_quotes(start_date: Optional[str] = None,
                              end_date: Optional[str] = None) -> list[Company]:
    """
    列出在某段期間有銷貨單的公司，照編號排序（一次印整個月的請款單/信封用）。
    start_date / end_date 格式 'YYYY-MM-DD'，含頭尾；不給就是不限
    """
    ...


def update_company(company: Company) -> str:
    """
    用 company.company_id 找到公司，把名稱/地址/郵遞區號換成新的（編號不能改）。
    回傳 "Success"；編號不存在 "NotFound"；名稱是 None "IntegrityError"
    """
    ...


def delete_company(company_id: str) -> str:
    """
    刪除一家公司。
    回傳 "Success"；編號不存在 "NotFound"；這家公司還有銷貨單 "IntegrityError"（不能刪）
    """
    ...


# ---------- 銷貨單 ----------

def add_quote(quote: Quote) -> str:
    """
    新增一張銷貨單（含 quote.items 裡所有 Item）。
    單號 order_id 由資料庫自動產生，建 Quote 時不用給（留 None）；就算給了也會被忽略。
    回傳 "Success"，並自動把 quote.order_id 和每個 item.item_id 填上；
    公司編號不存在、或必填欄位是 None 時回傳 "IntegrityError"，整張單都不會寫入
    """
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
    品名只要「包含」輸入的字就算：打 "鋸片" 會找到 "高速鋼鋸片"、"鎢鋼鋸片"；英文不分大小寫。
    注意：每張單的 items 是整張單的所有品項，不只符合的那一項，介面要自己挑出來顯示
    """
    ...


def update_quote(quote: Quote) -> str:
    """
    修改一張已存在的單：公司、日期覆蓋，品項整批換成 quote.items。
    回傳 "Success"，並把每個 item.item_id 換成新的（舊的 item_id 作廢）；
    order_id 是 None 或不存在 "NotFound"；公司不存在、必填欄位是 None "IntegrityError"
    （失敗時整張單維持修改前的樣子）
    """
    ...


def delete_quote(order_id: int) -> str:
    """刪除一張單（連同所有品項）。回傳 "Success"；單號不存在 "NotFound" """
    ...


# ---------- 常用品名（下拉選單） ----------

def add_catalog_item(item_name: str) -> str:
    """
    新增一個常用品名（下拉選單用），如 "高速鋼鋸片"。
    回傳 "Success"；品名已存在或是 None 回傳 "IntegrityError"
    """
    ...


def delete_catalog_item(item_name: str) -> str:
    """
    從下拉選單拿掉一個品名（已經存在單裡的品項不受影響）。
    回傳 "Success"；清單裡本來就沒有 "NotFound"
    """
    ...


def get_catalog_items() -> list[str]:
    """列出所有常用品名字串，可直接丟進下拉選單（依字元編碼排序，中文不照筆畫）"""
    ...


# ---------- 標籤佇列（給 print.py / label.py 用，UI 通常不會直接呼叫） ----------

def enqueue_label(company_id: str) -> str:
    """
    把一家公司加進待印標籤佇列（請款單審核通過時呼叫，UI 請用 approve_invoice）。
    回傳 "Success"；已經在佇列等著印 "AlreadyQueued"（不重複加入）；公司編號不存在 "IntegrityError"
    """
    ...


def get_pending_labels() -> list[tuple[int, Company]]:
    """列出還沒印的標籤，照加入順序。每筆是 (queue_id, Company)；沒有就是空 list"""
    ...


def get_next_label_cell() -> int:
    """貼紙下一個空格的位置（0~11，由左到右、由上到下）。沒設定過就是 0"""
    ...


def set_next_label_cell(cell: int) -> None:
    """設定貼紙下一個空格（換新的一張貼紙時設為 0）"""
    ...


def mark_labels_printed(queue_ids: list[int], next_cell: int) -> None:
    """把一批標籤標記為已印，並同時更新貼紙下一個空格（兩件事一起寫入，不會只成功一半）"""
    ...


# ============================================================
# print.py（請款單）
# ============================================================

def print_invoice(quotes: list[Quote], cycles_str: list[str]) -> str:
    """
    產生一家公司的請款單。
    quotes：同一家公司的 Quote 清單
    cycles_str：各會計週期開始日（'YYYY-MM-DD'），最後一個是本期
    回傳：產生的 .docx 路徑（輸出/請款單*公司編號*月份月.docx）
    例外 ValueError：沒有週期、沒有 quotes、quotes 不是同一家公司、查不到公司
    """
    ...


def approve_invoice(company_id: str) -> str:
    """
    請款單審核通過時呼叫，把公司加進待印標籤佇列。
    回傳 "Success" / "AlreadyQueued"（已在佇列等著印）/ "IntegrityError"（公司編號不存在）
    """
    ...


def split_by_cycles(quotes: list[Quote], cycle_starts: list[str]) -> list[AllQuotesCurrentPeriod]:
    """
    把 quotes 依週期分組，每組建一個 AllQuotesCurrentPeriod。
    回傳：由舊到新，最後一個是本期
    範圍：開始日[i] <= 日期 < 開始日[i+1]，最後一期沒有上限；早於第一個開始日的 quote 不列入
    """
    ...


def build_data(company: Company, periods: list[AllQuotesCurrentPeriod]) -> dict:
    """
    整理成請款單模板要的字典。
    key：公司名稱、前期（清單，每筆有 月份/金額/稅額/尚欠）、本月（月份/金額/稅額）、總欠額
    沒有單據的前期不放進「前期」
    """
    ...


def _to_date(s: str) -> datetime:
    """內部用：'YYYY-MM-DD' 轉成日期"""
    ...


def _fmt(n: int) -> str:
    """內部用：加千分位，12345 -> '12,345'"""
    ...


# ============================================================
# label.py（地址標籤）
# ============================================================

def print_pending_labels() -> Optional[str]:
    """
    批次印出佇列裡所有還沒印的標籤。
    自動從貼紙的下一個空格開始；印完更新空格位置，並把這批標記為已印
    回傳：.docx 路徑（輸出/地址標籤*日期*時間.docx）；佇列是空的回傳 None
    """
    ...


def print_labels(companies: list[Company], skip: int = 0, out_name: str = "地址標籤.docx") -> str:
    """
    把指定的公司排進標籤模板。
    skip：跳過前面幾格（由左到右、由上到下數，一頁 12 格）
    回傳：.docx 路徑。不碰資料庫，也不會標記已印
    """
    ...


# ============================================================
# 用法範例
# ============================================================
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
#
# q.items.append(Item("丸刀", 1, 10, 10))
# update_quote(q)         # -> "Success"
# delete_quote(q.order_id)  # -> "Success"
# delete_company("2-3")   # -> "Success"（還有單的話是 "IntegrityError"）
#
# 請款單流程：
# path = print_invoice(quotes, ["2026-10-01", "2026-11-01"])   # 產生請款單，人工檢查
# approve_invoice("2-3")                                       # 審核通過 -> 進標籤佇列
# print_pending_labels()                                       # 累積後一次印標籤
