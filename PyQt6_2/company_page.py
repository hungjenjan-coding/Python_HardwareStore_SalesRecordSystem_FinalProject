"""
PyQt6_2：第 3 頁「新增/修改/刪除公司資料」的程式

畫面是組員用 Qt Designer 畫好的 HardwareStoreSalesSystem/app/ui/userinterface.ui，
這個檔案不畫畫面，只負責「按了會做什麼」：用元件的名字找到元件，再把按鈕接到函式。

畫面分左右兩塊：
    左邊「新增公司資料」
        填公司編號、名稱、地址、郵遞區號 → 按「新增公司」→ 存進資料庫
    右邊「查詢/刪除公司資料」
        填公司編號 → 按「查詢」（或按 Enter）→ 名稱、地址、郵遞區號填進下面三格
        改下面三格 → 按「修改客戶資料」→ 存回資料庫
        按「清除客戶資料」→ 確認後刪掉這家公司
            （已經有銷貨單的公司不能刪，資料庫會擋下來，避免會計資料憑空消失）

用到的 .ui 元件名稱（跟組員整理的「使用者介面變數名.pdf」第 3 頁一樣）：
    左邊：addcompanyID_lineedit、addcompanyname_lineedit、addcompanylocation_lineedit、
          addcompanypostcode_lineedit、addcompany_pushbutton
    右邊：searchcompanyID_lineedit、searchcompany_pushbutton、
          editcompanyname_lineedit、editcompanylocation_lineedit、editcompanypostcode_lineedit、
          editcompany_pushbutton、deletecompany_pushbutton

還沒做：結算日期（PDF 上的 settle_lineedit、settle_radiobutton，以及右邊的 _2）。
    現在的 .ui 還沒有這些元件，資料庫的 companies 表、models.py 的 Company 也還沒有這個欄位，
    等組員加好之後，再照下面「新增公司」「修改」的寫法多接一格就好。

整合進主視窗時：
    在 MyApp.__init__ 的最後加
        self.company_page = CompanyPage(self, on_companies_changed=self.transaction_page.reload_companies)
    on_companies_changed 是「公司資料變了之後要呼叫的函式」，
    用來讓第 2 頁的公司下拉選單也更新；不需要的話可以不給。
    一定要存成 self.xxx，不然函式結束後物件會被 Python 回收，按鈕就沒反應了。

單獨執行（在專案根目錄）：
    python PyQt6_2/company_page.py

------------------------------------------------------------
PyQt 基本觀念（詳細說明見 b.py 最上面）
------------------------------------------------------------
    findChild(元件種類, "名字")  從 .ui 找出元件，名字要跟 Qt Designer 的 objectName 一樣
    訊號.connect(函式)          使用者做了動作（例如按按鈕 = clicked）就呼叫那個函式
"""

import os
import sys

from PyQt6 import uic
from PyQt6.QtWidgets import (
    QApplication, QLineEdit, QMainWindow, QMessageBox, QPushButton, QTabWidget, QWidget,
)

# ---------- 讓 Python 找得到組長整合好的 app/ 資料夾 ----------
# 這個檔案在 PyQt6_2/，app/ 在 HardwareStoreSalesSystem/ 裡面。
# 把 HardwareStoreSalesSystem/ 加進搜尋清單（sys.path），才能 from app import ...
_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.join(_HERE, "..", "HardwareStoreSalesSystem"))
from app import database as db        # 之後用 db.函式名稱() 呼叫，例如 db.get_company("2-3")
from app.models import Company
from app.paths import ui_path         # ui_path("userinterface.ui") → .ui 檔的完整路徑


def text_or_none(lineedit):
    """
    讀輸入框的文字（去掉前後空白）。
    沒填 → 回傳 None，存進資料庫就是 NULL（代表「沒有資料」），而不是一個空字串。
    """
    text = lineedit.text().strip()
    return text if text else None


