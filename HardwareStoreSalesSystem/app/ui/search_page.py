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

表格每張單最上面有一條分隔列（單號、日期、公司），下面是 11 欄品項；每格都藏著單號，點哪一列都知道是哪張單。
最後一欄「分類」（加工 / 庫存 / 不算）是下拉選單，故意超出表格寬度，要改的時候用橫向捲軸拉過去。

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
    invoice_pushbutton      匯出請款單（print_invoice）：用公司編號 + 開始/結束日期加進待印佇列，
                            再問要不要現在合併印出（A6 請款單一張 A4 排 4 張，見 app/print.py）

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

import html
from decimal import Decimal, ROUND_CEILING
import os
import subprocess
import sys

from PyQt6.QtCore import QDate, Qt
from PyQt6.QtGui import QCursor, QIcon
from PyQt6.QtWidgets import (
    QAbstractItemView, QComboBox, QDateEdit, QLabel, QLineEdit,
    QMessageBox, QPushButton, QTableWidget, QTableWidgetItem, QToolTip,
)

from app import database as db        # 之後用 db.函式名稱() 呼叫，例如 db.get_quote(1)
from app.models import Item, Quote
from app import print as invoice_printer   # print 是內建函式的名字，取別名避免混淆
from app.paths import asset_path   # asset_path("trash.png") → app/assets/ 裡圖片的完整路徑
from app.ui.source_dialog import (SOURCE_TEXTS, NO_SOURCE_TEXT, needs_source,
                                  source_to_text, text_to_source)


# ============================================================
# 常數：整個檔案共用、不會變的值（習慣用全大寫命名）
# ============================================================

TAX_RATE = 0.05     # 營業稅 5%


def open_path(p):
    """用系統預設程式打開檔案或資料夾（Windows / Mac / Linux 都能用）。"""
    if sys.platform == "win32":
        os.startfile(p)
    elif sys.platform == "darwin":
        subprocess.run(["open", p], check=True)
    else:
        subprocess.run(["xdg-open", p], check=True)


def calc_tax(amount: int) -> int:
    """
    稅金 = amount × TAX_RATE，無條件進位成整數（例如 10.05 → 11）。
    用 Decimal 算：0.05 存成小數本來就不精確，直接乘可能變成 10.000000000000002，
    無條件進位會多算 1 元
    """
    print('search_page.py calc_tax()')
    return int((Decimal(amount) * Decimal(str(TAX_RATE))).to_integral_value(rounding=ROUND_CEILING))


def show_cursor_tip(window, text, msec=2500, font_pt=25):
    """在滑鼠旁邊跳出小提示（類似 tooltip），時間到自動消失，不用按確定。font_pt 是字體大小"""
    print('search_page.py show_cursor_tip()')
    html_text = f"<span style='font-size:{font_pt}pt;'>{html.escape(text)}</span>"   # 用 HTML 放大字體
    QToolTip.showText(QCursor.pos(), html_text, window, window.rect(), msec)


def note_tip(note, font_pt=25):
    """
    備註格的滑鼠提示：顯示完整備註（格子太小看不完的時候用），字體大小跟 show_cursor_tip 一樣。
    備註是空的就回傳 ""（setToolTip("") = 不顯示提示）
    """
    print('search_page.py note_tip()')
    if not note:
        return ""
    return f"<span style='font-size:{font_pt}pt;'>{html.escape(note)}</span>"

# 表格的 11 欄（查詢狀態、修改狀態都一樣）：
#     品名 外徑 厚度 角度 內徑 齒數 數量 單價 總額 備註 分類
# 前 10 欄是一般的格子，每欄對應 Item 物件的屬性：(畫面上的標題, Item 的屬性名稱, 要轉成什麼型別)
# 最後一欄「分類」（加工 / 庫存 / 不算）是下拉選單，對應 item.source，故意放在表格寬度外面，
# 平常看不到，要改的時候再用下面的橫向捲軸拉過去。
#
# 單號、日期、公司是整張單的資料（在 Quote 物件上），不佔欄位，
# 而是每張單最上面放一條「分隔列」：整列合併成一格，靠左顯示。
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
    ("備註", "note", str),
]
HEADERS = [title for title, _attr, _kind in ITEM_COLUMNS] + ["分類"]

