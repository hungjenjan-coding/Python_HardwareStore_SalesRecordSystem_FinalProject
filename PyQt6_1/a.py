pip install PyQt6

import os
import sys
from PyQt6 import uic
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QApplication,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

TAX_RATE = 0.05
TAX_NAME = "稅金"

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

ITEM_HEADERS = [title for title, _, _ in ITEM_COLUMNS]
ITEM_KEYS = [attr for _, attr, _ in ITEM_COLUMNS]
RECORD_HEADERS = ["日期", "公司編號", "公司名稱"] + ITEM_HEADERS


class AccountingController:
    def __init__(self, window: QMainWindow):
        self.window = window
        self.companies = {
            "C001": "大安五金股份有限公司",
            "C002": "信義精密零件行",
            "C003": "中山工業材料有限公司",
        }
        self.item_names = ["齒輪", "墊圈", "軸承", "螺帽", "華司"]
        self.transaction_records: list[dict] = []

        self._bind_widgets()
        self._init_tables()
        self._connect_signals()

    def _bind_widgets(self):
        w = self.window
        self.tab_widget: QTabWidget = w.findChild(QTabWidget, "tabWidget")
        self.line_company_id: QLineEdit = w.findChild(QLineEdit, "lineEdit_company_id")
        self.label_company_name: QLabel = w.findChild(QLabel, "label_company_name")
        self.line_year: QLineEdit = w.findChild(QLineEdit, "lineEdit_year")
        self.line_month: QLineEdit = w.findChild(QLineEdit, "lineEdit_month")
        self.line_day: QLineEdit = w.findChild(QLineEdit, "lineEdit_day")

        self.btn_add_row: QPushButton = w.findChild(QPushButton, "btn_add_row")
        self.table_items: QTableWidget = w.findChild(QTableWidget, "table_items")
        self.label_grand_total: QLabel = w.findChild(QLabel, "label_grand_total")
        self.btn_save: QPushButton = w.findChild(QPushButton, "btn_save")

        self.filter_company: QLineEdit = w.findChild(QLineEdit, "filter_company")
        self.filter_date: QLineEdit = w.findChild(QLineEdit, "filter_date")
        self.filter_name: QLineEdit = w.findChild(QLineEdit, "filter_name")
        self.btn_search: QPushButton = w.findChild(QPushButton, "btn_search")
        self.btn_show_all: QPushButton = w.findChild(QPushButton, "btn_show_all")
        self.table_records: QTableWidget = w.findChild(QTableWidget, "table_records")

    def _init_tables(self):
        self.table_items.setColumnCount(len(ITEM_COLUMNS))
        self.table_items.setHorizontalHeaderLabels(ITEM_HEADERS)
        self.table_items.setRowCount(0)
        self.add_item_row()
        self.add_item_row()

        self.table_records.setColumnCount(len(RECORD_HEADERS))
        self.table_records.setHorizontalHeaderLabels(RECORD_HEADERS)
        self.table_records.setRowCount(0)

    def _connect_signals(self):
        self.line_company_id.textChanged.connect(self.on_company_id_changed)
        self.btn_add_row.clicked.connect(self.add_item_row)
        self.btn_save.clicked.connect(self.save_entry)
        self.btn_search.clicked.connect(self.refresh_query_table)
        self.btn_show_all.clicked.connect(self.reset_filter)

    def on_company_id_changed(self, text: str):
        cid = text.strip()
        if not cid:
            self.label_company_name.setText("顯示公司名稱")
        elif cid in self.companies:
            self.label_company_name.setText(self.companies[cid])
        else:
            self.label_company_name.setText("查無此公司（將以編號紀錄）")

    def add_item_row(self):
        row = self.table_items.rowCount()
        self.table_items.insertRow(row)

        # 欄 0：item_name 下拉選單
        combo = QComboBox()
        combo.setEditable(True)
        combo.addItem("")
        combo.addItems(self.item_names)
        self.table_items.setCellWidget(row, 0, combo)

        # 欄 1~7 與 欄 9：文字輸入框
        for col in [1, 2, 3, 4, 5, 6, 7, 9]:
            le = QLineEdit()
            if col in [1, 2, 3, 4, 5, 6, 7]:
                le.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            if col in [6, 7]:  # quantity、unit_price 變動時重算 amount
                le.textChanged.connect(lambda _, r=row: self.recalculate_row(r))
            self.table_items.setCellWidget(row, col, le)

        # 欄 8：amount（唯讀）
        amount_item = QTableWidgetItem("0")
        amount_item.setFlags(amount_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
        amount_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.table_items.setItem(row, 8, amount_item)

    @staticmethod
    def _to_number(text: str, dtype: type):
        t = text.strip()
        if not t:
            return 0 if dtype is int else 0.0
        try:
            if dtype is int:
                return int(float(t))
            return float(t)
        except ValueError:
            return 0 if dtype is int else 0.0

    def recalculate_row(self, row: int):
        qty_widget = self.table_items.cellWidget(row, 6)
        price_widget = self.table_items.cellWidget(row, 7)
        amount_item = self.table_items.item(row, 8)
        if not (qty_widget and price_widget and amount_item):
            return

        quantity = self._to_number(qty_widget.text(), int)
        unit_price = self._to_number(price_widget.text(), int)
        amount = int(round(quantity * unit_price))
        amount_item.setText(str(amount))
        self.recalculate_grand_total()

    def recalculate_grand_total(self):
        total = 0
        for r in range(self.table_items.rowCount()):
            item = self.table_items.item(r, 8)
            if item:
                total += self._to_number(item.text(), int)
        self.label_grand_total.setText(str(total))

    def _get_cell_text(self, row: int, col: int) -> str:
        widget = self.table_items.cellWidget(row, col)
        if isinstance(widget, QComboBox):
            return widget.currentText().strip()
        if isinstance(widget, QLineEdit):
            return widget.text().strip()
        item = self.table_items.item(row, col)
        return item.text().strip() if item else ""

    def save_entry(self):
        company_id = self.line_company_id.text().strip()
        company_name = self.label_company_name.text().strip()
        yyyy = self.line_year.text().strip()
        mm = self.line_month.text().strip().zfill(2)
        dd = self.line_day.text().strip().zfill(2)

        if not company_id:
            QMessageBox.warning(self.window, "欄位未完整", "請先輸入「公司編號」。")
            return
        if not (yyyy.isdigit() and mm.isdigit() and dd.isdigit() and len(yyyy) == 4):
            QMessageBox.warning(self.window, "日期格式錯誤", "請確認日期為 YYYY - MM - DD 數字格式。")
            return

        date_str = f"{yyyy}-{mm}-{dd}"
        packed_items = []

        for r in range(self.table_items.rowCount()):
            raw_vals = [self._get_cell_text(r, c) for c in range(len(ITEM_COLUMNS))]
            row_dict = dict(zip(ITEM_KEYS, raw_vals))

            # 跳過完全未填寫的列
            if not any(
                row_dict[k]
                for k in [
                    "item_name",
                    "outer_diameter",
                    "thickness",
                    "angle",
                    "inner_diameter",
                    "teeth",
                    "quantity",
                    "unit_price",
                    "note",
                ]
            ):
                continue

            record = {
                "date": date_str,
                "company_id": company_id,
                "company_name": company_name,
                "item_name": row_dict["item_name"],
                "outer_diameter": self._to_number(row_dict["outer_diameter"], float) if row_dict["outer_diameter"] else "",
                "thickness": self._to_number(row_dict["thickness"], float) if row_dict["thickness"] else "",
                "angle": self._to_number(row_dict["angle"], float) if row_dict["angle"] else "",
                "inner_diameter": self._to_number(row_dict["inner_diameter"], float) if row_dict["inner_diameter"] else "",
                "teeth": self._to_number(row_dict["teeth"], int) if row_dict["teeth"] else "",
                "quantity": self._to_number(row_dict["quantity"], int) if row_dict["quantity"] else "",
                "unit_price": self._to_number(row_dict["unit_price"], int) if row_dict["unit_price"] else "",
                "amount": self._to_number(row_dict["amount"], int) if row_dict["amount"] else 0,
                "note": row_dict["note"],
            }
            packed_items.append(record)

        if not packed_items:
            QMessageBox.warning(self.window, "無品項資料", "請至少填寫一列品項資訊再儲存。")
            return

        self.receive_records_for_query(packed_items)
        QMessageBox.information(self.window, "儲存成功", f"已整理 {len(packed_items)} 筆品項資訊並送入「查詢交易紀錄」。")
        self.clear_entry_form()

    def clear_entry_form(self):
        self.line_company_id.clear()
        self.label_company_name.setText("顯示公司名稱")
        for r in range(self.table_items.rowCount()):
            for c in range(len(ITEM_COLUMNS)):
                w = self.table_items.cellWidget(r, c)
                if isinstance(w, QComboBox):
                    w.setCurrentIndex(0)
                elif isinstance(w, QLineEdit):
                    w.clear()
            amt_item = self.table_items.item(r, 8)
            if amt_item:
                amt_item.setText("0")
        self.label_grand_total.setText("0")

    def receive_records_for_query(self, new_records: list[dict]):
        """接收從記帳單整理好的一組交易紀錄，並更新查詢表格"""
        self.transaction_records.extend(new_records)
        self.refresh_query_table()

    def reset_filter(self):
        self.filter_company.clear()
        self.filter_date.clear()
        self.filter_name.clear()
        self.refresh_query_table()

    def refresh_query_table(self):
        f_company = self.filter_company.text().strip().lower()
        f_date = self.filter_date.text().strip()
        f_name = self.filter_name.text().strip().lower()

        filtered = []
        for rec in self.transaction_records:
            if f_company and f_company not in rec["company_id"].lower() and f_company not in rec["company_name"].lower():
                continue
            if f_date and f_date not in rec["date"]:
                continue
            if f_name and f_name not in rec["item_name"].lower():
                continue
            filtered.append(rec)

        row_keys = ["date", "company_id", "company_name"] + ITEM_KEYS
        self.table_records.setRowCount(len(filtered))
        for r_idx, rec in enumerate(filtered):
            for c_idx, key in enumerate(row_keys):
                val = rec.get(key, "")
                item = QTableWidgetItem("" if val is None else str(val))
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self.table_records.setItem(r_idx, c_idx, item)


def build_fallback_ui() -> QMainWindow:
    """當尚未建立 accounting.ui 時使用的備用視窗"""
    win = QMainWindow()
    win.setWindowTitle("五金記帳系統（PyQt6 備用介面）")
    win.resize(1100, 650)

    tabs = QTabWidget()
    tabs.setObjectName("tabWidget")
    win.setCentralWidget(tabs)

    # 分頁 1
    tab1 = QWidget()
    t1_layout = QVBoxLayout(tab1)

    top = QHBoxLayout()
    le_cid = QLineEdit()
    le_cid.setObjectName("lineEdit_company_id")
    le_cid.setPlaceholderText("公司編號")
    lbl_cname = QLabel("顯示公司名稱")
    lbl_cname.setObjectName("label_company_name")

    le_y = QLineEdit("2026")
    le_y.setObjectName("lineEdit_year")
    le_y.setMaximumWidth(60)
    le_m = QLineEdit("11")
    le_m.setObjectName("lineEdit_month")
    le_m.setMaximumWidth(40)
    le_d = QLineEdit("30")
    le_d.setObjectName("lineEdit_day")
    le_d.setMaximumWidth(40)

    top.addWidget(QLabel("公司編號："))
    top.addWidget(le_cid)
    top.addWidget(lbl_cname)
    top.addSpacing(20)
    top.addWidget(QLabel("日期："))
    top.addWidget(le_y)
    top.addWidget(QLabel("-"))
    top.addWidget(le_m)
    top.addWidget(QLabel("-"))
    top.addWidget(le_d)
    top.addStretch()
    t1_layout.addLayout(top)

    btn_add = QPushButton("+ 新增品項列")
    btn_add.setObjectName("btn_add_row")
    t1_layout.addWidget(btn_add, alignment=Qt.AlignmentFlag.AlignLeft)

    tbl_items = QTableWidget()
    tbl_items.setObjectName("table_items")
    t1_layout.addWidget(tbl_items)

    bot = QHBoxLayout()
    lbl_total = QLabel("0")
    lbl_total.setObjectName("label_grand_total")
    btn_save = QPushButton("儲存")
    btn_save.setObjectName("btn_save")
    bot.addWidget(QLabel("總金額："))
    bot.addWidget(lbl_total)
    bot.addStretch()
    bot.addWidget(btn_save)
    t1_layout.addLayout(bot)

    # 分頁 2
    tab2 = QWidget()
    t2_layout = QVBoxLayout(tab2)
    f_bar = QHBoxLayout()
    f_cid = QLineEdit()
    f_cid.setObjectName("filter_company")
    f_cid.setPlaceholderText("公司編號/名稱")
    f_dt = QLineEdit()
    f_dt.setObjectName("filter_date")
    f_dt.setPlaceholderText("YYYY-MM-DD")
    f_nm = QLineEdit()
    f_nm.setObjectName("filter_name")
    f_nm.setPlaceholderText("品名")
    b_q = QPushButton("查詢")
    b_q.setObjectName("btn_search")
    b_all = QPushButton("顯示全部")
    b_all.setObjectName("btn_show_all")

    for w_item in [QLabel("公司："), f_cid, QLabel("日期："), f_dt, QLabel("品名："), f_nm, b_q, b_all]:
        f_bar.addWidget(w_item)
    t2_layout.addLayout(f_bar)

    tbl_rec = QTableWidget()
    tbl_rec.setObjectName("table_records")
    t2_layout.addWidget(tbl_rec)

    tabs.addTab(tab1, "新增記帳單")
    tabs.addTab(tab2, "查詢交易紀錄")
    tabs.addTab(QWidget(), "修改交易紀錄")
    tabs.addTab(QWidget(), "新增/修改公司")
    return win


def main():
    app = QApplication(sys.argv)
    ui_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "accounting.ui")

    if os.path.exists(ui_path):
        window = QMainWindow()
        uic.loadUi(ui_path, window)
    else:
        window = build_fallback_ui()

    _controller = AccountingController(window)
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()import os
import sys
from PyQt6 import uic
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QApplication,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

