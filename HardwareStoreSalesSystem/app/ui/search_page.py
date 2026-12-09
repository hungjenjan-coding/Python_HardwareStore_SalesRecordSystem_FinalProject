"""
第 2 頁「查詢/刪除/修改交易紀錄」

畫面是組員用 Qt Designer 畫好的 HardwareStoreSalesSystem/app/ui/userinterface.ui，
這個檔案不畫畫面，只負責「按了會做什麼」：用元件的名字找到元件，再把按鈕接到函式。

這個檔案做的事：
    查詢：依公司編號、日期區間、品名查詢，按「查詢」（search_pushbutton）→ 結果填進表格
          （refresh_query_table；刪除、修改完也會自己重新查詢）
    刪除：點選一列，按 🗑️（trash_pushbutton_2）→ 刪掉那一列所屬的整張單
    修改：點選一列，按 ✏️（pencil_pushbutton）→ 表格只剩那張單、可以直接改，
          改完按「更新交易紀錄」（updaterecord_pushbutton）存進資料庫；
          改到一半想放棄，再按一次 ✏️
    金額：點選一列 → 下方顯示那一列所屬那張單的 金額 / 稅 / 總計
    公司：公司編號框（company_lineedit_2）和下拉選單（company_comboBox_2）互相連動
          （查詢只讀編號框，下拉選單選了會把編號填進編號框）
    日期：結束日期（enddate_dateedit）預設改成今天
          （.ui 裡開始、結束日期都是 2000/1/1，不改的話查詢只會查到 2000/1/1 那天的單）

靠查詢結果表格裡的「單號」欄，知道每一列是哪一張單（QUERY_HEADERS 第一欄就是）。

用到的 .ui 元件名稱（如果組員改了 .ui 的名字，只要改 _find_widgets() 那一段）：
    page2title_text         頁面標題（修改中會顯示單號）
    company_lineedit_2      公司編號輸入框
    company_comboBox_2      公司下拉選單
    startdate_dateedit      開始日期
    enddate_dateedit        結束日期
    itemname_lineedit       品名
    search_pushbutton       查詢
    iteminformation_table_2 結果表格
    trash_pushbutton_2      刪除
    pencil_pushbutton       修改
    updaterecord_pushbutton 更新交易紀錄（儲存修改）
    amount_lineedit / tax_lineedit / total_lineedit  金額 / 稅 / 總計
    invoice_pushbutton      匯出請款單 → 不是這個檔案負責，沒有接

整合進主視窗（mainwindow.py）：
    self.searchpage = SearchPage(self)
    一定要存成 self.xxx，不然函式結束後物件會被 Python 回收，按鈕就沒反應了。
    別頁要讓這頁更新時，由主視窗呼叫 self.searchpage.refresh_query_table()。

------------------------------------------------------------
看這個檔案前，先懂 PyQt 的 3 個基本觀念
------------------------------------------------------------
1. 元件（widget）：畫面上的每個東西都是一個元件
       QLineEdit 輸入框、QComboBox 下拉選單、QDateEdit 日期、
       QPushButton 按鈕、QTableWidget 表格（每一格是一個 QTableWidgetItem）

2. findChild：從 .ui 載入的視窗裡，用「元件種類 + 名字」找出某個元件
       self.iteminformation_table_2 = window.findChild(QTableWidget, "iteminformation_table_2")
   名字要跟 Qt Designer 裡的 objectName 一模一樣，打錯會拿到 None。

3. 訊號（signal）和 connect：使用者做了某個動作，元件就會「發出訊號」
       按鈕被按 → clicked、輸入框文字變了 → textChanged、表格某格被改 → itemChanged
   用 訊號.connect(函式) 接起來，訊號一發出那個函式就會被呼叫。
       self.trash_pushbutton_2.clicked.connect(self.delete_order)  → 按 🗑️ 就執行 self.delete_order()
   同一個按鈕可以接很多個函式，按一次全部都會跑；
   所以「查詢」按鈕只在這裡接一次，別的檔案不要再接，不然按一次會查兩次。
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
# 這個檔案原本在 PyQt6_2/，app/ 在 HardwareStoreSalesSystem/ 裡面。
# 把 HardwareStoreSalesSystem/ 加進搜尋清單（sys.path），才能 from app import ...
_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.join(_HERE, "..", "HardwareStoreSalesSystem"))
from app import database as db        # 之後用 db.函式名稱() 呼叫，例如 db.get_quote(1)
from app.models import Item, Quote
from app.paths import ui_path         # ui_path("userinterface.ui") → .ui 檔的完整路徑


# ============================================================
# 常數：整個檔案共用、不會變的值（習慣用全大寫命名）
# ============================================================

TAX_RATE = 0.05     # 營業稅 5%

# 查詢結果表格裡，「單號」那一欄的標題。用標題找欄位，之後調整欄位順序也不會壞
ORDER_ID_HEADER = "單號"

# 修改狀態下，表格的欄位（跟 .ui 裡設計的欄位一樣）：
#     品名 外徑 厚度 角度 內徑 齒數 數量 單價 總額 日期
# 前 9 欄對應 Item 物件的屬性：(畫面上的標題, Item 的屬性名稱, 要轉成什麼型別)
# 第 10 欄「日期」是整張單的日期，在 Quote 物件上，所以另外處理
ITEM_COLUMNS = [
    ("品名", "item_name", str),
    ("外徑", "outer_diameter", float),
    ("厚度", "thickness", float),
    ("角度", "angle", float),
    ("內徑", "inner_diameter", float),
    ("齒數", "teeth", int),
    ("數量", "quantity", int),
    ("單價", "unit_price", int),
    ("總額", "amount", int),
]
EDIT_HEADERS = [title for title, _attr, _kind in ITEM_COLUMNS] + ["日期"]

# 查詢狀態下，表格的欄位：單頭 4 欄（在 Quote 物件上）+ 品項欄位 + 備註（在 Item 物件上）
QUOTE_COLUMNS = [
    (ORDER_ID_HEADER, "order_id"),
    ("日期", "order_date"),
    ("公司編號", "company_id"),
    ("公司名稱", "company_name"),
]
QUERY_ITEM_ATTRS = [attr for _title, attr, _kind in ITEM_COLUMNS] + ["note"]
QUERY_HEADERS = ([title for title, _attr in QUOTE_COLUMNS]
                 + [title for title, _attr, _kind in ITEM_COLUMNS] + ["備註"])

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
    把一張單的品項金額分成「不含稅的金額」和「稅」。
    輸入: Item 物件的 list
    輸出: (金額, 稅) 兩個整數
    """
    amount = sum(i.amount for i in items if not is_tax(i.item_name))
    tax = sum(i.amount for i in items if is_tax(i.item_name))
    return amount, tax


