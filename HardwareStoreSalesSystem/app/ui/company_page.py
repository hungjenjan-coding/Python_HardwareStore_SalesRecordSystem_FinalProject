"""
PyQt6_2：第 3 頁「新增/修改/刪除公司資料」的程式

畫面是組員用 Qt Designer 畫好的 HardwareStoreSalesSystem/app/ui/userinterface.ui，
這個檔案不畫畫面，只負責「按了會做什麼」：用元件的名字找到元件，再把按鈕接到函式。

畫面分左右兩塊：
    左邊「新增公司資料」
        填公司編號、名稱、地址、郵遞區號、結算日期 → 按「新增公司」→ 存進資料庫
        每一格按 Enter 跳到下一格，最後一格（結算日期）按 Enter 等於按「新增公司」，
        游標回到公司編號（右邊的修改區沒有這個功能）
    右邊「查詢/刪除公司資料」
        填公司編號 → 按「查詢」（或按 Enter）→ 名稱、地址、郵遞區號、結算日期填進下面
        改下面的欄位 → 按「修改客戶資料」→ 存回資料庫
        按「清除客戶資料」→ 確認後刪掉這家公司
            （已經有銷貨單或收款紀錄的公司不能刪，資料庫會擋下來，避免會計資料憑空消失）

用到的 .ui 元件名稱（跟組員整理的「使用者介面變數名.pdf」第 3 頁一樣）：
    左邊：addcompanyID_lineedit、addcompanyname_lineedit、addcompanylocation_lineedit、
          addcompanypostcode_lineedit、addcompany_pushbutton
    右邊：searchcompanyID_lineedit、searchcompany_pushbutton、
          editcompanyname_lineedit、editcompanylocation_lineedit、editcompanypostcode_lineedit、
          editcompany_pushbutton、deletecompany_pushbutton
    結算日期：左邊 settle_lineedit、settle_radiobutton；右邊 settle_lineedit_2、settle_radiobutton_2

結算日期（資料庫 companies 表的 settle_day 欄位，組員 2026-12-07 加的）：
    存的是「每月幾號結算」，1~31；0 代表月底（每個月天數不一樣，所以月底不能直接存 31）。
    畫面上：數字框填 1~31，或勾「月底」。勾了月底，數字框就不能填（變灰色）。
    數字框空白、也沒勾月底 → 當作月底（跟資料庫的預設值一樣）。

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

import html
import os
import sys

from PyQt6 import uic
from PyQt6.QtGui import QCursor
from PyQt6.QtWidgets import (
    QApplication, QLineEdit, QMainWindow, QMessageBox, QPushButton, QRadioButton, QTabWidget,
    QToolTip, QWidget,
)

# ---------- 讓 Python 找得到組長整合好的 app/ 資料夾 ----------
# 這個檔案在 PyQt6_2/，app/ 在 HardwareStoreSalesSystem/ 裡面。
# 把 HardwareStoreSalesSystem/ 加進搜尋清單（sys.path），才能 from app import ...
_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.join(_HERE, "..", "HardwareStoreSalesSystem"))
from app import database as db        # 之後用 db.函式名稱() 呼叫，例如 db.get_company("2-3")
from app.models import Company
from app.paths import ui_path         # ui_path("userinterface.ui") → .ui 檔的完整路徑

# 資料庫裡「月底」存成 0（組員在 database.py 定義的 MONTH_END）
MONTH_END = db.MONTH_END


def show_cursor_tip(window, text, msec=2500, font_pt=25):
    """在滑鼠旁邊跳出小提示（類似 tooltip），時間到自動消失，不用按確定。font_pt 是字體大小"""
    print('company_page.py show_cursor_tip()')
    html_text = f"<span style='font-size:{font_pt}pt;'>{html.escape(text)}</span>"   # 用 HTML 放大字體
    QToolTip.showText(QCursor.pos(), html_text, window, window.rect(), msec)


def text_or_none(lineedit):
    """
    讀輸入框的文字（去掉前後空白）。
    沒填 → 回傳 None，存進資料庫就是 NULL（代表「沒有資料」），而不是一個空字串。
    """
    print('company_page.py text_or_none()')
    text = lineedit.text().strip()
    return text if text else None


def read_settle_day(lineedit, radiobutton):
    """
    讀結算日期的數字框和「月底」按鈕，換成資料庫要的數字。
    回傳：
        0（MONTH_END）  勾了月底，或數字框空白
        1~31            數字框填的日期
        None            填錯了（不是數字、或不在 1~31），呼叫的人要跳警告
    """
    print('company_page.py read_settle_day()')
    if radiobutton.isChecked():
        return MONTH_END
    text = lineedit.text().strip()
    if text == "":
        return MONTH_END
    # isdigit()：字串全部都是數字才是 True，例如 "15" 是、"15號"、"-1" 不是
    if not text.isdigit() or not 1 <= int(text) <= 31:
        return None
    return int(text)


def show_settle_day(lineedit, radiobutton, settle_day):
    """把資料庫的結算日期顯示到畫面上：0 → 勾月底；1~31 → 填進數字框"""
    print('company_page.py show_settle_day()')
    if settle_day == MONTH_END:
        radiobutton.setChecked(True)
        lineedit.clear()
    else:
        radiobutton.setChecked(False)
        lineedit.setText(str(settle_day))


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
        print('company_page.py CompanyPage.__init__()')
        self.window = window
        self.on_companies_changed = on_companies_changed

        # 更改用
        self.current_company_id = None

        self._find_widgets()      # 1. 用名字找出 .ui 裡第 3 頁的元件
        self._connect_signals()   # 2. 把按鈕、輸入框接到對應的函式

    # ---------- 初始化 ----------

    def _find_widgets(self):
        """
        用 objectName 在視窗裡找出第 3 頁的每個元件，存成 self.xxx。
        組內統一的命名規則：self. 後面的變數名稱 = .ui 裡的元件名稱。
        """
        print('company_page.py CompanyPage._find_widgets()')
        w = self.window
        # 左邊：新增公司資料
        self.addcompanyID_lineedit = w.findChild(QLineEdit, "addcompanyID_lineedit")
        self.addcompanyname_lineedit = w.findChild(QLineEdit, "addcompanyname_lineedit")
        self.addcompanylocation_lineedit = w.findChild(QLineEdit, "addcompanylocation_lineedit")
        self.addcompanypostcode_lineedit = w.findChild(QLineEdit, "addcompanypostcode_lineedit")
        self.addcompany_pushbutton = w.findChild(QPushButton, "addcompany_pushbutton")

        # 右邊：查詢/刪除公司資料
        self.searchcompanyID_lineedit = w.findChild(QLineEdit, "searchcompanyID_lineedit")
        self.editcompanyname_lineedit = w.findChild(QLineEdit, "editcompanyname_lineedit")
        self.editcompanylocation_lineedit = w.findChild(QLineEdit, "editcompanylocation_lineedit")
        self.editcompanypostcode_lineedit = w.findChild(QLineEdit, "editcompanypostcode_lineedit")
        self.editcompany_pushbutton = w.findChild(QPushButton, "editcompany_pushbutton")
        self.deletecompany_pushbutton = w.findChild(QPushButton, "deletecompany_pushbutton")

        # 結算日期：左邊新增用、右邊修改用
        self.settle_lineedit = w.findChild(QLineEdit, "settle_lineedit")
        self.settle_radiobutton = w.findChild(QRadioButton, "settle_radiobutton")
        self.settle_lineedit_2 = w.findChild(QLineEdit, "settle_lineedit_2")
        self.settle_radiobutton_2 = w.findChild(QRadioButton, "settle_radiobutton_2")


    def _connect_signals(self):
        """
        把使用者的動作接到處理函式：
            按「新增公司」                → add_company
            按「查詢」/ 在編號框按 Enter  → search_company
            編號框的字被改了              → _on_search_id_changed（跟查到的公司不一樣就清空右邊）
            按「修改客戶資料」            → edit_company
            按「清除客戶資料」            → delete_company
        """
        print('company_page.py CompanyPage._connect_signals()')
        self.addcompany_pushbutton.clicked.connect(self.add_company)

        # 左邊新增區：每一格按 Enter 跳下一格，最後一格按 Enter = 按「新增公司」（右邊修改區不做）
        self.add_inputs = [self.addcompanyID_lineedit, self.addcompanyname_lineedit,
                           self.addcompanylocation_lineedit, self.addcompanypostcode_lineedit,
                           self.settle_lineedit]   # 畫面上由上到下的順序
        for lineedit in self.add_inputs:
            # lambda 裡的 le=lineedit 是先記住這一輪的輸入框，不然每一格都會拿到最後一個
            lineedit.returnPressed.connect(lambda le=lineedit: self._on_add_enter(le))
        self.searchcompanyID_lineedit.textChanged.connect(self.search_company)
        self.editcompany_pushbutton.clicked.connect(self.edit_company)
        self.deletecompany_pushbutton.clicked.connect(self.delete_company)

        for lineedit, radiobutton in ((self.settle_lineedit, self.settle_radiobutton),
                                      (self.settle_lineedit_2, self.settle_radiobutton_2)):
            # 單選鈕（radio button）預設「按了就取消不掉」，因為它是要跟同組的其他鈕互斥的。
            # 這裡只有一顆「月底」，要能勾也能取消，所以關掉互斥（autoExclusive）。
            radiobutton.setAutoExclusive(False)
            lineedit.setPlaceholderText("1~31")   # 框裡的灰色提示字
            # 勾了月底 → 數字框變灰色不能填。toggled 會把「現在有沒有勾」傳進來。
            # lambda 裡的 le=lineedit 是把這一輪的 lineedit 先記住，不然兩顆鈕都會接到最後一個框。
            radiobutton.toggled.connect(lambda checked, le=lineedit: le.setEnabled(not checked))

    # ---------- 左邊：新增公司 ----------

    def _on_add_enter(self, lineedit):
        """
        左邊新增區某一格按 Enter：跳到下一個可以填的格子，字全選（直接打就蓋掉）；
        後面沒有可以填的格子了（結算日期，或勾了月底時的郵遞區號）→ 等於按「新增公司」
        """
        print('company_page.py CompanyPage._on_add_enter()')
        for nxt in self.add_inputs[self.add_inputs.index(lineedit) + 1:]:
            if nxt.isEnabled():          # 勾了「月底」時結算日期是灰色的，跳過
                nxt.setFocus()
                nxt.selectAll()
                return
        self.add_company()

    def add_company(self):
        """按「新增公司」時呼叫：檢查必填 → 存進資料庫 → 清空左邊的輸入框"""
        print('company_page.py CompanyPage.add_company()')
        company_id = text_or_none(self.addcompanyID_lineedit)
        name = text_or_none(self.addcompanyname_lineedit)
        # 公司編號、名稱是必填（資料庫裡是 NOT NULL）
        if company_id is None or name is None:
            QMessageBox.warning(self.window, "資料不完整", "公司編號和公司名稱都要填。")
            return

        settle_day = read_settle_day(self.settle_lineedit, self.settle_radiobutton)
        if settle_day is None:
            QMessageBox.warning(self.window, "結算日期錯誤", "結算日期請填 1~31 的數字，或勾「月底」。")
            return

        # Company(公司編號, 名稱, 地址, 郵遞區號, 結算日期)；地址、郵遞區號沒填就是 None
        company = Company(company_id, name,
                          text_or_none(self.addcompanylocation_lineedit),
                          text_or_none(self.addcompanypostcode_lineedit),
                          settle_day)
        result = db.add_company(company)   # 成功回傳 "Success"
        if result != "Success":
            # 必填都檢查過了，會失敗只剩一種可能：這個編號已經有公司在用
            QMessageBox.warning(self.window, "新增失敗", f"公司編號「{company_id}」已經存在。")
            return

        show_cursor_tip(self.window, f"已新增公司：{company_id} {name}")
        for lineedit in (self.addcompanyID_lineedit, self.addcompanyname_lineedit,
                         self.addcompanylocation_lineedit, self.addcompanypostcode_lineedit):
            lineedit.clear()
        self.settle_lineedit.clear()
        self.settle_radiobutton.setChecked(False)
        self.addcompanyID_lineedit.setFocus()   # 游標回到公司編號，可以接著打下一家
        self._notify_changed()

    # ---------- 右邊：查詢 / 修改 / 刪除 ----------

    def search_company(self):
        """當公司編號輸入框內容改變時，呼叫 db.get_company 取得 Company 物件並顯示名稱"""
        print('company_page.py CompanyPage.search_company()')
        company_id = self.searchcompanyID_lineedit.text().strip()  # 去除前後空白
        display_text = ""  # 預設顯示文字
        print(company_id)
        company = None
        if '-' in company_id:  # 有輸入公司編號時向資料庫查詢
            company = db.get_company(company_id)  # 回傳 Company 物件或 None

        if company is not None:
            display_text = [company.name,company.address,company.zip_code,company.settle_day]
            self.current_company_id = company_id
        else:
            display_text =  ["無資料"] * 4

        # 資料庫裡沒填的欄位是 None，setText 不能放 None，所以用 or "" 換成空字串
        self.editcompanyname_lineedit.setText(display_text[0])  # 填入顯示文字
        self.editcompanylocation_lineedit.setText(display_text[1])
        self.editcompanypostcode_lineedit.setText(display_text[2])
        show_settle_day(self.settle_lineedit_2, self.settle_radiobutton_2,display_text[3])


    def edit_company(self):
        """按「修改客戶資料」時呼叫：把右邊的內容存回資料庫（公司編號不能改）"""
        print('company_page.py CompanyPage.edit_company()')
        name = text_or_none(self.editcompanyname_lineedit)
        if name is None:
            QMessageBox.warning(self.window, "資料不完整", "公司名稱不能是空的。")
            return

        settle_day = read_settle_day(self.settle_lineedit_2, self.settle_radiobutton_2)
        if settle_day is None:
            QMessageBox.warning(self.window, "結算日期錯誤", "結算日期請填 1~31 的數字，或勾「月底」。")
            return

        company = Company(self.current_company_id, name,
                          text_or_none(self.editcompanylocation_lineedit),
                          text_or_none(self.editcompanypostcode_lineedit),
                          settle_day)
        result = db.update_company(company)
        if result == "NotFound":
            QMessageBox.warning(self.window, "修改失敗", "這家公司已經不存在，可能被刪掉了。")
            self._clear_edit_fields()
            return
        if result != "Success":
            QMessageBox.critical(self.window, "修改失敗", f"資料庫回傳：{result}")
            return

        show_cursor_tip(self.window, f"已更新公司：{self.current_company_id} {name}")
        self._notify_changed()

    def delete_company(self):
        """按「清除客戶資料」時呼叫：先問使用者確定嗎，按「是」才刪"""
        print('company_page.py CompanyPage.delete_company()')
        if self.current_company_id is None:
            QMessageBox.information(self.window, "還沒查詢", "請先輸入公司編號再刪除。")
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
                                f"公司「{company_id}」已經有銷貨單或收款紀錄，不能刪除。\n"
                                "要刪的話，請先把這家公司的銷貨單（第 2 頁）和收款紀錄都刪掉。")
            return
        if result == "NotFound":
            QMessageBox.warning(self.window, "刪除失敗", "這家公司已經不存在，可能被刪掉了。")
        else:
            show_cursor_tip(self.window, f"公司「{company_id}」已刪除")
        self.searchcompanyID_lineedit.clear()   # 編號框一清空，_on_search_id_changed 會清掉右邊三格
        self._clear_edit_fields()
        self._notify_changed()

    # ---------- 小工具 ----------

    def _clear_edit_fields(self):
        """清空右邊的名稱、地址、郵遞區號、結算日期，並忘記目前查到的公司"""
        print('company_page.py CompanyPage._clear_edit_fields()')
        self.current_company_id = None
        for lineedit in (self.editcompanyname_lineedit, self.editcompanylocation_lineedit,
                         self.editcompanypostcode_lineedit):
            lineedit.clear()
        self.settle_lineedit_2.clear()
        self.settle_radiobutton_2.setChecked(False)

    def _notify_changed(self):
        """公司資料變了：如果有給 on_companies_changed，就呼叫它（讓別頁的公司選單更新）"""
        print('company_page.py CompanyPage._notify_changed()')
        if self.on_companies_changed is not None:
            self.on_companies_changed()


