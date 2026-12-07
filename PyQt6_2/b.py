"""
PyQt6_2：第二頁「查詢交易紀錄」、第三頁「修改交易紀錄」

QueryPage（查詢交易紀錄）
    - 條件：公司（可選全部）、日期範圍（可勾選不限）、品名（打部分字也行）
    - 結果一列一個品項；下方顯示幾張單、金額合計
    - 雙擊某一列，或選一列按「修改這張單」，會跳到修改頁並載入那張單

EditPage（修改交易紀錄）
    - 輸入單號按「載入」，或從查詢頁跳過來
    - 可以改公司、日期、品項（新增 / 刪除列、加 5% 稅），金額自動算
    - 「儲存修改」呼叫 update_quote()，「刪除整張單」呼叫 delete_quote()

兩頁都只呼叫 SQLite_1/database.py 的函式，不自己寫 SQL；
資料格式照 reference/輸入輸出規格.md（Company / Item / Quote）。

整合進主視窗時：QueryPage、EditPage 各自是一個 QWidget，可以直接放進 QTabWidget，
跳頁的接法參考最下面 OrdersWindow。

單獨執行：在專案根目錄
    pip install PyQt6
    python PyQt6_2/b.py

------------------------------------------------------------
看這個檔案前，先懂 PyQt 的 4 個基本觀念
------------------------------------------------------------
1. 元件（widget）：畫面上看得到的每個東西都是一個元件
       QLabel      文字標籤（只能看）
       QLineEdit   一行的輸入框
       QComboBox   下拉選單
       QDateEdit   日期選擇
       QSpinBox    只能輸入整數的框，旁邊有上下箭頭
       QCheckBox   勾選框
       QPushButton 按鈕
       QTableWidget 表格；表格裡每一格是一個 QTableWidgetItem
       QWidget     空白的元件，用來裝其他元件（像一個容器）

2. 排版（layout）：決定元件怎麼排
       QVBoxLayout 由上往下排（V = vertical，垂直）
       QHBoxLayout 由左往右排（H = horizontal，水平）
       addWidget(元件)   把元件放進去
       addLayout(排版)   把另一個排版放進去（排版可以一層包一層）
       addStretch()      放一個「彈簧」，把後面的東西推到最右邊 / 最下面
       addSpacing(數字)  空出固定寬度的空白

3. 訊號（signal）和 connect：
       使用者做了某個動作，元件就會「發出訊號」，例如
           按鈕被按 → clicked
           勾選框被勾 / 取消 → toggled
           表格某格內容被改 → itemChanged
       用 訊號.connect(函式) 把訊號接到函式，之後訊號一發出，那個函式就會被呼叫。
       例：search_btn.clicked.connect(self.search)  → 按「查詢」就會執行 self.search()

4. class 繼承 QWidget：
       class QueryPage(QWidget) 表示「QueryPage 是一種 QWidget」，
       所以它可以被放進視窗、分頁裡。__init__ 第一行一定要 super().__init__()，
       讓 PyQt 先把 QWidget 本身建好，不然按鈕、訊號都會沒反應。
"""

import os
import sys

from PyQt6.QtCore import QDate, Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDateEdit, QHBoxLayout, QHeaderView,
    QLabel, QLineEdit, QMessageBox, QPushButton, QSpinBox, QTableWidget,
    QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget,
)

# ---------- 讓 Python 找得到 database.py ----------
# database.py 不在這個資料夾，而是在旁邊的 SQLite_1/。
# Python 只會在幾個固定的地方找 import 的檔案，所以要先把 SQLite_1/ 加進「搜尋清單」(sys.path)。
# _HERE 是這個檔案所在的資料夾（.../PyQt6_2），".." 是上一層（專案根目錄）
_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.join(_HERE, "..", "SQLite_1"))
import database as db          # 之後用 db.函式名稱() 呼叫，例如 db.get_quote(1)
from models import Item, Quote  # database.py 會自己把 reference/ 加進搜尋清單，所以這裡找得到 models


# ============================================================
# 常數：整個檔案共用、不會變的值（習慣用全大寫命名）
# ============================================================

TAX_RATE = 0.05     # 營業稅 5%
TAX_NAME = "稅金"   # 名稱裡有「稅」，models.AllQuotesCurrentPeriod 才會把它算成稅額

# 品項表格的每一欄：(畫面上的標題, Item 物件裡對應的屬性名稱, 這欄要轉成什麼型別)
# 查詢頁和修改頁都照這個順序排欄位。
# 好處：要加一欄或改順序，只要改這裡，不用到處改。
ITEM_COLUMNS = [
    ("品名", "item_name", str),
    ("外徑", "outer_diameter", float),
    ("厚度", "thickness", float),
    ("角度", "angle", float),
    ("內徑", "inner_diameter", float),
    ("齒數", "teeth", int),
    ("數量", "quantity", int),
    ("單價", "unit_price", int),
    ("金額", "amount", int),
    ("備註", "note", str),
]

