"""
note_ui.py —— app/ui/ 底下四個檔案（mainwindow.py、add_page.py、company_page.py、search_page.py）的小抄

【範圍】這四個檔案裡用到的「非標準函式庫」東西：PyQt6，以及專案自己寫的 app.database / app.models /
        app.paths / app.print 的「呼叫方式」。
        標準函式庫（html、decimal、os、sys…）不在這裡。

【怎麼讀】每一段都是：
        形狀：換成你自己的名字就能用的寫法（中文是要你替換的部分）
        說明：這行在幹嘛、傳進去什麼、回傳什麼
        例  ：專案裡真實的一行
        註解裡的 → 代表「回傳」或「結果」。
        整份檔案只有註解，不會被執行，可以直接用 Ctrl+F 搜關鍵字（例如 "findChild"、"clicked"、"QTableWidget"）。

【目錄】
    1. 整體骨架：視窗 + 每頁一個控制 class
    2. 載入 .ui：uic.loadUi
    3. 找元件：findChild（以及有哪些元件型別）
    4. 訊號與槽：xxx.connect(函式)
    5. 讀寫各種元件的文字 / 值（取值方法對照表）
    6. QLineEdit 輸入框
    7. QLabel 文字標籤
    8. QComboBox 下拉選單
    9. QDateEdit 日期 + QDate
   10. QRadioButton 單選鈕
   11. QPushButton 按鈕 + QIcon 圖示 + ToolTip
   12. QTableWidget 表格（最複雜，分成 12-A ~ 12-H）
   13. 對齊、旗標等「列舉」（Qt.xxx.yyy）
   14. QMessageBox 訊息框
   15. QToolTip 滑鼠旁的小提示
   16. 視窗本身：QMainWindow、QScrollArea、螢幕大小
   17. 啟動程式（main.py）：QApplication
   18. 專案自己的函式（給介面層呼叫的）速查
   19. 組合食譜：想做某個功能時怎麼拼
   20. 常見錯誤與解法
"""

# =====================================================================================
# 1. 整體骨架：視窗 + 每頁一個控制 class
# =====================================================================================
# 這個專案的分工（詳細的層次圖請看 note_overview.py）：
#     畫面長相    → Qt Designer 畫好的 userinterface.ui（不是 python）
#     主視窗      → mainwindow.py 的 MyApp(QMainWindow)：載入 .ui、建立三個「頁面控制 class」
#     每一頁      → add_page.py / search_page.py / company_page.py 各一個 class：
#                   只負責「找出這一頁的元件、按了會做什麼」，本身不是畫面
#
# 【主視窗形狀】
#   from PyQt6 import uic
#   from PyQt6.QtWidgets import QMainWindow
#
#   class 主視窗名稱(QMainWindow):                # 繼承 QMainWindow，才是一個真的視窗
#       def __init__(self):
#           super().__init__()                    # 先呼叫父類別的建構子（一定要，而且要在最前面）
#           uic.loadUi(ui檔路徑, self)            # 把 .ui 的畫面長到這個視窗上（第 2 節）
#           self.setWindowTitle("標題")
#           self.頁面一 = 頁面控制class(self)     # 把「自己（視窗）」交給每一頁，頁面才找得到元件
#           self.頁面二 = 另一個頁面class(self, 要通知的函式=self.頁面一.某函式)
#           # 一定要存成 self.xxx，不然 __init__ 結束後物件被 Python 回收，按鈕就不會有反應
#
# 【頁面控制 class 形狀】（不繼承任何 Qt 類別，就是普通 class，只是「拿著」視窗）
#   class 頁面名稱:
#       def __init__(self, window, 完成後要通知的函式=None):
#           self.window = window                  # 視窗：找元件、跳訊息框的 parent 都用它
#           self.通知函式 = 完成後要通知的函式    # 回呼（callback）：可以不給，所以預設 None
#           self.某狀態 = None                    # 這一頁自己的狀態變數
#           self._find_widgets()                  # 步驟 1：用名字把 .ui 的元件抓出來存成 self.xxx（第 3 節）
#           self._setup_widgets()                 # 步驟 2：設定元件初始狀態（欄位數、預設日期、圖示…）
#           self._connect_signals()               # 步驟 3：把按鈕等動作接到函式（第 4 節）
#
#       def _find_widgets(self): ...
#       def _setup_widgets(self): ...
#       def _connect_signals(self): ...
#       def 按鈕按下後要做的事(self): ...          # 步驟 3 接上去的函式，放在同一個 class 裡
#
#       def _通知(self):                          # 回呼的標準寫法：有給才呼叫
#           if self.通知函式 is not None:
#               self.通知函式()
#   例：mainwindow.py
#       self.searchpage = SearchPage(self)
#       self.addpage = AddPage(self, on_quote_saved=self.searchpage.refresh_query_table)
#       → 「新增估價單存好之後，叫查詢頁重新查詢」這種跨頁的事，由主視窗接線，頁面彼此不認識。
#
# 底線開頭的名字（_find_widgets）只是慣例：「這是 class 內部用的，外面別直接呼叫」，Python 不會真的擋。


