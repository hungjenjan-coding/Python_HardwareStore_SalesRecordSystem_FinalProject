"""
demo.py —— 合併「疑點確認」的兩種呈現方式示範（只用假資料，不會讀寫任何 .db）

執行（在 merge 資料夾裡）：
    python demo.py            → 問你要看哪一種
    python demo.py console    → 純黑視窗逐題確認
    python demo.py html       → 開瀏覽器，在網頁上勾選

兩種做法吃的是同一份「疑點清單」(ISSUES)，只有「怎麼問你」不一樣。
真的 merge.py 會把掃描兩份 .db 得到的疑點，整理成同樣格式丟進來。

疑點的格式：
    title    題目
    rows     [(欄位名, A 的值, B 的值), ...]    A、B 不同的那列會標出來
    options  可選的處理方式
"""

import html
import json
import sys
import threading
import unicodedata
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

FILE_A = "舊檔1.db"
FILE_B = "舊檔2.db"

# ============================================================
# 假的疑點清單（真的合併時由程式掃描兩份 .db 產生）
# ============================================================
ISSUES = [
    {
        "title": "公司編號 3-1 兩邊內容不同",
        "rows": [
            ("名稱", "北齊風", "北齊風公司"),
            ("地址", "台北市中山路1號", "台北市中山路1號"),
            ("結算日", "月底", "25"),
        ],
        "options": ["用 A", "用 B"],
    },
    {
        "title": "不同編號、名稱相似（疑似同一家）",
        "rows": [
            ("編號", "3-3", "3-8"),
            ("名稱", "大家", "大家 "),          # B 多了一個空白
            ("地址", "新北市板橋區", "新北市板橋區"),
        ],
        "options": ["是不同公司，兩家都留", "是同一家，用 A 的編號", "是同一家，用 B 的編號"],
    },
    {
        "title": "3-3 公司在 2026-12-05 兩邊都有單（部分重複）",
        "rows": [
            ("高速鋼鋸片", "x2  $800", "x2  $800"),
            ("磨利", "x1  $120", "x1  $150"),
            ("運費", "$100", "（沒有）"),
        ],
        "options": ["兩張都留", "只留 A", "只留 B"],
    },
    {
        "title": "4-4 公司在 2026-12-07 兩邊都有一模一樣的單（完全重複）",
        "rows": [
            ("立銑刀", "x1  $350", "x1  $350"),
            ("稅金", "$18", "$18"),
        ],
        "options": ["只留一份（A）", "只留一份（B）", "兩份都留"],
    },
]


# ============================================================
# 做法一：純黑視窗，一題一題問
# ============================================================

def _wlen(s):
    """字串在黑視窗佔的格數（中文字佔 2 格）。"""
    return sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in s)


def _pad(s, width):
    return s + " " * (width - _wlen(s))


def _print_issue(no, total, issue):
    print()
    print(f"===== 疑點 {no} / {total}：{issue['title']} =====")
    label_w = max(_wlen(r[0]) for r in issue["rows"] + [("欄位", "", "")]) + 2
    a_w = max(_wlen(r[1]) for r in issue["rows"] + [("", f"A（{FILE_A}）", "")]) + 2
    b_w = max(_wlen(r[2]) for r in issue["rows"] + [("", "", f"B（{FILE_B}）")]) + 2
    print("  " + _pad("欄位", label_w) + _pad(f"A（{FILE_A}）", a_w) + f"B（{FILE_B}）")
    for label, a, b in issue["rows"]:
        mark = "← 不同" if a != b else ""
        print("  " + _pad(label, label_w) + _pad(a, a_w) + _pad(b, b_w) + mark)
    print("  " + "   ".join(f"[{i}] {o}" for i, o in enumerate(issue["options"], 1)))


def _ask_choice(issue):
    """問到輸入合法的數字為止，回傳選項的索引（從 0 開始）。"""
    n = len(issue["options"])
    while True:
        text = input("  你的選擇：").strip()
        if text.isdigit() and 1 <= int(text) <= n:
            return int(text) - 1
        print(f"  請輸入 1 ~ {n}")


def run_console():
    print(f"A = {FILE_A}    B = {FILE_B}")
    print(f"共 {len(ISSUES)} 個疑點，要一個一個確認。")
    answers = []
    for no, issue in enumerate(ISSUES, 1):
        _print_issue(no, len(ISSUES), issue)
        answers.append(_ask_choice(issue))

    # 最後的總表：可以用題號回頭改
    while True:
        print()
        print("===== 總表 =====")
        for no, (issue, ans) in enumerate(zip(ISSUES, answers), 1):
            print(f"  {no}. {issue['title']}")
            print(f"       → {issue['options'][ans]}")
        text = input("輸入題號可以重選，直接按 Enter 確認並開始合併：").strip()
        if text == "":
            break
        if text.isdigit() and 1 <= int(text) <= len(ISSUES):
            no = int(text)
            _print_issue(no, len(ISSUES), ISSUES[no - 1])
            answers[no - 1] = _ask_choice(ISSUES[no - 1])
        else:
            print(f"  請輸入 1 ~ {len(ISSUES)}，或直接按 Enter")
    return [ISSUES[i]["options"][a] for i, a in enumerate(answers)]