class CompanyPage:
    """
    控制第 3 頁「新增/修改/刪除公司資料」。
    這個 class 不是畫面，畫面是 .ui；它只是「拿著畫面上的元件，決定按了要做什麼」。
    """

    def __init__(self, window, on_companies_changed=None):
        """
        window：載入 .ui 的主視窗，找元件、跳訊息框都要用
        on_companies_changed：公司新增 / 修改 / 刪除之後要呼叫的函式（可以不給）
            例如第 2 頁的 reload_companies，讓那頁的公司下拉選單也更新
        """
        self.window = window
        self.on_companies_changed = on_companies_changed

        # 右邊目前查到的是哪一家公司（公司編號）；None 代表還沒查。
        # 修改、刪除都用這個編號，而不是直接讀編號框：
        # 使用者查完之後如果又去改編號框，才不會改到 / 刪到另一家公司。
        self.current_company_id = None

        self._find_widgets()      # 1. 用名字找出 .ui 裡第 3 頁的元件
        self._connect_signals()   # 2. 把按鈕、輸入框接到對應的函式

    # ---------- 初始化 ----------

    def _find_widgets(self):
        """
        用 objectName 在視窗裡找出第 3 頁的每個元件，存成 self.xxx。
        組內統一的命名規則：self. 後面的變數名稱 = .ui 裡的元件名稱。
        """
        w = self.window
        # 左邊：新增公司資料
        self.addcompanyID_lineedit = w.findChild(QLineEdit, "addcompanyID_lineedit")
        self.addcompanyname_lineedit = w.findChild(QLineEdit, "addcompanyname_lineedit")
        self.addcompanylocation_lineedit = w.findChild(QLineEdit, "addcompanylocation_lineedit")
        self.addcompanypostcode_lineedit = w.findChild(QLineEdit, "addcompanypostcode_lineedit")
        self.addcompany_pushbutton = w.findChild(QPushButton, "addcompany_pushbutton")

        # 右邊：查詢/刪除公司資料
        self.searchcompanyID_lineedit = w.findChild(QLineEdit, "searchcompanyID_lineedit")
        self.searchcompany_pushbutton = w.findChild(QPushButton, "searchcompany_pushbutton")
        self.editcompanyname_lineedit = w.findChild(QLineEdit, "editcompanyname_lineedit")
        self.editcompanylocation_lineedit = w.findChild(QLineEdit, "editcompanylocation_lineedit")
        self.editcompanypostcode_lineedit = w.findChild(QLineEdit, "editcompanypostcode_lineedit")
        self.editcompany_pushbutton = w.findChild(QPushButton, "editcompany_pushbutton")
        self.deletecompany_pushbutton = w.findChild(QPushButton, "deletecompany_pushbutton")

        # 找不到的元件會是 None，這裡先檢查，名字打錯時馬上知道是哪一個
        skip = ("on_companies_changed", "current_company_id")
        missing = [name for name, widget in vars(self).items() if widget is None and name not in skip]
        if missing:
            raise RuntimeError(f".ui 裡找不到這些元件（名字可能被改了）：{missing}")

    def _connect_signals(self):
        """
        把使用者的動作接到處理函式：
            按「新增公司」                → add_company
            按「查詢」/ 在編號框按 Enter  → search_company
            編號框的字被改了              → _on_search_id_changed（跟查到的公司不一樣就清空右邊）
            按「修改客戶資料」            → edit_company
            按「清除客戶資料」            → delete_company
        """
        self.addcompany_pushbutton.clicked.connect(self.add_company)
        self.searchcompany_pushbutton.clicked.connect(self.search_company)
        self.searchcompanyID_lineedit.returnPressed.connect(self.search_company)
        self.searchcompanyID_lineedit.textChanged.connect(self._on_search_id_changed)
        self.editcompany_pushbutton.clicked.connect(self.edit_company)
        self.deletecompany_pushbutton.clicked.connect(self.delete_company)

    # ---------- 左邊：新增公司 ----------

    def add_company(self):
        """按「新增公司」時呼叫：檢查必填 → 存進資料庫 → 清空左邊的輸入框"""
        company_id = text_or_none(self.addcompanyID_lineedit)
        name = text_or_none(self.addcompanyname_lineedit)
        # 公司編號、名稱是必填（資料庫裡是 NOT NULL）
        if company_id is None or name is None:
            QMessageBox.warning(self.window, "資料不完整", "公司編號和公司名稱都要填。")
            return

        # Company(公司編號, 名稱, 地址, 郵遞區號)；地址、郵遞區號沒填就是 None
        company = Company(company_id, name,
                          text_or_none(self.addcompanylocation_lineedit),
                          text_or_none(self.addcompanypostcode_lineedit))
        result = db.add_company(company)   # 成功回傳 "Success"
        if result != "Success":
            # 必填都檢查過了，會失敗只剩一種可能：這個編號已經有公司在用
            QMessageBox.warning(self.window, "新增失敗", f"公司編號「{company_id}」已經存在。")
            return

        QMessageBox.information(self.window, "新增成功", f"已新增公司：{company_id} {name}")
        for lineedit in (self.addcompanyID_lineedit, self.addcompanyname_lineedit,
                         self.addcompanylocation_lineedit, self.addcompanypostcode_lineedit):
            lineedit.clear()
        self._notify_changed()

    # ---------- 右邊：查詢 / 修改 / 刪除 ----------

    def search_company(self):
        """按「查詢」時呼叫：用編號查公司，把名稱、地址、郵遞區號填進右邊三格"""
        company_id = text_or_none(self.searchcompanyID_lineedit)
        if company_id is None:
            QMessageBox.information(self.window, "沒有輸入", "請先輸入要查詢的公司編號。")
            return

        company = db.get_company(company_id)   # 查不到回傳 None
        if company is None:
            self._clear_edit_fields()
            QMessageBox.warning(self.window, "查無此公司", f"沒有公司編號「{company_id}」。")
            return

        self.current_company_id = company.company_id
        # 資料庫裡沒填的欄位是 None，setText 不能放 None，所以用 or "" 換成空字串
        self.editcompanyname_lineedit.setText(company.name or "")
        self.editcompanylocation_lineedit.setText(company.address or "")
        self.editcompanypostcode_lineedit.setText(company.zip_code or "")

    def _on_search_id_changed(self, text):
        """
        查完之後如果又改了編號框，代表要看另一家公司了，
        就把右邊三格清空、忘記剛剛查到的公司，避免按「修改」改到錯的公司。
        """
        if self.current_company_id is not None and text.strip() != self.current_company_id:
            self._clear_edit_fields()

    def edit_company(self):
        """按「修改客戶資料」時呼叫：把右邊三格的內容存回資料庫（公司編號不能改）"""
        if self.current_company_id is None:
            QMessageBox.information(self.window, "還沒查詢", "請先輸入公司編號並按「查詢」，再修改。")
            return
        name = text_or_none(self.editcompanyname_lineedit)
        if name is None:
            QMessageBox.warning(self.window, "資料不完整", "公司名稱不能是空的。")
            return

        company = Company(self.current_company_id, name,
                          text_or_none(self.editcompanylocation_lineedit),
                          text_or_none(self.editcompanypostcode_lineedit))
        result = db.update_company(company)
        if result == "NotFound":
            QMessageBox.warning(self.window, "修改失敗", "這家公司已經不存在，可能被刪掉了。")
            self._clear_edit_fields()
            return
        if result != "Success":
            QMessageBox.critical(self.window, "修改失敗", f"資料庫回傳：{result}")
            return

        QMessageBox.information(self.window, "修改成功", f"已更新公司：{self.current_company_id} {name}")
        self._notify_changed()

    def delete_company(self):
        """按「清除客戶資料」時呼叫：先問使用者確定嗎，按「是」才刪"""
        if self.current_company_id is None:
            QMessageBox.information(self.window, "還沒查詢", "請先輸入公司編號並按「查詢」，再刪除。")
            return

        company_id = self.current_company_id
        answer = QMessageBox.question(
            self.window, "確定刪除？",
            f"確定要刪除公司「{company_id} {self.editcompanyname_lineedit.text()}」嗎？\n不能復原。")
        if answer != QMessageBox.StandardButton.Yes:   # 按了「否」或關掉視窗
            return

        result = db.delete_company(company_id)
        if result == "IntegrityError":
            # 資料庫的外鍵（foreign key）會擋：還有銷貨單指向這家公司，就不能刪
            QMessageBox.warning(self.window, "不能刪除",
                                f"公司「{company_id}」已經有銷貨單，不能刪除。\n"
                                "要刪的話，請先到第 2 頁把這家公司的單都刪掉。")
            return
        if result == "NotFound":
            QMessageBox.warning(self.window, "刪除失敗", "這家公司已經不存在，可能被刪掉了。")
        else:
            QMessageBox.information(self.window, "已刪除", f"公司「{company_id}」已刪除。")
        self.searchcompanyID_lineedit.clear()   # 編號框一清空，_on_search_id_changed 會清掉右邊三格
        self._clear_edit_fields()
        self._notify_changed()

    # ---------- 小工具 ----------

    def _clear_edit_fields(self):
        """清空右邊的名稱、地址、郵遞區號，並忘記目前查到的公司"""
        self.current_company_id = None
        for lineedit in (self.editcompanyname_lineedit, self.editcompanylocation_lineedit,
                         self.editcompanypostcode_lineedit):
            lineedit.clear()

    def _notify_changed(self):
        """公司資料變了：如果有給 on_companies_changed，就呼叫它（讓別頁的公司選單更新）"""
        if self.on_companies_changed is not None:
            self.on_companies_changed()


# ============================================================
# 單獨執行用：只載入 .ui 並接上第 3 頁
# ============================================================

def main():
    db.init_db()   # 第一次執行會建表，之後重複跑也沒關係
    app = QApplication(sys.argv)   # 每個 PyQt 程式都要先建立一個 QApplication
    window = QMainWindow()
    uic.loadUi(ui_path("userinterface.ui"), window)   # 把 .ui 畫好的畫面載入到 window 裡

    # 存在 window 身上（跟整合進主視窗時的寫法一樣），不然會被回收、按鈕沒反應
    window.company_page = CompanyPage(window)

    # 一打開就切到「新增/修改/刪除公司資料」這個分頁
    tabs = window.findChild(QTabWidget, "mainpage")
    tabs.setCurrentWidget(window.findChild(QWidget, "companyinformation"))

    window.show()                  # 視窗建好後要 show() 才會出現
    sys.exit(app.exec())           # app.exec() 開始等使用者操作，直到視窗被關掉


# 只有直接執行這個檔案時才會跑 main()；被主視窗 import 的時候不會跑
if __name__ == "__main__":
    main()