# =====================================================================================
# 2. 載入 .ui：uic.loadUi
# =====================================================================================
# from PyQt6 import uic
#
# 形狀：  uic.loadUi(ui檔的完整路徑, 視窗物件)
# 說明：  讀 Qt Designer 存的 .ui 檔，把裡面所有元件「長」到 視窗物件 上。
#         之後 .ui 裡每個元件都能用  視窗物件.元件objectName  直接取得
#         （例如 .ui 裡有個叫 mainpage 的 QTabWidget，載入後就是 self.mainpage）。
#         但這種寫法編輯器看不到型別、打錯名字才會在執行時爆炸，
#         所以本專案各頁改用 findChild 明確抓出來（第 3 節）。
# 例：    uic.loadUi(ui_path("userinterface.ui"), self)
#         ui_path() 是專案自己的函式（第 18 節），回傳 .ui 的絕對路徑。
# 注意：  路徑不要寫相對路徑（會看「在哪個資料夾執行」），一律用 ui_path / asset_path。


# =====================================================================================
# 3. 找元件：findChild
# =====================================================================================
# 形狀：  self.變數名稱 = self.視窗.findChild(元件型別, ".ui 裡的 objectName")
# 說明：  在視窗底下（含各分頁裡）找「型別 + 名字」都符合的元件，找不到回傳 None。
#         名字要跟 Qt Designer「物件檢視器」的 objectName 一模一樣（大小寫也要一樣）。
#         本專案命名規則：self.變數名稱 = .ui 裡的元件名稱（兩邊同名），看程式不必對照表。
# 例：    self.dateEdit = self.window.findChild(QDateEdit, "dateEdit")          # 估價單日期元件
#         self.add_pushbutton = self.window.findChild(QPushButton, "add_pushbutton")   # 新增按鈕
# 檢查：  找回來是 None → 通常是名字打錯，或型別選錯（QComboBox 的物件被當成 QLineEdit 找）。
#         之後一用就會出現  AttributeError: 'NoneType' object has no attribute ...
#         若某個元件有可能不存在，要先判斷：  if self.xxx is not None:
#
# 【本專案用到的元件型別對照】（全部從 PyQt6.QtWidgets 匯入）
#   型別             畫面上是什麼             Designer 裡叫什麼
#   QLineEdit        單行輸入框               Line Edit
#   QLabel           只能看的文字             Label
#   QComboBox        下拉選單                 Combo Box
#   QDateEdit        日期選擇                 Date Edit
#   QRadioButton     單選鈕（圓圈）           Radio Button
#   QPushButton      按鈕                     Push Button
#   QTableWidget     表格                     Table Widget
#   QTabWidget       分頁容器                 Tab Widget
#   QMainWindow      主視窗                   Main Window
#
# 小技巧：一次找很多個時，先 w = self.window 縮短寫法（company_page.py 這樣做）。


# =====================================================================================
# 4. 訊號與槽：xxx.connect(函式)
# =====================================================================================
# 概念：  元件在使用者操作時會「發出訊號」（signal）；用 connect 把訊號接到一個函式（槽 slot），
#         訊號一發出，那個函式就被呼叫。一個訊號可以 connect 很多個函式，按一次全部都會跑
#         → 所以同一個按鈕只在一個地方 connect，不然會執行兩次。
#
# 形狀：  self.元件變數.訊號名稱.connect(要呼叫的函式)       # 注意：函式後面「不要加括號」
# 例：    self.add_pushbutton.clicked.connect(self.add_item_row)
#         → 按「新增」時，呼叫 self.add_item_row()（class 裡自己定義的函式）
#         寫成 .connect(self.add_item_row()) 是錯的：那是「現在就執行，把結果接上去」。
#
# 【本專案用到的訊號】
#   元件           訊號                      什麼時候發出                      會傳給函式的參數
#   QPushButton    clicked                   按下按鈕                          checked(bool，通常用不到)
#   QLineEdit      textChanged               文字內容改變（打字、setText、clear 都算）  新的文字(str)
#   QLineEdit      returnPressed             在框裡按 Enter                    無
#   QComboBox      currentTextChanged        目前顯示的文字改變                新的文字(str)
#   QRadioButton   toggled                   勾選狀態改變（勾、取消都算）      checked(bool)
#   QTableWidget   itemSelectionChanged      選取的格子改變                    無
#   QTableWidget   itemChanged               某一格的內容被改                  那一格 QTableWidgetItem
#
# 【函式參數數量不用跟訊號一樣】
#   PyQt 會自動丟掉函式用不到的多餘參數，所以 def add_item_row(self): 接 clicked 沒問題；
#   def on_item_name_changed(self, text): 接 currentTextChanged 就會拿到新文字。
#
# 【要多傳一個自己的值：lambda + 預設參數】
#   形狀：  訊號.connect(lambda 訊號參數, 自訂名=當下的值: 函式(自訂名))
#   例：    for col in [1, 2, 3]:
#               le.returnPressed.connect(lambda c=col: self.on_input_enter(c))
#           radiobutton.toggled.connect(lambda checked, le=lineedit: le.setEnabled(not checked))
#   為什麼要寫 c=col：lambda 裡的變數是「用到才去找」，不寫的話迴圈跑完每一個 lambda 都拿到最後一個 col。
#                     寫成預設參數，等於「現在就把這一輪的值存起來」。
#   小心：clicked 會多傳一個 checked(bool)，若寫 lambda c=col: ... 接 clicked，c 會被 checked 蓋掉！
#         接 clicked 要寫  lambda checked=False, c=col: ...
#
# 【暫時不要觸發訊號：blockSignals】
#   形狀：  元件.blockSignals(True)；做事；元件.blockSignals(False)
#   用途：  程式自己改內容（clear、setText）時，不想讓 textChanged 等訊號觸發別的函式。
#   例：    widget.blockSignals(True); widget.clear(); widget.blockSignals(False)
#
# 【防止無限循環的旗子（search_page.py 的 _updating）】
#   表格 itemChanged → 函式裡程式又去改另一格 → 又發出 itemChanged → 又呼叫函式……
#   做法：self._updating = False 當旗子；程式要自己改格子前設 True，改完設回 False；
#         槽函式開頭  if self._updating: return
#   blockSignals 是「整個元件」安靜；旗子是「我的函式自己決定要不要理」，表格這種要靠旗子比較彈性。