# 幾個常用到的欄位是第幾欄（從 0 開始數），取名字是為了不要在程式裡寫看不懂的 6、7、8
COL_NAME = 0     # 品名
COL_QTY = 6      # 數量
COL_PRICE = 7    # 單價
COL_AMOUNT = 8   # 總額
COL_NOTE = 9     # 備註
COL_SOURCE = 10  # 分類（加工 / 庫存 / 不算），下拉選單

# 每一格身上都藏著「這列屬於哪張單」的單號（畫面上看不到，程式用 data(ORDER_ID_ROLE) 讀）。
# UserRole 是 Qt 留給程式自己存東西用的位置，不會顯示出來。
ORDER_ID_ROLE = Qt.ItemDataRole.UserRole


# ============================================================
# 小工具函式
# ============================================================

def is_tax(item_name):
    """品名裡有「稅」這個字，就當作是稅金那一列（例如「稅金」、「營業稅」）"""
    print('search_page.py is_tax()')
    return "稅" in item_name


# 使用者打的數字（尺寸、齒數、數量、單價）最多 9 位數；
# 金額（數量 × 單價）和稅金是算出來的，上限放寬到 9 位數 × 9 位數，約 10^18。
# 這樣才不會超過 SQLite 整數的上限（約 9.2×10^18），存檔時程式不會當掉
MAX_NUMBER = 999_999_999
MAX_AMOUNT = MAX_NUMBER * MAX_NUMBER


def to_number(text, kind, limit=MAX_NUMBER):
    """
    把表格格子裡的文字轉成數字。
    輸入: text 是格子裡的文字；kind 是要轉成的型別（int 或 float）
    輸出: 三種可能
        空白              → None（代表沒填）
        轉不了（如 "abc"）→ 字串 "bad"（讓呼叫的人知道填錯了）
        太大（超過 limit，預設 MAX_NUMBER）或 inf → 字串 "big"；nan 算轉不了 → "bad"
        轉得了            → 數字
    例: to_number("1,200", int) → 1200（逗號會先拿掉）
    """
    print('search_page.py to_number()')
    if text == "":
        return None
    try:
        value = kind(text.replace(",", ""))
    except ValueError:      # int("abc") 這種轉不了的情況會丟出 ValueError
        return "bad"
    if value != value:      # 只有 nan（not a number）自己不等於自己
        return "bad"
    # 太大的數字存不進資料庫（SQLite 整數上限約 9.2×10^18）；float("1e999") 是 inf，一樣算太大
    if abs(value) > limit:
        return "big"
    return value


