import sys
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QTableWidgetItem, 
    QPushButton, QHBoxLayout, QWidget, QMessageBox
)
from PyQt5 import uic

class MainApp(QMainWindow):
    def __init__(self):
        super().__init__()
        # 載入您的 UI 介面檔案
        uic.loadUi("userinterface.ui", self)
        
        # 假設您在 Qt Designer 裡的表格物件名稱叫 tableWidget
        # 初始先預留 0 列或 1 列，並為第一列加上刪除按鈕
        self.tableWidget.setRowCount(0)
        
        # 綁立下方「新增」按鈕的點擊事件
        # 假設您下方的新增按鈕 objectName 叫做 btn_add_item
        # 假設下方輸入品名的打字區叫 input_item_name
        self.btn_add_item.clicked.connect(self.add_row_to_table)

    def add_row_to_table(self):
        """點擊新增按鈕後執行：讀取下方輸入框並在表格下方插入新的一列"""
        # 1. 取得目前表格總列數
        current_row_count = self.tableWidget.rowCount()
        
        # 2. 在表格最下方插入新的一列
        self.tableWidget.insertRow(current_row_count)
        
        # 3. 模擬從下方輸入框取得資料（您可以換成您實際的 lineEdit 物件）
        item_name = "新商品項目"  # 範例文字，可改為 self.input_item_name.text()
        spec_ext = "2.5"        # 外徑
        price = "2450"          # 單價
        
        # 4. 將資料填入新列的各個儲存格中
        self.tableWidget.setItem(current_row_count, 0, QTableWidgetItem(item_name))
        self.tableWidget.setItem(current_row_count, 1, QTableWidgetItem(spec_ext))
        self.tableWidget.setItem(current_row_count, 6, QTableWidgetItem(price))
        self.tableWidget.setItem(current_row_count, 8, QTableWidgetItem(price)) # 總額
        
        # 5. 【關鍵】在該列的最後一欄（假設是第 9 欄）放入「垃圾桶刪除按鈕」
        self.add_delete_button(current_row_count)
        
        # 清空下方輸入框（如果有的話）
        # self.input_item_name.clear()

    def add_delete_button(self, row_idx):
        """在指定列的最後一欄建立並放入垃圾桶按鈕"""
        # 建立一個容器 widget 裝按鈕，讓排版置中好看
        widget = QWidget()
        layout = QHBoxLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0) # 消除邊距
        
        # 建立垃圾桶按鈕（也可以用字元 "🗑" 或圖示）
        btn_delete = QPushButton("🗑 刪除")
        btn_delete.setStyleSheet("background-color: #dc3545; color: white; border-radius: 3px; padding: 2px;")
        
        # 【關鍵技巧】使用 lambda 綁定點擊事件，並精準傳入當前是哪一列 (r=row_idx)
        btn_delete.clicked.connect(lambda checked, r=row_idx: self.delete_table_row(r))
        
        layout.addWidget(btn_delete)
        
        # 將按鈕放入表格的最後一欄（假設總共 10 欄，索引為 9）
        self.tableWidget.setCellWidget(row_idx, 9, widget)

    def delete_table_row(self, row_idx):
        """點擊垃圾桶後，刪除對應的那一列"""
        # 移除該列
        self.tableWidget.removeRow(row_idx)
        
        # 重新整理表格中所有垃圾桶按鈕的連結索引（非常重要！否則刪除中間列後索引會跑掉）
        self.refresh_table_buttons()

    def refresh_table_buttons(self):
        """更新整張表格的刪除按鈕索引，確保刪除時不會對錯行"""
        for row in range(self.tableWidget.rowCount()):
            # 重新建立該列的刪除按鈕並綁定正確的新 row 索引
            widget = QWidget()
            layout = QHBoxLayout(widget)
            layout.setContentsMargins(0, 0, 0, 0)
            
            btn_delete = QPushButton("🗑 刪除")
            btn_delete.setStyleSheet("background-color: #dc3545; color: white; border-radius: 3px; padding: 2px;")
            btn_delete.clicked.connect(lambda checked, r=row: self.delete_table_row(r))
            
            layout.addWidget(btn_delete)
            self.tableWidget.setCellWidget(row, 9, widget)

if __name__ == '__main__':
    app = QApplication(sys.argv)
    window = MainApp()
    window.show()
    sys.exit(app.exec_())