# ============================================================
# 「查詢/刪除/修改交易紀錄」分頁的刪除、修改
# ============================================================

class SearchPage:
    """
    控制「查詢/刪除/修改交易紀錄」這一頁的查詢、刪除、修改。
    這個 class 不是畫面，畫面是 .ui；它只是「拿著畫面上的元件，決定按了要做什麼」。

    這一頁有兩種狀態：
        查詢狀態（平常）：表格是 refresh_query_table 查出來的結果，只能看不能改
        修改狀態（按 ✏️ 之後）：表格暫時換成那一張單的品項，可以直接改格子
    用 self.editing_quote 分辨：None = 查詢狀態；是 Quote 物件 = 正在修改那張單
    """

    def __init__(self, window):
        self.window = window         # 載入 .ui 的主視窗，找元件、跳訊息框都要用

        # 修改狀態下正在改的那張單（Quote 物件）；None 代表不是修改狀態
        self.editing_quote = None

        # _updating 是一個「程式正在自己改表格，先別管」的旗子。
        # 原因：表格的格子一被改就會發出 itemChanged 訊號 → 觸發重算總額，
        # 但重算時程式自己也會去改「總額」那格 → 又發出 itemChanged → 又重算……
        # 為了避免這種無限循環，程式自己改格子前先把旗子設成 True，
        # 收到訊號時看到旗子是 True 就直接跳過，改完再設回 False。
        self._updating = False

        self._find_widgets()      # 1. 用名字找出 .ui 裡這一頁的元件
        self._setup_widgets()     # 2. 設定元件的初始狀態（公司選單、結束日期、表格）
        self._connect_signals()   # 3. 把按鈕、輸入框接到對應的函式
        self.refresh_query_table()   # 4. 一打開就先查一次（結束日期已經改成今天）

    # ---------- 初始化 ----------

    def _find_widgets(self):
        """
        用 objectName 在視窗裡找出這一頁的每個元件，存成 self.xxx。
        名字要跟 .ui 檔裡設定的一模一樣；組員改了名字的話，只要改這裡。

        組內統一的命名規則：self. 後面的變數名稱 = .ui 裡的元件名稱，
        例如 self.search_pushbutton 就是 .ui 裡叫 search_pushbutton 的那個按鈕，
        看程式的人不用對照表，直接就知道是畫面上的哪個元件。
        """
        w = self.window
        self.page2title_text = w.findChild(QLabel, "page2title_text")
        self.company_lineedit_2 = w.findChild(QLineEdit, "company_lineedit_2")
        self.company_comboBox_2 = w.findChild(QComboBox, "company_comboBox_2")
        self.startdate_dateedit = w.findChild(QDateEdit, "startdate_dateedit")
        self.enddate_dateedit = w.findChild(QDateEdit, "enddate_dateedit")
        self.itemname_lineedit = w.findChild(QLineEdit, "itemname_lineedit")
        self.search_pushbutton = w.findChild(QPushButton, "search_pushbutton")

        self.iteminformation_table_2 = w.findChild(QTableWidget, "iteminformation_table_2")
        self.trash_pushbutton_2 = w.findChild(QPushButton, "trash_pushbutton_2")
        self.pencil_pushbutton = w.findChild(QPushButton, "pencil_pushbutton")
        self.updaterecord_pushbutton = w.findChild(QPushButton, "updaterecord_pushbutton")

        self.amount_lineedit = w.findChild(QLineEdit, "amount_lineedit")
        self.tax_lineedit = w.findChild(QLineEdit, "tax_lineedit")
        self.total_lineedit = w.findChild(QLineEdit, "total_lineedit")

        # 找不到的元件會是 None，這裡先檢查，名字打錯時馬上知道是哪一個
        missing = [name for name, widget in vars(self).items()
                   if widget is None and name != "editing_quote"]
        if missing:
            raise RuntimeError(f".ui 裡找不到這些元件（名字可能被改了）：{missing}")

        self.original_title = self.page2title_text.text()   # 記住原本的標題，修改結束後改回來

    def _setup_widgets(self):
        """設定元件的初始狀態"""
        self.reload_companies()

        # .ui 的結束日期是 2000/1/1，改成今天，查詢才會查到 2000/1/1 ～ 今天的單
        self.enddate_dateedit.setDate(QDate.currentDate())

        # 表格：點一下就選整列，一次只能選一列（刪除、修改都是針對選到的那一列）
        table = self.iteminformation_table_2
        table.setColumnCount(len(QUERY_HEADERS))
        table.setHorizontalHeaderLabels(QUERY_HEADERS)
        table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)

        # 表格太矮的話拉高（見 TABLE_MIN_HEIGHT 的說明）
        if table.height() < TABLE_MIN_HEIGHT:
            g = table.geometry()
            table.setGeometry(g.x(), g.y(), g.width(), TABLE_MIN_HEIGHT)

        # 滑鼠停在圖示按鈕上時顯示說明文字
        self.trash_pushbutton_2.setToolTip("刪除選取那一列所屬的整張單")
        self.pencil_pushbutton.setToolTip("修改選取那一列所屬的整張單（修改中再按一次 = 放棄修改）")

    def _connect_signals(self):
        """
        把使用者的動作接到處理函式：
            按「查詢」        → refresh_query_table
            打公司編號       → _on_company_typed（下拉選單跟著選到那家公司）
            選下拉選單        → _on_company_picked（編號框跟著填入編號）
            點選表格某一列    → _on_selection_changed（下方顯示那張單的金額）
            表格某格被改      → _on_item_changed（修改狀態下自動算總額）
            按 🗑️            → delete_order
            按 ✏️            → toggle_edit（開始修改 / 放棄修改）
            按「更新交易紀錄」→ save_edit
        """
        self.search_pushbutton.clicked.connect(self.refresh_query_table)
        self.company_lineedit_2.textChanged.connect(self._on_company_typed)
        self.company_comboBox_2.currentIndexChanged.connect(self._on_company_picked)
        self.iteminformation_table_2.itemSelectionChanged.connect(self._on_selection_changed)
        self.iteminformation_table_2.itemChanged.connect(self._on_item_changed)
        self.trash_pushbutton_2.clicked.connect(self.delete_order)
        self.pencil_pushbutton.clicked.connect(self.toggle_edit)
        self.updaterecord_pushbutton.clicked.connect(self.save_edit)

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
        self.company_comboBox_2.blockSignals(True)
        self.company_comboBox_2.clear()
        self.company_comboBox_2.addItem("全部公司", None)
        for c in db.get_all_companies():      # c 是 Company 物件
            self.company_comboBox_2.addItem(f"{c.company_id}  {c.name}", c.company_id)
        self.company_comboBox_2.blockSignals(False)
        self._on_company_typed(self.company_lineedit_2.text())   # 照編號框現在的內容選好

    def _on_company_typed(self, text):
        """編號框的字一改就呼叫：下拉選單跳到那家公司；找不到就跳回「全部公司」"""
        index = self.company_comboBox_2.findData(text.strip())   # 找不到回傳 -1
        self.company_comboBox_2.blockSignals(True)    # 避免反過來又改到編號框
        self.company_comboBox_2.setCurrentIndex(max(index, 0))
        self.company_comboBox_2.blockSignals(False)

    def _on_company_picked(self, _index):
        """從下拉選單選了一家公司：把它的編號填進編號框（選「全部公司」就清空）"""
        company_id = self.company_comboBox_2.currentData()
        self.company_lineedit_2.blockSignals(True)    # 避免反過來又改到下拉選單
        self.company_lineedit_2.setText(company_id or "")
        self.company_lineedit_2.blockSignals(False)

    # ---------- 查詢 ----------

    def _collect_filtered_quotes(self):
        """
        依公司編號、日期區間、品名三個條件查詢，回傳 Quote 物件的 list。
        日期：開始 > 結束時當作沒有限定日期。
        同時填了公司和品名時，取兩邊都有的單（用單號取交集）。
        """
        company_id = self.company_lineedit_2.text().strip()
        item_name = self.itemname_lineedit.text().strip()
        start_date = self.startdate_dateedit.date().toString("yyyy-MM-dd")
        end_date = self.enddate_dateedit.date().toString("yyyy-MM-dd")
        if start_date > end_date:
            start_date = end_date = None

        candidate_lists = []      # 每個條件各自查出來的結果
        if company_id:
            candidate_lists.append(db.get_quotes_by_company(company_id, start_date, end_date))
        if item_name:
            candidate_lists.append(db.get_quotes_by_item(item_name, start_date, end_date))
        if not candidate_lists:   # 沒填公司也沒填品名：只看日期
            return db.get_quotes_by_date(start_date, end_date)

        # 多個條件時取單號交集；照第一個結果的順序，並去掉重複的單
        common_ids = set.intersection(*({q.order_id for q in quotes} for quotes in candidate_lists))
        result, seen = [], set()
        for q in candidate_lists[0]:
            if q.order_id in common_ids and q.order_id not in seen:
                seen.add(q.order_id)
                result.append(q)
        return result

    def refresh_query_table(self):
        """
        按「查詢」時呼叫：查出符合條件的單，每個品項一列填進結果表格。
        有填品名的話，只顯示品名符合的那幾列（同一張單其他品項不顯示）。
        修改狀態下不查，避免把改到一半的表格蓋掉。
        """
        if self.editing_quote is not None:
            return
        keyword = self.itemname_lineedit.text().strip().lower()

        rows = []
        for quote in self._collect_filtered_quotes():
            head = [getattr(quote, attr) for _title, attr in QUOTE_COLUMNS]
            for item in quote.items:
                if keyword and keyword not in str(item.item_name).lower():
                    continue
                rows.append(head + [getattr(item, attr) for attr in QUERY_ITEM_ATTRS])

        table = self.iteminformation_table_2
        self._updating = True
        table.setRowCount(len(rows))
        for r, values in enumerate(rows):
            for c, value in enumerate(values):
                cell = QTableWidgetItem(show_number(value))
                cell.setFlags(cell.flags() & ~Qt.ItemFlag.ItemIsEditable)   # 查詢結果唯讀
                table.setItem(r, c, cell)
        self._updating = False
        self._clear_totals()

    # ---------- 讀查詢結果 ----------

    def _order_id_column(self):
        """找出查詢結果表格裡「單號」是第幾欄；找不到回傳 None"""
        table = self.iteminformation_table_2
        for col in range(table.columnCount()):
            header = table.horizontalHeaderItem(col)
            if header is not None and header.text() == ORDER_ID_HEADER:
                return col
        return None

    def _selected_order_id(self, warn=True):
        """
        查詢狀態下，找出選到的那一列是哪一張單（單號）。
        沒選、或表格沒有「單號」欄時回傳 None；warn=True 時順便跳提示。
        """
        rows = self.iteminformation_table_2.selectionModel().selectedRows()
        col = self._order_id_column()
        if not rows or col is None:
            if warn and not rows:
                QMessageBox.information(self.window, "沒有選擇", "請先在表格裡點選一列。")
            elif warn:
                QMessageBox.warning(self.window, "找不到單號",
                                    f"查詢結果表格沒有「{ORDER_ID_HEADER}」欄，不知道這列是哪一張單。")
            return None
        cell = self.iteminformation_table_2.item(rows[0].row(), col)
        value = to_number(cell.text().strip(), int) if cell else None
        return value if isinstance(value, int) else None

    def _on_selection_changed(self):
        """查詢狀態下點選某一列：下方顯示那一列所屬那張單的 金額 / 稅 / 總計"""
        if self.editing_quote is not None or self._updating:
            return      # 修改狀態下由 _update_edit_totals 負責
        order_id = self._selected_order_id(warn=False)
        quote = db.get_quote(order_id) if order_id is not None else None
        if quote is None:
            self._clear_totals()
            return
        self._show_totals(*split_tax(quote.items))

    def _show_totals(self, amount, tax):
        """把金額、稅、總計填進下方三個框；{:,} 會加千分位逗號，例如 12345 → 12,345"""
        self.amount_lineedit.setText(f"{amount:,}")
        self.tax_lineedit.setText(f"{tax:,}")
        self.total_lineedit.setText(f"{amount + tax:,}")

    def _clear_totals(self):
        for edit in (self.amount_lineedit, self.tax_lineedit, self.total_lineedit):
            edit.clear()

    # ---------- 刪除 ----------

    def delete_order(self):
        """按 🗑️ 時呼叫：先問使用者確定嗎，按「是」才刪掉整張單"""
        if self.editing_quote is not None:
            order_id = self.editing_quote.order_id     # 修改中 → 刪的就是正在改的那張
        else:
            order_id = self._selected_order_id()
        if order_id is None:
            return
        quote = db.get_quote(order_id)
        if quote is None:
            QMessageBox.warning(self.window, "找不到", f"單號 {order_id} 已經不存在。")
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
        self._end_edit()   # 離開修改狀態（如果是），並重新查詢

    # ---------- 修改 ----------

    def toggle_edit(self):
        """
        按 ✏️ 時呼叫：
            查詢狀態 → 開始修改選到的那張單
            修改狀態 → 問要不要放棄修改
        """
        if self.editing_quote is None:
            self.start_edit()
            return
        answer = QMessageBox.question(
            self.window, "放棄修改？",
            f"單號 {self.editing_quote.order_id} 還沒按「更新交易紀錄」，確定要放棄修改嗎？")
        if answer == QMessageBox.StandardButton.Yes:
            self._end_edit()

    def start_edit(self):
        """
        進入修改狀態：表格暫時換成那張單的品項（欄位照 .ui 的設計），可以直接點兩下格子修改。
        查詢按鈕先停用，因為查詢會把表格換回查詢結果，改到一半的東西就不見了。
        """
        order_id = self._selected_order_id()
        if order_id is None:
            return
        # 從資料庫讀一次完整的單（查詢結果可能因為品名篩選，只顯示部分品項）
        quote = db.get_quote(order_id)
        if quote is None:
            QMessageBox.warning(self.window, "找不到", "這張單已經不存在，可能被刪掉了。")
            self.refresh_query_table()
            return

        table = self.iteminformation_table_2
        self.editing_quote = quote

        self._updating = True
        table.setRowCount(0)
        table.setColumnCount(len(EDIT_HEADERS))
        table.setHorizontalHeaderLabels(EDIT_HEADERS)
        for item in quote.items:
            self._append_edit_row(item, quote.order_date)
        # 列標題改成 1、2、3…，代表這張單的第幾個品項
        table.setVerticalHeaderLabels([str(i + 1) for i in range(len(quote.items))])
        # 可以點兩下、或選好格子直接打字來修改
        table.setEditTriggers(QAbstractItemView.EditTrigger.DoubleClicked
                              | QAbstractItemView.EditTrigger.AnyKeyPressed)
        self._updating = False

        self.search_pushbutton.setEnabled(False)
        # 標題顯示正在改哪一張，提醒使用者現在是修改狀態
        # （.ui 裡標題的寬度有限，太長會被切掉，所以只放單號和公司編號）
        self.page2title_text.setText(f"修改單號 {quote.order_id}（{quote.company_id}）")
        # 載入時稅金維持資料庫裡的數字；之後有改數量 / 單價才會重算
        self._update_edit_totals(recalc_tax=False)

    def _append_edit_row(self, item, order_date):
        """修改狀態下，在表格最下面加一列，填入一個品項（Item 物件）的資料"""
        table = self.iteminformation_table_2
        row = table.rowCount()
        table.insertRow(row)
        # 前 9 欄：照 ITEM_COLUMNS 的順序，從 Item 物件拿對應的屬性
        # getattr(item, "quantity") 等於 item.quantity，只是屬性名稱可以用字串變數
        texts = [show_number(getattr(item, attr)) for _title, attr, _kind in ITEM_COLUMNS]
        texts.append(order_date)     # 第 10 欄：日期
        locked = {COL_AMOUNT, COL_DATE}          # 總額自動算、日期是整張單的，不能在這裡改
        if is_tax(item.item_name):
            locked |= {COL_QTY, COL_PRICE}       # 稅金那列的數量、單價由程式算
        for col, text in enumerate(texts):
            cell = QTableWidgetItem(text)
            cell.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            if col in locked:
                # flags 是這格的「能力清單」，& ~ItemIsEditable 的意思是「拿掉可以編輯這個能力」
                cell.setFlags(cell.flags() & ~Qt.ItemFlag.ItemIsEditable)
            table.setItem(row, col, cell)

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
            self.iteminformation_table_2.item(row, COL_AMOUNT).setText(str(qty * price) if ok else "")
            self._updating = False
        self._update_edit_totals()

    def _update_edit_totals(self, recalc_tax=True):
        """
        修改狀態下，從表格算出金額 / 稅 / 總計，顯示在下方。
        有稅金那列的話：
            recalc_tax=True （預設）：把稅金重算成金額 × 5%，填回稅金那列
            recalc_tax=False（剛載入時）：不重算，直接用表格裡原本的稅金
        """
        table = self.iteminformation_table_2
        amount = 0
        tax_row = None
        for row in range(table.rowCount()):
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
                    table.item(tax_row, col).setText("1" if col == COL_QTY else str(tax))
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
        # Quote(公司編號, 日期, 公司名稱, 品項 list, 單號)；有單號 update_quote 才知道要改哪一張
        quote = Quote(old.company_id, old.order_date, old.company_name, items, old.order_id)
        result = db.update_quote(quote)   # 成功回傳 "Success"，失敗回傳錯誤種類
        if result != "Success":
            QMessageBox.critical(self.window, "更新失敗", f"資料庫回傳：{result}")
            return

        QMessageBox.information(self.window, "更新成功", f"單號 {old.order_id} 已更新。")
        self._end_edit()

    def collect_items(self):
        """
        修改狀態下，把表格的每一列轉成 Item 物件，並檢查有沒有填錯。
        輸出: (items, errors)
            items  是 Item 物件的 list
            errors 是錯誤訊息的 list，沒錯就是空 list []

        表格沒有「備註」欄，所以備註直接沿用原本那個品項的備註，不會被清掉。
        """
        items, errors = [], []
        for row in range(self.iteminformation_table_2.rowCount()):
            original = self.editing_quote.items[row]   # 第 row 列原本的品項
            values = {}
            bad = set()   # 填了但不是數字的欄位，下面就不用再說「沒有填」
            for col, (title, attr, kind) in enumerate(ITEM_COLUMNS):
                text = self._text(row, col)
                if kind is str:             # 文字欄位（品名）不用轉
                    values[attr] = text
                    continue
                value = to_number(text, kind)
                if value == "bad":
                    errors.append(f"第 {row + 1} 列「{title}」不是正確的數字：{text}")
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

    def _end_edit(self):
        """
        回到查詢狀態：標題、表格欄位改回查詢的樣子，查詢按鈕恢復可以按，再重新查詢。
        """
        table = self.iteminformation_table_2
        if self.editing_quote is not None:
            self.editing_quote = None
            self._updating = True
            table.setRowCount(0)
            table.setColumnCount(len(QUERY_HEADERS))
            table.setHorizontalHeaderLabels(QUERY_HEADERS)
            table.setVerticalHeaderLabels([])   # 列標題改回預設的 1、2、3…
            table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
            self._updating = False
            self.page2title_text.setText(self.original_title)
            self.search_pushbutton.setEnabled(True)
        self.refresh_query_table()   # 裡面會清空下方的金額 / 稅 / 總計

    def _text(self, row, col):
        """拿第 row 列、第 col 欄的文字（已經去掉前後空白）"""
        cell = self.iteminformation_table_2.item(row, col)
        return cell.text().strip() if cell else ""


