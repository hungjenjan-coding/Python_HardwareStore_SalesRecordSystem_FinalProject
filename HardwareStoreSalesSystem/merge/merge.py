"""
merge.py —— 把兩台電腦各自累積的 shop.db 合併成一個新的 shop.db

用法（平常雙擊「合併.bat」就好）：
    1. 把要合併的兩個 .db 放進這個資料夾（檔名隨便取，但不能叫 shop.db）
    2. 雙擊「合併.bat」
    3. 程式掃描兩份資料，把所有「有出入、疑似重複」的地方列在網頁上，一題一題由你選
    4. 全部選完按「確認並開始合併」，這個資料夾裡就會多出 shop.db 和一份合併報告
    5. 把兩個舊 .db 手動移出資料夾（資料夾裡超過 2 個 .db 時程式不會再執行，這是故意的）

規則：
    - 資料夾裡（只看第一層）剛好 2 個 .db 才會執行，其他副檔名的檔案不影響
    - 兩個來源檔只用「唯讀」開啟，絕對不會被改到
    - 任何疑點都不會自動處理，一定要你確認；中途關掉就什麼檔案都不會產生
    - 單號、品項號全部重新編（依訂單日期排序）
    - 待印標籤、待印請款單清空，貼紙下一格歸零（0）
    - 公司編號是唯一的身分：編號一樣就是同一家；名稱、地址等有出入就問你

只用 Python 標準函式庫，不需要先執行 setup.bat。
測試用：python merge.py 某個資料夾   （掃描指定資料夾，而不是這個檔案所在的資料夾）
"""

import difflib
import html
import json
import os
import sqlite3
import sys
import threading
import traceback
import unicodedata
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUTPUT_NAME = "shop.db"

# 合併會處理的 7 張表，欄位要跟 app/database.py 的 _create_tables 一樣。
# 兩份來源檔的欄位只要有一點不同就停下來（代表其中一份是不同版本的程式建的）。
EXPECTED_COLUMNS = {
    "companies": ["company_id", "name", "address", "zip_code", "settle_day"],
    "sales_orders": ["order_id", "company_id", "order_date"],
    "order_items": ["item_id", "order_id", "item_name", "outer_diameter", "thickness", "angle",
                    "inner_diameter", "teeth", "quantity", "unit_price", "amount", "note", "source"],
    "item_catalog": ["item_name"],
    "label_queue": ["queue_id", "company_id", "created_at", "printed_at"],
    "invoice_queue": ["queue_id", "company_id", "start_date", "end_date", "created_at", "printed_at"],
    "settings": ["key", "value"],
}

# 名稱相似判斷時，先把這些常見異體字換成同一個字
VARIANTS = str.maketrans({"臺": "台", "裏": "裡", "峯": "峰", "着": "著", "綫": "線", "啓": "啟"})
SIMILAR_RATIO = 0.8        # 名稱相似度門檻（0~1），越低問得越多
LABELS = ("A", "B")


class MergeError(Exception):
    """可以預期的失敗（檔案數量不對、欄位不一樣…），訊息直接顯示給使用者看。"""


# ============================================================
# 小工具：文字處理
# ============================================================

def txt(v):
    """None 當成空字串，其他轉文字。"""
    return "" if v is None else str(v)


def show(v):
    """給人看的文字。用「」框起來，這樣前後多餘的空白看得見。"""
    return "（空）" if v is None or v == "" else f"「{v}」"


def settle_text(v):
    if v == 0:
        return "月底"
    return txt(v) or "（空）"


def fmt_num(v):
    """100.0 → '100'，2.5 → '2.5'；None → ''。"""
    if v is None:
        return ""
    return f"{float(v):g}"


def num_key(v):
    return None if v is None else round(float(v), 4)


def norm_name(s):
    """名稱比對用：全形轉半形、去掉所有空白、異體字統一、不分大小寫。"""
    s = unicodedata.normalize("NFKC", txt(s))
    return "".join(s.split()).translate(VARIANTS).casefold()


def names_similar(a, b):
    na, nb = norm_name(a), norm_name(b)
    if not na or not nb:
        return False
    if na == nb:
        return True
    if min(len(na), len(nb)) >= 2 and (na in nb or nb in na):
        return True
    return difflib.SequenceMatcher(None, na, nb).ratio() >= SIMILAR_RATIO


# ============================================================
# 找來源檔、開檔、檢查
# ============================================================

