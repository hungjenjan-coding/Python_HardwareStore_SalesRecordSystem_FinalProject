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
"""

import os
import sys

from PyQt6.QtCore import QDate, Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDateEdit, QHBoxLayout, QHeaderView,
    QLabel, QLineEdit, QMessageBox, QPushButton, QSpinBox, QTableWidget,
    QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget,
)

# database.py 在 SQLite_1/，先把那裡加進搜尋路徑（它自己會再去 reference/ 找 models.py）
_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.join(_HERE, "..", "SQLite_1"))
import database as db
from models import Item, Quote


TAX_RATE = 0.05
TAX_NAME = "稅金"   # 名稱裡有「稅」，models.AllQuotesCurrentPeriod 才會把它算成稅額

# 品項欄位：(標題, Item 的屬性名稱, 型別)；查詢頁和修改頁共用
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
COL_NAME = 0
COL_QTY = 6
COL_PRICE = 7
COL_AMOUNT = 8


def is_tax(item_name):
    return "稅" in item_name


def to_number(text, kind):
    """
    把格子裡的文字轉成數字。
    輸出: 空白 → None；轉不了 → "bad"；否則回傳 int / float
    """
    if text == "":
        return None
    try:
        return kind(text.replace(",", ""))
    except ValueError:
        return "bad"


def show_number(value):
    """數字轉成格子裡顯示的文字：None 顯示空白，150.0 顯示 150"""
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def fill_company_combo(combo, with_all=False):
    """把所有公司放進下拉選單，顯示「編號 名稱」，userData 存編號"""
    combo.clear()
    if with_all:
        combo.addItem("全部公司", None)
    for c in db.get_all_companies():
        combo.addItem(f"{c.company_id}  {c.name}", c.company_id)


def read_only_cell(text):
    cell = QTableWidgetItem(text)
    cell.setFlags(cell.flags() & ~Qt.ItemFlag.ItemIsEditable)
    return cell


# ============================================================
# 第二頁：查詢交易紀錄
# ============================================================

class QueryPage(QWidget):
    # 使用者要修改某張單時發出，帶單號
    edit_requested = pyqtSignal(int)

    HEADERS = ["單號", "日期", "公司編號", "公司名稱"] + [c[0] for c in ITEM_COLUMNS]

    def __init__(self):
        super().__init__()
        self._build_ui()
        self.reload_companies()
        self.search()

    def _build_ui(self):
        layout = QVBoxLayout(self)

        # 查詢條件
        filters = QHBoxLayout()
        filters.addWidget(QLabel("公司："))
        self.company_combo = QComboBox()
        self.company_combo.setMinimumWidth(220)
        filters.addWidget(self.company_combo)

        filters.addSpacing(15)
        self.date_check = QCheckBox("限定日期：")
        filters.addWidget(self.date_check)
        today = QDate.currentDate()
        self.start_date = self._date_edit(QDate(today.year(), today.month(), 1))
        self.end_date = self._date_edit(today)
        filters.addWidget(self.start_date)
        filters.addWidget(QLabel("～"))
        filters.addWidget(self.end_date)
        self.date_check.toggled.connect(self._on_date_toggled)
        self._on_date_toggled(False)

        filters.addSpacing(15)
        filters.addWidget(QLabel("品名："))
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("打部分字也可以")
        self.name_edit.returnPressed.connect(self.search)
        filters.addWidget(self.name_edit)

        search_btn = QPushButton("查詢")
        search_btn.clicked.connect(self.search)
        reset_btn = QPushButton("顯示全部")
        reset_btn.clicked.connect(self.reset)
        filters.addWidget(search_btn)
        filters.addWidget(reset_btn)
        filters.addStretch()
        layout.addLayout(filters)

        # 結果表格（只能看，不能改）
        self.table = QTableWidget(0, len(self.HEADERS))
        self.table.setHorizontalHeaderLabels(self.HEADERS)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.horizontalHeader().setSectionResizeMode(
            len(self.HEADERS) - 1, QHeaderView.ResizeMode.Stretch)
        self.table.cellDoubleClicked.connect(lambda row, _col: self._request_edit(row))
        layout.addWidget(self.table)

        # 下方：合計、修改按鈕
        bottom = QHBoxLayout()
        self.summary_label = QLabel()
        self.summary_label.setStyleSheet("font-size: 15px; font-weight: bold;")
        bottom.addWidget(self.summary_label)
        bottom.addStretch()
        edit_btn = QPushButton("修改這張單")
        edit_btn.clicked.connect(lambda: self._request_edit(self.table.currentRow()))
        bottom.addWidget(edit_btn)
        layout.addLayout(bottom)

    def _date_edit(self, date):
        edit = QDateEdit(date)
        edit.setCalendarPopup(True)
        edit.setDisplayFormat("yyyy-MM-dd")
        return edit

    def _on_date_toggled(self, checked):
        self.start_date.setEnabled(checked)
        self.end_date.setEnabled(checked)

    def reload_companies(self):
        """公司清單可能被別頁改過，重新讀一次，盡量保持原本的選擇"""
        current = self.company_combo.currentData()
        fill_company_combo(self.company_combo, with_all=True)
        index = self.company_combo.findData(current)
        self.company_combo.setCurrentIndex(max(index, 0))

    def reset(self):
        self.company_combo.setCurrentIndex(0)
        self.date_check.setChecked(False)
        self.name_edit.clear()
        self.search()

    # ---------- 查詢 ----------

    def _fetch(self):
        """照條件從資料庫拿 Quote list"""
        start = end = None
        if self.date_check.isChecked():
            start = self.start_date.date().toString("yyyy-MM-dd")
            end = self.end_date.date().toString("yyyy-MM-dd")

        company_id = self.company_combo.currentData()
        name = self.name_edit.text().strip()
        if company_id is not None:
            return db.get_quotes_by_company(company_id, start, end)
        if name:
            return db.get_quotes_by_item(name, start, end)
        return db.get_quotes_by_date(start, end)

    def search(self):
        if self.date_check.isChecked() and self.start_date.date() > self.end_date.date():
            QMessageBox.warning(self, "日期錯誤", "開始日期不能比結束日期晚。")
            return

        name = self.name_edit.text().strip()
        rows = []
        order_ids = set()
        for quote in self._fetch():
            for item in quote.items:
                # 有打品名就只顯示符合的那幾項（get_quotes_by_item 回傳的是整張單）
                if name and name not in item.item_name:
                    continue
                rows.append((quote, item))
                order_ids.add(quote.order_id)

        self._show_rows(rows)
        total = sum(item.amount for _q, item in rows)
        self.summary_label.setText(f"共 {len(order_ids)} 張單、{len(rows)} 個品項，金額合計 {total:,}")

    def _show_rows(self, rows):
        self.table.setRowCount(0)
        for quote, item in rows:
            row = self.table.rowCount()
            self.table.insertRow(row)
            values = [quote.order_id, quote.order_date, quote.company_id,
                      getattr(quote, "company_name", "")]
            values += [getattr(item, attr) for _t, attr, _k in ITEM_COLUMNS]
            for col, value in enumerate(values):
                cell = QTableWidgetItem(show_number(value))
                if col != len(values) - 1:   # 備註靠左，其他置中
                    cell.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.table.setItem(row, col, cell)
        self.table.resizeColumnsToContents()

    def _request_edit(self, row):
        if row < 0:
            QMessageBox.information(self, "沒有選擇", "請先點選要修改的那一列。")
            return
        self.edit_requested.emit(int(self.table.item(row, 0).text()))


# ============================================================
# 第三頁：修改交易紀錄
# ============================================================

class EditPage(QWidget):
    # 單被改了或刪了的時候發出，讓查詢頁重新整理
    data_changed = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.catalog = db.get_catalog_items()
        self.order_id = None      # 目前載入的單號，None 表示還沒載入
        self._updating = False    # 程式自己改格子時，不要再觸發 itemChanged
        self._build_ui()
        self._set_loaded(False)

    # ---------- 畫面 ----------

    def _build_ui(self):
        layout = QVBoxLayout(self)

        # 第一排：輸入單號載入
        load_bar = QHBoxLayout()
        load_bar.addWidget(QLabel("單號："))
        self.id_spin = QSpinBox()
        self.id_spin.setRange(1, 10 ** 9)
        load_bar.addWidget(self.id_spin)
        load_btn = QPushButton("載入")
        load_btn.clicked.connect(lambda: self.load(self.id_spin.value()))
        load_bar.addWidget(load_btn)
        self.status_label = QLabel()
        load_bar.addSpacing(20)
        load_bar.addWidget(self.status_label)
        load_bar.addStretch()
        layout.addLayout(load_bar)

        # 以下是載入之後才能用的部分，包在 self.form 裡方便一起啟用 / 停用
        self.form = QWidget()
        form_layout = QVBoxLayout(self.form)
        form_layout.setContentsMargins(0, 0, 0, 0)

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

        self.table = QTableWidget(0, len(ITEM_COLUMNS))
        self.table.setHorizontalHeaderLabels([c[0] for c in ITEM_COLUMNS])
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(COL_NAME, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(len(ITEM_COLUMNS) - 1, QHeaderView.ResizeMode.Stretch)
        self.table.itemChanged.connect(self._on_item_changed)
        form_layout.addWidget(self.table)

        bottom = QHBoxLayout()
        for text, slot in (("新增一列", self.add_row),
                           ("刪除選取列", self.delete_rows),
                           ("加 5% 稅", self.add_tax_row)):
            btn = QPushButton(text)
            btn.clicked.connect(lambda _checked, s=slot: s())
            bottom.addWidget(btn)
        bottom.addStretch()
        self.total_label = QLabel()
        self.total_label.setStyleSheet("font-size: 16px; font-weight: bold;")
        bottom.addWidget(self.total_label)
        bottom.addSpacing(20)

        delete_btn = QPushButton("刪除整張單")
        delete_btn.setStyleSheet("color: #c0392b;")
        delete_btn.clicked.connect(self.delete_order)
        bottom.addWidget(delete_btn)
        reload_btn = QPushButton("放棄修改")
        reload_btn.clicked.connect(lambda: self.load(self.order_id))
        bottom.addWidget(reload_btn)
        save_btn = QPushButton("儲存修改")
        save_btn.setStyleSheet("font-weight: bold; padding: 6px 20px;")
        save_btn.clicked.connect(self.save)
        bottom.addWidget(save_btn)
        form_layout.addLayout(bottom)

        layout.addWidget(self.form)

    def _set_loaded(self, loaded):
        self.form.setEnabled(loaded)
        if not loaded:
            self.order_id = None
            self.table.setRowCount(0)
            self.company_combo.clear()
            self.total_label.setText("")
            self.status_label.setText("請輸入單號後按「載入」，或從查詢頁雙擊一列")

    # ---------- 載入 / 儲存 / 刪除 ----------

    def load(self, order_id):
        """從資料庫讀一張單放到畫面上"""
        quote = db.get_quote(order_id)
        if quote is None:
            QMessageBox.warning(self, "找不到", f"沒有單號 {order_id} 這張單。")
            return

        self.order_id = order_id
        self.id_spin.setValue(order_id)
        fill_company_combo(self.company_combo)
        self.company_combo.setCurrentIndex(self.company_combo.findData(quote.company_id))
        self.date_edit.setDate(QDate.fromString(quote.order_date, "yyyy-MM-dd"))

        self.table.setRowCount(0)
        for item in quote.items:
            self.add_row(item)
        # 載入時不重算稅金，維持資料庫裡原本的數字；之後有改動才會重算
        self._update_total(recalc_tax=False)

        self.status_label.setText(
            f"正在修改：單號 {order_id}（{quote.company_id} {getattr(quote, 'company_name', '')}）")
        self._set_loaded(True)

    def save(self):
        items, errors = self.collect_items()
        if not errors and not items:
            errors.append("這張單沒有任何品項；如果要整張不要，請按「刪除整張單」。")
        if errors:
            QMessageBox.warning(self, "資料有誤", "\n".join(errors))
            return

        quote = Quote(self.company_combo.currentData(),
                      self.date_edit.date().toString("yyyy-MM-dd"),
                      items, self.order_id)
        result = db.update_quote(quote)
        if result != "Success":
            QMessageBox.critical(self, "儲存失敗", f"資料庫回傳：{result}")
            return

        # 打過的新品名順便加進下拉清單
        for item in items:
            if item.item_name not in self.catalog and not is_tax(item.item_name):
                db.add_catalog_item(item.item_name)
        self.catalog = db.get_catalog_items()

        QMessageBox.information(self, "儲存成功", f"單號 {self.order_id} 已更新。")
        self.load(self.order_id)
        self.data_changed.emit()

    def delete_order(self):
        answer = QMessageBox.question(
            self, "確定刪除？",
            f"確定要刪除單號 {self.order_id} 整張單嗎？\n裡面所有品項都會一起刪掉，不能復原。")
        if answer != QMessageBox.StandardButton.Yes:
            return

        result = db.delete_quote(self.order_id)
        if result != "Success":
            QMessageBox.critical(self, "刪除失敗", f"資料庫回傳：{result}")
            return
        QMessageBox.information(self, "已刪除", f"單號 {self.order_id} 已刪除。")
        self._set_loaded(False)
        self.data_changed.emit()

    # ---------- 表格操作 ----------

    def add_row(self, item=None):
        """加一列；給 Item 就把它的值填進去，不給就是空白列"""
        self._updating = True
        row = self.table.rowCount()
        self.table.insertRow(row)

        # 品名用下拉選單，也可以直接打清單裡沒有的品名
        name_combo = QComboBox()
        name_combo.setEditable(True)
        name_combo.addItems(self.catalog)
        name_combo.setCurrentText(item.item_name if item else "")
        name_combo.currentTextChanged.connect(lambda _t: self._update_total())
        self.table.setCellWidget(row, COL_NAME, name_combo)

        for col in range(1, len(ITEM_COLUMNS)):
            attr = ITEM_COLUMNS[col][1]
            if item is not None:
                text = show_number(getattr(item, attr))
            else:
                text = "1" if col == COL_QTY else ""
            cell = QTableWidgetItem(text)
            if col == COL_AMOUNT:
                cell.setFlags(cell.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(row, col, cell)

        if item is not None and is_tax(item.item_name):
            self._lock_tax_row(row)
        self._updating = False
        return row

    def _lock_tax_row(self, row):
        # 稅金那列的數量、單價都由程式算，不給手改
        for col in (COL_QTY, COL_PRICE):
            cell = self.table.item(row, col)
            cell.setFlags(cell.flags() & ~Qt.ItemFlag.ItemIsEditable)

    def delete_rows(self):
        rows = sorted({i.row() for i in self.table.selectedIndexes()}, reverse=True)
        for row in rows:
            self.table.removeRow(row)
        self._update_total()

    def add_tax_row(self):
        if self._find_tax_row() is not None:
            QMessageBox.information(self, "已經有稅金", "這張單已經有稅金那一列了。")
            return
        row = self.add_row()
        self._updating = True
        self.table.cellWidget(row, COL_NAME).setCurrentText(TAX_NAME)
        self._updating = False
        self._lock_tax_row(row)
        self._update_total()

    def _on_item_changed(self, cell):
        if self._updating:
            return
        if cell.column() in (COL_QTY, COL_PRICE):
            self._recalc_row(cell.row())

    def _recalc_row(self, row):
        qty = to_number(self._text(row, COL_QTY), int)
        price = to_number(self._text(row, COL_PRICE), int)
        ok = isinstance(qty, int) and isinstance(price, int)
        self._updating = True
        self.table.item(row, COL_AMOUNT).setText(str(qty * price) if ok else "")
        self._updating = False
        self._update_total()

    # ---------- 讀表格 ----------

    def _text(self, row, col):
        if col == COL_NAME:
            widget = self.table.cellWidget(row, col)
            return widget.currentText().strip() if widget else ""
        cell = self.table.item(row, col)
        return cell.text().strip() if cell else ""

    def _find_tax_row(self):
        for row in range(self.table.rowCount()):
            if is_tax(self._text(row, COL_NAME)):
                return row
        return None

    def _subtotal(self):
        """不含稅的小計"""
        total = 0
        for row in range(self.table.rowCount()):
            if is_tax(self._text(row, COL_NAME)):
                continue
            amount = to_number(self._text(row, COL_AMOUNT), int)
            if isinstance(amount, int):
                total += amount
        return total

    def _update_total(self, recalc_tax=True):
        """更新下方合計；有稅金那一列的話，順便重算成小計 × 5%"""
        if self._updating:
            return
        subtotal = self._subtotal()
        tax = 0
        tax_row = self._find_tax_row()
        if tax_row is not None:
            if recalc_tax:
                tax = round(subtotal * TAX_RATE)
                self._updating = True
                self.table.item(tax_row, COL_QTY).setText("1")
                self.table.item(tax_row, COL_PRICE).setText(str(tax))
                self.table.item(tax_row, COL_AMOUNT).setText(str(tax))
                self._updating = False
            else:
                tax = to_number(self._text(tax_row, COL_AMOUNT), int)
                tax = tax if isinstance(tax, int) else 0
        self.total_label.setText(f"小計 {subtotal:,}　稅 {tax:,}　合計 {subtotal + tax:,}")

    def collect_items(self):
        """
        把表格轉成 Item list。
        輸出: (items, errors)；errors 是錯誤訊息的 list，沒錯就是空 list
        整列都空白的會略過。
        """
        items, errors = [], []
        for row in range(self.table.rowCount()):
            texts = [self._text(row, col) for col in range(len(ITEM_COLUMNS))]
            # 只有數量預設的 "1"、其他都空白 → 當作沒填的空列
            if not texts[COL_NAME] and all(t == "" for i, t in enumerate(texts) if i != COL_QTY):
                continue

            values = {}
            bad = set()   # 填了但不是數字的欄位，下面就不用再說「沒有填」
            for col, (title, attr, kind) in enumerate(ITEM_COLUMNS):
                if kind is str:
                    values[attr] = texts[col]
                    continue
                value = to_number(texts[col], kind)
                if value == "bad":
                    errors.append(f"第 {row + 1} 列「{title}」不是正確的數字：{texts[col]}")
                    bad.add(attr)
                    value = None
                values[attr] = value

            for attr, title in (("item_name", "品名"), ("quantity", "數量"), ("unit_price", "單價")):
                if attr not in bad and values[attr] in (None, ""):
                    errors.append(f"第 {row + 1} 列沒有填{title}")
            items.append(Item(**values))
        return items, errors


# ============================================================
# 單獨執行用：把兩頁放進分頁，並接好「查詢 → 修改」的跳頁
# ============================================================

class OrdersWindow(QTabWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("交易紀錄")
        self.resize(1200, 650)

        self.query_page = QueryPage()
        self.edit_page = EditPage()
        self.addTab(self.query_page, "查詢交易紀錄")
        self.addTab(self.edit_page, "修改交易紀錄")

        self.query_page.edit_requested.connect(self._open_in_edit)
        self.edit_page.data_changed.connect(self.query_page.search)
        # 切回查詢頁時，重新讀公司清單並重查，別頁新增的資料才看得到
        self.currentChanged.connect(self._on_tab_changed)

    def _open_in_edit(self, order_id):
        self.edit_page.load(order_id)
        self.setCurrentWidget(self.edit_page)

    def _on_tab_changed(self, index):
        if self.widget(index) is self.query_page:
            self.query_page.reload_companies()
            self.query_page.search()


def main():
    db.init_db()   # 第一次執行會建表，之後重複跑也沒關係
    app = QApplication(sys.argv)
    window = OrdersWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
