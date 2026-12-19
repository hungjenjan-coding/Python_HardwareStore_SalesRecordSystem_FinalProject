"""
第 1 頁「新增估價單」：填公司編號、日期、品項 → 按「儲存」存成一張銷貨單。

按 Enter：輸入列每一格按 Enter 跳到下一格，最後一格（備註）按 Enter 等於按「新增」，游標回到品名。
稅金：品名選「稅金」（品名有「稅」字）時，其他格都不能填，由程式算「下面表格其他品項加總 × TAX_RATE」，
      只能按「新增」；加進去之後，其他品項有新增、刪除，稅金那列會自動重算，並且固定放在最下面。

查詢交易紀錄不是這一頁的工作（第 2 頁 search_page.py）；
載入 .ui、各分頁之間互相通知是主視窗的工作（mainwindow.py）。
"""

import html
from decimal import Decimal, ROUND_CEILING

from PyQt6.QtCore import QDate, Qt
from PyQt6.QtGui import QCursor, QIcon
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDateEdit,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QLabel,
    QToolTip,
)

from app import database as db
from app.models import Item, Quote
from app.paths import asset_path
from app.ui.source_dialog import ask_sources

TAX_RATE = 0.05  # 稅率（5%）：稅金 = 其他品項金額加總 × TAX_RATE，無條件進位成整數
TAX_NAME = "稅金"  # 稅金顯示名稱


def calc_tax(amount: int) -> int:
    """
    稅金 = amount × TAX_RATE，無條件進位成整數（例如 10.05 → 11）。
    用 Decimal 算：0.05 存成小數本來就不精確，直接乘可能變成 10.000000000000002，
    無條件進位會多算 1 元
    """
    print('add_page.py calc_tax()')
    return int((Decimal(amount) * Decimal(str(TAX_RATE))).to_integral_value(rounding=ROUND_CEILING))


def is_tax(item_name: str) -> bool:
    """品名裡有「稅」這個字，就當作是稅金那一列（跟 search_page.py、models.py 的判斷一樣）"""
    print('add_page.py is_tax()')
    return "稅" in item_name


def show_cursor_tip(window, text, msec=2500, font_pt=25):
    """在滑鼠旁邊跳出小提示（類似 tooltip），時間到自動消失，不用按確定。font_pt 是字體大小"""
    print('add_page.py show_cursor_tip()')
    html_text = f"<span style='font-size:{font_pt}pt;'>{html.escape(text)}</span>"   # 用 HTML 放大字體
    QToolTip.showText(QCursor.pos(), html_text, window, window.rect(), msec)


def note_tip(note, font_pt=25):
    """
    備註格的滑鼠提示：顯示完整備註（格子太小看不完的時候用），字體大小跟 show_cursor_tip 一樣。
    備註是空的就回傳 ""（setToolTip("") = 不顯示提示）
    """
    print('add_page.py note_tip()')
    if not note:
        return ""
    return f"<span style='font-size:{font_pt}pt;'>{html.escape(note)}</span>"

# 品項欄位：(標題, Item 的屬性名稱, 型別)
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

ITEM_HEADERS = [title for title, _, _ in ITEM_COLUMNS]  # 品項表與明細欄位的中文標題
ITEM_KEYS = [attr for _, attr, _ in ITEM_COLUMNS]  # 品項欄位的英文屬性名稱（與 Item 屬性一致）

# 幾個常用到的欄位是第幾欄（從 0 開始數）
COL_NAME = 0     # 品名
COL_QTY = 6      # 數量
COL_PRICE = 7    # 單價
COL_AMOUNT = 8   # 金額
COL_NOTE = 9     # 備註

# 輸入列按 Enter 跳格的順序（金額是自動算的，跳過）；最後一格（備註）按 Enter = 按「新增」
INPUT_ORDER = [0, 1, 2, 3, 4, 5, 6, 7, COL_NOTE]


# 使用者打的數字（尺寸、齒數、數量、單價）最多 9 位數；
# 金額（數量 × 單價）和稅金是算出來的，上限放寬到 9 位數 × 9 位數，約 10^18。
# 這樣才不會超過 SQLite 整數的上限（約 9.2×10^18），存檔時程式不會當掉
MAX_NUMBER = 999_999_999
MAX_AMOUNT = MAX_NUMBER * MAX_NUMBER