def find_inputs(folder):
    dbs = sorted((p for p in folder.iterdir() if p.is_file() and p.suffix.lower() == ".db"),
                 key=lambda p: p.name.casefold())
    if len(dbs) != 2:
        names = "\n".join(f"    {p.name}" for p in dbs) or "    （沒有）"
        raise MergeError(
            f"這個資料夾裡要剛好有 2 個 .db 檔才能合併，目前有 {len(dbs)} 個：\n{names}\n"
            "請把多的移出去（上一次合併的舊檔、產生的 shop.db 都要移走），或補上缺的。")
    if any(p.name.casefold() == OUTPUT_NAME for p in dbs):
        raise MergeError(
            f"其中一個來源檔叫「{OUTPUT_NAME}」，會跟合併後的輸出檔撞名。\n"
            "請先把兩個舊檔手動改成別的名字（例如 舊1.db、舊2.db）。")
    return dbs


def open_readonly(path):
    conn = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("SELECT count(*) FROM sqlite_master").fetchone()
    except sqlite3.DatabaseError as e:
        conn.close()
        raise MergeError(f"「{path.name}」不是正常的 SQLite 資料庫檔：{e}")
    return conn


def table_columns(conn, table):
    return [r[1] for r in conn.execute(f"PRAGMA table_info({table})")]


def check_database(conn, name):
    """欄位版本、收款表、外鍵完整性。有問題就丟 MergeError。"""
    problems = []
    for table, expected in EXPECTED_COLUMNS.items():
        cols = table_columns(conn, table)
        if not cols:
            problems.append(f"  - 缺少資料表 {table}")
        elif set(cols) != set(expected):
            missing = sorted(set(expected) - set(cols))
            extra = sorted(set(cols) - set(expected))
            detail = []
            if missing:
                detail.append("缺欄位 " + "、".join(missing))
            if extra:
                detail.append("多欄位 " + "、".join(extra))
            problems.append(f"  - 資料表 {table}：{'；'.join(detail)}")
    if problems:
        raise MergeError(
            f"「{name}」的資料表結構跟目前的程式不一致（可能是別的版本建的）：\n"
            + "\n".join(problems) + "\n合併前要先讓兩份資料的結構一致。")

    # payments（收款）功能已經拿掉了，舊檔裡的空表可以忽略；有資料就不能默默丟掉
    if table_columns(conn, "payments"):
        n = conn.execute("SELECT count(*) FROM payments").fetchone()[0]
        if n:
            raise MergeError(f"「{name}」的 payments（收款）表裡有 {n} 筆資料，但合併程式不處理收款，"
                             "請先確認這些資料要怎麼辦。")

    bad = conn.execute("PRAGMA foreign_key_check").fetchall()
    if bad:
        raise MergeError(f"「{name}」有 {len(bad)} 筆資料指向不存在的資料（例如單子的公司不存在），"
                         "請先修好這份資料再合併。")


# ============================================================
# 讀資料
# ============================================================

class Side:
    """一份來源 .db 讀進記憶體後的樣子。"""

    def __init__(self, idx, path):
        self.idx = idx
        self.label = LABELS[idx]
        self.path = path
        self.name = path.name
        conn = open_readonly(path)
        try:
            check_database(conn, path.name)
            self.mtime = datetime.fromtimestamp(path.stat().st_mtime)
            self.companies = {r["company_id"]: dict(r)
                              for r in conn.execute("SELECT * FROM companies ORDER BY company_id")}
            items_by_order = {}
            for r in conn.execute("SELECT * FROM order_items ORDER BY item_id"):
                items_by_order.setdefault(r["order_id"], []).append(dict(r))
            self.orders = []
            for r in conn.execute("SELECT * FROM sales_orders ORDER BY order_id"):
                o = dict(r)
                o["side"] = idx
                o["items"] = items_by_order.get(o["order_id"], [])
                self.orders.append(o)
            self.item_count = sum(len(o["items"]) for o in self.orders)
            self.catalog = [r[0] for r in conn.execute("SELECT item_name FROM item_catalog ORDER BY rowid")]
            self.label_total = conn.execute("SELECT count(*) FROM label_queue").fetchone()[0]
            self.label_unprinted = conn.execute(
                "SELECT count(*) FROM label_queue WHERE printed_at IS NULL").fetchone()[0]
            self.invoice_total = conn.execute("SELECT count(*) FROM invoice_queue").fetchone()[0]
            self.invoice_unprinted = conn.execute(
                "SELECT count(*) FROM invoice_queue WHERE printed_at IS NULL").fetchone()[0]
            row = conn.execute("SELECT value FROM settings WHERE key='next_label_cell'").fetchone()
            self.next_cell = row[0] if row else None
        finally:
            conn.close()

    def date_range(self):
        dates = [o["order_date"] for o in self.orders]
        return f"{min(dates)} ~ {max(dates)}" if dates else "（沒有單）"

    def info_lines(self):
        return [
            ("檔名", self.name),
            ("最後修改", self.mtime.strftime("%Y-%m-%d %H:%M")),
            ("公司", f"{len(self.companies)} 家"),
            ("銷貨單", f"{len(self.orders)} 張（{self.item_count} 個品項）"),
            ("單的日期範圍", self.date_range()),
            ("品名清單", f"{len(self.catalog)} 個"),
        ]