# =====================================================================================
# 5. 讀寫各種元件的文字 / 值（取值方法對照表）
# =====================================================================================
# 不同型別的元件，取得「使用者填了什麼」的方法不一樣。傳錯型別的方法會 AttributeError。
#
#   型別           讀取                             寫入                          清空
#   QLineEdit      .text()                          .setText("字串")              .clear()
#   QLabel         .text()                          .setText("字串")              .clear()
#   QComboBox      .currentText()                   .setEditText("字串")(可編輯時) .setCurrentIndex(0)
#   QDateEdit      .date() → QDate                  .setDate(QDate)               —
#   QRadioButton   .isChecked() → bool              .setChecked(True/False)       .setChecked(False)
#   QTableWidget   .item(列, 欄).text()（見第 12 節）
#
# 一般化的寫法（依型別判斷用哪個方法）— add_page.py 的 _input_text：
#   if isinstance(widget, QComboBox):
#       return widget.currentText().strip()
#   return widget.text().strip()
#   isinstance(物件, 型別) → True/False：這個物件是不是那種型別（或其子類別）。
#   .strip() 是字串方法（標準的），去掉前後空白。
#
# 注意：setText() 一定要傳字串。資料庫的欄位若是 None，要先轉：  setText(值 or "")  或  setText(str(值))
#       數字要顯示就 str(數字)；要千分位逗號  f"{數字:,}"（12345 → "12,345"）。


# =====================================================================================
# 6. QLineEdit 輸入框
# =====================================================================================
# from PyQt6.QtWidgets import QLineEdit
#
# 讀 / 寫：
#   文字 = self.輸入框.text()                       # 取得目前文字
#   self.輸入框.setText("字串")                     # 設定文字（會觸發 textChanged）
#   self.輸入框.clear()                             # 清空（也會觸發 textChanged）
#   例：company_id = self.company_lineedit.text().strip()   # strip() 去掉前後空白
#
# 外觀 / 行為：
#   self.輸入框.setPlaceholderText("灰色提示字")    # 框空白時顯示的灰色字，打字後消失。例：lineedit.setPlaceholderText("1~31")
#   self.輸入框.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)   # 靠右 + 垂直置中（第 13 節）
#   self.輸入框.setEnabled(False)                   # 變灰、不能填；True 恢復
#   self.輸入框.isEnabled()                         # → bool
#   self.輸入框.setFocus()                          # 把游標移進這個框
#   self.輸入框.selectAll()                         # 全選框內文字（再打字就直接蓋掉），常跟 setFocus 一起用
#
# 建立新的輸入框（要放進表格格子時）：  le = QLineEdit()    # 不用 parent，放進表格時表格會接手
#
# 訊號：textChanged（文字變就觸發）、returnPressed（按 Enter）。
#   例：self.company_lineedit.textChanged.connect(self.on_company_id_changed)
#       le.returnPressed.connect(lambda c=col: self.on_input_enter(c))


# =====================================================================================
# 7. QLabel 文字標籤
# =====================================================================================
#   self.標籤.setText("字串")          # 顯示文字
#   self.標籤.text()                   # 讀出目前文字
#   self.標籤.clear()                  # 清空
#   例：self.sum_label.setText(f"{total:,}")      # 顯示千分位的總金額
#   QLabel 是「顯示用」，使用者不能打字；要給使用者填就用 QLineEdit。


# =====================================================================================
# 8. QComboBox 下拉選單
# =====================================================================================
# from PyQt6.QtWidgets import QComboBox
#
# 建立：     combo = QComboBox()
# 加選項：   combo.addItem("單一選項")              # 加一個
#            combo.addItems(["選項1", "選項2"])      # 一次加一串（參數是 list[str]）
#            例：combo.addItem(""); combo.addItems(db.get_catalog_items())    # 先放空白，再放資料庫的品名
# 可打字：   combo.setEditable(True)               # 除了選，也能自己打字（變成可編輯）
# 按 Enter 時不要把打的字加進選項（可編輯時預設會加）：
#            combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
# 讀：       combo.currentText()                   # 目前顯示的文字（選的或打的都拿得到）
# 寫 / 清：  combo.setCurrentIndex(0)              # 選第 0 個選項（0 開始數），例：回到空白選項
#            combo.setEditText("")                 # 把可編輯框裡的字直接設成某字串
# 取得內部的輸入框（可編輯時才有）：  combo.lineEdit()   → QLineEdit，可以接 returnPressed
#            例：combo.lineEdit().returnPressed.connect(lambda: self.on_input_enter(0))
# 訊號：     combo.currentTextChanged.connect(函式)    # 函式會拿到新文字
#
# 注意：QComboBox 沒有 .text()，要用 .currentText()（第 5 節）。