# ============================================================
# 單獨執行用：只載入 .ui 並接上這一頁的功能
# 要測完整流程（新增估價單後這頁自動更新），請執行 HardwareStoreSalesSystem/main.py
# ============================================================

def main():
    db.init_db()   # 第一次執行會建表，之後重複跑也沒關係
    app = QApplication(sys.argv)   # 每個 PyQt 程式都要先建立一個 QApplication
    window = QMainWindow()
    uic.loadUi(ui_path("userinterface.ui"), window)   # 把 .ui 畫好的畫面載入到 window 裡

    # 存在 window 身上（跟整合進主視窗時的寫法一樣），不然會被回收、按鈕沒反應
    window.transaction_page = SearchPage(window)

    # 一打開就切到「查詢/刪除/修改交易紀錄」這個分頁
    tabs = window.findChild(QTabWidget, "mainpage")
    tabs.setCurrentWidget(window.findChild(QWidget, "transactionhistory"))

    window.show()                  # 視窗建好後要 show() 才會出現
    sys.exit(app.exec())           # app.exec() 開始等使用者操作，直到視窗被關掉


# 只有直接執行這個檔案（python -m app.ui.search_page）時才會跑 main()；
# 被別的檔案 import 的時候不會跑，這樣主視窗就能直接 import SearchPage
if __name__ == "__main__":
    main()