# ============================================================
# 訂單的比對：指紋、對照列
# ============================================================

def item_norm(it):
    return (txt(it["item_name"]).strip(), num_key(it["outer_diameter"]), num_key(it["thickness"]),
            num_key(it["angle"]), num_key(it["inner_diameter"]), it["teeth"], it["quantity"],
            it["unit_price"], it["amount"], txt(it["note"]).strip(), it["source"])


def fingerprint(order):
    return tuple(sorted((item_norm(i) for i in order["items"]), key=repr))


def item_label(it):
    parts = [txt(it["item_name"])]
    for title, key in (("外徑", "outer_diameter"), ("厚", "thickness"), ("角度", "angle"), ("內徑", "inner_diameter")):
        if it[key] is not None:
            parts.append(f"{title}{fmt_num(it[key])}")
    if it["teeth"] is not None:
        parts.append(f"{it['teeth']}齒")
    return " ".join(parts)


def item_value(it):
    s = f"x{it['quantity']}  單價{it['unit_price']}  ${it['amount']}"
    if it["source"]:
        s += f"  {it['source']}"
    if txt(it["note"]).strip():
        s += f"  備註：{it['note']}"
    return s


def order_rows(oa, ob, sides):
    """兩張單的品項對照列：[(標籤, A 的文字, B 的文字)]。同標籤的品項依序配對。"""
    def keyed(order):
        seen, out = {}, {}
        for it in order["items"]:
            label = item_label(it)
            seen[label] = seen.get(label, 0) + 1
            out[(label, seen[label])] = item_value(it)
        return out

    ka, kb = keyed(oa), keyed(ob)
    keys = list(ka) + [k for k in kb if k not in ka]
    rows = []
    for label, n in keys:
        shown = label if n == 1 else f"{label}（第 {n} 筆）"
        rows.append((shown, ka.get((label, n), "（沒有）"), kb.get((label, n), "（沒有）")))
    return rows


def company_label(side, cid):
    c = side.companies.get(cid)
    return f"{cid} {c['name']}" if c else cid


# ============================================================
# 掃描：產生疑點清單
# ============================================================

def company_rows(ca, cb):
    def val(c, key, fn):
        return "（沒有這家）" if c is None else fn(c[key])
    return [
        ("公司編號", val(ca, "company_id", txt), val(cb, "company_id", txt)),
        ("名稱", val(ca, "name", show), val(cb, "name", show)),
        ("地址", val(ca, "address", show), val(cb, "address", show)),
        ("郵遞區號", val(ca, "zip_code", show), val(cb, "zip_code", show)),
        ("結算日", val(ca, "settle_day", settle_text), val(cb, "settle_day", settle_text)),
    ]


