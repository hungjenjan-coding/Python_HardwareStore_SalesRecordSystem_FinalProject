from PyQt6 import uic
from PyQt6.QtWidgets import QMainWindow
from app.paths import UI_DIR
from app.ui.company_page import CompanyPage
from app.ui.add_page import AddPage
from app.ui.search_page import SearchPage


class MyApp(QMainWindow):
    def __init__(self):
        """主視窗初始化：載入 .ui 介面、綁定元件、建立表格、連接事件訊號並載入初始查詢資料"""
        super().__init__()  # 呼叫 QMainWindow 父類別建構子
        uic.loadUi(UI_DIR, self)  # 載入 Qt Designer 設計的介面到目前主視窗

        self.companypage = CompanyPage(self)
        self.addpage = AddPage(self)
        self.searchpage = SearchPage(self)

        