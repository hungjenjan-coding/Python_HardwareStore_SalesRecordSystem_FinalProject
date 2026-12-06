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

# 匯入資料庫模組（所有資料讀寫與查詢皆透過此模組）
import database

TAX_RATE = 0.05  # 預設稅率（5%）[cite: 2]
TAX_NAME = "稅金"  # 稅金顯示名稱[cite: 2]

# 品項欄位：(標題, Item 的屬性名稱, 型別)；查詢頁和修改頁共用[cite: 2]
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

ITEM_HEADERS = [title for title, _, _ in ITEM_COLUMNS]  # 取出所有欄位的中文標題（給表頭顯示）
ITEM_KEYS = [attr for _, attr, _ in ITEM_COLUMNS]  # 取出所有欄位的英文屬性名稱（給字典鍵名使用）
RECORD_HEADERS = ["日期", "公司編號", "公司名稱"] + ITEM_HEADERS  # 查詢交易紀錄表的完整欄位標題


class AccountingController:
    def __init__(self, window: QMainWindow):
        """控制器初始化：依序綁定元件、建立表格、連接事件訊號並載入初始查詢資料"""
        self.window = window  # 儲存主視窗物件參考，供後續尋找子元件與跳出提示視窗使用

        self._bind_widgets()  # 動作 1：從視窗中依 objectName 抓取所有需要的 UI 元件
        self._init_tables()  # 動作 2：設定品項表與查詢紀錄表的欄位並建立預設列
        self._connect_signals()  # 動作 3：將輸入框與按鈕的事件綁定到對應處理函式
        self.refresh_query_table()  # 動作 4：啟動時先向 database 查詢一次紀錄並填入查詢表格

    def _bind_widgets(self):
        """從載入的視窗中，依 objectName 取得各個 UI 元件"""
        w = self.window  # 簡化主視窗變數名稱
        self.tab_widget: QTabWidget = w.findChild(QTabWidget, "tabWidget")  # 取得分頁容器元件
        self.line_company_id: QLineEdit = w.findChild(QLineEdit, "lineEdit_company_id")  # 取得「公司編號」輸入框
        self.label_company_name: QLabel = w.findChild(QLabel, "label_company_name")  # 取得「顯示公司名稱」標籤
        self.line_year: QLineEdit = w.findChild(QLineEdit, "lineEdit_year")  # 取得「年（YYYY）」輸入框
        self.line_month: QLineEdit = w.findChild(QLineEdit, "lineEdit_month")  # 取得「月（MM）」輸入框
        self.line_day: QLineEdit = w.findChild(QLineEdit, "lineEdit_day")  # 取得「日（DD）」輸入框

        self.btn_add_row: QPushButton = w.findChild(QPushButton, "btn_add_row")  # 取得「新增品項列」按鈕
        self.table_items: QTableWidget = w.findChild(QTableWidget, "table_items")  # 取得品項明細表格
        self.label_grand_total: QLabel = w.findChild(QLabel, "label_grand_total")  # 取得整張單「總金額」顯示標籤
        self.btn_save: QPushButton = w.findChild(QPushButton, "btn_save")  # 取得「儲存」按鈕

        self.filter_company: QLineEdit = w.findChild(QLineEdit, "filter_company")  # 取得查詢頁「公司」篩選輸入框
        self.filter_date: QLineEdit = w.findChild(QLineEdit, "filter_date")  # 取得查詢頁「日期」篩選輸入框
        self.filter_name: QLineEdit = w.findChild(QLineEdit, "filter_name")  # 取得查詢頁「品名」篩選輸入框
        self.btn_search: QPushButton = w.findChild(QPushButton, "btn_search")  # 取得查詢頁「查詢」按鈕
        self.btn_show_all: QPushButton = w.findChild(QPushButton, "btn_show_all")  # 取得查詢頁「顯示全部」按鈕
        self.table_records: QTableWidget = w.findChild(QTableWidget, "table_records")  # 取得查詢交易紀錄結果表格

    def _init_tables(self):
        """初始化「新增記帳單」品項表與「查詢交易紀錄」結果表的欄位與列數"""
        self.table_items.setColumnCount(len(ITEM_COLUMNS))  # 設定品項表總欄數（共 10 欄）
        self.table_items.setHorizontalHeaderLabels(ITEM_HEADERS)  # 設定品項表上方欄位標題
        self.table_items.setRowCount(0)  # 先清空品項表既有列數
        self.add_item_row()  # 新增第 1 列空白品項輸入列
        self.add_item_row()  # 新增第 2 列空白品項輸入列

        self.table_records.setColumnCount(len(RECORD_HEADERS))  # 設定查詢結果表總欄數
        self.table_records.setHorizontalHeaderLabels(RECORD_HEADERS)  # 設定查詢結果表上方欄位標題
        self.table_records.setRowCount(0)  # 初始化查詢結果表為 0 列

    def _connect_signals(self):
        """連接各元件的訊號（事件）到對應的處理函式"""
        self.line_company_id.textChanged.connect(self.on_company_id_changed)  # 公司編號文字變動時，自動帶出公司名稱
        self.btn_add_row.clicked.connect(self.add_item_row)  # 按下「新增品項列」時，新增一列品項輸入
        self.btn_save.clicked.connect(self.save_entry)  # 按下「儲存」時，整理並儲存記帳單資料
        self.btn_search.clicked.connect(self.refresh_query_table)  # 按下「查詢」時，依篩選條件重新查詢表格
        self.btn_show_all.clicked.connect(self.reset_filter)  # 按下「顯示全部」時，清除篩選條件並顯示全部紀錄

    def on_company_id_changed(self, text: str):
        """當公司編號輸入框內容改變時，呼叫 database.get_company_name 帶出公司名稱"""
        cid = text.strip()  # 去除公司編號前後空白
        if not cid:  # 若輸入框為空
            self.label_company_name.setText("顯示公司名稱")  # 恢復預設提示文字
            return  # 提前結束此函式

        company_name = database.get_company_name(cid)  # 向 database 查詢該公司編號對應的公司名稱
        if company_name:  # 若有查到公司名稱
            self.label_company_name.setText(company_name)  # 顯示查到的公司名稱
        else:  # 若查無此公司編號
            self.label_company_name.setText("查無此公司（將以編號紀錄）")  # 顯示提示文字

    def add_item_row(self):
        """在品項明細表格新增一列輸入元件（品名選單、規格/數量/單價輸入框、唯讀金額、備註）"""
        row = self.table_items.rowCount()  # 取得目前列數，作為新列的索引
        self.table_items.insertRow(row)  # 在表格最下方插入一個空白列

        item_name_options = database.get_item_names()  # 向 database 取得品名下拉選單選項

        combo = QComboBox()  # 建立品名下拉選單元件
        combo.setEditable(True)  # 允許使用者從選單挑選，也可自行手動輸入品名
        combo.addItem("")  # 在選單最上方加入一個空白選項
        combo.addItems(item_name_options)  # 將品名選項加入下拉選單
        self.table_items.setCellWidget(row, 0, combo)  # 將品名選單放到該列的第 0 欄

        for col in [1, 2, 3, 4, 5, 6, 7, 9]:  # 針對外徑、厚度、角度、內徑、齒數、數量、單價、備註建立輸入框
            le = QLineEdit()  # 建立單行文字輸入框
            if col in [1, 2, 3, 4, 5, 6, 7]:  # 數值相關欄位（外徑～單價）
                le.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)  # 設為靠右垂直置中對齊
            if col in [6, 7]:  # 若是「數量（欄 6）」或「單價（欄 7）」
                le.textChanged.connect(lambda _, r=row: self.recalculate_row(r))  # 輸入變動時自動重算該列金額
            self.table_items.setCellWidget(row, col, le)  # 將輸入框放入該列對應欄位

        amount_item = QTableWidgetItem("0")  # 建立「金額（欄 8）」儲存格，初始值為 "0"
        amount_item.setFlags(amount_item.flags() & ~Qt.ItemFlag.ItemIsEditable)  # 移除可編輯旗標，設為唯讀
        amount_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)  # 設為靠右垂直置中
        self.table_items.setItem(row, 8, amount_item)  # 將唯讀金額儲存格放入該列第 8 欄

    @staticmethod
    def _to_number(text: str, dtype: type):
        """將輸入字串安全轉成 int 或 float；空字串或非數字則回傳 0 / 0.0"""
        t = text.strip()  # 去除字串前後空白
        if not t:  # 若為空字串
            return 0 if dtype is int else 0.0  # 依指定型別回傳預設零值
        try:
            if dtype is int:  # 若目標型別為 int
                return int(float(t))  # 先轉 float 再轉 int，避免 "10.0" 轉 int 報錯
            return float(t)  # 否則轉成 float
        except ValueError:  # 若無法轉成數字（例如輸入非數字字元）
            return 0 if dtype is int else 0.0  # 安全回傳預設零值

    def recalculate_row(self, row: int):
        """重新計算指定品項列的「金額」（數量 × 單價），並觸發整張單總金額更新"""
        qty_widget = self.table_items.cellWidget(row, 6)  # 取得該列「數量」輸入框
        price_widget = self.table_items.cellWidget(row, 7)  # 取得該列「單價」輸入框
        amount_item = self.table_items.item(row, 8)  # 取得該列「金額」儲存格
        if not (qty_widget and price_widget and amount_item):  # 若任一元件不存在
            return  # 提前結束避免出錯

        quantity = self._to_number(qty_widget.text(), int)  # 取得數量數值
        unit_price = self._to_number(price_widget.text(), int)  # 取得單價數值
        amount = int(round(quantity * unit_price))  # 計算單列金額（數量 × 單價）並四捨五入取整數
        amount_item.setText(str(amount))  # 更新該列「金額」顯示文字
        self.recalculate_grand_total()  # 同步更新整張記帳單的「總金額」

    def recalculate_grand_total(self):
        """加總所有品項列的「金額」，更新畫面下方的總金額顯示"""
        total = 0  # 初始化總金額累加器
        for r in range(self.table_items.rowCount()):  # 逐列走訪品項明細表格
            item = self.table_items.item(r, 8)  # 取得第 r 列的「金額」儲存格
            if item:  # 若儲存格存在
                total += self._to_number(item.text(), int)  # 累加該列金額
        self.label_grand_total.setText(str(total))  # 將加總結果顯示在底部「總金額」標籤

    def _get_cell_text(self, row: int, col: int) -> str:
        """取得品項表格中某一格的文字內容（相容 QComboBox、QLineEdit 與 QTableWidgetItem）"""
        widget = self.table_items.cellWidget(row, col)  # 先嘗試取得該格的 CellWidget
        if isinstance(widget, QComboBox):  # 若是下拉選單
            return widget.currentText().strip()  # 回傳目前選取或輸入的文字
        if isinstance(widget, QLineEdit):  # 若是單行輸入框
            return widget.text().strip()  # 回傳輸入框文字
        item = self.table_items.item(row, col)  # 否則嘗試取得一般儲存格項目
        return item.text().strip() if item else ""  # 有項目就回傳去空白文字，否則回傳空字串

    def save_entry(self):
        """按下「儲存」：驗證欄位、整理成一組紀錄、存入 database、更新查詢頁並清空表單"""
        company_id = self.line_company_id.text().strip()  # 讀取並清理「公司編號」
        company_name = self.label_company_name.text().strip()  # 讀取目前顯示的「公司名稱」
        yyyy = self.line_year.text().strip()  # 讀取「年」
        mm = self.line_month.text().strip().zfill(2)  # 讀取「月」並補零成兩位數（例如 "3" -> "03"）
        dd = self.line_day.text().strip().zfill(2)  # 讀取「日」並補零成兩位數

        if not company_id:  # 檢查是否漏填公司編號
            QMessageBox.warning(self.window, "欄位未完整", "請先輸入「公司編號」。")  # 跳出警告視窗
            return  # 中止儲存流程
        if not (yyyy.isdigit() and mm.isdigit() and dd.isdigit() and len(yyyy) == 4):  # 檢查年/月/日是否皆為數字且年份為 4 碼
            QMessageBox.warning(self.window, "日期格式錯誤", "請確認日期為 YYYY - MM - DD 數字格式。")  # 跳出格式錯誤提示
            return  # 中止儲存流程

        date_str = f"{yyyy}-{mm}-{dd}"  # 組合成標準日期字串 YYYY-MM-DD
        packed_items = []  # 建立清單，用來存放這張記帳單整理出的所有品項紀錄

        for r in range(self.table_items.rowCount()):  # 逐列讀取品項明細表格
            raw_vals = [self._get_cell_text(r, c) for c in range(len(ITEM_COLUMNS))]  # 依序抓出該列 10 個欄位的文字
            row_dict = dict(zip(ITEM_KEYS, raw_vals))  # 將欄位值配對成以屬性名稱為 key 的字典

            # 檢查是否有填寫任何實質欄位（排除自動算出的 amount），若整列全空則跳過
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
                continue  # 跳過空白列，不納入紀錄

            record = {  # 將日期、公司資訊與該列品項整理成一筆完整的交易紀錄字典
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
            packed_items.append(record)  # 將整理好的這筆紀錄加入 packed_items 清單

        if not packed_items:  # 若没有任何一列有填寫資料
            QMessageBox.warning(self.window, "無品項資料", "請至少填寫一列品項資訊再儲存。")  # 提醒使用者至少填一列
            return  # 中止儲存流程

        database.save_transaction_records(packed_items)  # 呼叫 database 模組將這組交易紀錄存入儲存區／資料庫
        self.receive_records_for_query(packed_items)  # 將這組紀錄丟給查詢交易紀錄流程並刷新顯示

        QMessageBox.information(self.window, "儲存成功", f"已整理 {len(packed_items)} 筆品項資訊並送入「查詢交易紀錄」。")  # 顯示儲存成功訊息
        self.clear_entry_form()  # 清空記帳單輸入區，準備輸入下一張單

    def clear_entry_form(self):
        """儲存完成後，清空公司編號、品項列輸入與總金額顯示"""
        self.line_company_id.clear()  # 清空公司編號輸入框
        self.label_company_name.setText("顯示公司名稱")  # 重設公司名稱標籤文字
        for r in range(self.table_items.rowCount()):  # 逐列清空品項明細表格
            for c in range(len(ITEM_COLUMNS)):  # 逐欄重設輸入元件
                w = self.table_items.cellWidget(r, c)  # 取得該格元件
                if isinstance(w, QComboBox):  # 若是品名下拉選單
                    w.setCurrentIndex(0)  # 切回第 0 個空白選項
                elif isinstance(w, QLineEdit):  # 若是文字輸入框
                    w.clear()  # 清空輸入內容
            amt_item = self.table_items.item(r, 8)  # 取得該列「金額」儲存格
            if amt_item:  # 若存在
                amt_item.setText("0")  # 重設為 "0"
        self.label_grand_total.setText("0")  # 重設整張單「總金額」為 "0"

    def receive_records_for_query(self, new_records: list[dict]):
        """接收從記帳單整理好的一組交易紀錄，並觸發查詢交易紀錄表格重新整理"""
        _ = new_records  # 保留傳入的紀錄清單參數，供後續若需做額外提示或跳轉分頁使用
        self.refresh_query_table()  # 重新查詢並更新「查詢交易紀錄」表格畫面

    def reset_filter(self):
        """清空查詢頁的所有篩選輸入框，並重新顯示全部紀錄"""
        self.filter_company.clear()  # 清空公司篩選條件
        self.filter_date.clear()  # 清空日期篩選條件
        self.filter_name.clear()  # 清空品名篩選條件
        self.refresh_query_table()  # 重新載入並顯示所有交易紀錄

    def refresh_query_table(self):
        """向 database.query_transaction_records 查詢符合條件的紀錄，並填入查詢結果表格"""
        records = database.query_transaction_records(  # 呼叫 database 依目前篩選框條件查詢紀錄
            company_keyword=self.filter_company.text(),
            date_keyword=self.filter_date.text(),
            item_name_keyword=self.filter_name.text(),
        )

        row_keys = ["date", "company_id", "company_name"] + ITEM_KEYS  # 定義每一列要填入表格的欄位順序
        self.table_records.setRowCount(len(records))  # 依查詢到的筆數設定表格列數
        for r_idx, rec in enumerate(records):  # 逐筆交易紀錄填入表格
            for c_idx, key in enumerate(row_keys):  # 逐欄填入對應欄位值
                val = rec.get(key, "")  # 取出欄位值，若無則用空字串
                item = QTableWidgetItem("" if val is None else str(val))  # 轉成 QTableWidgetItem（None 轉空字串）
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)  # 查詢結果設為唯讀，避免誤改
                self.table_records.setItem(r_idx, c_idx, item)  # 將儲存格放入查詢表格