# =====================================================================================
# 9. QDateEdit 日期 + QDate
# =====================================================================================
# from PyQt6.QtWidgets import QDateEdit
# from PyQt6.QtCore import QDate
#
#   QDate.currentDate()                              # → 今天的 QDate
#   self.日期框.setDate(QDate)                       # 設定日期框。例：self.dateEdit.setDate(QDate.currentDate())
#   self.日期框.date()                               # → QDate（日期框現在的日期）
#   QDate.toString("yyyy-MM-dd")                     # → 字串 "2026-12-11"（格式碼：yyyy 年、MM 月、dd 日）
#   例：self.dateEdit.date().toString("yyyy-MM-dd")  # 轉成資料庫用的日期字串
#
# 注意：.ui 裡的預設日期是 2000/1/1，所以程式要在初始化時 setDate(QDate.currentDate())，
#       否則查詢「開始～結束」會只剩 2000/1/1 一天。
# 字串 "yyyy-MM-dd" 可以直接用 < > 比大小（格式固定時，字串順序 = 日期順序）。


# =====================================================================================
# 10. QRadioButton 單選鈕
# =====================================================================================
# from PyQt6.QtWidgets import QRadioButton
#
#   self.鈕.isChecked()            # → True/False：現在有沒有勾
#   self.鈕.setChecked(True)       # 勾起來；False 取消
#   self.鈕.setAutoExclusive(False)  # 關掉「同組互斥」。
#                                    # 單選鈕預設「勾了就取消不掉」（因為要跟同組其他鈕二選一）；
#                                    # 只有單獨一顆、想讓它能勾也能取消時，要關掉。
#   self.鈕.toggled.connect(函式)  # 勾 / 取消都會觸發，函式拿到 checked(bool)
#   例：radiobutton.toggled.connect(lambda checked, le=lineedit: le.setEnabled(not checked))
#       → 勾了「月底」，旁邊的數字輸入框就變灰色不能填。


# =====================================================================================
# 11. QPushButton 按鈕 + QIcon 圖示 + ToolTip
# =====================================================================================
# from PyQt6.QtWidgets import QPushButton
# from PyQt6.QtGui import QIcon
#
#   self.按鈕.clicked.connect(函式)             # 按下去就呼叫函式（最常用，見第 4 節）
#   self.按鈕.setEnabled(False)                 # 停用（變灰、按不了）；True 恢復
#   self.按鈕.setIcon(QIcon(圖片路徑))          # 設定按鈕上的圖示。
#                                               # 例：self.trash_pushbutton.setIcon(QIcon(asset_path("trash.png")))
#   self.按鈕.setToolTip("說明文字")            # 滑鼠停在按鈕上時出現的說明
#   任何元件都能用：  .setToolTip(...)、.setEnabled(...)、.setFocus()
#
# QIcon(路徑字串)：用圖片檔做圖示。路徑用 asset_path("檔名")（第 18 節）才不會因為執行位置不同找不到。


