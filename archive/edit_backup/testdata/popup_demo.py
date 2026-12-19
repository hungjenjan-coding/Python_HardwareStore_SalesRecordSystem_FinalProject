"""
「加工 / 庫存」選擇視窗的選項展示（獨立執行，不依賴專案其他檔案）
執行：python popup_demo.py

情境：新增頁按下「儲存」之後，跳出視窗讓使用者標記每一項是加工還是庫存。
稅、運費這種顯然都不是的品項自動跳過，不會出現在視窗裡。

按鈕說明：
    1. 逐項詢問          -> 一項跳一個視窗，按「加工 / 庫存 / 不算」（最原始的想法）
    2. 一個視窗 + 圓鈕    -> 所有品項列在同一個視窗，每列三個圓鈕，上面有「全部加工 / 全部庫存」
    3. 一個視窗 + 下拉選單 -> 用表格顯示，最後一欄是下拉選單，品項多的時候比較省空間
    4. 一個視窗 + 勾選框   -> 打勾 = 加工，沒勾 = 庫存（最快，但沒有「不算」）

共同的設計：
    - 預設值用「同一個品名上次選的結果」（這裡用 LAST_CHOICE 假裝），沒選過就是庫存
    - 按取消 = 這次不儲存，回到新增頁繼續改
"""
import sys

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QRadioButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

PROCESS = "加工"
STOCK = "庫存"
NONE = "不算"
CHOICES = [PROCESS, STOCK, NONE]

# 品名含這些字就自動跳過（稅、運費）
SKIP_WORDS = ("稅", "運費")

# 假的「上次選的結果」：實際做的時候從資料庫查這個品名最近一次的標記
LAST_CHOICE = {"磨利": PROCESS, "焊刃側銑刀": PROCESS}

# 假的一張銷貨單：(品名, 數量, 單價)
SAMPLE_ITEMS = [
    ("高速鋼鋸片", 2, 1500),
    ("磨利", 5, 200),
    ("立銑刀", 1, 800),
    ("焊刃側銑刀", 3, 650),
    ("運費", 1, 100),
    ("稅金", 1, 260),
]


def is_skipped(name):
    """稅、運費這種不用問的品項"""
    return any(word in name for word in SKIP_WORDS)


def default_choice(name):
    """預設值：上次選的，沒選過就是庫存"""
    return LAST_CHOICE.get(name, STOCK)


# ============================================================
# 1. 逐項詢問
# ============================================================

def ask_one_by_one(parent, items):
    """
    一項跳一個 QMessageBox。
    輸出: {品名: 選擇} 的 dict；中途按取消回傳 None
    """
    result = {}
    asked = [item for item in items if not is_skipped(item[0])]
    for i, (name, qty, price) in enumerate(asked, start=1):
        box = QMessageBox(parent)
        box.setWindowTitle(f"第 {i} / {len(asked)} 項")
        box.setText(f"{name}　　數量 {qty}　　單價 {price}\n\n這一項算加工還是庫存？")
        buttons = {}
        for choice in CHOICES:
            buttons[choice] = box.addButton(choice, QMessageBox.ButtonRole.AcceptRole)
        cancel = box.addButton("取消儲存", QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(buttons[default_choice(name)])  # 按 Enter = 預設值
        box.exec()
        if box.clickedButton() is cancel:
            return None
        for choice, button in buttons.items():
            if box.clickedButton() is button:
                result[name] = choice
    return result


# ============================================================
# 2. 一個視窗 + 圓鈕
# ============================================================

class RadioDialog(QDialog):
    def __init__(self, parent, items):
        super().__init__(parent)
        self.setWindowTitle("標記加工 / 庫存")
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("請確認每一項是加工還是庫存（稅、運費已自動跳過）"))

        # 上面的「全部…」按鈕
        top = QHBoxLayout()
        for choice in (PROCESS, STOCK):
            button = QPushButton(f"全部{choice}")
            button.clicked.connect(lambda checked, c=choice: self.set_all(c))
            top.addWidget(button)
        top.addStretch()
        layout.addLayout(top)

        # 每一列：品名、數量、單價、三個圓鈕
        grid = QGridLayout()
        for col, title in enumerate(["品名", "數量", "單價"] + CHOICES):
            header = QLabel(title)
            header.setStyleSheet("font-weight: bold;")
            grid.addWidget(header, 0, col)

        self.groups = {}   # {品名: QButtonGroup}
        row = 1
        for name, qty, price in items:
            if is_skipped(name):
                continue
            grid.addWidget(QLabel(name), row, 0)
            grid.addWidget(QLabel(str(qty)), row, 1)
            grid.addWidget(QLabel(str(price)), row, 2)
            # 同一列的三個圓鈕放進同一個 QButtonGroup，才會三選一
            group = QButtonGroup(self)
            for col, choice in enumerate(CHOICES, start=3):
                radio = QRadioButton()
                radio.setProperty("choice", choice)
                radio.setChecked(choice == default_choice(name))
                group.addButton(radio)
                grid.addWidget(radio, row, col, Qt.AlignmentFlag.AlignCenter)
            self.groups[name] = group
            row += 1
        layout.addLayout(grid)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok
                                   | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("確定儲存")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("取消")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def set_all(self, choice):
        for group in self.groups.values():
            for radio in group.buttons():
                if radio.property("choice") == choice:
                    radio.setChecked(True)

    def result_dict(self):
        return {name: group.checkedButton().property("choice")
                for name, group in self.groups.items()}