def build_fallback_ui() -> QMainWindow:
    """當尚未建立 accounting.ui 時使用的備用視窗，方便直接測試程式"""
    win = QMainWindow()  # 建立主視窗
    win.setWindowTitle("五金記帳系統（PyQt6 備用介面）")  # 設定視窗標題
    win.resize(1100, 650)  # 設定視窗寬高

    tabs = QTabWidget()  # 建立分頁元件
    tabs.setObjectName("tabWidget")  # 設定 objectName，讓控制器能找到
    win.setCentralWidget(tabs)  # 將分頁元件設為視窗中央元件

    tab1 = QWidget()  # 建立第 1 個分頁容器（新增記帳單）
    t1_layout = QVBoxLayout(tab1)  # 採用垂直排版

    top = QHBoxLayout()  # 建立表頭水平排版列
    le_cid = QLineEdit()  # 建立公司編號輸入框
    le_cid.setObjectName("lineEdit_company_id")  # 設定 objectName
    le_cid.setPlaceholderText("公司編號")  # 設定提示文字
    lbl_cname = QLabel("顯示公司名稱")  # 建立公司名稱顯示標籤
    lbl_cname.setObjectName("label_company_name")  # 設定 objectName

    le_y = QLineEdit("2026")  # 建立年份輸入框並預設 2026
    le_y.setObjectName("lineEdit_year")  # 設定 objectName
    le_y.setMaximumWidth(60)  # 限制寬度
    le_m = QLineEdit("12")  # 建立月份輸入框並預設 12
    le_m.setObjectName("lineEdit_month")  # 設定 objectName
    le_m.setMaximumWidth(40)  # 限制寬度
    le_d = QLineEdit("06")  # 建立日期輸入框並預設 06
    le_d.setObjectName("lineEdit_day")  # 設定 objectName
    le_d.setMaximumWidth(40)  # 限制寬度

    top.addWidget(QLabel("公司編號："))  # 加入「公司編號：」文字標籤
    top.addWidget(le_cid)  # 加入公司編號輸入框
    top.addWidget(lbl_cname)  # 加入公司名稱標籤
    top.addSpacing(20)  # 加入水平間距
    top.addWidget(QLabel("日期："))  # 加入「日期：」文字標籤
    top.addWidget(le_y)  # 加入年輸入框
    top.addWidget(QLabel("-"))  # 加入分隔符號 '-'
    top.addWidget(le_m)  # 加入月輸入框
    top.addWidget(QLabel("-"))  # 加入分隔符號 '-'
    top.addWidget(le_d)  # 加入日輸入框
    top.addStretch()  # 右側留白撐開
    t1_layout.addLayout(top)  # 將表頭列加入第 1 分頁

    btn_add = QPushButton("+ 新增品項列")  # 建立新增品項列按鈕
    btn_add.setObjectName("btn_add_row")  # 設定 objectName
    t1_layout.addWidget(btn_add, alignment=Qt.AlignmentFlag.AlignLeft)  # 靠左放入第 1 分頁

    tbl_items = QTableWidget()  # 建立品項明細表格
    tbl_items.setObjectName("table_items")  # 設定 objectName
    t1_layout.addWidget(tbl_items)  # 加入第 1 分頁

    bot = QHBoxLayout()  # 建立底部水平排版列
    lbl_total = QLabel("0")  # 建立總金額顯示標籤
    lbl_total.setObjectName("label_grand_total")  # 設定 objectName
    btn_save = QPushButton("儲存")  # 建立儲存按鈕
    btn_save.setObjectName("btn_save")  # 設定 objectName
    bot.addWidget(QLabel("總金額："))  # 加入「總金額：」標籤
    bot.addWidget(lbl_total)  # 加入總金額數值標籤
    bot.addStretch()  # 中間留白撐開
    bot.addWidget(btn_save)  # 將儲存按鈕放右下角
    t1_layout.addLayout(bot)  # 將底部列加入第 1 分頁

    tab2 = QWidget()  # 建立第 2 個分頁容器（查詢交易紀錄）
    t2_layout = QVBoxLayout(tab2)  # 採用垂直排版
    f_bar = QHBoxLayout()  # 建立篩選條件水平列
    f_cid = QLineEdit()  # 建立公司篩選輸入框
    f_cid.setObjectName("filter_company")  # 設定 objectName
    f_cid.setPlaceholderText("公司編號/名稱")  # 設定提示文字
    f_dt = QLineEdit()  # 建立日期篩選輸入框
    f_dt.setObjectName("filter_date")  # 設定 objectName
    f_dt.setPlaceholderText("YYYY-MM-DD")  # 設定提示文字
    f_nm = QLineEdit()  # 建立品名篩選輸入框
    f_nm.setObjectName("filter_name")  # 設定 objectName
    f_nm.setPlaceholderText("品名")  # 設定提示文字
    b_q = QPushButton("查詢")  # 建立查詢按鈕
    b_q.setObjectName("btn_search")  # 設定 objectName
    b_all = QPushButton("顯示全部")  # 建立顯示全部按鈕
    b_all.setObjectName("btn_show_all")  # 設定 objectName

    for w_item in [QLabel("公司："), f_cid, QLabel("日期："), f_dt, QLabel("品名："), f_nm, b_q, b_all]:  # 依序加入篩選列元件
        f_bar.addWidget(w_item)  # 放入水平列
    t2_layout.addLayout(f_bar)  # 將篩選列加入第 2 分頁

    tbl_rec = QTableWidget()  # 建立查詢交易紀錄表格
    tbl_rec.setObjectName("table_records")  # 設定 objectName
    t2_layout.addWidget(tbl_rec)  # 加入第 2 分頁

    tabs.addTab(tab1, "新增記帳單")  # 加入分頁 1
    tabs.addTab(tab2, "查詢交易紀錄")  # 加入分頁 2
    tabs.addTab(QWidget(), "修改交易紀錄")  # 加入分頁 3 佔位
    tabs.addTab(QWidget(), "新增/修改公司")  # 加入分頁 4 佔位
    return win  # 回傳建立好的備用視窗


def main():
    """程式進入點：建立 QApplication、載入 .ui 或備用介面、啟動控制器"""
    app = QApplication(sys.argv)  # 建立 PyQt6 應用程式實例
    ui_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "accounting.ui")  # 組合 accounting.ui 的完整路徑

    if os.path.exists(ui_path):  # 若同資料夾存在 accounting.ui
        window = QMainWindow()  # 建立主視窗容器
        uic.loadUi(ui_path, window)  # 載入 Qt Designer 設計的介面到主視窗
    else:  # 若尚未建立 accounting.ui
        window = build_fallback_ui()  # 使用備用介面視窗

    _controller = AccountingController(window)  # 建立控制器並綁定視窗邏輯
    window.show()  # 顯示主視窗
    sys.exit(app.exec())  # 啟動事件迴圈並在關閉視窗後結束程式


if __name__ == "__main__":  # 當直接執行此檔案時
    main()  # 呼叫 main() 啟動程式