# =====================================================================================
# 12. QTableWidget 表格（最複雜）
# =====================================================================================
# from PyQt6.QtWidgets import QTableWidget, QTableWidgetItem, QAbstractItemView
#
# 觀念：表格由「列 row」和「欄 col」組成，都是從 0 開始數。
#       每一格有兩種放法（擇一）：
#         A. QTableWidgetItem：純文字的格子（最常見），用 setItem / item 存取
#         B. 元件（QLineEdit、QComboBox…）：用 setCellWidget / cellWidget 存取，格子裡就能打字、選選項
#       item(r, c) 對「放了元件」或「沒放東西」的格子會回傳 None，要先判斷。
#
# ---------- 12-A 欄列與標題 ----------
#   表格.setColumnCount(欄數)                          # 例：table.setColumnCount(len(HEADERS))
#   表格.setHorizontalHeaderLabels(["欄名1", "欄名2"])   # 設定上方標題（list[str]，長度要等於欄數）
#   表格.setRowCount(列數)                             # 直接設總列數；setRowCount(0) = 清光所有列
#   表格.rowCount()  /  表格.columnCount()             # → 目前幾列 / 幾欄
#   表格.insertRow(位置)                               # 在該位置插入空白列；加在最後：insertRow(表格.rowCount())
#   表格.removeRow(列號)                               # 刪除那一列
#   表格.verticalHeader().setVisible(False)            # 藏起左邊的列號（1、2、3…）
#
# ---------- 12-B 格子：QTableWidgetItem ----------
#   cell = QTableWidgetItem("要顯示的文字")             # 建立一個格子物件（文字一定要是 str）
#   表格.setItem(列, 欄, cell)                          # 放進表格
#   表格.item(列, 欄)                                   # → QTableWidgetItem 或 None
#   cell.text()  /  cell.setText("新文字")              # 讀 / 寫格子文字
#   cell.row()  /  cell.column()                        # 這格在第幾列 / 第幾欄（itemChanged 的槽函式用它判斷改的是哪格）
#   cell.setTextAlignment(對齊)                          # 例：Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter（第 13 節）
#   安全取文字的一般化寫法（格子可能是 None）：
#       cell = 表格.item(列, 欄)
#       文字 = cell.text().strip() if cell else ""
#
# ---------- 12-C 格子裡放元件 ----------
#   表格.setCellWidget(列, 欄, 元件)                    # 例：table.setCellWidget(0, 0, combo)
#   表格.cellWidget(列, 欄)                             # → 放進去的元件 或 None
#   這種格子要用 cellWidget 取元件，再用該元件自己的方法讀值（第 5 節），不能用 item()。
#
# ---------- 12-D 格子的「旗標 flags」：能不能編輯 ----------
#   cell.flags()                                       # → 這格目前的能力組合
#   cell.setFlags(新的能力組合)
#   拿掉「可編輯」（變唯讀）：  cell.setFlags(cell.flags() & ~Qt.ItemFlag.ItemIsEditable)
#   加回「可編輯」：            cell.setFlags(cell.flags() | Qt.ItemFlag.ItemIsEditable)
#   讀法：flags 像一串開關；  & ~X = 關掉 X，  | X = 打開 X。
#
# ---------- 12-E 整張表的行為 ----------
#   表格.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
#         # 整張表不能編輯。
#   表格.setEditTriggers(QAbstractItemView.EditTrigger.DoubleClicked | QAbstractItemView.EditTrigger.AnyKeyPressed)
#         # 可以編輯：點兩下 或 選到格子直接打字。多個條件用 | 接起來。
#   表格.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
#         # 點一下就選「整列」（SelectItems = 只選一格）
#   表格.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
#         # 一次只能選一個（MultiSelection = 可多選）
#   表格.selectionModel().selectedRows()
#         # → 被選到的「列」的清單（元素是 QModelIndex，用 .row() 拿列號）；沒選 → 空 list
#         # 例：rows = table.selectionModel().selectedRows()
#         #     if not rows: （提醒使用者先選一列）
#         #     table.removeRow(rows[0].row())
#   表格.itemSelectionChanged  /  表格.itemChanged      # 訊號（第 4 節）
#
# ---------- 12-F 合併儲存格 ----------
#   表格.setSpan(列, 起始欄, 往下合併幾列, 往右合併幾欄)     # 例：table.setSpan(row, 0, 1, 欄數) → 整列合併成一格
#   表格.columnSpan(列, 欄)                             # → 這格往右合併了幾欄；大於 1 就是合併過的（用來辨認「分隔列」）
#   表格.clearSpans()                                   # 清掉所有合併（重新填資料前要先清，不然舊的合併會留著）
#
# ---------- 12-G 在格子上藏資料（畫面看不到） ----------
#   cell.setData(ORDER_ID_ROLE, 值)  /  cell.data(ORDER_ID_ROLE)
#   ORDER_ID_ROLE = Qt.ItemDataRole.UserRole           # UserRole 是 Qt 留給程式自己放資料的位置
#   用途：每一格都藏著「這列屬於哪張單」的單號，點哪一格都知道是哪張單。
#
# ---------- 12-H 格子外觀 ----------
#   font = cell.font();  font.setBold(True);  cell.setFont(font)       # 粗體（先取出 font，改完再放回去）
#   cell.setBackground(表格.palette().alternateBase())                  # 用系統的交替底色（深淺色模式都清楚）
#
# 【一般化：新增一列的完整形狀】（add_page.py 的 _append_show_row）
#   row = table.rowCount()                  # 新列的列號 = 目前列數
#   table.insertRow(row)                    # 加一列空的
#   for col, text in enumerate(文字list):    # enumerate 同時給 欄號 與 文字
#       cell = QTableWidgetItem(text)
#       table.setItem(row, col, cell)
#
# 【一般化：把整張表讀成資料】
#   for r in range(table.rowCount()):
#       值 = table.item(r, 欄號).text()


# =====================================================================================
# 13. 對齊、旗標等「列舉」：Qt.某分類.某值
# =====================================================================================
# from PyQt6.QtCore import Qt
# PyQt6 的列舉一律要寫完整：Qt.分類.值（PyQt5 可以省略分類，PyQt6 不行，會 AttributeError）。
#
#   對齊（Qt.AlignmentFlag）   AlignLeft、AlignRight、AlignCenter（水平垂直都置中）、AlignVCenter（只垂直置中）
#       組合用 |：  Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
#   格子旗標（Qt.ItemFlag）    ItemIsEditable（能不能編輯）
#   格子資料角色（Qt.ItemDataRole）  UserRole（自己放資料用）
#   視窗狀態（Qt.WindowState）  WindowMaximized（最大化）
#
#   其他列舉（各自在該型別底下，不在 Qt 裡）：
#       QAbstractItemView.EditTrigger.NoEditTriggers / DoubleClicked / AnyKeyPressed
#       QAbstractItemView.SelectionBehavior.SelectRows
#       QAbstractItemView.SelectionMode.SingleSelection
#       QComboBox.InsertPolicy.NoInsert
#       QMessageBox.StandardButton.Yes
#       QMessageBox.ButtonRole.AcceptRole / RejectRole
#       QFrame.Shape.NoFrame
#   遇到不認得的列舉時的規則：列舉的第一段是「它屬於哪個類別」，接著是分類名，最後才是值。


