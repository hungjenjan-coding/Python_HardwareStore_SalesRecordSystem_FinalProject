import os
from datetime import datetime
from docxtpl import DocxTemplate
from app.database import get_pending_labels, get_next_label_cell, mark_labels_printed

_HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE = os.path.join(_HERE, "標籤模板.docx")   # A4，2 欄 x 6 列，每張 105 x 49.5 mm
OUTPUT_DIR = os.path.join(_HERE, "輸出")
LABELS_PER_SHEET = 12

_BLANK = {"zip_code": "", "address": "", "name": ""}   # 空白標籤（模板不會印「台啟」）


def print_labels(companies, skip=0, out_name="地址標籤.docx"):
    """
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

    doc = DocxTemplate(TEMPLATE)
    doc.render({"rows": rows})

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    out_path = os.path.join(OUTPUT_DIR, out_name)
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
    path = print_pending_labels()
    print(path if path else "沒有待印的標籤")
