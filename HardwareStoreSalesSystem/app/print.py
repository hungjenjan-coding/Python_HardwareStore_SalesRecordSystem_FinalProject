import os
import calendar
from copy import deepcopy
from datetime import date, datetime, timedelta
from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Twips
from docxtpl import DocxTemplate

#請款單用
from app.paths import EXPORT_DIR,INVOICE_TEMPLATE_DIR
from app.models import AllQuotesCurrentPeriod
from app.database import (get_company, get_quotes_by_company, enqueue_label, MONTH_END,
                          get_pending_invoices, mark_invoices_printed)

#地址貼紙用
from app.paths import LABEL_TEMPLATE_DIR, EXPORT_DIR
from app.database import get_pending_labels, get_next_label_cell, mark_labels_printed

# ============================================================
# 印出請款單
# ============================================================
# 流程（搜尋頁「匯出請款單」按鈕）：
#   1. 按一次 → database.enqueue_invoice(公司, 開始日, 結束日) 放進待印佇列
#   2. 累積好了 → print_pending_invoices() 把佇列裡全部合併成一個 A4 的 .docx
#      模板是 A6，一張 A4 放 4 張（2 x 2），印完沿虛線裁開
#
# 會計週期由公司的 settle_day（結算日）決定，日期範圍決定要印哪幾期：
#   settle_day = 25  → 週期是「上個月 26 號 ~ 這個月 25 號」
#   settle_day = 0   → 月底結算，週期就是「1 號 ~ 月底」（MONTH_END）
#   settle_day 比那個月的天數大（例如 31 號遇到 2 月）→ 那個月就在月底結算
#   結束日所在的那一期 = 本期；開始日 ~ 本期之前、有單的週期 = 前期
#   只算開始日 ~ 結束日之間的單
# 月份名稱沿用 AllQuotesCurrentPeriod 的規則（看週期開始日：15 號以前算當月，之後算下個月）

def _to_date(s):
    """'YYYY-MM-DD' 字串 -> date"""
    print('print.py _to_date()')
    return datetime.strptime(s, "%Y-%m-%d").date()

def _fmt(n):
    """數字加千分位，如 12345 -> '12,345'"""
    print('print.py _fmt()')
    return f"{n:,}"

def _prev_month(year, month):
    print('print.py _prev_month()')
    return (year - 1, 12) if month == 1 else (year, month - 1)

def _next_month(year, month):
    print('print.py _next_month()')
    return (year + 1, 1) if month == 12 else (year, month + 1)

def _settle_date(year, month, settle_day):
    """某年某月的結算日（date）。月底結算或結算日超過當月天數時，回傳當月最後一天"""
    print('print.py _settle_date()')
    last = calendar.monthrange(year, month)[1]
    if settle_day == MONTH_END or settle_day > last:
        return date(year, month, last)
    return date(year, month, settle_day)

def period_of(d, settle_day):
    """
    找出日期 d 屬於哪個會計週期。
    輸入: d = date；settle_day = 公司的結算日（0 代表月底）
    輸出: (開始日, 結束日) 兩個 date，含頭尾
    """
    print('print.py period_of()')
    end = _settle_date(d.year, d.month, settle_day)
    if d > end:                                   # 已經過了這個月的結算日，算下一期
        end = _settle_date(*_next_month(d.year, d.month), settle_day)
    start = _settle_date(*_prev_month(end.year, end.month), settle_day) + timedelta(days=1)
    return start, end


def split_by_settle_day(quotes, settle_day, start_date, end_date):
    """
    依結算日把 quotes 分成一期一期。
    輸入: quotes = Quote list（日期都在 start_date ~ end_date 之間）
          settle_day = 公司的結算日
          start_date / end_date = 日期範圍（date）
    輸出: AllQuotesCurrentPeriod list，由舊到新，最後一個是本期（end_date 所在的那一期）；
          中間沒有單的週期也會有（quotes_count = 0）
    """
    print('print.py split_by_settle_day()')
    ranges = [period_of(end_date, settle_day)]
    while ranges[0][0] > start_date:              # 往前補週期，直到蓋住開始日
        ranges.insert(0, period_of(ranges[0][0] - timedelta(days=1), settle_day))

    groups = [[] for _ in ranges]
    for q in quotes:
        d = _to_date(q.order_date)
        for i, (s, e) in enumerate(ranges):
            if s <= d <= e:
                groups[i].append(q)
                break

    return [AllQuotesCurrentPeriod(g, s.isoformat()) for g, (s, _) in zip(groups, ranges)]