def scan(sides):
    """
    比對兩份資料，回傳 (疑點清單, 自動處理的說明, 公司編號對應 alias)。
    疑點的格式：{"title", "headers", "rows", "options": [(顯示文字, 動作代號)], "ref": {...}}
    """
    a, b = sides
    headers_ab = ["欄位", f"A（{a.name}）", f"B（{b.name}）"]
    issues = []

    # ---- 1. 公司：編號一樣，內容有出入 ----
    same_ids = sorted(set(a.companies) & set(b.companies))
    identical = 0
    for cid in same_ids:
        ca, cb = a.companies[cid], b.companies[cid]
        diff = [label for label, key in (("名稱", "name"), ("地址", "address"),
                                         ("郵遞區號", "zip_code"), ("結算日", "settle_day"))
                if txt(ca[key]) != txt(cb[key])]
        if not diff:
            identical += 1
            continue
        issues.append({
            "title": f"公司編號 {cid}：兩邊的{'、'.join(diff)}不一樣",
            "headers": headers_ab, "rows": company_rows(ca, cb),
            "options": [("用 A 的內容", "use_a"), ("用 B 的內容", "use_b")],
            "ref": {"type": "company_fields", "cid": cid},
        })

    # ---- 2. 公司：編號不同、名稱相似（只比「只出現在一邊」的編號） ----
    only_a = sorted(set(a.companies) - set(b.companies))
    only_b = sorted(set(b.companies) - set(a.companies))
    alias_b = {}      # B 的編號 → 視為同一家的 A 編號（只用來讓下面的訂單比對一起看）
    for ia in only_a:
        for ib in only_b:
            if names_similar(a.companies[ia]["name"], b.companies[ib]["name"]):
                alias_b.setdefault(ib, ia)
                issues.append({
                    "title": f"編號不同但名稱相似，是同一家嗎？（A 的 {ia} / B 的 {ib}）",
                    "headers": headers_ab, "rows": company_rows(a.companies[ia], b.companies[ib]),
                    "options": [("是不同公司，兩家都留", "keep_both"),
                                (f"是同一家，用 A 的編號（{ia}）", "same_a"),
                                (f"是同一家，用 B 的編號（{ib}）", "same_b")],
                    "ref": {"type": "company_similar", "ia": ia, "ib": ib},
                })

    # ---- 3. 訂單：同公司同一天，兩邊都有 ----
    def group(side, alias):
        g = {}
        for o in side.orders:
            g.setdefault((alias.get(o["company_id"], o["company_id"]), o["order_date"]), []).append(o)
        return g

    ga, gb = group(a, {}), group(b, alias_b)
    paired = 0
    for key in sorted(set(ga) & set(gb)):
        cid, date = key
        la, lb = list(ga[key]), list(gb[key])
        pairs = []                                  # (A 的單, B 的單, 是否完全相同)
        rest_a = []
        for oa in la:
            for ob in lb:
                if fingerprint(oa) == fingerprint(ob):
                    pairs.append((oa, ob, True))
                    lb.remove(ob)
                    break
            else:
                rest_a.append(oa)
        while rest_a and lb:                        # 剩下的，兩兩挑品項重疊最多的湊成一對
            best = max(((oa, ob) for oa in rest_a for ob in lb),
                       key=lambda p: len(set(map(repr, fingerprint(p[0]))) & set(map(repr, fingerprint(p[1])))))
            pairs.append((best[0], best[1], False))
            rest_a.remove(best[0])
            lb.remove(best[1])
        for oa, ob, exact in pairs:
            paired += 2
            cid_a, cid_b = oa["company_id"], ob["company_id"]
            cname = company_label(a, cid_a) if cid_a == cid_b else f"{company_label(a, cid_a)} / {company_label(b, cid_b)}"
            rows = [("公司", company_label(a, cid_a), company_label(b, cid_b)),
                    ("日期", date, date)] + order_rows(oa, ob, sides)
            if exact:
                title = f"{cname} 在 {date}：兩邊有一模一樣的單（完全重複）"
                options = [("只留一份（A 的）", "keep_a"), ("只留一份（B 的）", "keep_b"),
                           ("兩份都留", "keep_both")]
            else:
                shared = set(map(repr, fingerprint(oa))) & set(map(repr, fingerprint(ob)))
                hint = "" if shared else "，品項完全不同，也許只是同一天各接了一張"
                title = f"{cname} 在 {date}：兩邊都有單但內容不完全一樣（部分重複{hint}）"
                options = [("兩張都留", "keep_both"), ("只留 A 的", "only_a"), ("只留 B 的", "only_b")]
            issues.append({
                "title": title, "headers": headers_ab, "rows": rows, "options": options,
                "ref": {"type": "order_pair", "a": oa["order_id"], "b": ob["order_id"], "exact": exact},
            })

    # ---- 4. 單內的算式：數量 × 單價 ≠ 金額（稅金、運費這種 source 是空的不算） ----
    for side in sides:
        for o in side.orders:
            bad = [it for it in o["items"]
                   if it["source"] is not None and it["quantity"] * it["unit_price"] != it["amount"]]
            if bad:
                rows = [(item_label(it), f"{it['quantity']} × {it['unit_price']} = {it['quantity'] * it['unit_price']}",
                         f"單上寫 {it['amount']}") for it in bad]
                issues.append({
                    "title": (f"{side.label} 的單（{company_label(side, o['company_id'])}，{o['order_date']}）"
                              "有品項的「數量 × 單價」不等於金額"),
                    "headers": ["品項", "數量 × 單價", "金額"], "rows": rows,
                    "options": [("已看過，照原樣保留", "ack")],
                    "ref": {"type": "amount_check"},
                })

    # ---- 5. 常用品名清單兩邊不一樣 ----
    if set(a.catalog) != set(b.catalog):
        only_ca = [x for x in a.catalog if x not in set(b.catalog)]
        only_cb = [x for x in b.catalog if x not in set(a.catalog)]
        rows = [("只有這邊有", "、".join(only_ca) or "（無）", "、".join(only_cb) or "（無）")]
        issues.append({
            "title": "常用品名清單（下拉選單）兩邊不一樣",
            "headers": headers_ab, "rows": rows,
            "options": [("兩邊合起來", "union"), ("只用 A 的", "only_a"), ("只用 B 的", "only_b")],
            "ref": {"type": "catalog"},
        })

    # ---- 6. 會被清空的東西，先讓你知道 ----
    for side in sides:
        if side.label_total or side.invoice_total or side.next_cell not in (None, "0"):
            rows = [("待印標籤", f"{side.label_total} 筆（還沒印 {side.label_unprinted} 筆）", "清空"),
                    ("待印請款單", f"{side.invoice_total} 筆（還沒印 {side.invoice_unprinted} 筆）", "清空"),
                    ("貼紙下一格", txt(side.next_cell) or "（沒有）", "0")]
            issues.append({
                "title": f"{side.label}（{side.name}）有列印佇列的資料，合併後會被清掉",
                "headers": ["項目", "目前", "合併後"], "rows": rows,
                "options": [("了解，清空", "ack")],
                "ref": {"type": "queue_notice"},
            })

    auto = [
        f"公司：兩邊內容完全相同 {identical} 家；只在 A 有 {len(only_a)} 家；只在 B 有 {len(only_b)} 家",
        f"銷貨單：A {len(a.orders)} 張、B {len(b.orders)} 張；其中 {paired} 張出現在上面的比對題，其餘直接合併",
        "單號、品項號會全部重新編（依訂單日期排序）",
    ]
    return issues, auto, alias_b


