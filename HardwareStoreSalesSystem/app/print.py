import os
from datetime import datetime
from docxtpl import DocxTemplate

#請款單用
from app.paths import EXPORT_DIR,INVOICE_TEMPLATE_DIR
from app.models import AllQuotesCurrentPeriod
from app.database import get_company, enqueue_label

#地址貼紙用
from app.paths import LABEL_TEMPLATE_DIR, EXPORT_DIR
from app.database import get_pending_labels, get_next_label_cell, mark_labels_printed

# ============================================================
# 印出請款單
# ============================================================

def _to_date(s):
    """'YYYY-MM-DD' 字串 -> datetime"""
    return datetime.strptime(s, "%Y-%m-%d")

def _fmt(n):
    """數字加千分位，如 12345 -> '12,345'"""
    return f"{n:,}"

def split_by_cycles(quotes, cycle_starts):
    """
    依會計週期把 quotes 分成 subquotes。
    輸入: quotes = Quote list；cycle_starts = 各週期開始日 'YYYY-MM-DD' 的 list
    輸出: AllQuotesCurrentPeriod list，由舊到新，最後一個是本期
    範圍: 開始日[i] <= 日期 < 開始日[i+1]；最後一個週期沒有上限
          早於第一個開始日的 quote 不列入
    """
    starts = sorted(cycle_starts, key=_to_date)
    groups = [[] for _ in starts]

    for q in quotes:
        d = _to_date(q.order_date)
        # 由新往舊找，第一個「開始日 <= 單據日期」的週期就是它的歸屬
        for i in range(len(starts) - 1, -1, -1):
            if _to_date(starts[i]) <= d:
                groups[i].append(q)
                break

    return [AllQuotesCurrentPeriod(g, s) for g, s in zip(groups, starts)]


def build_data(company, periods):
    """
    把分好的週期整理成模板要的資料。
    前期: 本期以前、且有單據的週期（沒有單據的前期不印）
    本期: 最後一個週期，不印尚欠
    總欠額: 前期尚欠 + 本期金額 + 本期稅額
    """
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


def print_invoice(quotes, cycles_str):
    """
    產生一家公司的請款單 .docx。
    輸入: quotes = 同一家公司的 Quote list
          cycles_str = 各週期開始日 'YYYY-MM-DD' 的 list（使用者輸入）
    輸出: 產生的 .docx 路徑
    """
    if not cycles_str:
        raise ValueError("至少要輸入一個會計週期開始日")
    if not quotes:
        raise ValueError("沒有任何銷貨單")

    company_ids = {q.company_id for q in quotes}
    if len(company_ids) != 1:
        raise ValueError(f"quotes 必須是同一家公司，目前有：{company_ids}")

    company = get_company(quotes[0].company_id)
    if company is None:
        raise ValueError(f"查不到公司編號 {quotes[0].company_id}")

    periods = split_by_cycles(quotes, cycles_str)
    data = build_data(company, periods)

    doc = DocxTemplate(INVOICE_TEMPLATE_DIR)
    doc.render(data)

    month = periods[-1].month_name.strip()
    out_path = os.path.join(EXPORT_DIR, f"請款單_{company.name}_{month}月.docx")
    doc.save(out_path)
    return out_path


def approve_invoice(company_id):
    """
    請款單人工審核通過時呼叫：把這家公司加進待印標籤佇列。
    輸出: 同 enqueue_label，"Success" / "AlreadyQueued" / "IntegrityError"
    標籤累積後用 label.print_pending_labels() 批次印出
    """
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
    doc.render({"rows": rows})

    
    out_path = os.path.join(EXPORT_DIR, out_name)
    doc.save(out_path)
    return out_path


def print_pending_labels():
    """
    批次印出佇列裡所有還沒印的標籤。
    自動從貼紙的下一個空格開始，印完更新空格位置並標記為已印。
    輸出: 產生的 .docx 路徑；佇列是空的回傳 None
    """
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
    from database import get_quotes_by_company

    # 範例：三個週期，最後一個是本期
    cycles = ["2026-09-15", "2026-10-15", "2026-11-15"]
    quotes = get_quotes_by_company("2-3", start_date=cycles[0])   # 只抓第一個週期以後的單
    print(print_invoice(quotes, cycles))

    path = print_pending_labels()
    print(path if path else "沒有待印的標籤")