def parse_number(text: str, kind: type, limit=MAX_NUMBER):
    """
    把表格裡的文字轉成數字。
    空白 → None（沒填）
    轉不了（如 "abc"）、太大（超過 limit，預設 MAX_NUMBER）、或是 inf / nan → 丟出 ValueError，
        錯誤說明放在 ValueError 裡（str(e)），讓呼叫的人跳警告
    例: parse_number("1,200", int) → 1200（逗號會先拿掉）
    """
    print('add_page.py parse_number()')
    text = text.strip().replace(",", "")
    if text == "":
        return None
    try:
        value = kind(text)
    except ValueError:
        raise ValueError("不是正確的數字")
    if value != value:   # 只有 nan（not a number）自己不等於自己
        raise ValueError("不是正確的數字")
    if abs(value) > limit:   # float("1e999") 會變成 inf，一樣大於上限
        raise ValueError(f"太大了（最多 {limit:,}）")
    return value


class AddPage:
    def __init__(self, window, on_quote_saved=None):
        """
        window：載入 .ui 的主視窗，找元件、跳訊息框都要用
        on_quote_saved：存好一張單之後要呼叫的函式（可以不給），由主視窗決定要通知誰

        on_quote_saved 的運作方式（回呼函式 callback）：
          1. 主視窗建立本頁時把「函式本身」傳進來（後面沒有括號，不是執行結果）：
               AddPage(self, on_quote_saved=self.searchpage.refresh_query_table)
          2. 本頁先把它存在 self.on_quote_saved，這時還不會執行
          3. 存檔成功後（save 流程裡）才呼叫 self.on_quote_saved()，
             實際跑的就是 searchpage.refresh_query_table()，查詢頁表格就會更新
          好處：本頁不用 import 也不用認識查詢頁，要通知誰由主視窗決定；
                不給（None）也能單獨使用，所以呼叫前要先檢查 is not None
        """
        print('add_page.py AddPage.__init__()')
        self.window = window
        self.on_quote_saved = on_quote_saved  # 先存起來，存檔成功時才呼叫（見 __init__ 說明）

        self._bind_widgets()  # 動作 1：從視窗中依 objectName 抓取需要的 UI 元件
        self._init_tables()  # 動作 2：設定品項表的欄位與預設空白列
        self._connect_signals()  # 動作 3：將輸入框與按鈕的事件綁定到對應處理函式

    def _bind_widgets(self):
        """從載入的視窗中，依 .ui 的 objectName 取得第 1 頁的 UI 元件"""
        print('add_page.py AddPage._bind_widgets()')
        self.company_lineedit = self.window.findChild(QLineEdit, "company_lineedit")  # 公司編號輸入框
        self.company_label = self.window.findChild(QLabel, "company_label")  # 公司選單 / 顯示區
        self.dateEdit = self.window.findChild(QDateEdit, "dateEdit")  # 估價單日期元件

        self.iteminformationinput_table = self.window.findChild(QTableWidget, "iteminformationinput_table")  # 品項明細表格        
        self.add_pushbutton = self.window.findChild(QPushButton, "add_pushbutton")  # 新增品項按鈕

        self.iteminformationshow_table = self.window.findChild(QTableWidget, "iteminformationshow_table")  # 品項明細表格
        self.trash_pushbutton = self.window.findChild(QPushButton, "trash_pushbutton")  # 刪除品項列按鈕

        self.sum_label = self.window.findChild(QLabel, "sum_label")  # 整張單總金額輸入框
        self.save_pushbutton = self.window.findChild(QPushButton, "save_pushbutton")  # 儲存按鈕


    def _init_tables(self):
        """初始化兩個表格：上面輸入表（固定 1 列）、下面顯示表（按「新增」後一列一列加上去）"""
        print('add_page.py AddPage._init_tables()')
        self.iteminformationinput_table.setColumnCount(len(ITEM_COLUMNS))  # 設定輸入表共 10 欄
        self.iteminformationinput_table.setHorizontalHeaderLabels(ITEM_HEADERS)  # 設定輸入表標題
        self.iteminformationinput_table.setRowCount(0)  # 先清空列數
        self.set_input_row()  # 初始化第 1 列輸入品項列

        table = self.iteminformationshow_table
        table.setColumnCount(len(ITEM_COLUMNS))  # 設定顯示表共 10 欄
        table.setHorizontalHeaderLabels(ITEM_HEADERS)  # 設定顯示表標題
        table.setRowCount(0)  # 一開始沒有品項
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)  # 顯示表只能看不能改
        table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)  # 點一下選整列（給 🗑️ 用）
        table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)  # 一次只能選一列
        self.update_total()  # 總金額顯示 0

        # .ui 的日期預設是 2000/1/1，改成今天
        self.dateEdit.setDate(QDate.currentDate())

        # 按鈕圖片放在 app/assets/，用 asset_path 拿完整路徑（.ui 裡只寫檔名，loadUi 會去 app/ui/ 找，找不到）
        self.trash_pushbutton.setIcon(QIcon(asset_path("trash.png")))

    def _connect_signals(self):
        """連接各元件的訊號（事件）到對應的處理函式"""
        print('add_page.py AddPage._connect_signals()')
        self.company_lineedit.textChanged.connect(self.on_company_id_changed)  # 公司編號變動時查公司名稱
        self.add_pushbutton.clicked.connect(self.add_item_row)  # 按「新增」：輸入表那列 → 加到顯示表
        self.trash_pushbutton.clicked.connect(self.remove_item_row)  # 按 🗑️：刪掉顯示表選到的那列
        self.save_pushbutton.clicked.connect(self.save_entry)  # 按「儲存」時建立 Quote 並存檔

    def on_company_id_changed(self):
        """當公司編號輸入框內容改變時，呼叫 db.get_company 取得 Company 物件並顯示名稱"""
        print('add_page.py AddPage.on_company_id_changed()')
        company_id = self.company_lineedit.text().strip()  # 去除前後空白
        display_text = ""  # 預設顯示文字
        print(company_id)
        if '-' in company_id:  # 有輸入公司編號時向資料庫查詢
            company = db.get_company(company_id)  # 回傳 Company 物件或 None
            display_text = company.name if company is not None else "查無此公司"
            self.company_label.setText(display_text)  # 填入顯示文字

    def set_input_row(self):
        """在 iteminformationinput_table 建立唯一一列輸入元件，並自動計算數量 × 單價"""
        print('add_page.py AddPage.set_input_row()')
        self.iteminformationinput_table.insertRow(0)  # 初始化一列

        combo = QComboBox()  # 欄 0：品名下拉選單
        combo.setEditable(True)  # 允許選取或自行輸入
        combo.addItem("")  # 空白選項
        combo.addItems(db.get_catalog_items())  # 填入資料庫常用品名
        combo.currentTextChanged.connect(self.on_item_name_changed)  # 選到稅金時鎖住其他格、自動算
        # 按 Enter 時不要把打的字加進下拉選單（預設會），選單只放資料庫的常用品名
        combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        combo.lineEdit().returnPressed.connect(lambda: self.on_input_enter(0))
        self.iteminformationinput_table.setCellWidget(0, 0, combo)  # 放入第 0 欄

        for col in [1, 2, 3, 4, 5, 6, 7, 9]:  # 建立外徑、厚度、角度、內徑、齒數、數量、單價、備註輸入框
            le = QLineEdit()  # 建立文字輸入框
            if col in [1, 2, 3, 4, 5, 6, 7]:  # 數值欄位靠右對齊
                le.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            if col in [COL_QTY, COL_PRICE]:  # 數量或單價變動時重算金額
                le.textChanged.connect(self.recalculate_input_amount)
            if col == COL_NOTE:  # 備註打的字跟著更新滑鼠提示，太長看不完時滑鼠停上去看全文
                le.textChanged.connect(lambda text, w=le: w.setToolTip(note_tip(text)))
            # lambda 裡的 c=col 是先記住這一輪的欄位，不然每一格都會拿到最後一個 col
            le.returnPressed.connect(lambda c=col: self.on_input_enter(c))  # 按 Enter 跳下一格
            self.iteminformationinput_table.setCellWidget(0, col, le)  # 放入對應欄位

        amount_item = QTableWidgetItem("")  # 欄 8：金額（數量 × 單價，自動算，唯讀）
        amount_item.setFlags(amount_item.flags() & ~Qt.ItemFlag.ItemIsEditable)  # 設為唯讀
        amount_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)  # 靠右對齊
        self.iteminformationinput_table.setItem(0, COL_AMOUNT, amount_item)  # 放入第 8 欄

    def on_input_enter(self, col):
        """
        輸入列某一格按 Enter：
            跳到下一個可以填的格子（稅金模式下其他格都鎖住，會直接跳到最後）；
            後面沒有可以填的格子了（最後一格備註，或稅金的品名）→ 等於按「新增」
        """
        print('add_page.py AddPage.on_input_enter()')
        table = self.iteminformationinput_table
        for next_col in INPUT_ORDER[INPUT_ORDER.index(col) + 1:]:
            widget = table.cellWidget(0, next_col)
            if widget.isEnabled():
                widget.setFocus()
                if isinstance(widget, QLineEdit):
                    widget.selectAll()   # 原本有字的話整個選起來，直接打就會蓋掉
                return
        self.add_item_row()

    def _focus_first_input(self):
        """游標回到品名，準備打下一個品項"""
        print('add_page.py AddPage._focus_first_input()')
        self.iteminformationinput_table.cellWidget(0, 0).setFocus()

    def _input_text(self, col: int) -> str:
        """取得輸入表第 col 欄的文字：品名是下拉選單、金額是一般儲存格、其他是輸入框"""
        print('add_page.py AddPage._input_text()')
        if col == COL_AMOUNT:
            return self.iteminformationinput_table.item(0, col).text().strip()
        widget = self.iteminformationinput_table.cellWidget(0, col)
        if isinstance(widget, QComboBox):
            return widget.currentText().strip()
        return widget.text().strip()

    def recalculate_input_amount(self):
        """輸入表的數量或單價改了：重算金額；有一個沒填或不是數字，金額就留空白"""
        print('add_page.py AddPage.recalculate_input_amount()')
        try:
            quantity = parse_number(self._input_text(COL_QTY), int)
            unit_price = parse_number(self._input_text(COL_PRICE), int)
        except ValueError:
            quantity = unit_price = None
        text = "" if quantity is None or unit_price is None else str(quantity * unit_price)
        self.iteminformationinput_table.item(0, COL_AMOUNT).setText(text)

    # ---------- 稅金 ----------

    def _input_is_tax(self) -> bool:
        """輸入表現在選的品名是不是稅金"""
        print('add_page.py AddPage._input_is_tax()')
        return is_tax(self._input_text(COL_NAME))

    def _tax_row(self):
        """顯示表裡稅金那一列是第幾列；沒有回傳 None"""
        print('add_page.py AddPage._tax_row()')
        table = self.iteminformationshow_table
        for r in range(table.rowCount()):
            if is_tax(table.item(r, COL_NAME).text()):
                return r
        return None

    def _calc_tax(self) -> int:
        """顯示表裡「稅金以外」所有品項的金額加總 × TAX_RATE，無條件進位成整數"""
        print('add_page.py AddPage._calc_tax()')
        table = self.iteminformationshow_table
        subtotal = sum(int(table.item(r, COL_AMOUNT).text()) for r in range(table.rowCount())
                       if not is_tax(table.item(r, COL_NAME).text()))
        return calc_tax(subtotal)

    def on_item_name_changed(self, text):
        """
        品名改了就呼叫：
            選到稅金 → 其他格全部清空、鎖住（不能填），數量 1、單價和金額填自動算好的稅
            從稅金換回一般品項 → 解鎖、清空，讓使用者自己填
        """
        print('add_page.py AddPage.on_item_name_changed()')
        tax_mode = is_tax(text)
        table = self.iteminformationinput_table
        for col in range(1, len(ITEM_COLUMNS)):
            widget = table.cellWidget(0, col)
            if isinstance(widget, QLineEdit):
                was_tax_mode = not widget.isEnabled()
                if tax_mode or was_tax_mode:   # 進入或離開稅金模式才清空，一般品項之間切換不動
                    widget.blockSignals(True)  # 清空時先不要觸發重算金額
                    widget.clear()
                    widget.blockSignals(False)
                widget.setEnabled(not tax_mode)
        if tax_mode:
            self._fill_input_tax()
        elif table.item(0, COL_AMOUNT) is not None:
            self.recalculate_input_amount()

    def _fill_input_tax(self):
        """輸入表是稅金時，把自動算好的稅填進數量（1）、單價、金額"""
        print('add_page.py AddPage._fill_input_tax()')
        tax = self._calc_tax()
        table = self.iteminformationinput_table
        table.cellWidget(0, COL_QTY).setText("1")
        table.cellWidget(0, COL_PRICE).setText(str(tax))
        table.item(0, COL_AMOUNT).setText(str(tax))

    def update_tax_row(self):
        """
        顯示表的品項變了就呼叫：
            有稅金那一列 → 重算，並移到最下面（新加的品項不會跑到稅金下面）
            輸入表正選著稅金 → 預覽的稅也跟著更新
        """
        print('add_page.py AddPage.update_tax_row()')
        r = self._tax_row()
        if r is not None:
            table = self.iteminformationshow_table
            texts = [table.item(r, col).text() for col in range(len(ITEM_COLUMNS))]
            tax = str(self._calc_tax())
            texts[COL_QTY], texts[COL_PRICE], texts[COL_AMOUNT] = "1", tax, tax
            table.removeRow(r)
            self._append_show_row(texts)
        if self._input_is_tax():
            self._fill_input_tax()

    def _append_show_row(self, texts):
        """在顯示表最下面加一列"""
        print('add_page.py AddPage._append_show_row()')
        table = self.iteminformationshow_table
        row = table.rowCount()
        table.insertRow(row)
        for col, text in enumerate(texts):
            cell = QTableWidgetItem(text)
            if col != COL_NAME and col != COL_NOTE:  # 數值欄位靠右對齊
                cell.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            if col == COL_NOTE:
                cell.setToolTip(note_tip(text))   # 滑鼠停在備註上顯示完整備註
            table.setItem(row, col, cell)

    # ---------- 新增 / 刪除品項 ----------

    def add_item_row(self):
        """
        按「新增」時呼叫：
            1. 讀輸入表那一列，檢查有沒有填錯（品名、數量、單價必填；數字欄要是數字）
            2. 沒問題就加到顯示表最下面一列
            3. 清空輸入表，重算稅金（如果有），更新總金額
        稅金：不用檢查（都是自動算的），但一張單只能有一列，而且要先有其他品項
        """
        print('add_page.py AddPage.add_item_row()')
        if self._input_is_tax():
            if self._tax_row() is not None:
                QMessageBox.information(self.window, "已經有稅金",
                                        "下面的表格已經有稅金了，之後新增、刪除品項會自動重算。")
                return
            if self.iteminformationshow_table.rowCount() == 0:
                QMessageBox.information(self.window, "還沒有品項", "請先新增品項，再加稅金。")
                return
            self._fill_input_tax()   # 用最新的金額再算一次
            self._append_show_row([self._input_text(col) for col in range(len(ITEM_COLUMNS))])
            self.clear_input_row()
            self.update_total()
            self._focus_first_input()
            return

        texts = [self._input_text(col) for col in range(len(ITEM_COLUMNS))]

        errors = []
        for col, (title, _attr, kind) in enumerate(ITEM_COLUMNS):
            if kind is str or col == COL_AMOUNT:  # 文字欄不用檢查；金額是自動算的
                continue
            try:
                parse_number(texts[col], kind)
            except ValueError as e:
                errors.append(f"「{title}」{e}：{texts[col]}")
        for col, title in ((COL_NAME, "品名"), (COL_QTY, "數量"), (COL_PRICE, "單價")):
            if texts[col] == "":
                errors.append(f"沒有填{title}")
        if errors:
            QMessageBox.warning(self.window, "資料有誤", "\n".join(errors))
            return

        self._append_show_row(texts)
        self.clear_input_row()
        self.update_tax_row()   # 有稅金的話重算，並移回最下面
        self.update_total()
        self._focus_first_input()   # 游標回到品名，可以接著打下一個品項

    def remove_item_row(self):
        """按 🗑️ 時呼叫：刪掉顯示表選到的那一列"""
        print('add_page.py AddPage.remove_item_row()')
        rows = self.iteminformationshow_table.selectionModel().selectedRows()
        if not rows:
            QMessageBox.information(self.window, "沒有選擇", "請先在下面的表格點選要刪除的那一列。")
            return
        self.iteminformationshow_table.removeRow(rows[0].row())
        self.update_tax_row()   # 刪掉的是一般品項的話，稅金要跟著變
        self.update_total()

    def clear_input_row(self):
        """清空輸入表那一列"""
        print('add_page.py AddPage.clear_input_row()')
        for col in range(len(ITEM_COLUMNS)):
            widget = self.iteminformationinput_table.cellWidget(0, col)
            if isinstance(widget, QComboBox):
                widget.setCurrentIndex(0)  # 品名回到空白選項
                widget.setEditText("")
            elif isinstance(widget, QLineEdit):
                widget.clear()
        self.iteminformationinput_table.item(0, COL_AMOUNT).setText("")

    def update_total(self):
        """加總顯示表每一列的金額，顯示在 sum_label"""
        print('add_page.py AddPage.update_total()')
        table = self.iteminformationshow_table
        total = sum(int(table.item(r, COL_AMOUNT).text()) for r in range(table.rowCount()))
        self.sum_label.setText(f"{total:,}")  # {:,} 加千分位逗號，例如 12345 → 12,345

    def _get_order_date_str(self) -> str:
        """從 dateEdit 取得 'YYYY-MM-DD' 日期字串"""
        print('add_page.py AddPage._get_order_date_str()')
        return self.dateEdit.date().toString("yyyy-MM-dd")  # 轉換為資料庫日期格式

    def save_entry(self):
        """按下儲存：把顯示表的每一列組成 Item，加上公司、日期組成 Quote，呼叫 db.add_quote，成功後通知主視窗"""
        print('add_page.py AddPage.save_entry()')
        company_id = self.company_lineedit.text().strip()  # 取得公司編號
        order_date = self._get_order_date_str()  # 取得單據日期

        if not company_id or '-' not in company_id:  # 檢查公司編號是否已填
            QMessageBox.warning(self.window, "欄位未完整", "請先輸入「公司編號」。")
            return

        table = self.iteminformationshow_table
        if table.rowCount() == 0:  # 顯示表沒有任何品項
            QMessageBox.warning(self.window, "無品項資料", "請先在上面的表格填好品項，按「新增」加到下面，再儲存。")
            return

        company = db.get_company(company_id)  # 取得公司資料（要用公司名稱）
        if company is None:  # 公司編號尚未建檔
            QMessageBox.warning(self.window, "儲存失敗", f"公司編號「{company_id}」尚未建檔。")
            return

        items: list[Item] = []  # 存放這張單的所有 Item 物件
        for r in range(table.rowCount()):
            # 每一欄照 ITEM_COLUMNS 的型別轉好，變成 {"item_name": "鋸片", "quantity": 2, ...}
            # （按「新增」時已經檢查過，這裡不會轉失敗）
            values = {attr: table.item(r, col).text() if kind is str
                      else parse_number(table.item(r, col).text(), kind, MAX_AMOUNT)   # 新增時檢查過了，這裡只擋存不進去的
                      for col, (_title, attr, kind) in enumerate(ITEM_COLUMNS)}
            items.append(Item(**values))  # Item(item_name="鋸片", quantity=2, ...)

        # 跳出視窗讓使用者標記每一項是加工還是庫存（結果寫進 item.source）；按取消就不存，回來繼續改
        if not ask_sources(self.window, items):
            return

        quote = Quote(company_id, order_date, company.name, items)  # 建立銷貨單物件
        status = db.add_quote(quote)  # 呼叫 db.add_quote 存入資料庫

        if status == "Success":  # 存檔成功
            if self.on_quote_saved is not None:  # 主視窗沒傳函式進來就不通知，避免呼叫 None 出錯
                self.on_quote_saved()  # 通知主視窗：有新的單（目前主視窗傳的是 searchpage.refresh_query_table → 查詢頁表格更新）
            show_cursor_tip(self.window, f"估價單（單號：{quote.order_id}）已儲存")
            self.clear_entry_form()  # 清空輸入表單
        elif status == "IntegrityError":  # 違反外鍵或必填限制
            QMessageBox.warning(self.window, "儲存失敗", "資料不符合限制（請確認公司編號是否已建檔，以及必填欄位是否完整）。")
        else:  # 其他未預期狀態
            QMessageBox.warning(self.window, "儲存失敗", f"發生未預期的狀態：{status}")

    def clear_entry_form(self):
        """儲存成功後，清空公司編號、公司名稱、兩個表格與總金額"""
        print('add_page.py AddPage.clear_entry_form()')
        self.company_lineedit.clear()  # 清空公司編號輸入框
        self.company_label.clear()  # 清空公司名稱顯示
        self.clear_input_row()
        self.iteminformationshow_table.setRowCount(0)
        self.update_total()