# ============================================================
# 3. 一個視窗 + 下拉選單
# ============================================================

class ComboDialog(QDialog):
    def __init__(self, parent, items):
        super().__init__(parent)
        self.setWindowTitle("標記加工 / 庫存")
        self.resize(520, 320)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("請確認每一項是加工還是庫存（稅、運費已自動跳過）"))

        asked = [item for item in items if not is_skipped(item[0])]
        self.table = QTableWidget(len(asked), 4)
        self.table.setHorizontalHeaderLabels(["品名", "數量", "單價", "分類"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().hide()
        self.combos = {}
        for row, (name, qty, price) in enumerate(asked):
            for col, value in enumerate([name, qty, price]):
                cell = QTableWidgetItem(str(value))
                cell.setFlags(Qt.ItemFlag.ItemIsEnabled)   # 只能看不能改
                self.table.setItem(row, col, cell)
            combo = QComboBox()
            combo.addItems(CHOICES)
            combo.setCurrentText(default_choice(name))
            self.table.setCellWidget(row, 3, combo)
            self.combos[name] = combo
        layout.addWidget(self.table)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok
                                   | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("確定儲存")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("取消")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def result_dict(self):
        return {name: combo.currentText() for name, combo in self.combos.items()}


# ============================================================
# 4. 一個視窗 + 勾選框
# ============================================================

class CheckDialog(QDialog):
    def __init__(self, parent, items):
        super().__init__(parent)
        self.setWindowTitle("標記加工 / 庫存")
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("有打勾的是加工，沒打勾的是庫存（稅、運費已自動跳過）"))

        self.checks = {}
        for name, qty, price in items:
            if is_skipped(name):
                continue
            check = QCheckBox(f"{name}　　數量 {qty}　　單價 {price}")
            check.setChecked(default_choice(name) == PROCESS)
            layout.addWidget(check)
            self.checks[name] = check

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok
                                   | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("確定儲存")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("取消")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def result_dict(self):
        return {name: PROCESS if check.isChecked() else STOCK
                for name, check in self.checks.items()}


# ============================================================
# 展示用主視窗
# ============================================================

class DemoWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("加工 / 庫存 選擇視窗展示")
        self.resize(460, 360)

        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)

        layout.addWidget(QLabel("假的銷貨單：" + "、".join(name for name, _, _ in SAMPLE_ITEMS)))

        demos = [
            ("1. 逐項詢問（一項一個視窗）", self.demo_one_by_one),
            ("2. 一個視窗 + 圓鈕", lambda: self.demo_dialog(RadioDialog)),
            ("3. 一個視窗 + 下拉選單", lambda: self.demo_dialog(ComboDialog)),
            ("4. 一個視窗 + 勾選框（沒有「不算」）", lambda: self.demo_dialog(CheckDialog)),
        ]
        for text, slot in demos:
            button = QPushButton(text)
            button.clicked.connect(slot)
            layout.addWidget(button)

        self.lbl_result = QLabel("選完的結果會顯示在這裡")
        self.lbl_result.setWordWrap(True)
        layout.addWidget(self.lbl_result)
        layout.addStretch()

    def demo_one_by_one(self):
        self.show_result(ask_one_by_one(self, SAMPLE_ITEMS))

    def demo_dialog(self, dialog_class):
        dialog = dialog_class(self, SAMPLE_ITEMS)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.show_result(dialog.result_dict())
        else:
            self.show_result(None)

    def show_result(self, result):
        if result is None:
            self.lbl_result.setText("按了取消 → 不儲存，回到新增頁")
            return
        lines = [f"{name}：{choice}" for name, choice in result.items()]
        lines += [f"{name}：不算（自動跳過）" for name, _, _ in SAMPLE_ITEMS if is_skipped(name)]
        self.lbl_result.setText("要存進資料庫的結果：\n" + "\n".join(lines))


if __name__ == "__main__":
    app = QApplication(sys.argv)
    font = app.font()
    font.setPointSize(14)   # 字放大一點，比較好看清楚
    app.setFont(font)
    window = DemoWindow()
    window.show()
    sys.exit(app.exec())
