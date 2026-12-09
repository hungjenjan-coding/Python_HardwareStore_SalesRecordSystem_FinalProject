"""
提示訊息選項展示（獨立執行，不依賴專案其他檔案）
執行：python notify_demo.py

按鈕說明：
    1. 狀態列文字      -> 顯示在視窗最下方，幾秒後自動消失，最安靜
    2. 小提示 (toast)  -> 畫面底部浮出一條文字，時間到自動隱藏
    3. 游標提示        -> 滑鼠旁邊跳出提示，類似 tooltip
    4. QMessageBox 通知 -> 會彈出視窗，要按確定才關閉（最吵，作為對照）
    5. QMessageBox 確認 -> 刪除類操作的確認框，建議保留
"""
import sys

from PyQt6.QtCore import QTimer, Qt
from PyQt6.QtGui import QCursor
from PyQt6.QtWidgets import (
    QApplication,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QToolTip,
    QVBoxLayout,
    QWidget,
)


class DemoWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("提示訊息選項展示")
        self.resize(420, 300)

        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)

        # 按鈕 1：狀態列
        btn_status = QPushButton("1. 狀態列文字（3 秒）")
        btn_status.clicked.connect(self.show_status)
        layout.addWidget(btn_status)

        # 按鈕 2：小提示 toast
        btn_toast = QPushButton("2. 小提示 toast（2 秒）")
        btn_toast.clicked.connect(self.show_toast)
        layout.addWidget(btn_toast)

        # 按鈕 3：游標提示
        btn_tip = QPushButton("3. 游標提示（滑鼠旁）")
        btn_tip.clicked.connect(self.show_tooltip)
        layout.addWidget(btn_tip)

        # 按鈕 4：一般 MessageBox（對照）
        btn_msg = QPushButton("4. QMessageBox 通知（對照，最吵）")
        btn_msg.clicked.connect(self.show_messagebox)
        layout.addWidget(btn_msg)

        # 按鈕 5：確認框
        btn_confirm = QPushButton("5. QMessageBox 確認（如刪除）")
        btn_confirm.clicked.connect(self.show_confirm)
        layout.addWidget(btn_confirm)

        # 小提示用的 QLabel，平常隱藏
        self.lbl_toast = QLabel("")
        self.lbl_toast.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_toast.setStyleSheet(
            "background-color: rgba(40, 40, 40, 200);"
            "color: white; padding: 8px; border-radius: 6px;"
        )
        self.lbl_toast.hide()
        layout.addWidget(self.lbl_toast)

        self.statusBar()  # 建立狀態列

    # ---- 1. 狀態列 ----
    def show_status(self):
        self.statusBar().showMessage("已儲存（狀態列訊息）", 3000)

    # ---- 2. 小提示 toast ----
    def show_toast(self):
        self.lbl_toast.setText("已儲存（小提示）")
        self.lbl_toast.show()
        QTimer.singleShot(2000, self.lbl_toast.hide)

    # ---- 3. 游標提示 ----
    def show_tooltip(self):
        QToolTip.showText(QCursor.pos(), "已儲存（游標提示）", self, self.rect(), 2000)

    # ---- 4. 一般訊息框 ----
    def show_messagebox(self):
        QMessageBox.information(self, "通知", "已儲存（訊息框，需要按確定）")

    # ---- 5. 確認框 ----
    def show_confirm(self):
        reply = QMessageBox.question(
            self,
            "確認刪除",
            "確定要刪除這筆資料嗎？此操作無法復原。",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.statusBar().showMessage("已刪除", 3000)
        else:
            self.statusBar().showMessage("已取消刪除", 3000)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyleSheet("QToolTip { font-size: 20pt; padding: 10px; }")  # 放大游標提示
    window = DemoWindow()
    window.show()
    sys.exit(app.exec())