def build_data(company, periods):
    """
    把分好的週期整理成模板要的資料。
    前期: 本期以前、且有單據的週期（沒有單據的前期不印）
    本期: 最後一個週期，不印尚欠
    總欠額: 前期尚欠 + 本期金額 + 本期稅額
    """
    print('print.py build_data()')
    past = [p for p in periods[:-1] if p.quotes_count > 0]
    current = periods[-1]

    return {
        "公司名稱": company.name,
        "前期": [
            {"月份": p.month_name,
             "金額": _fmt(p.month_amount),
             "稅額": _fmt(p.month_tax),
             "尚欠": _fmt(p.month_total)}
            for p in past
        ],
        "本月": {
            "月份": current.month_name,
            "金額": _fmt(current.month_amount),
            "稅額": _fmt(current.month_tax),
        },
        "總欠額": _fmt(sum(p.month_total for p in past) + current.month_total),
    }


def invoice_data(company_id, start_date, end_date):
    """
    算出一張請款單要填的資料。
    輸入: company_id = 公司編號，如 "2-3"
          start_date / end_date = 'YYYY-MM-DD'，含頭尾
    輸出: 給模板的 dict（見 build_data）
    錯誤: 查不到公司、開始日晚於結束日、範圍內沒有單 → ValueError（訊息可以直接顯示給使用者）
    """
    print('print.py invoice_data()')
    company = get_company(company_id)
    if company is None:
        raise ValueError(f"查不到公司編號 {company_id}")

    start_date = _to_date(start_date)
    end_date = _to_date(end_date)
    if start_date > end_date:
        raise ValueError("開始日期不能晚於結束日期")

    quotes = get_quotes_by_company(company_id, start_date.isoformat(), end_date.isoformat())
    if not quotes:
        raise ValueError(f"{company.name} 在 {start_date} ~ {end_date} 沒有任何銷貨單")

    periods = split_by_settle_day(quotes, company.settle_day, start_date, end_date)
    return build_data(company, periods)


# ---------- A6 合併到 A4 ----------
# 單位都是 twip（1/20 pt，Word 內部用的單位；1 公分 = 567 twip）
# A4 = 11906 x 16838，A6 = 5953 x 8391，A4 剛好放 2 x 2 張 A6
# 頁邊界留 5mm（印表機邊緣印不到），格子內再補到每張 A6 的四邊都是 1 公分（跟模板一樣）
# 格子的分界剛好在 A4 的正中間（= A6 的邊），對折或從中間裁開就是 A6
INVOICES_PER_SHEET = 4
_A4_W, _A4_H = 11906, 16838
_PAGE_MARGIN = 284
_CELL_MARGIN = 283
_A6_MARGIN = 567                                 # 模板的頁邊界：內容離 A6 邊緣 1 公分
_CELL_W = _A4_W // 2 - _PAGE_MARGIN              # 5669：左右兩格的分界剛好在 A4 正中間
_ROW_H_TOP = _A4_H // 2 - _PAGE_MARGIN           # 8135：上下兩格的分界剛好在 A4 正中間
# 下面那一格不用頂到底，留一點位置給表格後面 Word 規定要有的段落，不然會多一頁空白
_ROW_H_BOTTOM = 8000
# 注意：Word 的「固定列高」不包含格子的下邊界，設了下邊界整列會變高、擠到下一頁，
# 所以格子只留上、左、右邊界，下面不留


def _render_invoice(data):
    """用模板產生一張 A6 請款單，回傳它內文的 XML 元素（不含頁面設定）"""
    print('print.py _render_invoice()')
    doc = DocxTemplate(INVOICE_TEMPLATE_DIR)
    # autoescape=True：docxtpl 預設不跳脫特殊字元，公司名稱若有 & < >（例如 "A&B"），
    # 產生的 XML 會壞掉，那一行文字整個消失而且不報錯。打開它，這些字元會自動轉成 &amp; &lt; &gt;
    doc.render(data, autoescape=True)
    body = doc.docx.element.body
    return [deepcopy(el) for el in body if el.tag != qn("w:sectPr")]


def _set(parent, tag, **attrs):
    """在 parent 底下加一個 <w:tag w:屬性=值 ...>，回傳它"""
    print('print.py _set()')
    el = OxmlElement(tag)
    for k, v in attrs.items():
        el.set(qn(f"w:{k}"), str(v))
    parent.append(el)
    return el