# =====================================================================================
# 14. QMessageBox 訊息框
# =====================================================================================
# from PyQt6.QtWidgets import QMessageBox
# 第一個參數 parent 放視窗（self.window），訊息框才會蓋在視窗上面、置中。
#
# 【一般訊息框（只有「確定」）】三種只差在圖示：
#   QMessageBox.information(self.window, "標題", "內容")      # i 圖示，一般提示
#   QMessageBox.warning(self.window, "標題", "內容")          # 驚嘆號，警告
#   QMessageBox.critical(self.window, "標題", "內容")         # 叉叉，嚴重錯誤
#   內容可以用 "\n".join(錯誤list) 把多行接起來一次顯示。
#   例：QMessageBox.warning(self.window, "資料有誤", "\n".join(errors))
#
# 【詢問框（是 / 否）】
#   answer = QMessageBox.question(self.window, "標題", "要問的問題？")
#   if answer != QMessageBox.StandardButton.Yes:   # 按了「否」或直接關掉
#       return
#   # 往下走 = 使用者按了「是」。例：刪除前確認。
#
# 【自訂按鈕文字】（search_page.py 的匯出請款單）
#   box = QMessageBox(self.window)                              # 建立訊息框物件
#   box.setWindowTitle("標題")
#   box.setText("內容")
#   box.setStyleSheet("QLabel { font-size: 24px; } QPushButton { font-size: 24px; min-width: 140px; }")
#         # setStyleSheet：用類似 CSS 的語法改外觀；「元件型別 { 屬性: 值; }」
#   按鈕A = box.addButton("按鈕文字", QMessageBox.ButtonRole.AcceptRole)    # 回傳那顆按鈕，要存起來
#   box.addButton("另一顆", QMessageBox.ButtonRole.RejectRole)
#   box.exec()                                                  # 顯示並等使用者按（卡在這行直到關閉）
#   if box.clickedButton() is 按鈕A:                            # 比對使用者按了哪一顆（用 is）
#       ...


# =====================================================================================
# 15. QToolTip 滑鼠旁的小提示（自動消失，不用按確定）
# =====================================================================================
# from PyQt6.QtWidgets import QToolTip
# from PyQt6.QtGui import QCursor
#
# 形狀：  QToolTip.showText(位置, 文字, 元件, 區域, 顯示毫秒數)
#         QCursor.pos()           → 目前滑鼠在螢幕上的位置（QPoint）
#         視窗.rect()             → 視窗的範圍（QRect）；提示只在這個範圍內有效，離開範圍就消失
# 例：    QToolTip.showText(QCursor.pos(), html_text, window, window.rect(), 2500)
# 文字可以用 HTML 放大字體： f"<span style='font-size:25pt;'>{html.escape(text)}</span>"
#         （html.escape 是標準函式庫，避免文字裡有 < > 被當成 HTML 標籤）
# 用途：  存檔成功這類「讓使用者知道一下就好」的通知，比 QMessageBox 不打斷操作。


# =====================================================================================
# 16. 視窗本身：QMainWindow、QScrollArea、螢幕大小（mainwindow.py）
# =====================================================================================
# from PyQt6.QtWidgets import QMainWindow, QScrollArea, QFrame, QTabWidget
#
# 【QMainWindow 常用】（self 是繼承 QMainWindow 的視窗）
#   super().__init__()                       # 初始化父類別（__init__ 第一行）
#   self.setWindowTitle("標題")               # 視窗最上面那條顯示的名字
#   self.centralWidget() / self.takeCentralWidget()   # 取得 / 「拿下」中央元件（拿下後視窗中央是空的）
#   self.setCentralWidget(元件)               # 設定中央元件
#   self.width() / self.height()             # 視窗寬 / 高（像素）
#   self.rect()                              # 視窗範圍 QRect（左上角是 0,0）
#   self.move(QPoint)                        # 把視窗左上角搬到某位置
#   self.setWindowState(Qt.WindowState.WindowMaximized)   # 最大化
#   self.screen()                            # → 視窗目前所在的螢幕（QScreen）
#   self.screen().availableGeometry()        # → 螢幕「扣掉工作列」後可用的範圍 QRect（已經算進 Windows 顯示比例）
#   self.show()                              # 顯示視窗（main.py 呼叫）
#
# 【QRect / QPoint 常用】
#   rect.width() / rect.height() / rect.right() / rect.bottom() / rect.center()
#   QPoint 可以相減：  available.center() - self.rect().center()
#       → 把「視窗中心」對到「螢幕中心」所需要移動的量，再  self.move(...)  就等於置中。
#
# 【QTabWidget 分頁容器】（self.mainpage 是 .ui 裡的 QTabWidget）
#   self.mainpage.count()                    # 共幾個分頁
#   self.mainpage.widget(i)                  # 第 i 個分頁的內容元件
#   page.childrenRect()                      # → 這個元件裡「所有子元件合起來」的範圍 QRect
#   page.setMinimumSize(寬, 高)              # 設定最小尺寸，視窗小於它就不再縮
#   例：page.setMinimumSize(rect.right() + margin, rect.bottom() + margin)
#
# 【加捲動軸：把整個畫面包進 QScrollArea】（_fit_to_screen）
#   content = self.takeCentralWidget()       # 1. 把原本的中央元件拿出來
#   scroll = QScrollArea()                   # 2. 建一個捲動區
#   scroll.setWidgetResizable(True)          #    視窗比內容大時，內容跟著撐滿
#   scroll.setFrameShape(QFrame.Shape.NoFrame)   # 拿掉外框線
#   scroll.setWidget(content)                #    把原內容放進捲動區
#   self.setCentralWidget(scroll)            # 3. 捲動區當新的中央元件
#   視窗比內容小時，自動出現捲軸。