# ============================================================
# 套用你的選擇，算出合併結果
# ============================================================

def build_plan(sides, issues, answers):
    a, b = sides
    choice = {}                       # cid → 0(A) / 1(B)（欄位有出入的公司）
    remap = ({}, {})                  # remap[side][舊編號] = 新編號
    drop = set()                      # (side, order_id)
    catalog_mode = "union"
    final = {}                        # cid → 公司資料

    for issue, ans in zip(issues, answers):
        action = issue["options"][ans][1]
        ref = issue["ref"]
        if ref["type"] == "company_fields":
            choice[ref["cid"]] = 0 if action == "use_a" else 1
        elif ref["type"] == "company_similar" and action in ("same_a", "same_b"):
            ia, ib = ref["ia"], ref["ib"]
            if action == "same_a":
                if ib in remap[1] and remap[1][ib] != ia:
                    raise MergeError(f"B 的 {ib} 被你選成同時對應到不同的 A 公司，請重新選擇。")
                remap[1][ib] = ia
            else:
                if ia in remap[0] and remap[0][ia] != ib:
                    raise MergeError(f"A 的 {ia} 被你選成同時對應到不同的 B 公司，請重新選擇。")
                remap[0][ia] = ib
        elif ref["type"] == "order_pair":
            if action in ("keep_a", "only_a"):
                drop.add((1, ref["b"]))
            elif action in ("keep_b", "only_b"):
                drop.add((0, ref["a"]))
        elif ref["type"] == "catalog":
            catalog_mode = action

    # 公司
    for cid in set(a.companies) | set(b.companies):
        if cid in a.companies and cid in b.companies:
            final[cid] = dict((b if choice.get(cid, 0) == 1 else a).companies[cid])
        else:
            final[cid] = dict((a if cid in a.companies else b).companies[cid])
    for idx, mapping in enumerate(remap):
        for old, new in mapping.items():
            if new in remap[1 - idx] or new in remap[idx]:
                raise MergeError("公司編號的合併選擇互相矛盾（合併後的編號又被合併到別處），請重新選擇。")
            # 被併掉的那個編號從結果拿掉；留下來的編號本來就帶著該邊自己的公司內容
            final.pop(old, None)

    # 訂單：照日期排序後重新編號
    kept = [o for side in sides for o in side.orders if (side.idx, o["order_id"]) not in drop]
    kept.sort(key=lambda o: (o["order_date"], o["side"], o["order_id"]))
    for new_id, o in enumerate(kept, 1):
        o["new_id"] = new_id
        o["new_company"] = remap[o["side"]].get(o["company_id"], o["company_id"])
        if o["new_company"] not in final:
            raise MergeError(f"內部錯誤：單的公司 {o['new_company']} 不存在。")

    # 品名清單
    if catalog_mode == "only_a":
        catalog = list(a.catalog)
    elif catalog_mode == "only_b":
        catalog = list(b.catalog)
    else:
        catalog = list(a.catalog) + [x for x in b.catalog if x not in set(a.catalog)]

    return {"companies": final, "orders": kept, "catalog": catalog, "dropped": len(drop)}