TAX_RATE = 0.05
TAX_NAME = "稅金"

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

ITEM_HEADERS = [title for title, _, _ in ITEM_COLUMNS]
ITEM_KEYS = [attr for _, attr, _ in ITEM_COLUMNS]
RECORD_HEADERS = ["日期", "公司編號", "公司名稱"] + ITEM_HEADERS


class AccountingController:
    def __init__(self, window: QMainWindow):
        self.window = window
        self.companies = {
            "C001": "大安五金股份有限公司",
            "C002": "信義精密零件行",
            "C003": "中山工業材料有限公司",
        }
        self.item_names = ["齒輪", "墊圈", "軸承", "螺帽", "華司"]
        self.transaction_records: list[dict] = []

        self._bind_widgets()
        self._init_tables()
        self._connect_signals()

    def _bind_widgets(self):
        w = self.window
        self.tab_widget: QTabWidget = w.findChild(QTabWidget, "tabWidget")
        self.line_company_id: QLineEdit = w.findChild(QLineEdit, "lineEdit_company_id")
        self.label_company_name: QLabel = w.findChild(QLabel, "label_company_name")
        self.line_year: QLineEdit = w.findChild(QLineEdit, "lineEdit_year")
        self.line_month: QLineEdit = w.findChild(QLineEdit, "lineEdit_month")
        self.line_day: QLineEdit = w.findChild(QLineEdit, "lineEdit_day")

        self.btn_add_row: QPushButton = w.findChild(QPushButton, "btn_add_row")
        self.table_items: QTableWidget = w.findChild(QTableWidget, "table_items")
        self.label_grand_total: QLabel = w.findChild(QLabel, "label_grand_total")
        self.btn_save: QPushButton = w.findChild(QPushButton, "btn_save")

        self.filter_company: QLineEdit = w.findChild(QLineEdit, "filter_company")
        self.filter_date: QLineEdit = w.findChild(QLineEdit, "filter_date")
        self.filter_name: QLineEdit = w.findChild(QLineEdit, "filter_name")
        self.btn_search: QPushButton = w.findChild(QPushButton, "btn_search")
        self.btn_show_all: QPushButton = w.findChild(QPushButton, "btn_show_all")
        self.table_records: QTableWidget = w.findChild(QTableWidget, "table_records")

    def _init_tables(self):
        self.table_items.setColumnCount(len(ITEM_COLUMNS))
        self.table_items.setHorizontalHeaderLabels(ITEM_HEADERS)
        self.table_items.setRowCount(0)
        self.add_item_row()
        self.add_item_row()

        self.table_records.setColumnCount(len(RECORD_HEADERS))
        self.table_records.setHorizontalHeaderLabels(RECORD_HEADERS)
        self.table_records.setRowCount(0)

    def _connect_signals(self):
        self.line_company_id.textChanged.connect(self.on_company_id_changed)
        self.btn_add_row.clicked.connect(self.add_item_row)
        self.btn_save.clicked.connect(self.save_entry)
        self.btn_search.clicked.connect(self.refresh_query_table)
        self.btn_show_all.clicked.connect(self.reset_filter)

    def on_company_id_changed(self, text: str):
        cid = text.strip()
        if not cid:
            self.label_company_name.setText("顯示公司名稱")
        elif cid in self.companies:
            self.label_company_name.setText(self.companies[cid])
        else:
            self.label_company_name.setText("查無此公司（將以編號紀錄）")

    def add_item_row(self):
        row = self.table_items.rowCount()
        self.table_items.insertRow(row)

        # 欄 0：item_name 下拉選單
        combo = QComboBox()
        combo.setEditable(True)
        combo.addItem("")
        combo.addItems(self.item_names)
        self.table_items.setCellWidget(row, 0, combo)

        # 欄 1~7 與 欄 9：文字輸入框
        for col in [1, 2, 3, 4, 5, 6, 7, 9]:
            le = QLineEdit()
            if col in [1, 2, 3, 4, 5, 6, 7]:
                le.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            if col in [6, 7]:  # quantity、unit_price 變動時重算 amount
                le.textChanged.connect(lambda _, r=row: self.recalculate_row(r))
            self.table_items.setCellWidget(row, col, le)

        # 欄 8：amount（唯讀）
        amount_item = QTableWidgetItem("0")
        amount_item.setFlags(amount_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
        amount_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.table_items.setItem(row, 8, amount_item)

    @staticmethod
    def _to_number(text: str, dtype: type):
        t = text.strip()
        if not t:
            return 0 if dtype is int else 0.0
        try:
            if dtype is int:
                return int(float(t))
            return float(t)
        except ValueError:
            return 0 if dtype is int else 0.0

    def recalculate_row(self, row: int):
        qty_widget = self.table_items.cellWidget(row, 6)
        price_widget = self.table_items.cellWidget(row, 7)
        amount_item = self.table_items.item(row, 8)
        if not (qty_widget and price_widget and amount_item):
            return

        quantity = self._to_number(qty_widget.text(), int)
        unit_price = self._to_number(price_widget.text(), int)
        amount = int(round(quantity * unit_price))
        amount_item.setText(str(amount))
        self.recalculate_grand_total()

    def recalculate_grand_total(self):
        total = 0
        for r in range(self.table_items.rowCount()):
            item = self.table_items.item(r, 8)
            if item:
                total += self._to_number(item.text(), int)
        self.label_grand_total.setText(str(total))

    def _get_cell_text(self, row: int, col: int) -> str:
        widget = self.table_items.cellWidget(row, col)
        if isinstance(widget, QComboBox):
            return widget.currentText().strip()
        if isinstance(widget, QLineEdit):
            return widget.text().strip()
        item = self.table_items.item(row, col)
        return item.text().strip() if item else ""

    def save_entry(self):
        company_id = self.line_company_id.text().strip()
        company_name = self.label_company_name.text().strip()
        yyyy = self.line_year.text().strip()
        mm = self.line_month.text().strip().zfill(2)
        dd = self.line_day.text().strip().zfill(2)

        if not company_id:
            QMessageBox.warning(self.window, "欄位未完整", "請先輸入「公司編號」。")
            return
        if not (yyyy.isdigit() and mm.isdigit() and dd.isdigit() and len(yyyy) == 4):
            QMessageBox.warning(self.window, "日期格式錯誤", "請確認日期為 YYYY - MM - DD 數字格式。")
            return

        date_str = f"{yyyy}-{mm}-{dd}"
        packed_items = []

        for r in range(self.table_items.rowCount()):
            raw_vals = [self._get_cell_text(r, c) for c in range(len(ITEM_COLUMNS))]
            row_dict = dict(zip(ITEM_KEYS, raw_vals))

            # 跳過完全未填寫的列
            if not any(
                row_dict[k]
                for k in [
                    "item_name",
                    "outer_diameter",
                    "thickness",
                    "angle",
                    "inner_diameter",
                    "teeth",
                    "quantity",
                    "unit_price",
                    "note",
                ]
            ):
                continue

            record = {
                "date": date_str,
                "company_id": company_id,
                "company_name": company_name,
                "item_name": row_dict["item_name"],
                "outer_diameter": self._to_number(row_dict["outer_diameter"], float) if row_dict["outer_diameter"] else "",
                "thickness": self._to_number(row_dict["thickness"], float) if row_dict["thickness"] else "",
                "angle": self._to_number(row_dict["angle"], float) if row_dict["angle"] else "",
                "inner_diameter": self._to_number(row_dict["inner_diameter"], float) if row_dict["inner_diameter"] else "",
                "teeth": self._to_number(row_dict["teeth"], int) if row_dict["teeth"] else "",
                "quantity": self._to_number(row_dict["quantity"], int) if row_dict["quantity"] else "",
                "unit_price": self._to_number(row_dict["unit_price"], int) if row_dict["unit_price"] else "",
                "amount": self._to_number(row_dict["amount"], int) if row_dict["amount"] else 0,
                "note": row_dict["note"],
            }
            packed_items.append(record)

        if not packed_items:
            QMessageBox.warning(self.window, "無品項資料", "請至少填寫一列品項資訊再儲存。")
            return

        self.receive_records_for_query(packed_items)
        QMessageBox.information(self.window, "儲存成功", f"已整理 {len(packed_items)} 筆品項資訊並送入「查詢交易紀錄」。")
        self.clear_entry_form()

    def clear_entry_form(self):
        self.line_company_id.clear()
        self.label_company_name.setText("顯示公司名稱")
        for r in range(self.table_items.rowCount()):
            for c in range(len(ITEM_COLUMNS)):
                w = self.table_items.cellWidget(r, c)
                if isinstance(w, QComboBox):
                    w.setCurrentIndex(0)
                elif isinstance(w, QLineEdit):
                    w.clear()
            amt_item = self.table_items.item(r, 8)
            if amt_item:
                amt_item.setText("0")
        self.label_grand_total.setText("0")

    def receive_records_for_query(self, new_records: list[dict]):
        """接收從記帳單整理好的一組交易紀錄，並更新查詢表格"""
        self.transaction_records.extend(new_records)
        self.refresh_query_table()

    def reset_filter(self):
        self.filter_company.clear()
        self.filter_date.clear()
        self.filter_name.clear()
        self.refresh_query_table()

    def refresh_query_table(self):
        f_company = self.filter_company.text().strip().lower()
        f_date = self.filter_date.text().strip()
        f_name = self.filter_name.text().strip().lower()

        filtered = []
        for rec in self.transaction_records:
            if f_company and f_company not in rec["company_id"].lower() and f_company not in rec["company_name"].lower():
                continue
            if f_date and f_date not in rec["date"]:
                continue
            if f_name and f_name not in rec["item_name"].lower():
                continue
            filtered.append(rec)

        row_keys = ["date", "company_id", "company_name"] + ITEM_KEYS
        self.table_records.setRowCount(len(filtered))
        for r_idx, rec in enumerate(filtered):
            for c_idx, key in enumerate(row_keys):
                val = rec.get(key, "")
                item = QTableWidgetItem("" if val is None else str(val))
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self.table_records.setItem(r_idx, c_idx, item)


def build_fallback_ui() -> QMainWindow:
    """當尚未建立 accounting.ui 時使用的備用視窗"""
    win = QMainWindow()
    win.setWindowTitle("五金記帳系統（PyQt6 備用介面）")
    win.resize(1100, 650)

    tabs = QTabWidget()
    tabs.setObjectName("tabWidget")
    win.setCentralWidget(tabs)

    # 分頁 1
    tab1 = QWidget()
    t1_layout = QVBoxLayout(tab1)

    top = QHBoxLayout()
    le_cid = QLineEdit()
    le_cid.setObjectName("lineEdit_company_id")
    le_cid.setPlaceholderText("公司編號")
    lbl_cname = QLabel("顯示公司名稱")
    lbl_cname.setObjectName("label_company_name")

    le_y = QLineEdit("2026")
    le_y.setObjectName("lineEdit_year")
    le_y.setMaximumWidth(60)
    le_m = QLineEdit("11")
    le_m.setObjectName("lineEdit_month")
    le_m.setMaximumWidth(40)
    le_d = QLineEdit("30")
    le_d.setObjectName("lineEdit_day")
    le_d.setMaximumWidth(40)

    top.addWidget(QLabel("公司編號："))
    top.addWidget(le_cid)
    top.addWidget(lbl_cname)
    top.addSpacing(20)
    top.addWidget(QLabel("日期："))
    top.addWidget(le_y)
    top.addWidget(QLabel("-"))
    top.addWidget(le_m)
    top.addWidget(QLabel("-"))
    top.addWidget(le_d)
    top.addStretch()
    t1_layout.addLayout(top)

    btn_add = QPushButton("+ 新增品項列")
    btn_add.setObjectName("btn_add_row")
    t1_layout.addWidget(btn_add, alignment=Qt.AlignmentFlag.AlignLeft)

    tbl_items = QTableWidget()
    tbl_items.setObjectName("table_items")
    t1_layout.addWidget(tbl_items)

    bot = QHBoxLayout()
    lbl_total = QLabel("0")
    lbl_total.setObjectName("label_grand_total")
    btn_save = QPushButton("儲存")
    btn_save.setObjectName("btn_save")
    bot.addWidget(QLabel("總金額："))
    bot.addWidget(lbl_total)
    bot.addStretch()
    bot.addWidget(btn_save)
    t1_layout.addLayout(bot)

    # 分頁 2
    tab2 = QWidget()
    t2_layout = QVBoxLayout(tab2)
    f_bar = QHBoxLayout()
    f_cid = QLineEdit()
    f_cid.setObjectName("filter_company")
    f_cid.setPlaceholderText("公司編號/名稱")
    f_dt = QLineEdit()
    f_dt.setObjectName("filter_date")
    f_dt.setPlaceholderText("YYYY-MM-DD")
    f_nm = QLineEdit()
    f_nm.setObjectName("filter_name")
    f_nm.setPlaceholderText("品名")
    b_q = QPushButton("查詢")
    b_q.setObjectName("btn_search")
    b_all = QPushButton("顯示全部")
    b_all.setObjectName("btn_show_all")

    for w_item in [QLabel("公司："), f_cid, QLabel("日期："), f_dt, QLabel("品名："), f_nm, b_q, b_all]:
        f_bar.addWidget(w_item)
    t2_layout.addLayout(f_bar)

    tbl_rec = QTableWidget()
    tbl_rec.setObjectName("table_records")
    t2_layout.addWidget(tbl_rec)

    tabs.addTab(tab1, "新增記帳單")
    tabs.addTab(tab2, "查詢交易紀錄")
    tabs.addTab(QWidget(), "修改交易紀錄")
    tabs.addTab(QWidget(), "新增/修改公司")
    return win


def main():
    app = QApplication(sys.argv)
    ui_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "accounting.ui")

    if os.path.exists(ui_path):
        window = QMainWindow()
        uic.loadUi(ui_path, window)
    else:
        window = build_fallback_ui()

    _controller = AccountingController(window)
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