# =====================================================================================
# 17. 啟動程式（main.py）：QApplication
# =====================================================================================
# from PyQt6.QtWidgets import QApplication
# from PyQt6.QtGui import QIcon
#
#   qt_app = QApplication([])                    # 整個程式只能建一次，而且要在任何視窗建立「之前」
#   qt_app.setWindowIcon(QIcon(圖片路徑))         # 所有視窗左上角的小圖示（要 .ico）
#   window = 主視窗class()
#   window.show()                                # 顯示視窗
#   qt_app.exec()                                # 進入事件迴圈（卡在這行，直到視窗全部關閉才往下）
#   sys.exit(qt_app.exec())                      # 關掉時把結束碼交給作業系統（標準寫法）
# 視窗 class 的檔案裡不要自己建 QApplication，只在 main.py 建一次。


# =====================================================================================
# 18. 專案自己的函式（給介面層呼叫的）速查
# =====================================================================================
# 這些不是函式庫，是組員寫的，但 ui 一直在用。資料庫內部細節請看 note_database.py。
#
# 【app.paths】  from app.paths import asset_path, ui_path
#   ui_path("檔名.ui")     → .ui 的絕對路徑字串（在 app/ui/ 底下）
#   asset_path("檔名.png") → assets/ 底下檔案的絕對路徑字串
#
# 【app.models】  from app.models import Company, Item, Quote   （只是放資料的 class，沒有動作）
#   Company(company_id, name, address, zip_code, settle_day)            # 公司；address/zip_code 沒填給 None
#   Item(item_name, quantity, unit_price, amount,
#        outer_diameter=None, thickness=None, angle=None, inner_diameter=None,
#        teeth=None, note="", item_id=None, source=None)                # 一個品項；數字欄沒填給 None
#                                                                        # source："加工" / "庫存" / None（稅金、運費）
#   Quote(company_id, order_date, company_name, items=None, order_id=None)
#                                                                        # 一張單；order_date 是 'YYYY-MM-DD'
#                                                                        # items 是 Item 的 list；order_id 存檔前是 None
#   取出屬性： company.name、item.quantity、quote.items…（直接點屬性）
#   動態取屬性： getattr(item, "quantity") 等於 item.quantity（屬性名稱放在字串變數裡時用）
#   用字典一次填滿： Item(**{"item_name": "鋸片", "quantity": 2, ...}) 等於 Item(item_name="鋸片", quantity=2, ...)
#
# 【app.database】  from app import database as db
#   寫入類函式回傳「狀態字串」，UI 用 if 判斷後跳不同訊息框：
#       "Success"（成功） / "IntegrityError"（違反限制，例如編號重複、公司不存在） / "NotFound"（找不到）
#       "AlreadyQueued"（enqueue_invoice 專用：已經在待印清單）
#   公司：
#     db.get_company(公司編號)        → Company 或 None（查不到）
#     db.add_company(Company)         → "Success" / "IntegrityError"
#     db.update_company(Company)      → "Success" / "NotFound" / "IntegrityError"
#     db.delete_company(公司編號)     → "Success" / "NotFound" / "IntegrityError"（已有銷貨單就不能刪）
#   銷貨單（Quote）：
#     db.add_quote(Quote)             → "Success"（並補上 quote.order_id）/ "IntegrityError"
#     db.update_quote(Quote)          → "Success" / "NotFound" / "IntegrityError"   （Quote 要有 order_id）
#     db.delete_quote(單號)           → "Success" / "NotFound"
#     db.get_quote(單號)              → Quote 或 None
#     db.get_quotes_by_company(公司編號, 開始日期=None, 結束日期=None)  → [Quote, ...]
#     db.get_quotes_by_date(開始日期=None, 結束日期=None)               → [Quote, ...]
#     db.get_quotes_by_item(品名關鍵字, 開始日期=None, 結束日期=None)   → [Quote, ...]
#         日期都是 'YYYY-MM-DD' 字串，None = 不限；品名是「包含」比對
#   常用品名：
#     db.get_catalog_items()          → ["品名", ...]（給下拉選單用）
#   請款單待印清單：
#     db.enqueue_invoice(公司編號, 開始日期, 結束日期)  → "Success" / "AlreadyQueued" / "IntegrityError"
#     db.get_pending_invoices()       → [(queue_id, company_id, start_date, end_date), ...]
#   常數： db.MONTH_END → 0（結算日期「月底」在資料庫的存法）
#
# 【app.print】  from app import print as invoice_printer      （print 是內建名字，所以取別名）
#   invoice_printer.invoice_data(公司編號, 開始日期, 結束日期)
#         → 請款單要填的資料 dict；查不到公司 / 日期顛倒 / 期間沒單 → 丟 ValueError（訊息可以直接給使用者看）
#   invoice_printer.print_pending_invoices()
#         → (請款單.docx 路徑, 地址標籤.docx 路徑, 失敗清單[(公司編號, 原因), ...])；佇列是空的 → (None, None, [])
#   invoice_printer.INVOICES_PER_SHEET → 4（一張 A4 印幾張請款單）
#   try/except 形狀：
#       try:
#           資料 = invoice_printer.invoice_data(公司編號, 開始, 結束)
#       except ValueError as e:
#           QMessageBox.warning(self.window, "無法匯出請款單", str(e))
#           return