def _setup_sheet_table(table):
    """把表格設成固定大小、格子內留邊、不印框線"""
    print('print.py _setup_sheet_table()')
    # Word 對 tblPr 裡面的順序很嚴格（tblStyle, tblW, tblInd, tblBorders, tblLayout, tblCellMar, tblLook）
    # 所以先把 python-docx 預設放的 tblW、tblLook 拿掉，再照順序加
    tblPr = table._tbl.tblPr
    for tag in ("w:tblW", "w:tblLook"):
        for el in tblPr.findall(qn(tag)):
            tblPr.remove(el)
    _set(tblPr, "w:tblW", w=_CELL_W * 2, type="dxa")
    # Word 預設會把表格往左推「格子左邊界」那麼多（讓格子裡的字對齊頁邊界），
    # 整張就偏左 5mm；往右縮回來，格子的邊才會剛好在頁邊界上
    _set(tblPr, "w:tblInd", w=_CELL_MARGIN, type="dxa")
    borders = _set(tblPr, "w:tblBorders")
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        _set(borders, f"w:{side}", val="nil")
    _set(tblPr, "w:tblLayout", type="fixed")
    mar = _set(tblPr, "w:tblCellMar")
    for side, w in (("top", _CELL_MARGIN), ("left", _CELL_MARGIN),
                    ("bottom", 0), ("right", _CELL_MARGIN)):
        _set(mar, f"w:{side}", w=w, type="dxa")

    for col in table.columns:
        col.width = Twips(_CELL_W)
    for i, row in enumerate(table.rows):
        trPr = row._tr.get_or_add_trPr()
        _set(trPr, "w:cantSplit")
        height = _ROW_H_TOP if i % 2 == 0 else _ROW_H_BOTTOM   # 一頁兩列：上、下
        _set(trPr, "w:trHeight", val=height, hRule="exact")
        for j, cell in enumerate(row.cells):
            cell.width = Twips(_CELL_W)
            # 每張 A6 的內容都要離自己的四邊 1 公分（跟模板一樣）：
            # 靠 A4 外側那邊已經有 5mm 頁邊界，格子只要再留 5mm；靠 A4 中間那邊要留滿 1 公分
            # 下邊界一律 0（見上面的注意），所以上下只設上邊界
            tcMar = _set(cell._tc.get_or_add_tcPr(), "w:tcMar")
            _set(tcMar, "w:top", w=_CELL_MARGIN if i % 2 == 0 else _A6_MARGIN, type="dxa")
            _set(tcMar, "w:left", w=_CELL_MARGIN if j == 0 else _A6_MARGIN, type="dxa")
            _set(tcMar, "w:right", w=_A6_MARGIN if j == 0 else _CELL_MARGIN, type="dxa")


