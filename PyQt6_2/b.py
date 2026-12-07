"""
PyQt6_2：「查詢/刪除/修改交易紀錄」分頁的程式

畫面是組員用 Qt Designer 畫好的 HardwareStoreSalesSystem/app/ui/userinterface.ui，
這個檔案不畫畫面，只負責「按了會做什麼」：用元件的名字找到元件，再把按鈕接到函式。

這一頁可以做三件事（全部在同一頁，不用換分頁）：
    查詢：填公司編號 / 日期範圍 / 品名，按「查詢」→ 結果放進表格，一列一個品項
    刪除：點選一列，按 🗑️（trash_pushbutton_2）→ 刪掉那一列所屬的整張單
    修改：點選一列，按 ✏️（pencil_pushbutton）→ 表格只剩那張單、可以直接改，
          改完按「更新交易紀錄」（updaterecord_pushbutton）存進資料庫

用到的 .ui 元件名稱（如果組員改了 .ui 的名字，只要改 _find_widgets() 那一段）：
    company_lineedit_2      公司編號輸入框
    company_comboBox_2      公司下拉選單（跟編號輸入框連動）
    startdate_dateedit      開始日期
    enddate_dateedit        結束日期
    itemname_lineedit       品名
    search_pushbutton       查詢
    iteminformation_table_2 結果表格（品名、外徑…總額、日期）
    trash_pushbutton_2      刪除
    pencil_pushbutton       修改
    updaterecord_pushbutton 更新交易紀錄（儲存修改）
    amount_lineedit / tax_lineedit / total_lineedit  金額 / 稅 / 總計
    page2title_text         頁面標題（修改中會顯示單號）
    invoice_pushbutton      匯出請款單 → 不是這個檔案負責，沒有接

整合進組長的主視窗（app/ui/main_window.py）時：
    在 MyApp.__init__ 裡 uic.loadUi(...) 之後加一行
        self.transaction_page = TransactionPage(self)
    一定要存成 self.xxx，不然函式結束後物件會被 Python 回收，按鈕就沒反應了。

單獨執行（在專案根目錄）：
    pip install PyQt6
    python PyQt6_2/b.py

------------------------------------------------------------
看這個檔案前，先懂 PyQt 的 3 個基本觀念
------------------------------------------------------------
1. 元件（widget）：畫面上的每個東西都是一個元件
       QLineEdit 輸入框、QComboBox 下拉選單、QDateEdit 日期、
       QPushButton 按鈕、QTableWidget 表格（每一格是一個 QTableWidgetItem）

2. findChild：從 .ui 載入的視窗裡，用「元件種類 + 名字」找出某個元件
       self.table = window.findChild(QTableWidget, "iteminformation_table_2")
   名字要跟 Qt Designer 裡的 objectName 一模一樣，打錯會拿到 None。

3. 訊號（signal）和 connect：使用者做了某個動作，元件就會「發出訊號」
       按鈕被按 → clicked、輸入框文字變了 → textChanged、表格某格被改 → itemChanged
   用 訊號.connect(函式) 接起來，訊號一發出那個函式就會被呼叫。
       self.btn_search.clicked.connect(self.search)  → 按「查詢」就執行 self.search()
"""

import os
import sys

from PyQt6 import uic
from PyQt6.QtCore import QDate, Qt
from PyQt6.QtWidgets import (
    QAbstractItemView, QApplication, QComboBox, QDateEdit, QLabel, QLineEdit,
    QMainWindow, QMessageBox, QPushButton, QTableWidget, QTableWidgetItem, QTabWidget,
    QWidget,
)

# ---------- 讓 Python 找得到組長整合好的 app/ 資料夾 ----------
# b.py 在 PyQt6_2/，app/ 在 HardwareStoreSalesSystem/ 裡面。
# 把 HardwareStoreSalesSystem/ 加進搜尋清單（sys.path），才能 from app import ...
# 這樣用的就是組長那份 database.py，跟整合後的程式完全一樣。
_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.join(_HERE, "..", "HardwareStoreSalesSystem"))
from app import database as db        # 之後用 db.函式名稱() 呼叫，例如 db.get_quote(1)
from app.models import Item, Quote
from app.paths import ui_path         # ui_path("userinterface.ui") → .ui 檔的完整路徑