# 幾個常用到的欄位是第幾欄（從 0 開始數），取名字是為了不要在程式裡寫看不懂的 6、7、8
COL_NAME = 0     # 品名
COL_QTY = 6      # 數量
COL_PRICE = 7    # 單價
COL_AMOUNT = 8   # 金額


# ============================================================
# 小工具函式：兩頁都會用到
# ============================================================

def is_tax(item_name):
    """品名裡有「稅」這個字，就當作是稅金那一列（例如「稅金」、「營業稅」）"""
    return "稅" in item_name


def to_number(text, kind):
    """
    把表格格子裡的文字轉成數字。
    輸入: text 是格子裡的文字；kind 是要轉成的型別（int 或 float）
    輸出: 三種可能
        空白          → None（代表沒填）
        轉不了（如 "abc"）→ 字串 "bad"（讓呼叫的人知道填錯了）
        轉得了        → 數字
    例: to_number("1,200", int) → 1200（逗號會先拿掉）
    """
    if text == "":
        return None
    try:
        return kind(text.replace(",", ""))
    except ValueError:      # int("abc") 這種轉不了的情況會丟出 ValueError
        return "bad"


def show_number(value):
    """
    把資料庫讀出來的值轉成格子裡要顯示的文字（跟 to_number 反過來）。
    None  → ""（空白）
    150.0 → "150"（小數點後是 0 就不顯示，比較好看）
    1.5   → "1.5"
    """
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def fill_company_combo(combo, with_all=False):
    """
    從資料庫讀出所有公司，放進下拉選單。
    每個選項有兩個部分：
        顯示的文字：「2-3  某某工業社」（給人看）
        userData  ：「2-3」（給程式用，之後用 combo.currentData() 拿出來）
    with_all=True 時，最上面多一個「全部公司」，它的 userData 是 None。
    """
    combo.clear()   # 先清空，避免重複呼叫時選項越來越多
    if with_all:
        combo.addItem("全部公司", None)
    for c in db.get_all_companies():     # c 是 Company 物件
        combo.addItem(f"{c.company_id}  {c.name}", c.company_id)


# ============================================================
# 第二頁：查詢交易紀錄
# ============================================================