# =====================================================================================
# 19. 組合食譜：想做某個功能時怎麼拼
# =====================================================================================
# ---- 食譜 A：新增一個按鈕並讓它做事 ----
#   1. Qt Designer 放一顆 QPushButton，objectName 取 foo_pushbutton，存檔
#   2. _find_widgets：  self.foo_pushbutton = w.findChild(QPushButton, "foo_pushbutton")
#   3. 寫函式：          def do_foo(self): ...
#   4. _connect_signals：self.foo_pushbutton.clicked.connect(self.do_foo)
#
# ---- 食譜 B：輸入框按 Enter 跳到下一格，最後一格等於按按鈕 ----（company_page.py 的 _on_add_enter）
#   self.order = [框1, 框2, 框3]                               # 畫面由上到下的順序
#   for le in self.order:
#       le.returnPressed.connect(lambda le=le: self.on_enter(le))
#   def on_enter(self, le):
#       for nxt in self.order[self.order.index(le) + 1:]:      # 取出「它後面」的所有框
#           if nxt.isEnabled():                                 # 被鎖住（灰色）的跳過
#               nxt.setFocus(); nxt.selectAll(); return
#       self.按按鈕要做的事()                                    # 後面沒有可以填的 → 視同按下按鈕
#
# ---- 食譜 C：勾選某個選項時，鎖住另一個輸入框 ----
#   radiobutton.setAutoExclusive(False)
#   radiobutton.toggled.connect(lambda checked, le=lineedit: le.setEnabled(not checked))
#
# ---- 食譜 D：刪除前確認 ----
#   answer = QMessageBox.question(self.window, "確定刪除？", "不能復原。")
#   if answer != QMessageBox.StandardButton.Yes:
#       return
#   result = db.delete_xxx(...)       # 然後依狀態字串顯示對應訊息
#
# ---- 食譜 E：依資料庫回傳的狀態字串顯示不同訊息 ----
#   status = db.add_quote(quote)
#   if status == "Success": ...（提示成功、清空表單）
#   elif status == "IntegrityError": QMessageBox.warning(...)
#   else: QMessageBox.warning(self.window, "儲存失敗", f"發生未預期的狀態：{status}")
#
# ---- 食譜 F：使用者選到表格某一列 → 找出它代表哪筆資料 ----
#   rows = table.selectionModel().selectedRows()
#   if not rows: （提示先選一列）; return
#   cell = table.item(rows[0].row(), 0)
#   order_id = cell.data(ORDER_ID_ROLE) if cell else None     # 之前用 setData 藏在格子裡的單號
#
# ---- 食譜 G：重新填一次表格（查詢結果）----
#   self._updating = True              # 擋掉 itemChanged（避免填資料時一直觸發重算）
#   table.clearSpans(); table.setRowCount(0)
#   for 資料 in 查詢結果:
#       ...insertRow、setItem...
#   self._updating = False
#
# ---- 食譜 H：把表格每一列轉成物件，同時收集錯誤 ----（search_page.py 的 collect_items）
#   items, errors = [], []
#   for n, row in enumerate(列號list, start=1):      # enumerate(…, start=1)：編號從 1 開始，給人看的「第 n 列」
#       values = {屬性名: 轉型後的值 ...}
#       if 有問題: errors.append(f"第 {n} 列...")
#       items.append(Item(**values))
#   if errors: QMessageBox.warning(self.window, "資料有誤", "\n".join(errors)); return
#
# ---- 食譜 I：兩頁互相通知（不讓頁面彼此 import）----
#   主視窗：  self.A頁 = A頁(self, 完成後通知=self.B頁.refresh)
#   A頁內：   if self.完成後通知 is not None: self.完成後通知()
#   先建被通知的 B頁，再建 A頁（A 才拿得到 B 頁的函式）。


# =====================================================================================
# 20. 常見錯誤與解法
# =====================================================================================
# 錯誤訊息 / 現象                                    原因                                      解法
# 'NoneType' object has no attribute 'xxx'          findChild 沒找到（名字打錯、型別錯）；      對照 Designer 的 objectName；
#                                                    或 table.item(r,c) 的格子是空的 / 放了元件  先 if cell: / 用 cellWidget
# 按鈕按了沒反應                                     物件被回收（沒存 self.xxx）；               頁面 class 一定要 self.xxx = 頁面class(self)
#                                                    或根本沒 connect；或 connect 寫成函式()     connect 後面不加括號
# 按一次，函式跑兩次                                 同一個訊號 connect 了兩次                   只在一個地方 connect
# TypeError: setText(self, str): argument 1 has     傳了 None 或數字給 setText                  setText(值 or "") 或 str(值)
#   unexpected type 'NoneType'
# AttributeError: type object 'Qt' has no           PyQt6 的列舉要寫完整                        Qt.AlignmentFlag.AlignRight（不是 Qt.AlignRight）
#   attribute 'AlignRight'
# 迴圈裡 lambda 每個都拿到最後一個值                  lambda 晚綁定                               lambda c=col: ... （第 4 節）
# 用 clicked 接 lambda c=col，c 變成 False            clicked 多傳了 checked                      lambda checked=False, c=col: ...
# 表格一改格子就無限遞迴 / 卡住                       itemChanged 裡又改格子                      用 _updating 旗子（第 4 節）
# 重新填表格後，合併的格子位置不對                    沒清掉舊的合併                              填之前 table.clearSpans()
# 日期查詢只查到 2000/1/1                             .ui 預設日期是 2000/1/1                     setDate(QDate.currentDate())
# ModuleNotFoundError: app                            從 app/ 資料夾裡面執行                      在 main.py 旁邊執行 python main.py
# 圖示不顯示                                          .ui 裡只寫檔名，loadUi 去 app/ui/ 找不到    程式裡 setIcon(QIcon(asset_path("檔名.png")))