# ============================================================
# 寫出 shop.db 並驗證
# ============================================================

def write_database(plan, sides, out_path):
    tmp = out_path.with_suffix(".db.tmp")
    if tmp.exists():
        tmp.unlink()
    src = open_readonly(sides[0].path)
    try:
        schema = {t: src.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (t,)).fetchone()[0]
                  for t in EXPECTED_COLUMNS}
    finally:
        src.close()

    out = sqlite3.connect(tmp)
    try:
        out.execute("PRAGMA foreign_keys = ON")
        for t in EXPECTED_COLUMNS:
            out.execute(schema[t])
        out.executemany(
            "INSERT INTO companies (company_id, name, address, zip_code, settle_day) VALUES (?,?,?,?,?)",
            [(c["company_id"], c["name"], c["address"], c["zip_code"], c["settle_day"])
             for _, c in sorted(plan["companies"].items())])
        out.executemany("INSERT INTO item_catalog (item_name) VALUES (?)", [(x,) for x in plan["catalog"]])
        for o in plan["orders"]:
            out.execute("INSERT INTO sales_orders (order_id, company_id, order_date) VALUES (?,?,?)",
                        (o["new_id"], o["new_company"], o["order_date"]))
            out.executemany(
                "INSERT INTO order_items (order_id, item_name, outer_diameter, thickness, angle, inner_diameter,"
                " teeth, quantity, unit_price, amount, note, source) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                [(o["new_id"], i["item_name"], i["outer_diameter"], i["thickness"], i["angle"],
                  i["inner_diameter"], i["teeth"], i["quantity"], i["unit_price"], i["amount"],
                  i["note"], i["source"]) for i in o["items"]])
        out.execute("INSERT INTO settings (key, value) VALUES ('next_label_cell', '0')")
        out.commit()

        # ---- 驗證：結果要跟「來源資料扣掉你選擇不留的」完全吻合 ----
        exp_orders = len(plan["orders"])
        exp_items = sum(len(o["items"]) for o in plan["orders"])
        exp_amount = sum(i["amount"] for o in plan["orders"] for i in o["items"])
        got_orders = out.execute("SELECT count(*) FROM sales_orders").fetchone()[0]
        got_items, got_amount = out.execute("SELECT count(*), coalesce(sum(amount),0) FROM order_items").fetchone()
        got_companies = out.execute("SELECT count(*) FROM companies").fetchone()[0]
        problems = []
        if got_orders != exp_orders:
            problems.append(f"單數不符：應為 {exp_orders}，實際 {got_orders}")
        if got_items != exp_items:
            problems.append(f"品項數不符：應為 {exp_items}，實際 {got_items}")
        if got_amount != exp_amount:
            problems.append(f"總金額不符：應為 {exp_amount}，實際 {got_amount}")
        if got_companies != len(plan["companies"]):
            problems.append(f"公司數不符：應為 {len(plan['companies'])}，實際 {got_companies}")
        if out.execute("PRAGMA foreign_key_check").fetchall():
            problems.append("外鍵檢查沒通過")
        if out.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            problems.append("資料庫完整性檢查沒通過")
        if problems:
            raise MergeError("合併結果驗證失敗，沒有產生 shop.db：\n  - " + "\n  - ".join(problems))
        stats = {"companies": got_companies, "orders": got_orders, "items": got_items, "amount": got_amount}
    except Exception:
        out.close()
        tmp.unlink(missing_ok=True)
        raise
    out.close()
    os.replace(tmp, out_path)
    return stats


# ============================================================
# 網頁確認
# ============================================================