# ============================================================
# 常數：整個檔案共用、不會變的值（習慣用全大寫命名）
# ============================================================

TAX_RATE = 0.05     # 營業稅 5%

# 結果表格的欄位順序（跟 .ui 裡 iteminformation_table_2 的欄位標題一樣）：
#     品名 外徑 厚度 角度 內徑 齒數 數量 單價 總額 日期
# 前 9 欄對應 Item 物件的屬性：(Item 的屬性名稱, 要轉成什麼型別)
# 第 10 欄「日期」是整張單的日期，在 Quote 物件上，所以另外處理
ITEM_COLUMNS = [
    ("item_name", str),        # 品名
    ("outer_diameter", float),  # 外徑
    ("thickness", float),       # 厚度
    ("angle", float),           # 角度
    ("inner_diameter", float),  # 內徑
    ("teeth", int),             # 齒數
    ("quantity", int),          # 數量
    ("unit_price", int),        # 單價
    ("amount", int),            # 總額
]
# 錯誤訊息要顯示中文欄名，照上面的順序
COLUMN_TITLES = ["品名", "外徑", "厚度", "角度", "內徑", "齒數", "數量", "單價", "總額"]

# 幾個常用到的欄位是第幾欄（從 0 開始數），取名字是為了不要在程式裡寫看不懂的 6、7、8
COL_NAME = 0     # 品名
COL_QTY = 6      # 數量
COL_PRICE = 7    # 單價
COL_AMOUNT = 8   # 總額
COL_DATE = 9     # 日期

# 結果表格最少要多高（像素）。
# .ui 裡表格只有 87 像素高，只看得到一列，所以程式打開時把它拉高。
# 等組員在 Qt Designer 把表格拉高之後，這個設定就不會有作用（已經夠高就不動）。
TABLE_MIN_HEIGHT = 480


# ============================================================
# 小工具函式
# ============================================================

def is_tax(item_name):
    """品名裡有「稅」這個字，就當作是稅金那一列（例如「稅金」、「營業稅」）"""
    return "稅" in item_name


def to_number(text, kind):
    """
    把表格格子裡的文字轉成數字。
    輸入: text 是格子裡的文字；kind 是要轉成的型別（int 或 float）
    輸出: 三種可能
        空白              → None（代表沒填）
        轉不了（如 "abc"）→ 字串 "bad"（讓呼叫的人知道填錯了）
        轉得了            → 數字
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
    """
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def split_tax(items):
    """
    把一堆品項的金額分成「不含稅的金額」和「稅」。
    輸入: Item 物件的 list
    輸出: (金額, 稅) 兩個整數
    """
    amount = sum(i.amount for i in items if not is_tax(i.item_name))
    tax = sum(i.amount for i in items if is_tax(i.item_name))
    return amount, tax


# ============================================================
# 「查詢/刪除/修改交易紀錄」分頁
# ============================================================