def merge_invoices_to_a4(data_list, out_path):
    """
    把好幾張 A6 請款單排在 A4 上（由左到右、由上到下，一頁 4 張），存成一個 .docx。
    輸入: data_list = 每張請款單的模板資料（invoice_data 的回傳值）的 list
          out_path = 存檔路徑
    輸出: out_path
    注意: 一張 A6 的內容太長（前期太多）會被格子切掉，印之前先看一下
    """
    print('print.py merge_invoices_to_a4()')
    # 用模板本身當底，樣式、字型才會一樣；把內容清掉、頁面改成 A4
    doc = Document(INVOICE_TEMPLATE_DIR)
    body = doc.element.body
    for el in list(body):
        if el.tag != qn("w:sectPr"):
            body.remove(el)
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Twips(_A4_W), Twips(_A4_H)
    sec.top_margin = sec.bottom_margin = Twips(_PAGE_MARGIN)
    sec.left_margin = sec.right_margin = Twips(_PAGE_MARGIN)

    rows = (len(data_list) + 1) // 2
    table = doc.add_table(rows=rows, cols=2)
    _setup_sheet_table(table)

    for i, data in enumerate(data_list):
        cell = table.cell(i // 2, i % 2)
        tc = cell._tc
        for p in tc.findall(qn("w:p")):          # 拿掉新格子預設的空段落
            tc.remove(p)
        elements = _render_invoice(data)
        for el in elements:
            tc.append(el)
        if not elements or elements[-1].tag != qn("w:p"):   # Word 規定格子最後要是段落
            tc.append(OxmlElement("w:p"))

    # 表格後面 Word 一定要有一個段落，沒有的話 Word 會自己補一個正常大小的，被擠到下一頁變空白頁
    # 所以自己放一個縮到 1pt 高的
    tail = OxmlElement("w:p")
    pPr = _set(tail, "w:pPr")
    _set(pPr, "w:spacing", before=0, after=0, line=20, lineRule="exact")
    _set(_set(pPr, "w:rPr"), "w:sz", val=2)
    body.insert(list(body).index(table._tbl) + 1, tail)

    doc.save(out_path)
    return out_path


def print_invoice(company_id, start_date, end_date):
    """
    直接產生一家公司的請款單（單獨一張，也是排在 A4 左上角）。
    平常 UI 用佇列 + print_pending_invoices；這個留給測試或只要印一張的時候用。
    輸出: 產生的 .docx 路徑
    """
    print('print.py print_invoice()')
    data = invoice_data(company_id, start_date, end_date)
    month = data["本月"]["月份"].strip()
    # 檔名用公司編號（如 2-3），不用公司名稱：名稱裡可能有 \ / : * ? 這些檔名不能用的符號
    out_path = os.path.join(EXPORT_DIR, f"請款單_{company_id}_{month}月.docx")
    return merge_invoices_to_a4([data], out_path)


def print_pending_invoices():
    """
    批次印出佇列裡所有還沒印的請款單，合併成一個 A4 的 .docx，印完標記為已印；
    同時把這些公司的地址標籤一起印出來（加進標籤佇列，再呼叫 print_pending_labels）。
    輸出: (請款單 .docx 路徑, 地址標籤 .docx 路徑, 失敗清單)
          佇列是空的 → (None, None, [])
          失敗清單是 (company_id, 原因) 的 list，例如那段日期的單後來被刪光了；
          失敗的那幾筆不會標記為已印，留在佇列裡，也不會印它的標籤
    """
    print('print.py print_pending_invoices()')
    pending = get_pending_invoices()
    if not pending:
        return None, None, []

    data_list, done_ids, done_companies, failed = [], [], [], []
    for queue_id, company_id, start, end in pending:
        try:
            data_list.append(invoice_data(company_id, start, end))
            done_ids.append(queue_id)
            done_companies.append(company_id)
        except ValueError as e:
            failed.append((company_id, str(e)))

    if not data_list:
        return None, None, failed

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = merge_invoices_to_a4(data_list, os.path.join(EXPORT_DIR, f"請款單_{stamp}.docx"))
    mark_invoices_printed(done_ids)

    # 地址標籤：同一家公司印了好幾張請款單也只會有一張標籤（enqueue_label 不重複加入）
    for company_id in done_companies:
        enqueue_label(company_id)
    label_path = print_pending_labels()
    return path, label_path, failed


def approve_invoice(company_id):
    """
    請款單人工審核通過時呼叫：把這家公司加進待印標籤佇列。
    輸出: 同 enqueue_label，"Success" / "AlreadyQueued" / "IntegrityError"
    標籤累積後用 label.print_pending_labels() 批次印出
    """
    print('print.py approve_invoice()')
    return enqueue_label(company_id)

# ============================================================
# 印出地址貼紙
# ============================================================
# 需要在main_window按下儲存時在那裏呼叫database.enqueue_label()

LABELS_PER_SHEET = 12
_BLANK = {"zip_code": "", "address": "", "name": ""}   # 空白標籤（模板不會印「台啟」）

def print_labels(companies, skip=0, out_name="地址標籤.docx"):
    """
    內部使用
    產生信封地址標籤 .docx。
    輸入: companies = Company list
          skip = 前面跳過幾格（貼紙用過一部分時使用，由左到右、由上到下數）
    輸出: 產生的 .docx 路徑
    一頁 12 張，超過自動換頁；最後不足的格子留空
    """
    print('print.py print_labels()')
    cells = [_BLANK] * skip
    for c in companies:
        cells.append({
            "zip_code": c.zip_code or "",   # 資料庫可能是 None
            "address": c.address or "",
            "name": c.name,
        })
    if len(cells) % 2:                     # 一列兩格，單數補一格空白
        cells.append(_BLANK)

    rows = [cells[i:i + 2] for i in range(0, len(cells), 2)]   # 每兩格組成一列

    doc = DocxTemplate(LABEL_TEMPLATE_DIR)
    # autoescape=True：理由同 _render_invoice。標籤上的公司名稱、地址也可能含 & < >，不跳脫會整格文字消失
    doc.render({"rows": rows}, autoescape=True)

    
    out_path = os.path.join(EXPORT_DIR, out_name)
    doc.save(out_path)
    return out_path


def print_pending_labels():
    """
    批次印出佇列裡所有還沒印的標籤。
    自動從貼紙的下一個空格開始，印完更新空格位置並標記為已印。
    輸出: 產生的 .docx 路徑；佇列是空的回傳 None
    """
    print('print.py print_pending_labels()')
    pending = get_pending_labels()
    if not pending:
        return None

    skip = get_next_label_cell()
    companies = [c for _, c in pending]
    stamp = datetime.now().strftime("%Y%m%d_%H%M")
    path = print_labels(companies, skip=skip, out_name=f"地址標籤_{stamp}.docx")

    next_cell = (skip + len(companies)) % LABELS_PER_SHEET   # 剛好用完一張就回到 0
    mark_labels_printed([qid for qid, _ in pending], next_cell)
    return path


if __name__ == '__main__':
    # 在 HardwareStoreSalesSystem/ 底下用  python -m app.print  執行
    print(print_invoice("2-3", "2026-09-15", "2026-12-10"))

    path = print_pending_labels()
    print(path if path else "沒有待印的標籤")