PAGE_CSS = """
body { font-family: "Microsoft JhengHei", sans-serif; max-width: 920px; margin: 24px auto; color: #222; padding: 0 12px; }
h1 { font-size: 22px; } h2 { font-size: 16px; margin: 0 0 10px; }
.box { background: #f6f8fa; border-radius: 8px; padding: 10px 16px; margin: 12px 0; }
.card { border: 1px solid #ccc; border-radius: 8px; padding: 14px 18px; margin: 16px 0; }
.card.done { border-color: #4a9; background: #f4fbf8; }
table { border-collapse: collapse; width: 100%; margin-bottom: 10px; }
th, td { border: 1px solid #ddd; padding: 6px 10px; text-align: left; vertical-align: top; }
th { background: #f0f0f0; } tr.diff td { background: #fff3cd; }
.info td:first-child { width: 120px; color: #666; }
label { margin-right: 18px; cursor: pointer; display: inline-block; margin-bottom: 4px; }
button { font-size: 16px; padding: 8px 24px; margin-right: 12px; } button:disabled { opacity: .4; }
.bar { position: sticky; bottom: 0; background: #fff; border-top: 1px solid #ccc; padding: 10px 0; }
"""

PAGE_JS = """
const total = __TOTAL__;
function refresh() {
  let n = 0;
  for (let i = 0; i < total; i++) {
    const done = document.querySelector('input[name="q' + i + '"]:checked') !== null;
    document.getElementById('card' + i).classList.toggle('done', done);
    if (done) n++;
  }
  document.getElementById('progress').textContent = '已確認 ' + n + ' / ' + total;
  document.getElementById('submit').disabled = (n < total);
}
document.addEventListener('change', refresh);
async function submitAll() {
  const answers = [];
  for (let i = 0; i < total; i++) {
    answers.push(parseInt(document.querySelector('input[name="q' + i + '"]:checked').value));
  }
  await fetch('/submit', {method: 'POST', body: JSON.stringify(answers)});
  document.body.innerHTML = '<h1>已送出。可以關掉這個分頁，回到黑視窗看結果。</h1>';
}
async function cancelAll() {
  if (!confirm('確定取消？不會產生任何檔案。')) return;
  await fetch('/cancel', {method: 'POST', body: '{}'});
  document.body.innerHTML = '<h1>已取消，沒有產生任何檔案。可以關掉這個分頁。</h1>';
}
refresh();
"""


def build_page(sides, auto, issues):
    e = html.escape
    info = "".join(
        f"<div class=\"box\"><b>{s.label}</b>"
        "<table class=\"info\">" + "".join(f"<tr><td>{e(k)}</td><td>{e(v)}</td></tr>" for k, v in s.info_lines())
        + "</table></div>" for s in sides)
    cards = []
    for i, issue in enumerate(issues):
        rows = "".join(
            f"<tr class=\"{'diff' if a != b else ''}\"><td>{e(label)}</td><td>{e(a)}</td>"
            f"<td>{e(b)}{'　← 不同' if a != b else ''}</td></tr>"
            for label, a, b in issue["rows"])
        head = "".join(f"<th>{e(h)}</th>" for h in issue["headers"])
        radios = "".join(
            f"<label><input type=\"radio\" name=\"q{i}\" value=\"{j}\"> {e(o[0])}</label>"
            for j, o in enumerate(issue["options"]))
        cards.append(f"<div class=\"card\" id=\"card{i}\"><h2>疑點 {i + 1} / {len(issues)}：{e(issue['title'])}</h2>"
                     f"<table><tr>{head}</tr>{rows}</table>{radios}</div>")
    return (
        "<!DOCTYPE html><html lang=\"zh-Hant\"><head><meta charset=\"utf-8\"><title>合併確認</title>"
        f"<style>{PAGE_CSS}</style></head><body><h1>合併確認：共 {len(issues)} 個疑點要你決定</h1>"
        + info
        + "<div class=\"box\"><b>沒有疑點的部分會自動處理</b><ul>" + "".join(f"<li>{e(x)}</li>" for x in auto) + "</ul></div>"
        + "".join(cards)
        + "<div class=\"bar\"><span id=\"progress\"></span>　<button id=\"submit\" onclick=\"submitAll()\">確認並開始合併</button>"
        + "<button onclick=\"cancelAll()\">取消</button></div>"
        + f"<script>{PAGE_JS.replace('__TOTAL__', str(len(issues)))}</script></body></html>")