class TransactionPage:
    """
    控制「查詢/刪除/修改交易紀錄」這一頁。
    這個 class 不是畫面，畫面是 .ui；它只是「拿著畫面上的元件，決定按了要做什麼」。

    這一頁有兩種狀態：
        查詢狀態（平常）：表格只能看不能改，一列一個品項，可以是很多張單的品項
        修改狀態（按 ✏️ 之後）：表格只剩那一張單的品項，可以直接改格子
    用 self.editing_quote 分辨：None = 查詢狀態；是 Quote 物件 = 正在修改那張單
    """

    def __init__(self, window):
        self.window = window         # 載入 .ui 的主視窗，找元件、跳訊息框都要用

        # 查詢狀態下，表格每一列是哪張單的哪個品項：[(Quote, Item), ...]
        # 第 r 列的資料就是 self.rows[r]，刪除、修改時用它找出單號
        self.rows = []

        # 修改狀態下正在改的那張單（Quote 物件）；None 代表不是修改狀態
        self.editing_quote = None

        # _updating 是一個「程式正在自己改表格，先別管」的旗子。
        # 原因：表格的格子一被改就會發出 itemChanged 訊號 → 觸發重算總額，
        # 但重算時程式自己也會去改「總額」那格 → 又發出 itemChanged → 又重算……
        # 為了避免這種無限循環，程式自己改格子前先把旗子設成 True，
        # 收到訊號時看到旗子是 True 就直接跳過，改完再設回 False。
        self._updating = False

        self._find_widgets()      # 1. 用名字找出 .ui 裡這一頁的元件
        self._setup_widgets()     # 2. 設定元件的初始狀態（公司選單、日期、表格）
        self._connect_signals()   # 3. 把按鈕、輸入框接到對應的函式
        self.search()             # 4. 一打開就先查一次，顯示全部的交易紀錄

    # ---------- 初始化 ----------

    def _find_widgets(self):
        """
        用 objectName 在視窗裡找出這一頁的每個元件，存成 self.xxx。
        名字要跟 .ui 檔裡設定的一模一樣；組員改了名字的話，只要改這裡。
        """
        w = self.window
        self.page_title: QLabel = w.findChild(QLabel, "page2title_text")
        self.company_edit: QLineEdit = w.findChild(QLineEdit, "company_lineedit_2")
        self.company_combo: QComboBox = w.findChild(QComboBox, "company_comboBox_2")
        self.start_date: QDateEdit = w.findChild(QDateEdit, "startdate_dateedit")
        self.end_date: QDateEdit = w.findChild(QDateEdit, "enddate_dateedit")
        self.name_edit: QLineEdit = w.findChild(QLineEdit, "itemname_lineedit")
        self.btn_search: QPushButton = w.findChild(QPushButton, "search_pushbutton")

        self.table: QTableWidget = w.findChild(QTableWidget, "iteminformation_table_2")
        self.btn_delete: QPushButton = w.findChild(QPushButton, "trash_pushbutton_2")
        self.btn_edit: QPushButton = w.findChild(QPushButton, "pencil_pushbutton")
        self.btn_update: QPushButton = w.findChild(QPushButton, "updaterecord_pushbutton")

        self.amount_edit: QLineEdit = w.findChild(QLineEdit, "amount_lineedit")
        self.tax_edit: QLineEdit = w.findChild(QLineEdit, "tax_lineedit")
        self.total_edit: QLineEdit = w.findChild(QLineEdit, "total_lineedit")

        # 找不到的元件會是 None，這裡先檢查，名字打錯時馬上知道是哪一個
        missing = [name for name, widget in vars(self).items()
                   if widget is None and name not in ("editing_quote",)]
        if missing:
            raise RuntimeError(f".ui 裡找不到這些元件（名字可能被改了）：{missing}")

        self.page_title_text = self.page_title.text()   # 記住原本的標題，修改結束後改回來

    def _setup_widgets(self):
        """設定元件的初始狀態"""
        self.reload_companies()

        # 日期預設：.ui 的開始日期是 2000/1/1，結束日期改成今天 → 等於查全部
        self.end_date.setDate(QDate.currentDate())

        # 表格：點一下就選整列；查詢狀態下不能改格子
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setRowCount(0)   # .ui 裡預設有一列空白的「品項」，先清掉

        # 表格太矮的話拉高（見 TABLE_MIN_HEIGHT 的說明）
        if self.table.height() < TABLE_MIN_HEIGHT:
            g = self.table.geometry()
            self.table.setGeometry(g.x(), g.y(), g.width(), TABLE_MIN_HEIGHT)

        # 滑鼠停在圖示按鈕上時顯示說明文字
        self.btn_delete.setToolTip("刪除選取那一列所屬的整張單")
        self.btn_edit.setToolTip("修改選取那一列所屬的整張單")

    def _connect_signals(self):
        """
        把使用者的動作接到處理函式：
            打公司編號        → _on_company_typed（下拉選單跟著選到那家公司）
            選下拉選單        → _on_company_picked（編號框跟著填入編號）
            按「查詢」/ 在品名框按 Enter → search
            點選表格某一列    → _on_selection_changed（下方顯示那張單的金額）
            表格某格被改      → _on_item_changed（修改狀態下自動算總額）
            按 🗑️            → delete_order
            按 ✏️            → start_edit
            按「更新交易紀錄」→ save_edit
        """
        self.company_edit.textChanged.connect(self._on_company_typed)
        self.company_combo.currentIndexChanged.connect(self._on_company_picked)
        self.btn_search.clicked.connect(self.search)
        self.name_edit.returnPressed.connect(self.search)
        self.table.itemSelectionChanged.connect(self._on_selection_changed)
        self.table.itemChanged.connect(self._on_item_changed)
        self.btn_delete.clicked.connect(self.delete_order)
        self.btn_edit.clicked.connect(self.start_edit)
        self.btn_update.clicked.connect(self.save_edit)

    # ---------- 公司編號框 ↔ 下拉選單 連動 ----------

    def reload_companies(self):
        """
        從資料庫讀出所有公司，放進下拉選單。
        每個選項有兩個部分：
            顯示的文字：「2-3  某某工業社」（給人看）
            userData  ：「2-3」（給程式用，之後用 currentData() 拿出來）
        最上面是「全部公司」，它的 userData 是 None。
        """
        # blockSignals(True)：重新放選項的時候不要發出訊號，不然會一直觸發 _on_company_picked
        self.company_combo.blockSignals(True)
        self.company_combo.clear()
        self.company_combo.addItem("全部公司", None)
        for c in db.get_all_companies():      # c 是 Company 物件
            self.company_combo.addItem(f"{c.company_id}  {c.name}", c.company_id)
        self.company_combo.blockSignals(False)
        self._on_company_typed(self.company_edit.text())   # 照編號框現在的內容選好

    def _on_company_typed(self, text):
        """編號框的字一改就呼叫：下拉選單跳到那家公司；找不到就跳回「全部公司」"""
        index = self.company_combo.findData(text.strip())   # 找不到回傳 -1
        self.company_combo.blockSignals(True)    # 避免反過來又改到編號框
        self.company_combo.setCurrentIndex(max(index, 0))
        self.company_combo.blockSignals(False)

    def _on_company_picked(self, _index):
        """從下拉選單選了一家公司：把它的編號填進編號框（選「全部公司」就清空）"""
        company_id = self.company_combo.currentData()
        self.company_edit.blockSignals(True)     # 避免反過來又改到下拉選單
        self.company_edit.setText(company_id or "")
        self.company_edit.blockSignals(False)

    # ---------- 查詢 ----------

    def search(self):
        """
        按「查詢」時呼叫：照三個條件從資料庫拿單 → 篩選品名 → 顯示在表格。
        如果正在修改某張單，會先問要不要放棄修改。
        """
        if self.editing_quote is not None and not self._confirm_discard():
            return

        company_text = self.company_edit.text().strip()
        company_id = self.company_combo.currentData()   # 「全部公司」的話是 None
        if company_text and company_id is None:
            QMessageBox.warning(self.window, "查無此公司", f"沒有公司編號「{company_text}」。")
            return

        start = self.start_date.date()
        end = self.end_date.date()
        if start > end:
            QMessageBox.warning(self.window, "日期錯誤", "開始日期不能比結束日期晚。")
            return
        # 資料庫存的日期格式是 'YYYY-MM-DD'，所以轉成一樣的格式
        start = start.toString("yyyy-MM-dd")
        end = end.toString("yyyy-MM-dd")
        name = self.name_edit.text().strip()

        # database.py 有三個查詢函式，依條件選一個用：
        #     有公司 → get_quotes_by_company（這家公司的單）
        #     有品名 → get_quotes_by_item（有賣過這個品名的單）
        #     都沒有 → get_quotes_by_date（全部的單）
        # 公司 + 品名同時有的話，先用公司查，品名在下面再篩一次
        if company_id is not None:
            quotes = db.get_quotes_by_company(company_id, start, end)
        elif name:
            quotes = db.get_quotes_by_item(name, start, end)
        else:
            quotes = db.get_quotes_by_date(start, end)

        self.rows = []
        for quote in quotes:
            for item in quote.items:
                # 有打品名就只顯示符合的那幾項（get_quotes_by_item 回傳的是整張單）
                if name and name not in item.item_name:
                    continue      # 不符合，跳過這個品項
                self.rows.append((quote, item))

        self._show_search_rows()

    def _show_search_rows(self):
        """把 self.rows 一列一列放進表格（查詢狀態，不能改）"""
        self._updating = True
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setRowCount(0)
        labels = []
        for quote, item in self.rows:
            self._append_row(item, quote.order_date)
            # 表格最左邊的列標題顯示單號，看得出哪幾列是同一張單
            # （不用 "#"，因為 .ui 設定的字型裡沒有 # 這個字，會顯示成方框）
            labels.append(f"單{quote.order_id}")
        self.table.setVerticalHeaderLabels(labels)
        self._updating = False
        self._on_selection_changed()   # 更新下方的金額

    def _append_row(self, item, order_date, editable=False):
        """
        在表格最下面加一列，填入一個品項（Item 物件）的資料。
        editable=True 時（修改狀態），除了總額、日期、稅金那列的數量單價，其他格子都可以改。
        """
        row = self.table.rowCount()
        self.table.insertRow(row)
        # 前 9 欄：照 ITEM_COLUMNS 的順序，從 Item 物件拿對應的屬性
        # getattr(item, "quantity") 等於 item.quantity，只是屬性名稱可以用字串變數
        texts = [show_number(getattr(item, attr)) for attr, _kind in ITEM_COLUMNS]
        texts.append(order_date)     # 第 10 欄：日期
        locked = {COL_AMOUNT, COL_DATE}          # 總額自動算、日期是整張單的，不能在這裡改
        if is_tax(item.item_name):
            locked |= {COL_QTY, COL_PRICE}       # 稅金那列的數量、單價由程式算
        for col, text in enumerate(texts):
            cell = QTableWidgetItem(text)
            cell.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            if not editable or col in locked:
                # flags 是這格的「能力清單」，& ~ItemIsEditable 的意思是「拿掉可以編輯這個能力」
                cell.setFlags(cell.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(row, col, cell)

    def _on_selection_changed(self):
        """
        查詢狀態下，下方的金額 / 稅 / 總計要顯示什麼：
            有選一列 → 那一列所屬的整張單
            沒選     → 表格裡所有品項加起來
        修改狀態下由 _update_edit_totals 負責，這裡不處理。
        """
        if self.editing_quote is not None or self._updating:
            return
        row = self._selected_row()
        if row is None:
            items = [item for _q, item in self.rows]
        else:
            items = self.rows[row][0].items      # 這列所屬那張單的所有品項
        self._show_totals(*split_tax(items))

    def _show_totals(self, amount, tax):
        """把金額、稅、總計填進下方三個框；{:,} 會加千分位逗號，例如 12345 → 12,345"""
        self.amount_edit.setText(f"{amount:,}")
        self.tax_edit.setText(f"{tax:,}")
        self.total_edit.setText(f"{amount + tax:,}")

    def _selected_row(self):
        """目前選到第幾列；沒選回傳 None"""
        rows = self.table.selectionModel().selectedRows()
        return rows[0].row() if rows else None

    def _selected_quote(self):
        """
        按 🗑️ / ✏️ 時，找出要處理哪一張單。
        修改狀態 → 就是正在改的那張；查詢狀態 → 選到的那列所屬的單
        沒選任何一列時跳提示，回傳 None。
        """
        if self.editing_quote is not None:
            return self.editing_quote
        row = self._selected_row()
        if row is None:
            QMessageBox.information(self.window, "沒有選擇", "請先在表格裡點選一列。")
            return None
        return self.rows[row][0]

    # ---------- 刪除 ----------

    def delete_order(self):
        """按 🗑️ 時呼叫：先問使用者確定嗎，按「是」才刪掉整張單"""
        quote = self._selected_quote()
        if quote is None:
            return
        answer = QMessageBox.question(
            self.window, "確定刪除？",
            f"確定要刪除單號 {quote.order_id}（{quote.order_date} {quote.company_id} "
            f"{quote.company_name}）整張單嗎？\n"
            f"裡面 {len(quote.items)} 個品項都會一起刪掉，不能復原。")
        if answer != QMessageBox.StandardButton.Yes:   # 按了「否」或關掉視窗
            return

        result = db.delete_quote(quote.order_id)   # 成功回傳 "Success"
        if result != "Success":
            QMessageBox.critical(self.window, "刪除失敗", f"資料庫回傳：{result}")
            return
        QMessageBox.information(self.window, "已刪除", f"單號 {quote.order_id} 已刪除。")
        self._end_edit()
        self.search()     # 重新查詢，表格就不會再出現被刪掉的單

    # ---------- 修改 ----------

    def start_edit(self):
        """
        按 ✏️ 時呼叫：進入修改狀態。
        表格只留下那張單的品項，而且可以直接點兩下格子修改。
        """
        if self.editing_quote is not None:
            QMessageBox.information(self.window, "正在修改",
                                    "改完請按「更新交易紀錄」；要放棄修改請按「查詢」。")
            return
        quote = self._selected_quote()
        if quote is None:
            return
        # 從資料庫重新讀一次，確保拿到的是最新、完整的單（查詢時可能只顯示部分品項）
        quote = db.get_quote(quote.order_id)
        if quote is None:
            QMessageBox.warning(self.window, "找不到", "這張單已經不存在，可能被刪掉了。")
            self.search()
            return

        self.editing_quote = quote
        self._updating = True
        self.table.setRowCount(0)
        for item in quote.items:
            self._append_row(item, quote.order_date, editable=True)
        # 列標題改成 1、2、3…，代表這張單的第幾個品項
        self.table.setVerticalHeaderLabels([str(i + 1) for i in range(len(quote.items))])
        # 可以點兩下、或選好格子直接打字來修改
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.DoubleClicked
                                   | QAbstractItemView.EditTrigger.AnyKeyPressed)
        self._updating = False

        # 標題顯示正在改哪一張，提醒使用者現在是修改狀態
        # （.ui 裡標題的寬度有限，太長會被切掉，所以只放單號和公司編號）
        self.page_title.setText(f"修改單號 {quote.order_id}（{quote.company_id}）")
        # 載入時稅金維持資料庫裡的數字；之後有改數量 / 單價才會重算
        self._update_edit_totals(recalc_tax=False)

    def _on_item_changed(self, cell):
        """
        表格任何一格被改都會呼叫這裡（itemChanged 訊號）。
        只有在修改狀態、而且改的是「數量」或「單價」時，才需要重算那列的總額。
        """
        if self._updating or self.editing_quote is None:
            return
        if cell.column() in (COL_QTY, COL_PRICE):
            row = cell.row()
            qty = to_number(self._text(row, COL_QTY), int)
            price = to_number(self._text(row, COL_PRICE), int)
            # 兩個都是正確的整數才算；有一個沒填（None）或填錯（"bad"），總額就留空白
            ok = isinstance(qty, int) and isinstance(price, int)
            self._updating = True
            self.table.item(row, COL_AMOUNT).setText(str(qty * price) if ok else "")
            self._updating = False
        self._update_edit_totals()

    def _update_edit_totals(self, recalc_tax=True):
        """
        修改狀態下，從表格算出金額 / 稅 / 總計，顯示在下方。
        有稅金那列的話：
            recalc_tax=True （預設）：把稅金重算成金額 × 5%，填回稅金那列
            recalc_tax=False（剛載入時）：不重算，直接用表格裡原本的稅金
        """
        amount = 0
        tax_row = None
        for row in range(self.table.rowCount()):
            if is_tax(self._text(row, COL_NAME)):
                tax_row = row
                continue
            value = to_number(self._text(row, COL_AMOUNT), int)
            if isinstance(value, int):      # 總額空白（None）的列不算
                amount += value

        tax = 0
        if tax_row is not None:
            if recalc_tax:
                tax = round(amount * TAX_RATE)   # round() 四捨五入成整數
                self._updating = True
                for col in (COL_QTY, COL_PRICE, COL_AMOUNT):
                    self.table.item(tax_row, col).setText("1" if col == COL_QTY else str(tax))
                self._updating = False
            else:
                value = to_number(self._text(tax_row, COL_AMOUNT), int)
                tax = value if isinstance(value, int) else 0
        self._show_totals(amount, tax)

    def save_edit(self):
        """
        按「更新交易紀錄」時呼叫：
            1. 把表格轉成 Item list，順便檢查有沒有填錯
            2. 組成 Quote，交給 db.update_quote() 存進資料庫
            3. 回到查詢狀態，重新查詢
        """
        if self.editing_quote is None:
            QMessageBox.information(self.window, "還沒選要改的單",
                                    "請先點選一列，按 ✏️ 開始修改，改完再按「更新交易紀錄」。")
            return

        items, errors = self.collect_items()
        if errors:
            # "\n".join(errors) 把每個錯誤用換行接起來，一次全部顯示
            QMessageBox.warning(self.window, "資料有誤", "\n".join(errors))
            return

        old = self.editing_quote
        # Quote(公司編號, 日期, 品項 list, 單號)；有單號 update_quote 才知道要改哪一張
        quote = Quote(old.company_id, old.order_date, items, old.order_id)
        result = db.update_quote(quote)   # 成功回傳 "Success"，失敗回傳錯誤種類
        if result != "Success":
            QMessageBox.critical(self.window, "更新失敗", f"資料庫回傳：{result}")
            return

        QMessageBox.information(self.window, "更新成功", f"單號 {old.order_id} 已更新。")
        self._end_edit()
        self.search()

    def collect_items(self):
        """
        修改狀態下，把表格的每一列轉成 Item 物件，並檢查有沒有填錯。
        輸出: (items, errors)
            items  是 Item 物件的 list
            errors 是錯誤訊息的 list，沒錯就是空 list []

        表格沒有「備註」欄，所以備註直接沿用原本那個品項的備註，不會被清掉。
        """
        items, errors = [], []
        for row in range(self.table.rowCount()):
            original = self.editing_quote.items[row]   # 第 row 列原本的品項
            values = {}
            bad = set()   # 填了但不是數字的欄位，下面就不用再說「沒有填」
            for col, (attr, kind) in enumerate(ITEM_COLUMNS):
                text = self._text(row, col)
                if kind is str:             # 文字欄位（品名）不用轉
                    values[attr] = text
                    continue
                value = to_number(text, kind)
                if value == "bad":
                    errors.append(f"第 {row + 1} 列「{COLUMN_TITLES[col]}」不是正確的數字：{text}")
                    bad.add(attr)
                    value = None
                values[attr] = value

            # 品名、數量、單價在資料庫是必填
            for attr, title in (("item_name", "品名"), ("quantity", "數量"), ("unit_price", "單價")):
                if attr not in bad and values[attr] in (None, ""):
                    errors.append(f"第 {row + 1} 列沒有填{title}")
            # Item(**values)：把 dict 拆開當參數傳，等於 Item(item_name="立銑刀", quantity=2, ...)
            items.append(Item(**values, note=original.note))
        return items, errors

    def _confirm_discard(self):
        """修改到一半要離開時，問使用者要不要放棄；放棄回傳 True"""
        answer = QMessageBox.question(
            self.window, "放棄修改？",
            f"單號 {self.editing_quote.order_id} 還沒按「更新交易紀錄」，確定要放棄修改嗎？")
        if answer == QMessageBox.StandardButton.Yes:
            self._end_edit()
            return True
        return False

    def _end_edit(self):
        """離開修改狀態：標題改回來，表格恢復成不能改"""
        self.editing_quote = None
        self.page_title.setText(self.page_title_text)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)

    def _text(self, row, col):
        """拿第 row 列、第 col 欄的文字（已經去掉前後空白）"""
        cell = self.table.item(row, col)
        return cell.text().strip() if cell else ""


# ============================================================
# 單獨執行用：載入組員的 .ui，只接上這一頁，並切到這一頁
# ============================================================

def main():
    db.init_db()   # 第一次執行會建表，之後重複跑也沒關係
    app = QApplication(sys.argv)   # 每個 PyQt 程式都要先建立一個 QApplication
    window = QMainWindow()
    uic.loadUi(ui_path("userinterface.ui"), window)   # 把 .ui 畫好的畫面載入到 window 裡

    page = TransactionPage(window)   # 存在變數裡，不然會被回收、按鈕沒反應
    # 一打開就切到「查詢/刪除/修改交易紀錄」這個分頁
    tabs = window.findChild(QTabWidget, "mainpage")
    tabs.setCurrentWidget(window.findChild(QWidget, "transactionhistory"))

    window.show()                  # 視窗建好後要 show() 才會出現
    sys.exit(app.exec())           # app.exec() 開始等使用者操作，直到視窗被關掉


# 只有直接執行這個檔案（python b.py）時才會跑 main()；
# 被別的檔案 import 的時候不會跑，這樣組長的主視窗就能直接 import TransactionPage
if __name__ == "__main__":
    main()