class QueryPage(QWidget):
    """
    查詢頁的畫面（由上到下）：
        [公司▼] [□限定日期 開始～結束] [品名____] [查詢] [顯示全部]
        ┌──────────── 結果表格（一列一個品項）────────────┐
        └──────────────────────────────────────────────┘
        共 N 張單、N 個品項，金額合計 N            [修改這張單]
    """

    # 自訂訊號：使用者想修改某張單時發出，並附上單號（int）。
    # 查詢頁自己不負責換頁，只負責「喊一聲」；
    # 誰接到這個訊號（最下面的 OrdersWindow）就負責切到修改頁。
    # 這樣兩頁不用互相認識，之後放進組長的主視窗也只要接這條線。
    edit_requested = pyqtSignal(int)

    # 結果表格的欄位標題：前 4 欄是單的資訊，後面接品項的 10 欄
    HEADERS = ["單號", "日期", "公司編號", "公司名稱"] + [c[0] for c in ITEM_COLUMNS]

    def __init__(self):
        super().__init__()        # 先把 QWidget 本身建好（見最上面第 4 點）
        self._build_ui()          # 1. 建立畫面上的所有元件
        self.reload_companies()   # 2. 從資料庫讀公司，放進「公司」下拉選單
        self.search()             # 3. 一打開就先查一次，顯示全部的交易紀錄

    def _build_ui(self):
        """建立畫面：上面一排查詢條件、中間結果表格、下面合計和按鈕"""
        layout = QVBoxLayout(self)   # 整頁由上往下排

        # ---------- 第一排：查詢條件（由左往右排）----------
        filters = QHBoxLayout()
        filters.addWidget(QLabel("公司："))
        self.company_combo = QComboBox()
        self.company_combo.setMinimumWidth(220)   # 最小寬度，避免公司名稱被切掉
        filters.addWidget(self.company_combo)

        filters.addSpacing(15)
        self.date_check = QCheckBox("限定日期：")
        filters.addWidget(self.date_check)
        today = QDate.currentDate()
        # 日期預設：這個月 1 號 ～ 今天
        self.start_date = self._date_edit(QDate(today.year(), today.month(), 1))
        self.end_date = self._date_edit(today)
        filters.addWidget(self.start_date)
        filters.addWidget(QLabel("～"))
        filters.addWidget(self.end_date)
        # 勾選框被勾 / 取消時，日期框跟著變成能用 / 不能用
        self.date_check.toggled.connect(self._on_date_toggled)
        self._on_date_toggled(False)   # 一開始沒勾，所以先把日期框設成不能用

        filters.addSpacing(15)
        filters.addWidget(QLabel("品名："))
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("打部分字也可以")   # 框裡灰色的提示字
        self.name_edit.returnPressed.connect(self.search)     # 在品名框按 Enter 也會查詢
        filters.addWidget(self.name_edit)

        search_btn = QPushButton("查詢")
        search_btn.clicked.connect(self.search)
        reset_btn = QPushButton("顯示全部")
        reset_btn.clicked.connect(self.reset)
        filters.addWidget(search_btn)
        filters.addWidget(reset_btn)
        filters.addStretch()          # 彈簧：讓上面這些元件靠左
        layout.addLayout(filters)

        # ---------- 中間：結果表格（只能看，不能改）----------
        self.table = QTableWidget(0, len(self.HEADERS))    # 一開始 0 列，欄數 = 標題數
        self.table.setHorizontalHeaderLabels(self.HEADERS)
        # 不允許在查詢頁直接改格子（要改請到修改頁）
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        # 點一下就選整列，而且一次只能選一列
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        # 最後一欄（備註）自動拉長，填滿表格右邊的空白
        self.table.horizontalHeader().setSectionResizeMode(
            len(self.HEADERS) - 1, QHeaderView.ResizeMode.Stretch)
        # 雙擊某一格 → 修改那一列的單。
        # cellDoubleClicked 會給兩個值（第幾列, 第幾欄），我們只需要列，
        # 所以用 lambda 包一層，把欄 (_col) 丟掉，只把 row 傳給 _request_edit
        self.table.cellDoubleClicked.connect(lambda row, _col: self._request_edit(row))
        layout.addWidget(self.table)

        # ---------- 下面一排：合計、修改按鈕 ----------
        bottom = QHBoxLayout()
        self.summary_label = QLabel()
        self.summary_label.setStyleSheet("font-size: 15px; font-weight: bold;")  # 字大一點、粗體
        bottom.addWidget(self.summary_label)
        bottom.addStretch()           # 彈簧：把後面的按鈕推到最右邊
        edit_btn = QPushButton("修改這張單")
        # currentRow() 是目前選到的那一列；沒選的話是 -1
        edit_btn.clicked.connect(lambda: self._request_edit(self.table.currentRow()))
        bottom.addWidget(edit_btn)
        layout.addLayout(bottom)

    def _date_edit(self, date):
        """建立一個日期框：點右邊箭頭會跳出月曆，顯示成 2026-12-07 的格式"""
        edit = QDateEdit(date)
        edit.setCalendarPopup(True)
        edit.setDisplayFormat("yyyy-MM-dd")
        return edit

    def _on_date_toggled(self, checked):
        """「限定日期」被勾 / 取消時呼叫；checked 是 True（勾了）或 False（沒勾）"""
        self.start_date.setEnabled(checked)   # setEnabled(False) 會變灰色、不能點
        self.end_date.setEnabled(checked)

    def reload_companies(self):
        """
        重新從資料庫讀公司清單（別頁可能新增了公司），
        讀完盡量選回原本選的那家公司，不要每次都跳回「全部公司」。
        """
        current = self.company_combo.currentData()           # 記住原本選的公司編號
        fill_company_combo(self.company_combo, with_all=True)
        index = self.company_combo.findData(current)          # 找那家公司現在是第幾個選項
        # 找不到時 findData 回傳 -1，max(-1, 0) = 0，就選第 0 個「全部公司」
        self.company_combo.setCurrentIndex(max(index, 0))

    def reset(self):
        """「顯示全部」：把三個條件清空，再查一次"""
        self.company_combo.setCurrentIndex(0)   # 第 0 個是「全部公司」
        self.date_check.setChecked(False)
        self.name_edit.clear()
        self.search()

    # ---------- 查詢 ----------

    def _fetch(self):
        """
        照畫面上的條件，呼叫 database.py 拿資料。
        輸出: Quote 物件的 list（每個 Quote 是一張單，quote.items 是這張單的品項）

        database.py 有三個查詢函式，依條件選一個用：
            有選公司 → get_quotes_by_company（這家公司的單）
            有打品名 → get_quotes_by_item（有賣過這個品名的單）
            都沒有   → get_quotes_by_date（全部的單）
        三個都可以再加日期範圍（start, end），None 代表不限。
        公司 + 品名同時有的話，先用公司查，品名在 search() 裡再篩一次。
        """
        start = end = None
        if self.date_check.isChecked():
            # 資料庫存的日期格式是 'YYYY-MM-DD'，所以轉成一樣的格式
            start = self.start_date.date().toString("yyyy-MM-dd")
            end = self.end_date.date().toString("yyyy-MM-dd")

        company_id = self.company_combo.currentData()   # 「全部公司」的話是 None
        name = self.name_edit.text().strip()            # strip() 去掉前後空白
        if company_id is not None:
            return db.get_quotes_by_company(company_id, start, end)
        if name:
            return db.get_quotes_by_item(name, start, end)
        return db.get_quotes_by_date(start, end)

    def search(self):
        """按「查詢」時呼叫：拿資料 → 篩選品名 → 顯示在表格 → 更新下方合計"""
        if self.date_check.isChecked() and self.start_date.date() > self.end_date.date():
            QMessageBox.warning(self, "日期錯誤", "開始日期不能比結束日期晚。")
            return

        name = self.name_edit.text().strip()
        rows = []            # 要顯示的資料，每個元素是 (這張單, 這個品項)
        order_ids = set()    # 用 set 記單號，重複的只算一次 → 拿來算「共幾張單」
        for quote in self._fetch():
            for item in quote.items:
                # 有打品名就只顯示符合的那幾項（get_quotes_by_item 回傳的是整張單）
                if name and name not in item.item_name:
                    continue      # 不符合，跳過這個品項
                rows.append((quote, item))
                order_ids.add(quote.order_id)

        self._show_rows(rows)
        total = sum(item.amount for _q, item in rows)
        # {total:,} 會加千分位逗號，例如 12345 → 12,345
        self.summary_label.setText(f"共 {len(order_ids)} 張單、{len(rows)} 個品項，金額合計 {total:,}")

    def _show_rows(self, rows):
        """把 (單, 品項) 的 list 一列一列放進表格"""
        self.table.setRowCount(0)   # 先清空舊的結果
        for quote, item in rows:
            row = self.table.rowCount()   # 新的這列是第幾列 = 目前的列數
            self.table.insertRow(row)
            # 前 4 欄：單號、日期、公司編號、公司名稱
            values = [quote.order_id, quote.order_date, quote.company_id,
                      getattr(quote, "company_name", "")]
            # 後面 10 欄：照 ITEM_COLUMNS 的順序，從 Item 物件拿對應的屬性
            # getattr(item, "quantity") 等於 item.quantity，只是屬性名稱可以用字串變數
            values += [getattr(item, attr) for _t, attr, _k in ITEM_COLUMNS]
            for col, value in enumerate(values):     # enumerate 同時給「第幾個」和「值」
                cell = QTableWidgetItem(show_number(value))
                if col != len(values) - 1:   # 備註靠左，其他置中
                    cell.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.table.setItem(row, col, cell)
        self.table.resizeColumnsToContents()   # 欄寬自動配合內容

    def _request_edit(self, row):
        """使用者要修改第 row 列的那張單：讀出單號，發出 edit_requested 訊號"""
        if row < 0:     # -1 代表沒有選任何一列
            QMessageBox.information(self, "沒有選擇", "請先點選要修改的那一列。")
            return
        # 第 0 欄是單號；表格裡存的是文字，所以用 int() 轉回數字
        self.edit_requested.emit(int(self.table.item(row, 0).text()))


