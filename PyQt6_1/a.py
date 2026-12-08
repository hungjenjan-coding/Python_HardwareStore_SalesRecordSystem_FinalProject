import sqlite3
from PyQt6 import uic
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QComboBox,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QTableWidget,
    QTabWidget,
    QDateEdit,
    QPushButton
)

import database as db
from app.models import Company, Item, Quote

UI_DIR = "accounting.ui"  # Qt Designer 產出的介面檔路徑

TAX_RATE = 0.05  # 預設稅率（5%）
TAX_NAME = "稅金"  # 稅金顯示名稱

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

ITEM_HEADERS = [title for title, _, _ in ITEM_COLUMNS]  # 品項表與明細欄位的中文標題
ITEM_KEYS = [attr for _, attr, _ in ITEM_COLUMNS]  # 品項欄位的英文屬性名稱（與 Item 屬性一致）
RECORD_HEADERS = ["單號", "日期", "公司編號", "公司名稱"] + ITEM_HEADERS  # 查詢交易紀錄表的欄位標題


class MyApp(QMainWindow):
    def __init__(self):
        """主視窗初始化：載入 .ui 介面、綁定元件、建立表格、連接事件訊號並載入初始查詢資料"""
        super().__init__()  # 呼叫 QMainWindow 父類別建構子
        uic.loadUi(UI_DIR, self)  # 載入 Qt Designer 設計的介面到目前主視窗

        self._bind_widgets()  # 動作 1：從視窗中依 objectName 抓取需要的 UI 元件
        self._init_tables()  # 動作 2：設定品項表與查詢紀錄表的欄位與預設空白列
        self._connect_signals()  # 動作 3：將輸入框與按鈕的事件綁定到對應處理函式
        self.refresh_query_table()  # 動作 4：啟動時向 database 查詢銷貨單並填入查詢表格

    def _bind_widgets(self):
        """從載入的視窗中，依 .ui 的 objectName 取得各個 UI 元件"""
        self.mainpage = self.findChild(QTabWidget, "mainpage")  # 主分頁元件

        # --- 分頁 1：新增估價單 ---
        self.company_lineedit = self.findChild(QLineEdit, "company_lineedit")  # 公司編號輸入框
        self.company_comboBox = self.findChild(QComboBox, "company_comboBox")  # 公司選單 / 顯示區
        self.dateEdit = self.findChild(QDateEdit, "dateEdit")  # 估價單日期元件

        self.additem_lineedit = self.findChild(QLineEdit, "additem_lineedit")  # 品名輸入框
        self.additem_combobox = self.findChild(QComboBox, "additem_combobox")  # 常用品名下拉選單
        self.OD_lineedit = self.findChild(QLineEdit, "OD_lineedit")  # 外徑輸入框
        self.thickness_lineedit = self.findChild(QLineEdit, "thickness_lineedit")  # 厚度輸入框
        self.angle_lineedit = self.findChild(QLineEdit, "angle_lineedit")  # 角度輸入框
        self.ID_lineedit = self.findChild(QLineEdit, "ID_lineedit")  # 內徑輸入框
        self.toothcount_lineedit = self.findChild(QLineEdit, "toothcount_lineedit")  # 齒數輸入框
        self.num_lineedit = self.findChild(QLineEdit, "num_lineedit")  # 數量輸入框
        self.unitprice_lineedit = self.findChild(QLineEdit, "unitprice_lineedit")  # 單價輸入框
        self.unitsum_lineedit = self.findChild(QLineEdit, "unitsum_lineedit")  # 單列總額輸入框
        self.note_lineedit = self.findChild(QLineEdit, "note_lineedit")  # 備註輸入框
        self.add_pushbutton = self.findChild(QPushButton    , "add_pushbutton")  # 新增品項按鈕

        self.iteminformation_table = self.findChild(QTableWidget, "iteminformation_table")  # 品項明細表格
        self.trash_pushbutton = self.findChild(QPushButton, "trash_pushbutton")  # 刪除品項列按鈕
        self.sum_lineedit = self.findChild(QLineEdit, "sum_lineedit")  # 整張單總金額輸入框
        self.save_pushbutton = self.findChild(QPushButton, "save_pushbutton")  # 儲存按鈕

        # --- 分頁 2：查詢/刪除/修改交易紀錄 ---
        self.company_lineedit_2 = self.findChild(QLineEdit, "company_lineedit_2")  # 查詢頁公司編號輸入框
        self.company_comboBox_2 = self.findChild(QComboBox, "company_comboBox_2")  # 查詢頁公司選單
        self.startdate_dateedit = self.findChild(QLineEdit, "startdate_dateedit")  # 查詢起始日期
        self.enddate_dateedit = self.findChild(QLineEdit, "enddate_dateedit")  # 查詢結束日期
        self.itemname_lineedit = self.findChild(QLineEdit, "itemname_lineedit")  # 查詢品名輸入框
        self.search_pushbutton = self.findChild(QPushButton, "search_pushbutton")  # 查詢按鈕

        self.iteminformation_table_2 = self.findChild(QTableWidget, "iteminformation_table_2")  # 交易紀錄查詢表格
        self.trash_pushbutton_2 = self.findChild(QPushButton, "trash_pushbutton_2")  # 刪除交易紀錄按鈕
        self.pencil_pushbutton = self.findChild(QPushButton, "pencil_pushbutton")  # 修改交易紀錄按鈕

        self.amount_lineedit = self.findChild(QLineEdit, "amount_lineedit")  # 未稅金額顯示框
        self.tax_lineedit = self.findChild(QLineEdit, "tax_lineedit")  # 稅金顯示框
        self.total_lineedit = self.findChild(QLineEdit, "total_lineedit")  # 總計顯示框
        self.updaterecord_pushbutton = self.findChild(QPushButton, "updaterecord_pushbutton")  # 更新交易紀錄按鈕
        self.invoice_pushbutton = self.findChild(QPushButton, "invoice_pushbutton")  # 匯出請款單按鈕

    def _init_tables(self):
        """初始化品項表格與交易紀錄表格的欄位與列數"""
        self.iteminformation_table.setColumnCount(len(ITEM_COLUMNS))  # 設定品項表共 10 欄
        self.iteminformation_table.setHorizontalHeaderLabels(ITEM_HEADERS)  # 設定品項表標題
        self.iteminformation_table.setRowCount(0)  # 先清空列數
        self.add_item_row()  # 新增第 1 列空白品項列
        self.add_item_row()  # 新增第 2 列空白品項列

        # 載入常用品名到新增區的下拉選單（若存在）
        if self.additem_combobox is not None and isinstance(self.additem_combobox, QComboBox):
            self.additem_combobox.clear()  # 清空既有選項
            self.additem_combobox.addItem("")  # 加入空白選項
            self.additem_combobox.addItems(db.get_catalog_items())  # 填入資料庫常用品名

        self.iteminformation_table_2.setColumnCount(len(RECORD_HEADERS))  # 設定交易紀錄表欄位數
        self.iteminformation_table_2.setHorizontalHeaderLabels(RECORD_HEADERS)  # 設定交易紀錄表標題
        self.iteminformation_table_2.setRowCount(0)  # 初始設為 0 列

    def _connect_signals(self):
        """連接各元件的訊號（事件）到對應的處理函式"""
        if self.company_lineedit is not None:
            self.company_lineedit.textChanged.connect(self.on_company_id_changed)  # 公司編號變動時查公司名稱
        if self.add_pushbutton is not None:
            self.add_pushbutton.clicked.connect(self.add_item_row)  # 按「新增」時新增一列品項
        if self.save_pushbutton is not None:
            self.save_pushbutton.clicked.connect(self.save_entry)  # 按「儲存」時建立 Quote 並存檔
        if self.search_pushbutton is not None:
            self.search_pushbutton.clicked.connect(self.refresh_query_table)  # 按「查詢」時篩選交易紀錄

    def on_company_id_changed(self, text: str):
        """當公司編號輸入框內容改變時，呼叫 db.get_company 取得 Company 物件並顯示名稱"""
        company_id = text.strip()  # 去除前後空白
        display_text = ""  # 預設顯示文字

        if company_id:  # 有輸入公司編號時向資料庫查詢
            company = db.get_company(company_id)  # 回傳 Company 物件或 None
            display_text = company.name if company is not None else "查無此公司"

        # 同步顯示在 company_comboBox
        if isinstance(self.company_comboBox, QComboBox):
            idx = self.company_comboBox.findText(display_text)  # 尋找是否已有相同項目
            if idx >= 0:
                self.company_comboBox.setCurrentIndex(idx)  # 切換至對應選項
            else:
                self.company_comboBox.setEditText(display_text)  # 填入顯示文字
        elif hasattr(self.company_comboBox, "setText"):
            self.company_comboBox.setText(display_text)  # 若為 QLabel 或 QLineEdit 則直接設文字

    def add_item_row(self):
        """在 iteminformation_table 新增一列品項輸入元件，並自動計算數量 × 單價"""
        row = self.iteminformation_table.rowCount()  # 取得新列索引
        self.iteminformation_table.insertRow(row)  # 插入新列

        catalog_items = db.get_catalog_items()  # 向 database 取得常用品名清單

        combo = QComboBox()  # 欄 0：品名下拉選單
        combo.setEditable(True)  # 允許選取或自行輸入
        combo.addItem("")  # 空白選項
        combo.addItems(catalog_items)  # 填入常用品名
        self.iteminformation_table.setCellWidget(row, 0, combo)  # 放入第 0 欄

        for col in [1, 2, 3, 4, 5, 6, 7, 9]:  # 建立外徑、厚度、角度、內徑、齒數、數量、單價、備註輸入框
            le = QLineEdit()  # 建立文字輸入框
            if col in [1, 2, 3, 4, 5, 6, 7]:  # 數值欄位靠右對齊
                le.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            if col in [6, 7]:  # 數量（欄 6）或單價（欄 7）變動時重算該列金額
                le.textChanged.connect(lambda _, r=row: self.recalculate_row(r))
            self.iteminformation_table.setCellWidget(row, col, le)  # 放入對應欄位

        amount_item = QTableWidgetItem("0")  # 欄 8：金額（對應 Item.amount，唯讀）
        amount_item.setFlags(amount_item.flags() & ~Qt.ItemFlag.ItemIsEditable)  # 設為唯讀
        amount_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)  # 靠右對齊
        self.iteminformation_table.setItem(row, 8, amount_item)  # 放入第 8 欄

    @staticmethod
    def _to_number(text: str, dtype: type, allow_none_if_empty: bool = False):
        """將字串轉成 int 或 float；空白時依需求回傳 None 或預設零值"""
        t = text.strip()  # 去除前後空白
        if not t:  # 空字串處理
            return None if allow_none_if_empty else (0 if dtype is int else 0.0)
        try:
            if dtype is int:  # 轉整數
                return int(float(t))
            return float(t)  # 轉浮點數
        except ValueError:  # 無法轉數字時的防呆回傳
            return None if allow_none_if_empty else (0 if dtype is int else 0.0)

    def recalculate_row(self, row: int):
        """重新計算指定品項列的金額（quantity × unit_price），並更新整張單總金額"""
        qty_widget = self.iteminformation_table.cellWidget(row, 6)  # 取得數量輸入框
        price_widget = self.iteminformation_table.cellWidget(row, 7)  # 取得單價輸入框
        amount_item = self.iteminformation_table.item(row, 8)  # 取得金額儲存格
        if not (qty_widget and price_widget and amount_item):  # 元件未齊全則返回
            return

        quantity = self._to_number(qty_widget.text(), int)  # 取得數量
        unit_price = self._to_number(price_widget.text(), int)  # 取得單價
        amount = int(round(quantity * unit_price))  # 計算單列金額
        amount_item.setText(str(amount))  # 更新單列金額顯示
        self.recalculate_grand_total()  # 更新整張單總金額

    def recalculate_grand_total(self):
        """加總所有品項列的金額，更新 sum_lineedit"""
        total = 0  # 總金額累加器
        for r in range(self.iteminformation_table.rowCount()):  # 逐列走訪品項表
            item = self.iteminformation_table.item(r, 8)  # 取得第 r 列金額儲存格
            if item:
                total += self._to_number(item.text(), int)  # 累加金額
        if self.sum_lineedit is not None:
            self.sum_lineedit.setText(str(total))  # 更新總金額顯示框

    def _get_cell_text(self, row: int, col: int) -> str:
        """取得 iteminformation_table 中某一格的文字內容"""
        widget = self.iteminformation_table.cellWidget(row, col)  # 先取 CellWidget
        if isinstance(widget, QComboBox):  # 下拉選單
            return widget.currentText().strip()
        if isinstance(widget, QLineEdit):  # 單行輸入框
            return widget.text().strip()
        item = self.iteminformation_table.item(row, col)  # 一般儲存格
        return item.text().strip() if item else ""

    def _get_order_date_str(self) -> str:
        """從 dateEdit 取得 'YYYY-MM-DD' 日期字串"""
        if self.dateEdit is not None and hasattr(self.dateEdit, "date"):
            return self.dateEdit.date().toString("yyyy-MM-dd")  # 轉換為資料庫日期格式
        return ""

    def save_entry(self):
        """按下儲存：整理 company_id、order_date 與品項列成 Quote，呼叫 db.add_quote 並刷新查詢頁"""
        company_id = self.company_lineedit.text().strip() if self.company_lineedit else ""  # 取得公司編號
        order_date = self._get_order_date_str()  # 取得單據日期

        if not company_id:  # 檢查公司編號是否已填
            QMessageBox.warning(self, "欄位未完整", "請先輸入「公司編號」。")
            return
        if not order_date:  # 檢查日期是否有效
            QMessageBox.warning(self, "日期未完整", "請確認「日期」欄位。")
            return

        items: list[Item] = []  # 存放這張單的所有 Item 物件
        for r in range(self.iteminformation_table.rowCount()):  # 逐列讀取品項表格
            raw_vals = [self._get_cell_text(r, c) for c in range(len(ITEM_COLUMNS))]  # 抓出該列 10 欄文字
            row_data = dict(zip(ITEM_KEYS, raw_vals))  # 配對成以 Item 屬性名稱為 key 的字典

            # 若整列主要欄位皆為空，則跳過不寫入
            if not any(
                row_data[k]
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

            quantity = self._to_number(row_data["quantity"], int)  # 數量
            unit_price = self._to_number(row_data["unit_price"], int)  # 單價
            amount = (
                self._to_number(row_data["amount"], int)
                if row_data["amount"]
                else int(round(quantity * unit_price))
            )  # 金額

            # 依 Item 建構子參數順序建立 Item 物件
            item_obj = Item(
                row_data["item_name"],
                quantity,
                unit_price,
                amount,
                self._to_number(row_data["outer_diameter"], float, allow_none_if_empty=True),
                self._to_number(row_data["thickness"], float, allow_none_if_empty=True),
                self._to_number(row_data["angle"], float, allow_none_if_empty=True),
                self._to_number(row_data["inner_diameter"], float, allow_none_if_empty=True),
                self._to_number(row_data["teeth"], int, allow_none_if_empty=True),
                row_data["note"],
            )
            items.append(item_obj)  # 加入品項清單

        if not items:  # 若没有任何有效品項列
            QMessageBox.warning(self, "無品項資料", "請至少填寫一列品項資訊再儲存。")
            return

        quote = Quote(company_id, order_date, items)  # 建立銷貨單物件
        status = db.add_quote(quote)  # 呼叫 db.add_quote 存入資料庫

        if status == "Success":  # 存檔成功
            self.receive_quote_for_query(quote)  # 通知查詢頁重新整理
            QMessageBox.information(self, "儲存成功", f"估價單（單號：{quote.order_id}）已儲存並更新交易紀錄。")
            self.clear_entry_form()  # 清空輸入表單
        elif status == "IntegrityError":  # 違反外鍵或必填限制
            QMessageBox.warning(self, "儲存失敗", "資料不符合限制（請確認公司編號是否已建檔，以及必填欄位是否完整）。")
        else:  # 其他未預期狀態
            QMessageBox.warning(self, "儲存失敗", f"發生未預期的狀態：{status}")

    def clear_entry_form(self):
        """儲存成功後，清空公司編號、品項列輸入與總金額"""
        if self.company_lineedit is not None:
            self.company_lineedit.clear()  # 清空公司編號輸入框
        if isinstance(self.company_comboBox, QComboBox):
            self.company_comboBox.setCurrentIndex(0)  # 重設公司選單
        elif hasattr(self.company_comboBox, "setText"):
            self.company_comboBox.setText("")  # 清空公司名稱顯示

        for r in range(self.iteminformation_table.rowCount()):  # 逐列清空品項表
            for c in range(len(ITEM_COLUMNS)):
                w = self.iteminformation_table.cellWidget(r, c)
                if isinstance(w, QComboBox):
                    w.setCurrentIndex(0)  # 重設品名下拉選單
                elif isinstance(w, QLineEdit):
                    w.clear()  # 清空文字輸入框
            amt_item = self.iteminformation_table.item(r, 8)
            if amt_item:
                amt_item.setText("0")  # 重設單列金額為 "0"

        if self.sum_lineedit is not None:
            self.sum_lineedit.setText("0")  # 重設整張單總金額為 "0"

    def receive_quote_for_query(self, quote: Quote):
        """接收剛儲存成功的 Quote 物件，並觸發查詢交易紀錄表格重新整理"""
        _ = quote  # 保留 quote 物件參數以供後續擴充
        self.refresh_query_table()  # 刷新查詢交易紀錄表格

    def _collect_filtered_quotes(self) -> list[Quote]:
        """依查詢頁篩選條件（company_lineedit_2、startdate_dateedit、enddate_dateedit、itemname_lineedit）查詢 Quote"""
        company_id = self.company_lineedit_2.text().strip() if self.company_lineedit_2 else ""  # 公司編號條件
        item_name = self.itemname_lineedit.text().strip() if self.itemname_lineedit else ""  # 品名條件

        start_date = (
            self.startdate_dateedit.date().toString("yyyy-MM-dd")
            if self.startdate_dateedit is not None and hasattr(self.startdate_dateedit, "date")
            else None
        )  # 起始日期
        end_date = (
            self.enddate_dateedit.date().toString("yyyy-MM-dd")
            if self.enddate_dateedit is not None and hasattr(self.enddate_dateedit, "date")
            else None
        )  # 結束日期

        has_date_range = start_date is not None and end_date is not None and start_date <= end_date  # 判斷日期區間是否有效

        candidate_lists: list[list[Quote]] = []  # 收集各條件查詢結果

        if company_id:  # 依公司編號查詢
            candidate_lists.append(
                db.get_quotes_by_company(
                    company_id,
                    start_date if has_date_range else None,
                    end_date if has_date_range else None,
                )
            )

        if item_name:  # 依品名查詢
            candidate_lists.append(
                db.get_quotes_by_item(
                    item_name,
                    start_date if has_date_range else None,
                    end_date if has_date_range else None,
                )
            )

        if not candidate_lists:  # 未填公司與品名時，依日期區間或全部查詢
            if has_date_range:
                return db.get_quotes_by_date(start_date, end_date)
            return db.get_quotes_by_date()

        # 多個條件同時存在時，取 order_id 交集
        common_order_ids = {q.order_id for q in candidate_lists[0]}
        for q_list in candidate_lists[1:]:
            common_order_ids &= {q.order_id for q in q_list}

        # 保留順序並去除重複單號
        seen_order_ids = set()
        result: list[Quote] = []
        for q in candidate_lists[0]:
            if q.order_id in common_order_ids and q.order_id not in seen_order_ids:
                seen_order_ids.add(q.order_id)
                result.append(q)
        return result

    def refresh_query_table(self):
        """查詢符合條件的 Quote 清單，填入 iteminformation_table_2"""
        quotes = self._collect_filtered_quotes()  # 取得符合篩選條件的 Quote 清單
        item_name_kw = self.itemname_lineedit.text().strip().lower() if self.itemname_lineedit else ""  # 品名篩選關鍵字

        rows_to_display = []  # 準備寫入表格的列資料
        for quote in quotes:  # 逐張銷貨單展開
            company_name = getattr(quote, "company_name", "") or ""  # 取得公司名稱
            if not company_name:  # 若無 company_name 則向資料庫補查
                comp = db.get_company(quote.company_id)
                company_name = comp.name if comp else ""

            for item in quote.items:  # 逐一走訪單內品項
                if item_name_kw and item_name_kw not in str(item.item_name).lower():  # 若有指定品名則篩選符合列
                    continue

                row_values = [
                    quote.order_id,
                    quote.order_date,
                    quote.company_id,
                    company_name,
                ] + [getattr(item, key, "") for key in ITEM_KEYS]  # 組合單頭與各品項欄位值
                rows_to_display.append(row_values)

        self.iteminformation_table_2.setRowCount(len(rows_to_display))  # 設定查詢結果表格列數
        for r_idx, row_vals in enumerate(rows_to_display):  # 逐列填入表格
            for c_idx, val in enumerate(row_vals):
                text = "" if val is None else str(val)  # None 轉空字串
                cell = QTableWidgetItem(text)  # 建立儲存格
                cell.setFlags(cell.flags() & ~Qt.ItemFlag.ItemIsEditable)  # 查詢結果設為唯讀
                self.iteminformation_table_2.setItem(r_idx, c_idx, cell)  # 放入儲存格
