"""
「加工 / 庫存」：每個品項賣出去的是加工還是庫存，給之後的數據分析用。

這個檔案放兩頁共用的東西：
    SourceDialog / ask_sources  新增頁按「儲存」後跳出的視窗，一次列出所有品項，每列一個下拉選單
    needs_source               哪些品項要問（稅金、運費不用問，存 None）
    source_to_text / text_to_source  資料庫的值（"加工" / "庫存" / None）↔ 畫面上的文字（None 顯示「不算」）
搜尋頁修改單子時，表格最後一欄也是用同一組文字的下拉選單。
"""

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QHeaderView,
    QLabel,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from app import database as db

NO_SOURCE_TEXT = "不算"   # 資料庫存 None（NULL）的時候，畫面上顯示的字
SOURCE_TEXTS = [db.SOURCE_PROCESS, db.SOURCE_STOCK, NO_SOURCE_TEXT]   # 下拉選單的選項

# 品名含這些字就不用問（稅金、運費），直接存 None
SKIP_WORDS = ("稅", "運費")

# 跟 .ui 裡表格一樣的字型、標題顏色
DIALOG_STYLE = """
QWidget { font-size: 22px; font-family: "Microsoft JhengHei"; }
QHeaderView::section {
    font-size: 22px;
    font-weight: bold;
    background-color: #575785;
    color: white;
    padding: 6px;
}
QPushButton { min-width: 140px; min-height: 44px; }
"""


def needs_source(item_name):
    """這個品項要不要標記加工 / 庫存（稅金、運費不用）"""
    print('source_dialog.py needs_source()')
    return not any(word in item_name for word in SKIP_WORDS)


def source_to_text(source):
    """資料庫的值 → 下拉選單的文字：None 顯示「不算」"""
    print('source_dialog.py source_to_text()')
    return NO_SOURCE_TEXT if source is None else source


def text_to_source(text):
    """下拉選單的文字 → 資料庫的值：「不算」存 None"""
    print('source_dialog.py text_to_source()')
    return None if text == NO_SOURCE_TEXT else text


def default_source(item_name):
    """視窗的預設值：同一個品名上次選的；從來沒選過就是庫存"""
    print('source_dialog.py default_source()')
    return db.get_last_source(item_name) or db.SOURCE_STOCK


class SourceDialog(QDialog):
    """
    一個視窗列出所有要問的品項：品名、數量、單價，最後一欄是下拉選單（加工 / 庫存 / 不算）。
    按「確定儲存」→ exec() 回傳 Accepted；按「取消」→ Rejected。
    """

    def __init__(self, parent, items):
        """items：要問的 Item list（已經濾掉稅金、運費）"""
        print('source_dialog.py SourceDialog.__init__()')
        super().__init__(parent)
        self.setWindowTitle("標記加工 / 庫存")
        self.setStyleSheet(DIALOG_STYLE)
        self.resize(760, 480)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("請確認每一項是加工還是庫存（稅金、運費已自動跳過）"))

        self.table = QTableWidget(len(items), 4)
        self.table.setHorizontalHeaderLabels(["品名", "數量", "單價", "分類"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(43)   # 跟 .ui 的表格列高一樣

        self.items = items
        self.combos = []   # 跟 items 一樣的順序
        for row, item in enumerate(items):
            for col, value in enumerate([item.item_name, item.quantity, item.unit_price]):
                cell = QTableWidgetItem(str(value))
                cell.setFlags(Qt.ItemFlag.ItemIsEnabled)   # 只能看不能改
                cell.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.table.setItem(row, col, cell)
            combo = QComboBox()
            combo.addItems(SOURCE_TEXTS)
            combo.setCurrentText(default_source(item.item_name))
            self.table.setCellWidget(row, 3, combo)
            self.combos.append(combo)
        layout.addWidget(self.table)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok
                                   | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("確定儲存")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("取消")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def apply_choices(self):
        """把每個下拉選單選的結果寫回 item.source"""
        print('source_dialog.py SourceDialog.apply_choices()')
        for item, combo in zip(self.items, self.combos):
            item.source = text_to_source(combo.currentText())


def ask_sources(parent, items):
    """
    跳出視窗讓使用者標記每一項是加工還是庫存，結果直接寫進每個 item.source。
    稅金、運費不會出現在視窗裡，source 設成 None。
    輸出: True = 按了確定；False = 按了取消（items 的 source 不會被改）
    """
    print('source_dialog.py ask_sources()')
    asked = [item for item in items if needs_source(item.item_name)]
    if asked:
        dialog = SourceDialog(parent, asked)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return False
        dialog.apply_choices()
    for item in items:
        if not needs_source(item.item_name):
            item.source = None
    return True