# ============================================================
# 第三頁：修改交易紀錄
# ============================================================

class EditPage(QWidget):
    """
    修改頁的畫面（由上到下）：
        單號 [___] [載入]   正在修改：單號 N（公司）
        公司 [▼]     日期 [____]
        ┌──────────── 品項表格（可以直接改）────────────┐
        └──────────────────────────────────────────────┘
        [新增一列][刪除選取列][加 5% 稅]   小計/稅/合計   [刪除整張單][放棄修改][儲存修改]

    「單號」那排之外的部分都包在 self.form 裡，還沒載入單之前整塊是灰色不能用。
    """

    # 自訂訊號：單被改了或刪了的時候發出，讓查詢頁重新查一次（不用帶任何值）
    data_changed = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.catalog = db.get_catalog_items()   # 品名下拉選單的選項（從資料庫讀）
        self.order_id = None      # 目前載入的單號，None 表示還沒載入

        # _updating 是一個「程式正在自己改表格，先別管」的旗子。
        # 原因：表格的格子一被改就會發出 itemChanged 訊號 → 觸發重算金額，
        # 但重算金額時程式自己也會去改「金額」那格 → 又發出 itemChanged → 又重算……
        # 為了避免這種無限循環，程式自己改格子前先把旗子設成 True，
        # 收到訊號時看到旗子是 True 就直接跳過，改完再設回 False。
        self._updating = False

        self._build_ui()
        self._set_loaded(False)   # 一開始還沒載入任何單，下半部先設成不能用

    # ---------- 畫面 ----------

    def _build_ui(self):
        """建立畫面：最上面輸入單號，下面是公司/日期、品項表格、按鈕"""
        layout = QVBoxLayout(self)

        # ---------- 第一排：輸入單號載入 ----------
        load_bar = QHBoxLayout()
        load_bar.addWidget(QLabel("單號："))
        self.id_spin = QSpinBox()           # 只能打整數的框
        self.id_spin.setRange(1, 10 ** 9)   # 單號從 1 開始，上限設很大
        load_bar.addWidget(self.id_spin)
        load_btn = QPushButton("載入")
        # 按「載入」→ 讀出框裡的數字，呼叫 self.load(那個數字)
        # 要傳參數，所以用 lambda 包起來（connect 只能接「不帶參數」的寫法）
        load_btn.clicked.connect(lambda: self.load(self.id_spin.value()))
        load_bar.addWidget(load_btn)
        self.status_label = QLabel()        # 顯示「正在修改：單號 N」或提示文字
        load_bar.addSpacing(20)
        load_bar.addWidget(self.status_label)
        load_bar.addStretch()
        layout.addLayout(load_bar)

        # ---------- 以下是載入之後才能用的部分 ----------
        # 全部包在 self.form 這個容器裡，之後 self.form.setEnabled(True/False) 就能整塊一起開關
        self.form = QWidget()
        form_layout = QVBoxLayout(self.form)
        form_layout.setContentsMargins(0, 0, 0, 0)   # 容器不要多留邊界

        # 公司、日期
        top = QHBoxLayout()
        top.addWidget(QLabel("公司："))
        self.company_combo = QComboBox()
        self.company_combo.setMinimumWidth(280)
        top.addWidget(self.company_combo)
        top.addSpacing(30)
        top.addWidget(QLabel("日期："))
        self.date_edit = QDateEdit()
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDisplayFormat("yyyy-MM-dd")
        top.addWidget(self.date_edit)
        top.addStretch()
        form_layout.addLayout(top)

        # 品項表格（可以直接點兩下格子修改）
        self.table = QTableWidget(0, len(ITEM_COLUMNS))
        self.table.setHorizontalHeaderLabels([c[0] for c in ITEM_COLUMNS])
        header = self.table.horizontalHeader()
        # 品名和備註兩欄自動拉長，填滿剩下的寬度
        header.setSectionResizeMode(COL_NAME, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(len(ITEM_COLUMNS) - 1, QHeaderView.ResizeMode.Stretch)
        # 任何一格內容被改 → 呼叫 _on_item_changed（用來自動算金額）
        self.table.itemChanged.connect(self._on_item_changed)
        form_layout.addWidget(self.table)

        # 最下面一排按鈕
        bottom = QHBoxLayout()
        # 三個長得很像的按鈕用迴圈建：(按鈕文字, 按下去要呼叫的函式)
        for text, slot in (("新增一列", self.add_row),
                           ("刪除選取列", self.delete_rows),
                           ("加 5% 稅", self.add_tax_row)):
            btn = QPushButton(text)
            # clicked 訊號會附帶一個 True/False（_checked），這裡用不到所以丟掉。
            # s=slot 是必要的寫法：不這樣寫的話，三個按鈕都會呼叫迴圈最後一個函式
            btn.clicked.connect(lambda _checked, s=slot: s())
            bottom.addWidget(btn)
        bottom.addStretch()
        self.total_label = QLabel()     # 顯示「小計 / 稅 / 合計」
        self.total_label.setStyleSheet("font-size: 16px; font-weight: bold;")
        bottom.addWidget(self.total_label)
        bottom.addSpacing(20)

        delete_btn = QPushButton("刪除整張單")
        delete_btn.setStyleSheet("color: #c0392b;")    # 紅字，提醒這是危險動作
        delete_btn.clicked.connect(self.delete_order)
        bottom.addWidget(delete_btn)
        reload_btn = QPushButton("放棄修改")
        # 放棄修改 = 重新從資料庫讀一次這張單，畫面上改到一半的東西就被蓋掉了
        reload_btn.clicked.connect(lambda: self.load(self.order_id))
        bottom.addWidget(reload_btn)
        save_btn = QPushButton("儲存修改")
        save_btn.setStyleSheet("font-weight: bold; padding: 6px 20px;")
        save_btn.clicked.connect(self.save)
        bottom.addWidget(save_btn)
        form_layout.addLayout(bottom)

        layout.addWidget(self.form)

    def _set_loaded(self, loaded):
        """
        切換「有沒有載入單」的狀態。
        loaded=True ：下半部可以用
        loaded=False：下半部變灰色，並清空畫面（剛打開、或單被刪掉之後）
        """
        self.form.setEnabled(loaded)
        if not loaded:
            self.order_id = None
            self.table.setRowCount(0)
            self.company_combo.clear()
            self.total_label.setText("")
            self.status_label.setText("請輸入單號後按「載入」，或從查詢頁雙擊一列")

    # ---------- 載入 / 儲存 / 刪除 ----------

    def load(self, order_id):
        """從資料庫讀一張單，把公司、日期、每個品項放到畫面上"""
        quote = db.get_quote(order_id)    # 查不到會回傳 None
        if quote is None:
            QMessageBox.warning(self, "找不到", f"沒有單號 {order_id} 這張單。")
            return

        self.order_id = order_id          # 記住現在在改哪張單，儲存時要用
        self.id_spin.setValue(order_id)
        fill_company_combo(self.company_combo)
        # 在下拉選單裡找到這張單的公司，選它
        self.company_combo.setCurrentIndex(self.company_combo.findData(quote.company_id))
        # 資料庫的日期是文字 '2026-12-07'，要轉成 QDate 才能放進日期框
        self.date_edit.setDate(QDate.fromString(quote.order_date, "yyyy-MM-dd"))

        self.table.setRowCount(0)         # 清空表格
        for item in quote.items:          # 每個品項加一列
            self.add_row(item)
        # 載入時不重算稅金，維持資料庫裡原本的數字；之後有改動才會重算
        self._update_total(recalc_tax=False)

        # getattr(quote, 'company_name', '')：有 company_name 屬性就拿，沒有就用 ''
        self.status_label.setText(
            f"正在修改：單號 {order_id}（{quote.company_id} {getattr(quote, 'company_name', '')}）")
        self._set_loaded(True)

    def save(self):
        """
        按「儲存修改」時呼叫：
            1. 把表格轉成 Item list，順便檢查有沒有填錯
            2. 組成一個 Quote，交給 db.update_quote() 存進資料庫
            3. 新打的品名加進下拉選單
            4. 重新載入這張單，並通知查詢頁更新
        """
        items, errors = self.collect_items()
        if not errors and not items:
            errors.append("這張單沒有任何品項；如果要整張不要，請按「刪除整張單」。")
        if errors:
            # "\n".join(errors) 把每個錯誤用換行接起來，一次全部顯示
            QMessageBox.warning(self, "資料有誤", "\n".join(errors))
            return

        # Quote(公司編號, 日期, 品項 list, 單號)；有單號 update_quote 才知道要改哪一張
        quote = Quote(self.company_combo.currentData(),
                      self.date_edit.date().toString("yyyy-MM-dd"),
                      items, self.order_id)
        result = db.update_quote(quote)   # 成功回傳 "Success"，失敗回傳錯誤種類
        if result != "Success":
            QMessageBox.critical(self, "儲存失敗", f"資料庫回傳：{result}")
            return

        # 打過的新品名順便加進下拉清單（稅金不用加）
        for item in items:
            if item.item_name not in self.catalog and not is_tax(item.item_name):
                db.add_catalog_item(item.item_name)
        self.catalog = db.get_catalog_items()   # 重新讀一次，下拉選單才會有新的品名

        QMessageBox.information(self, "儲存成功", f"單號 {self.order_id} 已更新。")
        self.load(self.order_id)    # 重新從資料庫讀，確認畫面上的就是存進去的樣子
        self.data_changed.emit()    # 發出訊號 → 查詢頁會重新查詢

    def delete_order(self):
        """按「刪除整張單」時呼叫：先問使用者確定嗎，按「是」才真的刪"""
        answer = QMessageBox.question(
            self, "確定刪除？",
            f"確定要刪除單號 {self.order_id} 整張單嗎？\n裡面所有品項都會一起刪掉，不能復原。")
        if answer != QMessageBox.StandardButton.Yes:   # 按了「否」或關掉視窗
            return

        result = db.delete_quote(self.order_id)
        if result != "Success":
            QMessageBox.critical(self, "刪除失敗", f"資料庫回傳：{result}")
            return
        QMessageBox.information(self, "已刪除", f"單號 {self.order_id} 已刪除。")
        self._set_loaded(False)     # 單已經不存在了，清空畫面
        self.data_changed.emit()    # 通知查詢頁更新

    # ---------- 表格操作 ----------

    def add_row(self, item=None):
        """
        在表格最下面加一列。
        有給 item（Item 物件）：把它的值填進去（載入單的時候用）
        沒給（item=None）    ：加一列空白列，數量預設 1（按「新增一列」的時候用）
        輸出: 新的這列是第幾列
        """
        self._updating = True     # 開始自己改表格，先舉旗子（原因見 __init__）
        row = self.table.rowCount()
        self.table.insertRow(row)

        # 品名那格放一個「可以打字的下拉選單」：可以從清單選，也可以直接打新的品名
        name_combo = QComboBox()
        name_combo.setEditable(True)
        name_combo.addItems(self.catalog)
        # A if 條件 else B：條件成立用 A，不成立用 B
        name_combo.setCurrentText(item.item_name if item else "")
        # 品名被改時也要更新合計（例如把某列改名成「稅金」，它就變成稅金那列）
        name_combo.currentTextChanged.connect(lambda _t: self._update_total())
        # 一般格子用 setItem 放文字；要放「元件」（下拉選單）要用 setCellWidget
        self.table.setCellWidget(row, COL_NAME, name_combo)

        # 其他 9 欄（第 1 欄到最後一欄）放文字格子
        for col in range(1, len(ITEM_COLUMNS)):
            attr = ITEM_COLUMNS[col][1]      # 這欄對應 Item 的哪個屬性，例如 "quantity"
            if item is not None:
                text = show_number(getattr(item, attr))
            else:
                text = "1" if col == COL_QTY else ""   # 空白列：數量預設 1，其他空白
            cell = QTableWidgetItem(text)
            if col == COL_AMOUNT:
                # 金額是自動算的，不給手改。
                # flags 是這格的「能力清單」，& ~ItemIsEditable 的意思是「拿掉可以編輯這個能力」
                cell.setFlags(cell.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(row, col, cell)

        if item is not None and is_tax(item.item_name):
            self._lock_tax_row(row)
        self._updating = False    # 改完了，放下旗子
        return row

    def _lock_tax_row(self, row):
        """稅金那列的數量、單價都由程式算，不給手改"""
        for col in (COL_QTY, COL_PRICE):
            cell = self.table.item(row, col)
            cell.setFlags(cell.flags() & ~Qt.ItemFlag.ItemIsEditable)

    def delete_rows(self):
        """按「刪除選取列」時呼叫：刪掉使用者選到的列"""
        # selectedIndexes() 是選到的每一「格」，同一列可能選到好幾格，
        # 所以用 set {} 去掉重複的列號。
        # 從下面往上刪（reverse=True）：如果從上面先刪，下面的列號會往上移，就刪錯列了
        rows = sorted({i.row() for i in self.table.selectedIndexes()}, reverse=True)
        for row in rows:
            self.table.removeRow(row)
        self._update_total()

    def add_tax_row(self):
        """按「加 5% 稅」時呼叫：在最下面加一列「稅金」，金額自動算"""
        if self._find_tax_row() is not None:   # 已經有稅金那列，就不要再加一次
            QMessageBox.information(self, "已經有稅金", "這張單已經有稅金那一列了。")
            return
        row = self.add_row()
        self._updating = True
        self.table.cellWidget(row, COL_NAME).setCurrentText(TAX_NAME)
        self._updating = False
        self._lock_tax_row(row)
        self._update_total()   # 這裡會把稅金算出來填進去

    def _on_item_changed(self, cell):
        """
        表格任何一格被改都會呼叫這裡（itemChanged 訊號）。
        cell 是被改的那一格，cell.row() / cell.column() 是它在第幾列、第幾欄。
        只有改「數量」或「單價」才需要重算金額。
        """
        if self._updating:     # 是程式自己在改，不是使用者改的，跳過
            return
        if cell.column() in (COL_QTY, COL_PRICE):
            self._recalc_row(cell.row())

    def _recalc_row(self, row):
        """重算第 row 列的金額 = 數量 × 單價，再更新下方合計"""
        qty = to_number(self._text(row, COL_QTY), int)
        price = to_number(self._text(row, COL_PRICE), int)
        # 兩個都是正確的整數才算；有一個沒填（None）或填錯（"bad"），金額就留空白
        ok = isinstance(qty, int) and isinstance(price, int)
        self._updating = True
        self.table.item(row, COL_AMOUNT).setText(str(qty * price) if ok else "")
        self._updating = False
        self._update_total()

    # ---------- 讀表格 ----------

    def _text(self, row, col):
        """
        拿第 row 列、第 col 欄的文字（已經去掉前後空白）。
        品名那欄是下拉選單（cellWidget），其他欄是文字格子（item），拿法不一樣，所以統一包在這裡。
        """
        if col == COL_NAME:
            widget = self.table.cellWidget(row, col)
            return widget.currentText().strip() if widget else ""
        cell = self.table.item(row, col)
        return cell.text().strip() if cell else ""

    def _find_tax_row(self):
        """找稅金那列是第幾列；沒有稅金那列就回傳 None"""
        for row in range(self.table.rowCount()):
            if is_tax(self._text(row, COL_NAME)):
                return row
        return None

    def _subtotal(self):
        """不含稅的小計 = 除了稅金那列以外，所有列的金額加起來"""
        total = 0
        for row in range(self.table.rowCount()):
            if is_tax(self._text(row, COL_NAME)):
                continue
            amount = to_number(self._text(row, COL_AMOUNT), int)
            if isinstance(amount, int):    # 金額空白（None）的列不算
                total += amount
        return total

    def _update_total(self, recalc_tax=True):
        """
        更新下方的「小計 / 稅 / 合計」。
        有稅金那列的話：
            recalc_tax=True （預設）：把稅金重算成小計 × 5%，填回稅金那列
            recalc_tax=False（載入時）：不重算，直接用表格裡原本的稅金
        """
        if self._updating:
            return
        subtotal = self._subtotal()
        tax = 0
        tax_row = self._find_tax_row()
        if tax_row is not None:
            if recalc_tax:
                tax = round(subtotal * TAX_RATE)   # round() 四捨五入成整數
                self._updating = True
                self.table.item(tax_row, COL_QTY).setText("1")
                self.table.item(tax_row, COL_PRICE).setText(str(tax))
                self.table.item(tax_row, COL_AMOUNT).setText(str(tax))
                self._updating = False
            else:
                tax = to_number(self._text(tax_row, COL_AMOUNT), int)
                tax = tax if isinstance(tax, int) else 0
        # 中間的空白是全形空白，讓三個數字隔開一點
        self.total_label.setText(f"小計 {subtotal:,}　稅 {tax:,}　合計 {subtotal + tax:,}")

    def collect_items(self):
        """
        把表格的每一列轉成 Item 物件，並檢查有沒有填錯。
        輸出: (items, errors)
            items  是 Item 物件的 list
            errors 是錯誤訊息的 list，沒錯就是空 list []
        整列都空白的會略過（不算錯，也不會存）。
        """
        items, errors = [], []
        for row in range(self.table.rowCount()):
            # 先把這列每一格的文字都拿出來
            texts = [self._text(row, col) for col in range(len(ITEM_COLUMNS))]
            # 沒填品名、而且除了數量（預設 "1"）以外都空白 → 當作沒填的空列，跳過
            if not texts[COL_NAME] and all(t == "" for i, t in enumerate(texts) if i != COL_QTY):
                continue

            # values 會變成 {"item_name": "立銑刀", "quantity": 2, ...}，最後拿來建立 Item
            values = {}
            bad = set()   # 填了但不是數字的欄位，下面就不用再說「沒有填」
            for col, (title, attr, kind) in enumerate(ITEM_COLUMNS):
                if kind is str:             # 文字欄位（品名、備註）不用轉
                    values[attr] = texts[col]
                    continue
                value = to_number(texts[col], kind)
                if value == "bad":
                    errors.append(f"第 {row + 1} 列「{title}」不是正確的數字：{texts[col]}")
                    bad.add(attr)
                    value = None
                values[attr] = value

            # 品名、數量、單價在資料庫是必填
            for attr, title in (("item_name", "品名"), ("quantity", "數量"), ("unit_price", "單價")):
                if attr not in bad and values[attr] in (None, ""):
                    errors.append(f"第 {row + 1} 列沒有填{title}")
            # Item(**values)：把 dict 拆開當參數傳，
            # 等於 Item(item_name="立銑刀", quantity=2, ...)
            items.append(Item(**values))
        return items, errors


# ============================================================
# 單獨執行用：把兩頁放進分頁，並接好「查詢 → 修改」的跳頁
# 之後整合進組長的主視窗時，主視窗要做的事就跟這個 class 一樣：
#     1. 把 QueryPage、EditPage 放進分頁
#     2. 接好兩條訊號（edit_requested、data_changed）
# ============================================================

class OrdersWindow(QTabWidget):
    """有兩個分頁的視窗：查詢交易紀錄 / 修改交易紀錄"""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("交易紀錄")
        self.resize(1200, 650)   # 視窗大小：寬 1200、高 650

        self.query_page = QueryPage()
        self.edit_page = EditPage()
        self.addTab(self.query_page, "查詢交易紀錄")
        self.addTab(self.edit_page, "修改交易紀錄")

        # 查詢頁喊「我要修改單號 N」→ 載入那張單並切到修改頁
        self.query_page.edit_requested.connect(self._open_in_edit)
        # 修改頁喊「資料變了」→ 查詢頁重新查一次
        self.edit_page.data_changed.connect(self.query_page.search)
        # 切換分頁時呼叫 _on_tab_changed
        self.currentChanged.connect(self._on_tab_changed)

    def _open_in_edit(self, order_id):
        """收到查詢頁的 edit_requested：載入那張單，切到修改頁"""
        self.edit_page.load(order_id)
        self.setCurrentWidget(self.edit_page)

    def _on_tab_changed(self, index):
        """切回查詢頁時，重新讀公司清單並重查，別頁新增的資料才看得到"""
        if self.widget(index) is self.query_page:
            self.query_page.reload_companies()
            self.query_page.search()


def main():
    db.init_db()   # 第一次執行會建表，之後重複跑也沒關係
    app = QApplication(sys.argv)   # 每個 PyQt 程式都要先建立一個 QApplication
    window = OrdersWindow()
    window.show()                  # 視窗建好後要 show() 才會出現
    sys.exit(app.exec())           # app.exec() 開始等使用者操作，直到視窗被關掉


# 只有直接執行這個檔案（python b.py）時才會跑 main()；
# 被別的檔案 import 的時候不會跑，這樣組長的主視窗就能直接 import QueryPage、EditPage
if __name__ == "__main__":
    main()