# ============================================================
# 做法二：HTML。Python 開一個只有自己電腦連得到的小網頁伺服器，
#         你在瀏覽器勾選、按「確認」，答案直接送回 Python（不用存檔、搬檔）
# ============================================================

PAGE_CSS = """
body { font-family: "Microsoft JhengHei", sans-serif; max-width: 860px; margin: 24px auto; color: #222; }
h1 { font-size: 20px; }
.card { border: 1px solid #ccc; border-radius: 8px; padding: 14px 18px; margin: 16px 0; }
.card.done { border-color: #4a9; background: #f4fbf8; }
.card h2 { font-size: 16px; margin: 0 0 10px; }
table { border-collapse: collapse; width: 100%; margin-bottom: 10px; }
th, td { border: 1px solid #ddd; padding: 6px 10px; text-align: left; }
th { background: #f0f0f0; }
tr.diff td { background: #fff3cd; }
label { margin-right: 18px; cursor: pointer; }
button { font-size: 16px; padding: 8px 24px; }
button:disabled { opacity: .4; }
"""

PAGE_JS = """
const total = %d;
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
  document.body.innerHTML = '<h1>已送出。可以關掉這個分頁，回到黑視窗。</h1>';
}
refresh();
"""


def _build_page():
    cards = []
    for i, issue in enumerate(ISSUES):
        rows = "".join(
            f"<tr class=\"{'diff' if a != b else ''}\"><td>{html.escape(label)}</td>"
            f"<td>{html.escape(a)}</td><td>{html.escape(b)}{'　← 不同' if a != b else ''}</td></tr>"
            for label, a, b in issue["rows"]
        )
        radios = "".join(
            f"<label><input type=\"radio\" name=\"q{i}\" value=\"{j}\"> {html.escape(o)}</label>"
            for j, o in enumerate(issue["options"])
        )
        cards.append(
            f"<div class=\"card\" id=\"card{i}\"><h2>疑點 {i + 1} / {len(ISSUES)}：{html.escape(issue['title'])}</h2>"
            f"<table><tr><th>欄位</th><th>A（{html.escape(FILE_A)}）</th><th>B（{html.escape(FILE_B)}）</th></tr>{rows}</table>"
            f"{radios}</div>"
        )
    return (
        "<!DOCTYPE html><html lang=\"zh-Hant\"><head><meta charset=\"utf-8\"><title>合併確認</title>"
        f"<style>{PAGE_CSS}</style></head><body>"
        f"<h1>合併確認：共 {len(ISSUES)} 個疑點</h1>"
        + "".join(cards)
        + "<p id=\"progress\"></p><button id=\"submit\" onclick=\"submitAll()\">確認並開始合併</button>"
        + f"<script>{PAGE_JS % len(ISSUES)}</script></body></html>"
    )


class _Handler(BaseHTTPRequestHandler):
    # 瀏覽器常會先偷開一條「空連線」備用。伺服器如果一次只處理一個連線，
    # 就會傻傻等那條空連線送資料，真正的請求排在後面（頁面要等好幾秒才出來）。
    # 所以用 ThreadingHTTPServer（一個連線一個執行緒），再加上逾時，空連線 5 秒後自己斷掉。
    timeout = 5

    def do_GET(self):
        body = _build_page().encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        self.server.answers = json.loads(self.rfile.read(length).decode("utf-8"))
        self.send_response(200)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def log_message(self, *args):   # 不要在黑視窗印每一筆網頁請求
        pass


def run_html(open_browser=True, ready=None):
    """open_browser=False、ready 給一個 threading.Event 是測試用的。"""
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)   # 只接受本機連線；埠號讓系統挑一個沒人用的
    server.answers = None
    server.timeout = 0.5
    url = f"http://127.0.0.1:{server.server_port}/"
    print(f"已在瀏覽器開啟確認頁面：{url}")
    print("在網頁上勾完所有疑點、按「確認」後，這裡會自動繼續。（Ctrl+C 可取消）")
    if ready is not None:
        ready.url = url
        ready.set()
    if open_browser:
        webbrowser.open(url)
    try:
        while server.answers is None:
            server.handle_request()
    finally:
        server.server_close()
    return [ISSUES[i]["options"][a] for i, a in enumerate(server.answers)]


# ============================================================

def main():
    if len(sys.argv) > 1:
        mode = sys.argv[1]
    else:
        print("[1] 純黑視窗逐題確認")
        print("[2] 網頁確認（開瀏覽器）")
        mode = {"1": "console", "2": "html"}.get(input("要看哪一種：").strip(), "")
    if mode == "console":
        result = run_console()
    elif mode == "html":
        result = run_html()
    else:
        print("用法：python demo.py [console|html]")
        return
    print()
    print("===== 你的決定（真的 merge.py 會照這些寫出 shop.db；demo 不會寫任何檔案）=====")
    for no, (issue, choice) in enumerate(zip(ISSUES, result), 1):
        print(f"  {no}. {issue['title']} → {choice}")


if __name__ == "__main__":
    main()
