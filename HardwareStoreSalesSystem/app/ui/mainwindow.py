from PyQt6 import uic
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QFrame, QMainWindow, QScrollArea
from app.paths import ui_path
from app.ui.company_page import CompanyPage
from app.ui.add_page import AddPage
from app.ui.search_page import SearchPage
from app.ui.scaling import ProportionalScaler


class MyApp(QMainWindow):
    """
    主視窗：載入 .ui，建立三個分頁物件，並負責分頁之間的互相通知。
    每個分頁只管自己那一頁；「A 頁做完事要讓 B 頁更新」這種跨頁的事在這裡接。
    """

    def __init__(self):
        print('mainwindow.py MyApp.__init__()')
        super().__init__()  # 呼叫 QMainWindow 父類別建構子
        uic.loadUi(ui_path("userinterface.ui"), self)  # 載入 Qt Designer 設計的介面到目前主視窗
        # loadUi 之後，.ui 裡每個元件都會變成 self.objectName，例如分頁元件是 self.mainpage
        self.setWindowTitle("五金行銷貨系統")   # 視窗最上面那條顯示的名字
        
        # 一定要存成 self.xxx，不然函式結束後物件會被 Python 回收，按鈕就沒反應了。
        # 查詢頁先建，因為另外兩頁都要通知它
        self.searchpage = SearchPage(self)
        # 新增估價單之後 → 第 2 頁的交易紀錄重新查詢
        self.addpage = AddPage(self, on_quote_saved=self.searchpage.refresh_query_table)
        # 第 2 頁已經沒有公司下拉選單，公司資料變了不用通知別頁
        self.companypage = CompanyPage(self)

        # 放在建好分頁之後：分頁可能會調整元件大小（例如查詢頁會把表格拉高）
        self._fit_to_screen()

    def _fit_to_screen(self):
        """
        讓畫面跟著視窗大小等比例縮放，Windows 顯示比例 150%、200% 時也看得到每個角落。

        問題：.ui 裡分頁內的元件是用固定座標擺的，視窗拉大拉小元件都不會動；
            Windows 調成 200% 時，PyQt 會把整個畫面放大兩倍，螢幕放不下，角落就跑出去了。
        做法：
            1. ProportionalScaler（app/ui/scaling.py）：分頁大小一變，就把每個元件的位置、大小、
               字體、表格欄寬列高照比例重算。最小縮到原本的一半
            2. 整個畫面包進捲動區（QScrollArea），視窗比「一半大小」還小的時候出現捲軸
            3. 視窗開啟時，原本的大小放得下就用原本的，放不下就直接最大化（內容會自動縮小塞進去）
        """
        print('mainwindow.py MyApp._fit_to_screen()')
        # 1. 等比例縮放（一定要存成 self.scaler，不然會被回收）。
        #    要放在建好分頁之後，記下的才是分頁調整過的位置大小
        self.scaler = ProportionalScaler(self.mainpage, min_scale=0.5)

        # 2. 把原本的中央元件拿出來，放進捲動區，再把捲動區設成新的中央元件
        content = self.takeCentralWidget()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)          # 視窗比內容大時，內容跟著撐滿
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(content)
        self.setCentralWidget(scroll)

        # 3. 視窗大小配合螢幕（availableGeometry 是扣掉工作列之後的可用範圍，已經算進顯示比例）
        available = self.screen().availableGeometry()
        title_bar = 40   # 標題列的高度不算在視窗大小裡，預留一點
        if self.width() <= available.width() and self.height() + title_bar <= available.height():
            self.move(available.center() - self.rect().center())   # 放得下：置中
        else:
            self.setWindowState(Qt.WindowState.WindowMaximized)    # 放不下：最大化