def ask_in_browser(sides, auto, issues):
    """開網頁讓使用者選。回傳每題選的選項索引 list；按取消回傳 None。"""
    page = build_page(sides, auto, issues).encode("utf-8")

    class Handler(BaseHTTPRequestHandler):
        timeout = 5   # 瀏覽器偷開的空連線 5 秒後自己斷掉，不要卡住真正的請求

        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(page)))
            self.end_headers()
            self.wfile.write(page)

        def do_POST(self):
            body = self.rfile.read(int(self.headers.get("Content-Length", 0))).decode("utf-8")
            status = 200
            if self.path == "/cancel":
                self.server.result = "cancel"
            elif self.path == "/submit":
                try:
                    ans = json.loads(body)
                    ok = (isinstance(ans, list) and len(ans) == len(issues) and
                          all(isinstance(x, int) and 0 <= x < len(i["options"]) for x, i in zip(ans, issues)))
                except ValueError:
                    ok = False
                if ok:
                    self.server.result = ans
                else:
                    status = 400
            self.send_response(status)
            self.send_header("Content-Length", "0")
            self.end_headers()

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)   # 只接受本機連線
    server.result = None
    server.timeout = 0.5
    url = f"http://127.0.0.1:{server.server_port}/"
    print(f"\n已在瀏覽器開啟確認頁面（如果沒有自動開，請手動貼上這個網址）：\n  {url}")
    print("在網頁上選完所有疑點、按「確認並開始合併」後，這裡會自動繼續。（Ctrl+C 可取消）")
    webbrowser.open(url)
    try:
        while server.result is None:
            server.handle_request()
    finally:
        server.server_close()
    return None if server.result == "cancel" else server.result


# ============================================================
# 報告
# ============================================================

def write_report(folder, sides, auto, issues, answers, stats, plan):
    path = folder / f"合併報告_{datetime.now():%Y%m%d_%H%M%S}.txt"
    lines = [f"合併時間：{datetime.now():%Y-%m-%d %H:%M:%S}", ""]
    for s in sides:
        lines.append(f"{s.label} = {s.name}")
        lines += [f"    {k}：{v}" for k, v in s.info_lines()[1:]]
    lines += ["", "【自動處理】"] + [f"  - {x}" for x in auto]
    lines += ["", f"【疑點與你的選擇】共 {len(issues)} 個"]
    for n, (issue, ans) in enumerate(zip(issues, answers), 1):
        lines.append(f"\n{n}. {issue['title']}")
        lines.append("   " + " | ".join(issue["headers"]))
        for row in issue["rows"]:
            lines.append("   " + " | ".join(row))
        lines.append(f"   → 你選：{issue['options'][ans][0]}")
    lines += ["", "【合併結果】",
              f"  公司 {stats['companies']} 家、銷貨單 {stats['orders']} 張、品項 {stats['items']} 個、"
              f"品項金額總和 {stats['amount']}",
              f"  依你的選擇捨棄的單：{plan['dropped']} 張",
              "  驗證：單數、品項數、總金額、公司數、外鍵、完整性檢查都通過"]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


# ============================================================
# 主流程
# ============================================================

def run(folder, ask=ask_in_browser):
    out_path = folder / OUTPUT_NAME
    dbs = find_inputs(folder)
    print("要合併的檔案：")
    sides = []
    for idx, p in enumerate(dbs):
        s = Side(idx, p)
        sides.append(s)
        print(f"  {s.label} = {s.name}　公司 {len(s.companies)} 家、單 {len(s.orders)} 張")

    issues, auto, _ = scan(sides)
    print("\n沒有疑點的部分會自動處理：")
    for line in auto:
        print("  - " + line)

    if issues:
        print(f"\n掃描完成，有 {len(issues)} 個疑點要你確認。")
        answers = ask(sides, auto, issues)
        if answers is None:
            print("\n已取消，沒有產生任何檔案。")
            return
    else:
        print("\n掃描完成，沒有發現任何疑點。")
        if input("按 Enter 開始合併（輸入 n 取消）：").strip().lower() == "n":
            print("已取消，沒有產生任何檔案。")
            return
        answers = []

    plan = build_plan(sides, issues, answers)
    stats = write_database(plan, sides, out_path)
    report = write_report(folder, sides, auto, issues, answers, stats, plan)
    print("\n合併完成！")
    print(f"  {out_path.name}：公司 {stats['companies']} 家、單 {stats['orders']} 張、品項 {stats['items']} 個")
    print(f"  報告：{report.name}")
    print("\n接下來請手動把兩個舊的 .db 移出這個資料夾；")
    print(f"確認 {OUTPUT_NAME} 沒問題後，再把它放進程式資料夾裡的 local 資料夾，取代舊的 shop.db。")


def main():
    folder = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else HERE
    try:
        run(folder)
    except MergeError as e:
        print(f"\n【無法合併】{e}")
    except KeyboardInterrupt:
        print("\n已取消，沒有產生任何檔案。")
    except Exception:
        print("\n【程式出錯了】把下面這段貼給我：")
        traceback.print_exc()
    input("\n按 Enter 關閉視窗…")


if __name__ == "__main__":
    main()