def show_number(value):
    """
    把資料庫讀出來的值轉成格子裡要顯示的文字（跟 to_number 反過來）。
    None  → ""（空白）
    150.0 → "150"（小數點後是 0 就不顯示，比較好看）
    """
    print('search_page.py show_number()')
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
    print('search_page.py split_tax()')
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
        print('search_page.py SearchPage.__init__()')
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
        print('search_page.py SearchPage._find_widgets()')
        w = self.window

        # 狀態列
        self.page2title_text = w.findChild(QLabel, "page2title_text")

        ## 搜尋列
        self.company_lineedit_2 = w.findChild(QLineEdit, "company_lineedit_2")
        self.company_label_2 = w.findChild(QLabel, "company_label_2")
        self.startdate_dateedit = w.findChild(QDateEdit, "startdate_dateedit")
        self.enddate_dateedit = w.findChild(QDateEdit, "enddate_dateedit")
        self.itemname_combobox = w.findChild(QComboBox, "itemname_comboBox")
        self.search_pushbutton = w.findChild(QPushButton, "search_pushbutton")

        ## 表格
        self.iteminformation_table_2 = w.findChild(QTableWidget, "iteminformation_table_2")
        self.trash_pushbutton_2 = w.findChild(QPushButton, "trash_pushbutton_2")
        self.pencil_pushbutton = w.findChild(QPushButton, "pencil_pushbutton")

        ## 總結列
        self.amount_label = w.findChild(QLabel, "amount_label")
        self.tax_label = w.findChild(QLabel, "tax_label")
        self.total_label = w.findChild(QLabel, "total_label")
        self.updaterecord_pushbutton = w.findChild(QPushButton, "updaterecord_pushbutton")
        self.invoice_pushbutton = w.findChild(QPushButton, "invoice_pushbutton")

        self.original_title = self.page2title_text.text()   # 記住原本的標題，修改結束後改回來

    def _setup_widgets(self):
        """設定元件的初始狀態"""
        print('search_page.py SearchPage._setup_widgets()')
        # .ui 的結束日期是 2000/1/1，改成今天，查詢才會查到 2000/1/1 ～ 今天的單
        self.enddate_dateedit.setDate(QDate.currentDate())

        # 表格：點一下就選整列，一次只能選一列（刪除、修改都是針對選到的那一列）
        table = self.iteminformation_table_2
        table.setColumnCount(len(HEADERS))
        table.setHorizontalHeaderLabels(HEADERS)
        table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)   # 查詢狀態不能改
        # 左邊的列號（1、2、3…）會把分隔列也算進去，看了反而混亂，所以藏起來
        table.verticalHeader().setVisible(False)

        # 品名下拉
        combo=self.itemname_combobox
        combo.setEditable(True)  # 允許選取或自行輸入
        combo.addItem("")  # 空白選項
        combo.addItems(db.get_catalog_items())  # 填入資料庫常用品名

        # 按鈕圖片放在 app/assets/，用 asset_path 拿完整路徑（.ui 裡只寫檔名，loadUi 會去 app/ui/ 找，找不到）
        self.trash_pushbutton_2.setIcon(QIcon(asset_path("trash.png")))
        self.pencil_pushbutton.setIcon(QIcon(asset_path("nobgpencil.png")))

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
            按「匯出請款單」  → print_invoice
        """
        print('search_page.py SearchPage._connect_signals()')
        self.company_lineedit_2.textChanged.connect(self.on_company_id_changed)  # 公司編號變動時查公司名稱
        self.search_pushbutton.clicked.connect(self.refresh_query_table)
        # 日期、品名一改就自動重新查詢
        self.startdate_dateedit.dateChanged.connect(self.refresh_query_table)
        self.enddate_dateedit.dateChanged.connect(self.refresh_query_table)
        self.itemname_combobox.currentTextChanged.connect(self.refresh_query_table)
        self.iteminformation_table_2.itemSelectionChanged.connect(self._on_selection_changed)
        self.iteminformation_table_2.itemChanged.connect(self._on_item_changed)
        self.trash_pushbutton_2.clicked.connect(self.delete_order)
        self.pencil_pushbutton.clicked.connect(self.toggle_edit)
        self.updaterecord_pushbutton.clicked.connect(self.save_edit)
        self.invoice_pushbutton.clicked.connect(self.print_invoice)

    # ---------- 公司編號框 ↔ 下拉選單 連動 ----------

    def on_company_id_changed(self):
        """當公司編號輸入框內容改變時，呼叫 db.get_company 取得 Company 物件並顯示名稱"""
        print('search_page.py SearchPage.on_company_id_changed()')
        company_id = self.company_lineedit_2.text().strip()  # 去除前後空白
        print(company_id)
        display_text = ""  # 預設顯示文字
        print(company_id)
        if '-' in company_id:  # 有輸入公司編號時向資料庫查詢
            company = db.get_company(company_id)  # 回傳 Company 物件或 None
            display_text = company.name if company is not None else "查無此公司"
            self.company_label_2.setText(display_text)  # 填入顯示文字
            if company is not None:   # 確定有這家公司才自動查詢（打到一半的編號不查）
                self.refresh_query_table()

    # ---------- 查詢 ----------

    def _collect_filtered_quotes(self):
        """
        依公司編號、日期區間、品名三個條件查詢，回傳 Quote 物件的 list。
        日期：開始 > 結束時當作沒有限定日期。
        同時填了公司和品名時，取兩邊都有的單（用單號取交集）。
        """
        print('search_page.py SearchPage._collect_filtered_quotes()')
        company_id = self.company_lineedit_2.text().strip()
        item_name = self.itemname_combobox.currentText().strip()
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
        按「查詢」時呼叫：查出符合條件的單，每張單先放一條分隔列，下面每個品項一列。
        有填品名的話，只顯示品名符合的那幾列（同一張單其他品項不顯示）。
        修改狀態下不查，避免把改到一半的表格蓋掉。
        """
        print('search_page.py SearchPage.refresh_query_table()')
        if self.editing_quote is not None:
            return
        keyword = self.itemname_combobox.currentText().strip().lower()

        table = self.iteminformation_table_2
        self._updating = True
        table.clearSpans()       # 清掉上次的合併格，不然換資料後還會留著
        table.setRowCount(0)
        shown_items = []   # 表格上顯示的所有品項，查完用來算整批的金額 / 稅 / 總計
        for quote in self._collect_filtered_quotes():
            items = [i for i in quote.items
                     if not keyword or keyword in str(i.item_name).lower()]
            self._append_header_row(quote)
            for item in items:
                self._append_item_row(item, quote.order_id, editable=False)
            shown_items.extend(items)
        self._updating = False
        if shown_items:
            self._show_totals(*split_tax(shown_items))   # 整批查詢結果的合計（點某一列會改顯示那張單的）
        else:
            self._clear_totals()

    # ---------- 表格的兩種列：分隔列、品項列 ----------

    def _append_header_row(self, quote):
        """
        在表格最下面加一條分隔列：10 格合併成一格，靠左顯示這張單的單號、日期、公司。
        分隔列不能改；格子上藏著單號，點分隔列也知道是哪張單。
        """
        print('search_page.py SearchPage._append_header_row()')
        table = self.iteminformation_table_2
        row = table.rowCount()
        table.insertRow(row)
        # setSpan(列, 起始欄, 合併幾列, 合併幾欄)：從第 0 欄開始，把這一列的全部欄合併成一格
        table.setSpan(row, 0, 1, len(HEADERS))

        text = f"單號 {quote.order_id}　{quote.order_date}　{quote.company_id} {quote.company_name}"
        cell = QTableWidgetItem(text)
        cell.setData(ORDER_ID_ROLE, quote.order_id)
        cell.setFlags(cell.flags() & ~Qt.ItemFlag.ItemIsEditable)
        cell.setTextAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        font = cell.font()
        font.setBold(True)                      # 粗體，跟品項列區分開
        cell.setFont(font)
        cell.setBackground(table.palette().alternateBase())   # 用系統的「交替底色」，深色 / 淺色模式都看得清楚
        table.setItem(row, 0, cell)

    def _append_item_row(self, item, order_id, editable):
        """
        在表格最下面加一列品項（Item 物件），每格都藏著單號。
        editable=False：查詢狀態，整列不能改
        editable=True ：修改狀態，總額（自動算）不能改；稅金那列的數量、單價也由程式算
        最後一欄「分類」是下拉選單：查詢狀態停用（只能看）；修改狀態可以選，也可以直接打字，
        稅金、運費固定是「不算」。
        """
        print('search_page.py SearchPage._append_item_row()')
        table = self.iteminformation_table_2
        row = table.rowCount()
        table.insertRow(row)

        if not editable:
            locked = set(range(len(HEADERS)))        # 全部鎖住
        else:
            locked = {COL_AMOUNT}
            if is_tax(item.item_name):
                locked |= {COL_QTY, COL_PRICE}

        # getattr(item, "quantity") 等於 item.quantity，只是屬性名稱可以用字串變數
        for col, (_title, attr, _kind) in enumerate(ITEM_COLUMNS):
            cell = QTableWidgetItem(show_number(getattr(item, attr)))
            cell.setData(ORDER_ID_ROLE, order_id)
            cell.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            if col in locked:
                # flags 是這格的「能力清單」，& ~ItemIsEditable 的意思是「拿掉可以編輯這個能力」
                cell.setFlags(cell.flags() & ~Qt.ItemFlag.ItemIsEditable)
            if col == COL_NOTE:
                cell.setToolTip(note_tip(item.note))   # 滑鼠停在備註上顯示完整備註
            table.setItem(row, col, cell)

        # 分類：下拉選單放進格子裡（setCellWidget）
        combo = QComboBox()
        combo.setEditable(True)   # 可以選，也可以直接打字；存檔時會檢查只能是 加工 / 庫存 / 不算
        combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)   # 打的字不要加進選單
        combo.addItems(SOURCE_TEXTS)
        combo.setCurrentText(source_to_text(item.source))
        combo.setEnabled(editable and needs_source(item.item_name))
        table.setCellWidget(row, COL_SOURCE, combo)

    def _is_header_row(self, row):
        """這一列是不是分隔列（第 0 欄往右合併了好幾欄的就是）"""
        print('search_page.py SearchPage._is_header_row()')
        return self.iteminformation_table_2.columnSpan(row, 0) > 1

    def _item_rows(self):
        """表格裡所有品項列的列號（跳過分隔列）"""
        print('search_page.py SearchPage._item_rows()')
        return [r for r in range(self.iteminformation_table_2.rowCount()) if not self._is_header_row(r)]

    # ---------- 讀查詢結果 ----------

    def _selected_order_id(self, warn=True):
        """
        查詢狀態下，找出選到的那一列是哪一張單（單號）。點品項列、分隔列都可以。
        沒選時回傳 None；warn=True 時順便跳提示。
        """
        print('search_page.py SearchPage._selected_order_id()')
        rows = self.iteminformation_table_2.selectionModel().selectedRows()
        if not rows:
            if warn:
                QMessageBox.information(self.window, "沒有選擇", "請先在表格裡點選一列。")
            return None
        cell = self.iteminformation_table_2.item(rows[0].row(), 0)
        return cell.data(ORDER_ID_ROLE) if cell else None

    def _on_selection_changed(self):
        """查詢狀態下點選某一列：下方顯示那一列所屬那張單的 金額 / 稅 / 總計"""
        print('search_page.py SearchPage._on_selection_changed()')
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
        print('search_page.py SearchPage._show_totals()')
        self.amount_label.setText(f"{amount:,}")
        self.tax_label.setText(f"{tax:,}")
        self.total_label.setText(f"{amount + tax:,}")

    def _clear_totals(self):
        print('search_page.py SearchPage._clear_totals()')
        for edit in (self.amount_label, self.tax_label, self.total_label):
            edit.clear()

    # ---------- 刪除 ----------

    def delete_order(self):
        """按 🗑️ 時呼叫：先問使用者確定嗎，按「是」才刪掉整張單"""
        print('search_page.py SearchPage.delete_order()')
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
        show_cursor_tip(self.window, f"單號 {quote.order_id} 已刪除")
        self._end_edit()   # 離開修改狀態（如果是），並重新查詢

    # ---------- 修改 ----------

    def toggle_edit(self):
        """
        按 ✏️ 時呼叫：
            查詢狀態 → 開始修改選到的那張單
            修改狀態 → 問要不要放棄修改
        """
        print('search_page.py SearchPage.toggle_edit()')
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
        進入修改狀態：表格暫時只剩那張單（最上面一條分隔列 + 它的品項），可以直接點兩下格子修改。
        查詢按鈕先停用，因為查詢會把表格換回查詢結果，改到一半的東西就不見了。
        """
        print('search_page.py SearchPage.start_edit()')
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
        table.clearSpans()
        table.setRowCount(0)
        self._append_header_row(quote)          # 第 0 列：分隔列（單號、日期、公司，不能改）
        for item in quote.items:                 # 第 1 列起：品項
            self._append_item_row(item, quote.order_id, editable=True)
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

    def _on_item_changed(self, cell):
        """
        表格任何一格被改都會呼叫這裡（itemChanged 訊號）。只有修改狀態才要處理：
            改「數量」或「單價」→ 重算那列的總額
            改「品名」→ 改成稅金、運費的話，分類固定成「不算」並停用；改回一般品項就可以選
            改「備註」→ 滑鼠提示換成新的備註
        """
        print('search_page.py SearchPage._on_item_changed()')
        if self._updating or self.editing_quote is None:
            return
        if cell.column() == COL_NAME:
            combo = self.iteminformation_table_2.cellWidget(cell.row(), COL_SOURCE)
            if needs_source(cell.text()):
                combo.setEnabled(True)
            else:
                combo.setCurrentText(NO_SOURCE_TEXT)
                combo.setEnabled(False)
        if cell.column() == COL_NOTE:
            self._updating = True   # setToolTip 也會發出 itemChanged，先擋住
            cell.setToolTip(note_tip(cell.text()))
            self._updating = False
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
        print('search_page.py SearchPage._update_edit_totals()')
        table = self.iteminformation_table_2
        amount = 0
        tax_row = None
        for row in self._item_rows():          # 跳過最上面的分隔列
            if is_tax(self._text(row, COL_NAME)):
                tax_row = row
                continue
            value = to_number(self._text(row, COL_AMOUNT), int, MAX_AMOUNT)
            if isinstance(value, int):      # 總額空白（None）的列不算
                amount += value

        tax = 0
        if tax_row is not None:
            if recalc_tax:
                tax = calc_tax(amount)   # 無條件進位成整數
                self._updating = True
                for col in (COL_QTY, COL_PRICE, COL_AMOUNT):
                    table.item(tax_row, col).setText("1" if col == COL_QTY else str(tax))
                self._updating = False
            else:
                value = to_number(self._text(tax_row, COL_AMOUNT), int, MAX_AMOUNT)
                tax = value if isinstance(value, int) else 0
        self._show_totals(amount, tax)

    def save_edit(self):
        """
        按「更新交易紀錄」時呼叫：
            1. 把表格轉成 Item list，順便檢查有沒有填錯
            2. 組成 Quote，交給 db.update_quote() 存進資料庫
            3. 回到查詢狀態，重新查詢
        """
        print('search_page.py SearchPage.save_edit()')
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

        show_cursor_tip(self.window, f"單號 {old.order_id} 已更新")
        self._end_edit()

    # ---------- 匯出請款單 ----------

    def print_invoice(self):
        """
        按「匯出請款單」時呼叫：
            1. 檢查有沒有填公司、日期對不對、那段期間有沒有單（有問題就跳提示，不加入）
            2. 加進待印佇列（db.enqueue_invoice）
            3. 問使用者：全部列印 / 繼續累積（全部列印會連地址標籤一起印）
        一次只能一家公司；要印很多家就換公司、按很多次，最後一次印出。
        """
        print('search_page.py SearchPage.print_invoice()')
        company_id = self.company_lineedit_2.text().strip()
        if not company_id:
            QMessageBox.information(self.window, "沒有指定公司", "請先在公司編號欄填入要請款的公司。")
            return
        start_date = self.startdate_dateedit.date().toString("yyyy-MM-dd")
        end_date = self.enddate_dateedit.date().toString("yyyy-MM-dd")

        try:   # 先算一次，查不到公司、日期顛倒、沒有單都會在這裡擋下來
            invoice_printer.invoice_data(company_id, start_date, end_date)
        except ValueError as e:
            QMessageBox.warning(self.window, "無法匯出請款單", str(e))
            return

        result = db.enqueue_invoice(company_id, start_date, end_date)
        if result == "AlreadyQueued":
            note = "這張請款單已經在待印清單裡了。"
        elif result == "Success":
            note = f"已加入待印：{company_id}（{start_date} ~ {end_date}）"
        else:
            QMessageBox.critical(self.window, "加入失敗", f"資料庫回傳：{result}")
            return

        count = len(db.get_pending_invoices())
        box = QMessageBox(self.window)
        box.setWindowTitle("匯出請款單")
        box.setText(f"{note}\n\n目前共 {count} 張待印（一張 A4 印 {invoice_printer.INVOICES_PER_SHEET} 張）。")
        # 字放大，跟 .ui 裡其他按鈕一樣用 24px 微軟正黑體
        box.setStyleSheet("QLabel { font-size: 24px; font-family: 'Microsoft JhengHei'; }"
                          "QPushButton { font-size: 24px; font-family: 'Microsoft JhengHei';"
                          " min-width: 140px; min-height: 44px; }")
        print_btn = box.addButton("全部列印", QMessageBox.ButtonRole.AcceptRole)
        box.addButton("繼續累積", QMessageBox.ButtonRole.RejectRole)
        box.exec()

        if box.clickedButton() is print_btn:
            self._print_pending_invoices()

    def _print_pending_invoices(self):
        """
        把待印佇列合併成一個 A4 .docx，連同這些公司的地址標籤一起產生，用預設程式打開。
        電腦上沒有可以開 .docx 的程式（沒裝 Word）時，改成打開檔案所在的資料夾，並告訴使用者檔案在哪。
        """
        print('search_page.py SearchPage._print_pending_invoices()')
        path, label_path, failed = invoice_printer.print_pending_invoices()
        if failed:
            lines = "\n".join(f"{cid}：{reason}" for cid, reason in failed)
            QMessageBox.warning(self.window, "有幾張沒印出來",
                                f"下面這幾張沒有印出來，還留在待印清單裡：\n{lines}")
        if path is None:
            return

        files = [f for f in (path, label_path) if f]
        try:
            for f in files:
                open_path(f)          # 用預設程式（Word）打開
        except (OSError, subprocess.CalledProcessError):   # 沒有程式可以開 .docx
            try:
                open_path(os.path.dirname(path))   # 打開資料夾
            except (OSError, subprocess.CalledProcessError):
                pass
            QMessageBox.information(
                self.window, "找不到可以開 Word 檔的程式",
                "檔案已經產生，但這台電腦沒有可以開 .docx 的程式（例如 Word）。\n"
                "請把下面的檔案複製到有 Word 的電腦列印：\n" + "\n".join(files))

    def collect_items(self):
        """
        修改狀態下，把表格的每一列轉成 Item 物件，並檢查有沒有填錯。
        輸出: (items, errors)
            items  是 Item 物件的 list
            errors 是錯誤訊息的 list，沒錯就是空 list []
        錯誤訊息裡的「第 N 列」是這張單的第幾個品項（不算分隔列）。
        """
        print('search_page.py SearchPage.collect_items()')
        items, errors = [], []
        for n, row in enumerate(self._item_rows(), start=1):   # n 是第幾個品項，從 1 開始數
            values = {}
            bad = set()   # 填了但不是數字的欄位，下面就不用再說「沒有填」
            for col, (title, attr, kind) in enumerate(ITEM_COLUMNS):
                text = self._text(row, col)
                if kind is str:             # 文字欄位（品名）不用轉
                    values[attr] = text
                    continue
                # 金額、稅金那列的單價是算出來的，上限放寬
                big_ok = col == COL_AMOUNT or (col == COL_PRICE and is_tax(values["item_name"]))
                limit = MAX_AMOUNT if big_ok else MAX_NUMBER
                value = to_number(text, kind, limit)
                if value == "bad":
                    errors.append(f"第 {n} 列「{title}」不是正確的數字：{text}")
                if value == "big":
                    errors.append(f"第 {n} 列「{title}」太大了（最多 {limit:,}）：{text}")
                if value in ("bad", "big"):
                    bad.add(attr)
                    value = None
                values[attr] = value

            # 品名、數量、單價在資料庫是必填
            for attr, title in (("item_name", "品名"), ("quantity", "數量"), ("unit_price", "單價")):
                if attr not in bad and values[attr] in (None, ""):
                    errors.append(f"第 {n} 列沒有填{title}")

            # 分類：下拉選單可以打字，所以要檢查是不是三個選項之一
            source_text = self.iteminformation_table_2.cellWidget(row, COL_SOURCE).currentText().strip()
            if source_text not in SOURCE_TEXTS:
                errors.append(f"第 {n} 列「分類」只能是 {' / '.join(SOURCE_TEXTS)}：{source_text}")
            values["source"] = text_to_source(source_text) if needs_source(values["item_name"]) else None
            # Item(**values)：把 dict 拆開當參數傳，等於 Item(item_name="立銑刀", quantity=2, ..., note="急件")
            items.append(Item(**values))
        return items, errors

    def _end_edit(self):
        """
        回到查詢狀態：標題改回來、表格不能改、查詢按鈕恢復可以按，再重新查詢。
        """
        print('search_page.py SearchPage._end_edit()')
        table = self.iteminformation_table_2
        if self.editing_quote is not None:
            self.editing_quote = None
            table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
            self.page2title_text.setText(self.original_title)
            self.search_pushbutton.setEnabled(True)
        self.refresh_query_table()   # 裡面會清空下方的金額 / 稅 / 總計

    def _text(self, row, col):
        """拿第 row 列、第 col 欄的文字（已經去掉前後空白）"""
        print('search_page.py SearchPage._text()')
        cell = self.iteminformation_table_2.item(row, col)
        return cell.text().strip() if cell else ""
