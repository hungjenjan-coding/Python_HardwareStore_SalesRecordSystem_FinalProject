"""
note_overview.py —— 整個專案的「地圖」：檔案放哪、誰呼叫誰、一個動作從頭到尾怎麼跑、想改 X 要動哪裡

【這份跟另外五份不一樣】
    note_ui.py        PyQt6 的函式怎麼用（畫面層）
    note_print.py     python-docx / docxtpl 的函式怎麼用（列印）
    note_database.py  sqlite3 / SQL 怎麼用（資料庫）
    note_bat.py       .bat / PowerShell / .command 怎麼用（安裝、啟動、更新腳本）
    note_merge.py     merge/（合併兩台電腦的 shop.db）怎麼運作
    note_overview.py  （這份）不講函式庫，講「整個程式怎麼分工、資料怎麼流動」。
                      先讀這份，知道要去哪個檔案，再翻對應的小抄查語法。

【怎麼讀】整份只有註解，可以用 Ctrl+F 搜關鍵字。→ 代表「呼叫」或「回傳」。

【目錄】
    1. 資料夾地圖
    2. 層次圖與 import 方向規則
    3. 啟動流程
    4. 一個動作從頭到尾怎麼跑（4 條旅程）
    5. 資料的三種形狀：文字 / 物件 / 資料列
    6. 專案慣例速查
    7. 「想改 X，要動哪裡」索引（含：同一條規則散在多個檔案）
    8. 周邊：備份、安裝、啟動、怎麼執行
    9. 小抄的閱讀地圖
"""

# =====================================================================================
# 1. 資料夾地圖
# =====================================================================================
# 真正的程式在 HardwareStoreSalesSystem/ 裡面（上一層專案根目錄的 archive/ 放練習與舊版草稿，
# 不屬於現在跑的程式）。
#
#   HardwareStoreSalesSystem/
#   ├─ main.py              程式入口：python main.py（第 3 節）
#   ├─ requirements.txt     要安裝的套件：PyQt6、docxtpl、python-docx
#   ├─ setup.bat / start.bat / update.bat  新電腦安裝 / 雙擊啟動 / 更新（第 8 節、note_bat.py）
#   │                     scripts/ 放 update.ps1（update.bat 呼叫的更新程式）和 macOS 用的 setup / start / update.command
#   │                     （Mac 要用時複製到 main.py 旁邊）；使用說明.txt 是給舅舅看的操作步驟
#   ├─ local/               這台電腦自己的資料；.gitignore 不上傳，update.bat 更新時整個保留
#   │    ├─ shop.db         資料庫檔案（第一次執行時自動建立）
#   │    ├─ backup/         資料庫自動備份（保留 7 天）
#   │    └─ local_config.json   本機設定（可有可無，例如 Word 輸出資料夾）
#   ├─ notes/               這幾份小抄
#   ├─ merge/               合併兩台電腦的 shop.db：合併.bat → merge.py（網頁上一題一題選）；小抄 note_merge.py
#   └─ app/
#        ├─ assets/         圖片、icon、Word 模板
#        │    ├─ icon.ico、trash.png、nobgpencil.png      視窗與按鈕的圖
#        │    └─ 請款單模板.docx、標籤模板.docx            列印用的 Word 模板（用 Word 改版型）
#        ├─ paths.py        所有路徑（資料庫、模板、輸出資料夾）都從這拿          ← 最底層，不 import 別人
#        ├─ models.py       放資料的 class：Company、Item、Quote、AllQuotesCurrentPeriod ← 不 import 別人
#        ├─ database.py     所有 SQL 都在這；外面只呼叫函式（note_database.py）
#        ├─ print.py        請款單、地址標籤：算資料 + 填 Word 模板（note_print.py）
#        ├─ backup.py       開程式時備份 shop.db
#        └─ ui/
#             ├─ userinterface.ui   Qt Designer 畫好的畫面（三個分頁），不是 python
#             ├─ mainwindow.py      主視窗 MyApp：載入 .ui、建立三頁、跨頁接線、視窗縮放
#             ├─ add_page.py        第 1 頁「新增估價單」
#             ├─ search_page.py     第 2 頁「查詢 / 修改 / 刪除交易紀錄」+ 匯出請款單
#             ├─ company_page.py    第 3 頁「新增 / 修改 / 刪除公司資料」
#             └─ source_dialog.py   存檔時跳出的「標記加工 / 庫存」視窗，及分類文字轉換的小函式
#
# 命名小規則：資料夾與檔名用英文、不要有空格或 -，也不要跟內建套件同名（例如 sqlite3.py）；
#            新增子資料夾要放一個空的 __init__.py，不然 import 不到。


# =====================================================================================
# 2. 層次圖與 import 方向規則
# =====================================================================================
#   使用者（滑鼠、鍵盤）
#      │  點按鈕、打字
#      ▼
#   【畫面層】userinterface.ui（長相） + mainwindow.py / add_page.py / search_page.py / company_page.py / source_dialog.py
#      │  只做：找元件、讀畫面、檢查格式、跳訊息框、決定「按了要做什麼」
#      │  呼叫函式、傳物件（Company / Item / Quote）
#      ▼
#   【邏輯 / 資料層】database.py                       print.py（算請款資料、排 Word）
#      │  只做：SQL、存取、回傳狀態字串          │  會呼叫 database.py 取資料
#      ▼                                          ▼
#   sqlite3 → shop.db                          python-docx / docxtpl → 模板 .docx → 輸出 .docx
#
#   models.py（資料 class）與 paths.py（路徑）不屬於哪一層，是每一層都會用到的「共用零件」。
#
# 【import 方向（用腳本掃過全部 import，目前沒有循環）】
#   main.py            → backup、database、paths、ui.mainwindow
#   ui.mainwindow      → paths、ui.add_page、ui.search_page、ui.company_page
#   ui.add_page        → database、models、paths、ui.source_dialog
#   ui.search_page     → database、models、paths、print、ui.source_dialog
#   ui.company_page    → database、models
#   ui.source_dialog   → database
#   print              → database、models、paths
#   database           → models、paths
#   backup             → paths
#   models、paths      → （不 import 任何 app 內的東西）
#
#   規則：箭頭只能往「下」走：ui → database / print → models / paths。
#     ● database.py 絕對不能 import 任何 ui 的東西，不然 A import B、B 又 import A，程式一開就當掉。
#     ● 頁面和頁面之間也不互相 import；需要「A 頁做完事，叫 B 頁更新」就用回呼，由 mainwindow 接線
#       （AddPage(…, on_quote_saved=searchpage.refresh_query_table)，note_ui.py 第 1 節）。
#     ● import 一律從 app. 開頭寫（from app.models import …），不用相對 import（from .models …）。


# =====================================================================================
# 3. 啟動流程
# =====================================================================================
# 在 HardwareStoreSalesSystem/ 底下  python main.py：
#
#   main.py: main()
#     1. backup_database()        先備份 shop.db（要在動資料庫「之前」；第一次沒有 shop.db 就跳過）
#     2. init_db()                建 7 張表（已存在就跳過）；品名清單是空的才放預設品名
#     3. qt_app = QApplication([])  整個程式只建一次，要在任何視窗之前
#     4. qt_app.setWindowIcon(…)   app/assets/icon.ico 存在才設
#     5. window = MyApp()          建主視窗（下面）
#     6. window.show()
#     7. qt_app.exec()             進入事件迴圈：之後程式就「等使用者操作」，每個動作觸發對應函式，直到關視窗
#
#   mainwindow.py: MyApp.__init__
#     1. uic.loadUi(ui_path("userinterface.ui"), self)   畫面長出來
#     2. setWindowTitle(…)
#     3. self.searchpage  = SearchPage(self)             ← 先建查詢頁，因為新增頁要拿它的函式
#     4. self.addpage     = AddPage(self, on_quote_saved=self.searchpage.refresh_query_table)
#     5. self.companypage = CompanyPage(self)
#     6. self._fit_to_screen()                           ← 最後做：分頁建好之後元件大小才確定
#     三頁一定要存成 self.xxx，不然函式結束後被回收，按鈕就沒反應。
#
#   每一頁 class 的 __init__ 都是同一套三步：
#     _find_widgets()    用 objectName 把 .ui 的元件抓出來存成 self.xxx
#     _setup_widgets() / _init_tables()   設定初始狀態（欄位數、預設日期、圖示、下拉選單內容）
#     _connect_signals() 把按鈕、輸入框的動作接到函式
#     （SearchPage 最後還會先查一次，讓一打開就有資料。）
#
#   【程式閉上之後】qt_app.exec() 回傳 → sys.exit()；資料都已經在每次操作時 commit 進 shop.db，沒有「存檔」這個總開關。


# =====================================================================================
# 4. 一個動作從頭到尾怎麼跑（追著函式走）
# =====================================================================================
# 格式：   事件（誰發的訊號）→ 被呼叫的函式 〔檔案〕 → 它再呼叫誰 …
#
# ---------- 旅程 A：新增一張估價單（第 1 頁） ----------
#   1. 打公司編號           company_lineedit.textChanged → AddPage.on_company_id_changed 〔add_page〕
#                           → db.get_company（有 "-" 才查）→ company_label 顯示公司名稱或「查無此公司」
#   2. 填輸入列（上面那一列）  數量 / 單價 textChanged → recalculate_input_amount 〔add_page〕 → 金額格自動 = 數量 × 單價
#                           每格按 Enter → on_input_enter：跳到下一個可填的格；最後一格 = 按「新增」
#                           品名選「稅金」→ on_item_name_changed：其他格鎖住，稅 = 下表其他品項加總 × TAX_RATE（無條件進位）
#   3. 按「新增」           add_pushbutton.clicked → add_item_row 〔add_page〕
#                           → 檢查必填、數字格式（parse_number）→ 錯就 QMessageBox.warning 並停
#                           → _append_show_row（加到下面的顯示表）→ clear_input_row → update_tax_row（有稅金就重算、移到最下面）
#                           → update_total（加總顯示在 sum_label）→ _focus_first_input（游標回品名）
#   4. 按 🗑️               trash_pushbutton.clicked → remove_item_row：刪掉選到的那列，再重算稅與總額
#   5. 按「儲存」           save_pushbutton.clicked → save_entry 〔add_page〕
#                           → 檢查公司編號、有品項 → db.get_company
#                           → 顯示表每一列轉成 Item（用 ITEM_COLUMNS 的型別）
#                           → ask_sources(window, items) 〔source_dialog〕：跳出「標記加工 / 庫存」視窗
#                                 稅金、運費自動跳過（source = None）；其他每項一個下拉選單，預設 = db.get_last_source(品名) 或 "庫存"
#                                 按取消 → 回傳 False → save_entry 直接 return，什麼都沒存
#                           → Quote(公司編號, 日期, 公司名稱, items)
#                           → status = db.add_quote(quote) 〔database〕：寫單頭 → 寫每個品項 → commit（任何一步失敗整張不存）
#                           → "Success"：on_quote_saved() → SearchPage.refresh_query_table（第 2 頁自動更新）
#                                       → show_cursor_tip 「已儲存」→ clear_entry_form
#                             "IntegrityError"：跳訊息框（公司沒建檔 / 必填是空的）
#
# ---------- 旅程 B：查詢、刪除、修改交易紀錄（第 2 頁） ----------
#   查詢有四個觸發點，最後都走同一個函式 refresh_query_table 〔search_page〕：
#           按「查詢」（search_pushbutton.clicked）
#           開始 / 結束日期改變（dateChanged）、品名改變（currentTextChanged）→ 自動查
#           公司編號改變 → on_company_id_changed：「確定有這家公司」才自動查（打到一半的編號查不到公司，不會查）
#   查詢：  refresh_query_table 〔search_page〕
#           → _collect_filtered_quotes：依「公司編號 / 品名 / 日期區間」各查一次
#                 db.get_quotes_by_company / get_quotes_by_item / get_quotes_by_date，多個條件取「單號交集」
#           → 每張單：_append_header_row（合併成一格的單號、日期、公司）+ 每個品項 _append_item_row
#           （表格有 11 欄：前 10 欄是品項資料，最後一欄「分類」是放在格子裡的下拉選單）
#   點一列： itemSelectionChanged → _on_selection_changed → db.get_quote(單號) → split_tax → 下方顯示 金額 / 稅 / 總計
#   刪除：  按 🗑️ → delete_order → QMessageBox.question 確認 → db.delete_quote（連品項一起刪）→ _end_edit → 重新查詢
#   修改：  按 ✏️ → toggle_edit → start_edit
#             editing_quote = db.get_quote(單號)；表格換成「只有這張單」、可編輯；查詢按鈕停用；標題顯示「修改單號 N」
#           改格子 → itemChanged → _on_item_changed：數量 / 單價 → 重算那列總額；品名 → 稅金 / 運費的「分類」鎖成「不算」
#                    → _update_edit_totals（有稅金列就用 calc_tax 重算）
#           按「更新交易紀錄」→ save_edit → collect_items（表格 → Item list，並收集錯誤）
#                    → Quote(…, 原單號) → db.update_quote（改單頭、刪舊品項、寫新品項，同一個交易）→ _end_edit
#           再按一次 ✏️ → 問要不要放棄修改。
#   兩種狀態：self.editing_quote 是 None = 查詢狀態；是 Quote = 修改狀態（修改狀態下 refresh_query_table 會直接 return）。
#
# ---------- 旅程 C：匯出請款單（第 2 頁） ----------
#   1. 按「匯出請款單」     invoice_pushbutton.clicked → print_invoice 〔search_page〕
#   2. 先試算一次           invoice_printer.invoice_data(公司, 開始, 結束) 〔print〕
#                           → db.get_company、db.get_quotes_by_company → split_by_settle_day（依公司結算日分「期」）→ build_data
#                           查不到公司 / 日期顛倒 / 期間沒單 → ValueError → 跳警告，不加入
#   3. 加進待印佇列         db.enqueue_invoice(公司, 開始, 結束) 〔database〕：同公司同日期已在佇列 → "AlreadyQueued"
#   4. 跳出詢問框           「全部列印」/「繼續累積」。累積：換一家公司再按，最後一次印出。
#   5. 全部列印             _print_pending_invoices → invoice_printer.print_pending_invoices() 〔print〕
#                           → db.get_pending_invoices → 逐筆 invoice_data（失敗的記進失敗清單，留在佇列裡）
#                           → merge_invoices_to_a4：每張填進 請款單模板.docx，排成一頁 4 張的 A4（note_print.py 第 5 節）
#                           → db.mark_invoices_printed
#                           → 這些公司各 db.enqueue_label → print_pending_labels → print_labels（標籤模板.docx）
#                           → 回傳 (請款單路徑, 標籤路徑, 失敗清單) → open_path 用預設程式（Word）打開；沒有 Word 就開資料夾
#
# ---------- 旅程 D：公司資料（第 3 頁） ----------
#   新增：  按「新增公司」→ add_company 〔company_page〕→ 必填檢查（編號、名稱）→ read_settle_day（0 = 月底，1~31 = 日期，其他 = 錯）
#           → Company(…) → db.add_company → "Success" 清空輸入框；否則「編號已存在」
#           每格按 Enter 跳下一格，最後一格 = 按「新增公司」。勾「月底」→ 結算日數字框變灰。
#   查詢：  右邊編號框 textChanged → search_company → db.get_company → 名稱、地址、郵遞區號、結算日填進下面
#   修改：  edit_company → db.update_company（編號不能改）。刪除：delete_company → 問確認 → db.delete_company
#           已有銷貨單 → "IntegrityError" → 說明為什麼不能刪（避免會計資料憑空消失）


# =====================================================================================
# 5. 資料的三種形狀：文字 / 物件 / 資料列
# =====================================================================================
#   同一筆資料在不同層長得不一樣，每跨一層就轉一次：
#
#   【畫面層】 全部都是「字串」           "2" "150" "鋸片" "2026-12-11"      ← 輸入框、格子裡的東西
#        │  parse_number / to_number：字串 → int / float（空白 → None，轉不了 → 錯誤）
#        │  日期：QDate.toString("yyyy-MM-dd")
#        ▼
#   【物件】  Company / Item / Quote       Item(item_name="鋸片", quantity=2, unit_price=150, amount=300, …)
#        │  database.py：物件的屬性 ←→ SQL 的 ? 參數
#        ▼
#   【資料庫】 資料列（tuple）             ("鋸片", 2, 150, 300, None, None, …)
#
#   轉換的位置（改欄位時就知道要動哪些）：
#     字串 → 物件   add_page.save_entry（用 ITEM_COLUMNS 的 (標題, 屬性名, 型別) 逐欄轉）；search_page.collect_items
#     物件 → 資料列 database._insert_items（INSERT 的欄位順序）
#     資料列 → 物件 database._get_items（Item(*row)，SELECT 的欄位順序必須等於 Item.__init__ 的參數順序）
#     物件 → 字串   search_page._append_item_row（show_number：None → ""，150.0 → "150"）
#
#   【ITEM_COLUMNS 是整個品項欄位的「總表」】（add_page.py 和 search_page.py 各有一份）
#       [(畫面標題, Item 的屬性名, 型別), …]      例：("單價", "unit_price", int)
#       標題 → 表頭；屬性名 → 對應 Item 屬性；型別 → 字串轉什麼。
#       COL_NAME=0、COL_QTY=6、COL_PRICE=7、COL_AMOUNT=8、COL_NOTE=9、COL_SOURCE=10（只有查詢頁）是「第幾欄」的常數，
#       欄位順序一變，這些數字也要跟著改。
#
#   【驗證分工】
#     UI：格式（是不是數字、有沒有填必填）→ 跳訊息框讓使用者改
#     資料庫：限制（編號不重複、NOT NULL、外鍵、CHECK）→ 回傳 "IntegrityError"，UI 再翻成人話
#     所以 UI 要盡量先檢查，因為 IntegrityError 分不出是哪一種原因。


# =====================================================================================
# 6. 專案慣例速查
# =====================================================================================
#   命名      self.變數名 = .ui 裡的元件 objectName（例：self.add_pushbutton ↔ add_pushbutton）。名字改了要兩邊一起改。
#   回傳      database 的寫入函式回傳字串："Success" / "IntegrityError" / "NotFound" / "AlreadyQueued"
#             查詢：單筆查不到 None、多筆查不到 []；print 的資料函式查不到、日期錯 → ValueError（訊息直接顯示給使用者）
#   回呼      頁面互相通知用「傳函式進來」，不互相 import（旅程 A 第 5 點）
#   旗子      search_page._updating：程式自己改表格時，擋住 itemChanged 的連鎖觸發
#   底線      _xxx 開頭 = 內部用，外面別直接呼叫（只是慣例，Python 不擋）
#   除錯      每個函式第一行有 print('檔名.py 類別.函式()')，用來看執行順序（終端機會刷很多行，是正常的）
#   路徑      一律從 paths.py 拿（asset_path / ui_path / EXPORT_DIR…），不要寫相對路徑
#   最外層    檔案最外層不要放會直接執行的東西；測試程式包在 if __name__ == "__main__": 裡
#   日期      一律 'YYYY-MM-DD' 字串（字串比大小就等於日期先後）
#   稅金      品名含「稅」字的那一列就是稅金；稅 = 其他品項金額加總 × TAX_RATE（0.05），無條件進位成整數（用 Decimal 算）
#   結算日    companies.settle_day：1~31 = 每月幾號結算；0 = 月底（MONTH_END）。結算日大於當月天數 → 當月最後一天
#   分類      order_items.source：'加工' / '庫存' / None；None 畫面上顯示「不算」，稅金與運費固定是 None
#   佇列      標籤、請款單的待印清單：printed_at 是 NULL = 還沒印；印完才填時間
#   錢        金額、單價、數量都是整數（台幣沒有小數）


# =====================================================================================
# 7. 「想改 X，要動哪裡」索引
# =====================================================================================
#   需求 → 要動的地方 → 對應小抄
#
#   ● 改畫面外觀、位置、加元件
#       用 Qt Designer 開 userinterface.ui；元件取好 objectName，再到對應頁面的 _find_widgets 加一行 findChild。
#       （note_ui.py 食譜 A）
#   ● 加一個按鈕並讓它做事
#       .ui 放按鈕 → 頁面 _find_widgets 找出來 → 寫函式 → _connect_signals 接上去。（note_ui.py 食譜 A）
#   ● 加一個新頁面
#       Designer 加分頁 → 新增 app/ui/xxx_page.py，照三步骨架（找元件 / 設定 / 接訊號）→ mainwindow.py 建立並存成 self.xxx
#   ● 改視窗標題、圖示、縮放行為
#       標題：mainwindow.py setWindowTitle；圖示：app/assets/icon.ico（main.py）；縮放 / 捲軸：mainwindow._fit_to_screen
#   ● 改稅率
#       ⚠ TAX_RATE = 0.05 定義了兩次：add_page.py（約第 35 行）、search_page.py（約第 86 行），要兩邊一起改。
#         calc_tax() 也各有一份（內容一樣）。已經存進資料庫的舊單，稅金是「金額」，不會自動變。
#   ● 改「什麼算稅金 / 運費」
#       ⚠ 判斷散在 4 處：models.py（AllQuotesCurrentPeriod 裡 '稅' not in item.item_name，算月稅額）、
#         add_page.py 的 is_tax()、search_page.py 的 is_tax()、source_dialog.py 的 SKIP_WORDS = ("稅", "運費")（分類視窗要不要問）。
#         add_page 的 TAX_NAME = "稅金" 目前沒有被用到。
#   ● 加一個品項欄位（例：折扣）
#       鏈很長，照順序：
#         1. database._create_tables 的 order_items 加欄位；舊 shop.db 要 ALTER TABLE（note_database.py 食譜 C）
#         2. models.Item.__init__ 加參數（放最後面）
#         3. database._insert_items、database._get_items 兩處同步（欄位清單、? 數量、順序）
#         4. add_page.ITEM_COLUMNS、COL_* 常數、INPUT_ORDER、set_input_row（輸入列的元件）
#         5. search_page.ITEM_COLUMNS、COL_* 常數、HEADERS、_append_item_row；COL_SOURCE 是「最後一欄」，插欄位會讓它位移
#         6. .ui 的表格欄寬（若有設）
#   ● 改「加工 / 庫存」的選項
#       文字：source_dialog.SOURCE_TEXTS；資料庫的值：database.SOURCE_PROCESS / SOURCE_STOCK；
#       ⚠ order_items.source 有 CHECK (source IN ('加工', '庫存'))，SQLite 不能 ALTER 改 CHECK，要重建表。
#   ● 改請款單的長相 / 文字
#       用 Word 開 app/assets/請款單模板.docx 改（保留 {{ }} 與 {%tr %} 標記）；要多印欄位 → print.build_data 加 key。（note_print.py 食譜 A）
#   ● 改一張 A4 排幾張請款單 / 版面邊界
#       print.merge_invoices_to_a4、_setup_sheet_table 與 _A4_*、_CELL_* 常數。INVOICES_PER_SHEET 只是給畫面顯示用的數字，改它不會改排版。
#   ● 改地址標籤
#       app/assets/標籤模板.docx；print.print_labels；LABELS_PER_SHEET = 12
#   ● 改結算日 / 會計週期怎麼切
#       print.period_of、_settle_date、split_by_settle_day；畫面端是 company_page.read_settle_day / show_settle_day；
#       資料庫的限制是 settle_day 0~31。
#   ● 改預設常用品名
#       database.DEFAULT_CATALOG_ITEMS 只在 item_catalog「是空的」時放進去（第一次建表）；已有資料的 shop.db 不會再變。
#       （database.py 有 add_catalog_item / delete_catalog_item，但目前沒有畫面呼叫它們。）
#   ● 輸出的 Word 檔放哪
#       paths.EXPORT_DIR（使用者「文件」資料夾底下的 HardwareStore匯出）
#   ● 備份保留幾天
#       backup.KEEP_DAYS = 7
#
# 【目前資料庫有、但畫面還沒有用到的東西】（database.py 已有函式，ui 沒呼叫）
#   add_catalog_item / delete_catalog_item、get_all_companies、
#   get_companies_with_quotes、get_settle_day / set_settle_day、set_next_label_cell、print.print_invoice（單張測試用）、approve_invoice。


# =====================================================================================
# 8. 周邊：備份、安裝、啟動、怎麼執行
# =====================================================================================
# 【備份 app/backup.py】
#   每次開程式、動資料庫「之前」，把 shop.db 備份到 local/backup/shop_20261210_143005.db（檔名是時間），超過 7 天的自動刪掉。
#   用 sqlite3 自己的 backup 功能，不是直接複製檔案，所以備份一定是完整的。備份失敗不會讓程式打不開，只在終端機印原因。
#   還原：先關掉程式 → 把想要的備份複製到 HardwareStoreSalesSystem/local/ → 改名成 shop.db 蓋掉原本的。
#   手動備份一次：  python -m app.backup
#
# 【更新 update.bat】舅舅要更新時才按：下載 GitHub main 的 zip → 把整個資料夾搬進 previous\ → 放新版 → 把 local\ 複製回來。
#   他的資料（local\）不會被動；merge\ 會被換掉。細節、失敗還原、怎麼測：note_bat.py。
#
# 【新電腦安裝 setup.bat】只要執行一次：
#   找 Python（先 py -3，再 python）→ 沒有就用 winget 裝 Python 3.12（裝完要關掉視窗再點一次）→ pip install -r requirements.txt
# 【日常啟動 start.bat】雙擊：
#   檢查 PyQt6 / docx / docxtpl 能不能 import（不行就叫你先跑 setup.bat）→ python main.py → 程式當掉（結束碼不是 0）時暫停，讓你看得到錯誤訊息。
#   .bat 檔要保持純英文（ASCII）：繁體中文 Windows 的命令列用 Big5 讀 .bat，UTF-8 的中文會被當成指令亂執行。
#
# 【怎麼執行】一律在 HardwareStoreSalesSystem/（main.py 旁邊）：
#   python main.py                  跑整個程式
#   python -m app.print             單獨測試列印（-m 的寫法才找得到 app 這個套件）
#   python -m app.database          只建表
#   python -m app.backup            手動備份
#   ✗ 不要 cd app 再 python print.py：會 ModuleNotFoundError: app（from app.xxx 要從最外層才找得到）
#   ✗ 不要在 VS Code 直接對 app/xxx.py 按 Run，原因同上（改用終端機 python -m）。
#
# 【套件】requirements.txt：PyQt6（畫面）、docxtpl（Word 模板填空）、python-docx（Word 排版）。
#   pip 的名字是 python-docx / docxtpl，程式裡 import 的名字是 docx / docxtpl。


# =====================================================================================
# 9. 小抄的閱讀地圖
# =====================================================================================
#   遇到的問題                                              去哪看
#   不知道要改哪個檔案 / 一個動作怎麼跑                      note_overview.py（這份）第 4、7 節
#   元件怎麼找、按鈕怎麼接、表格怎麼用、訊息框、彈出視窗      note_ui.py
#   findChild / connect / lambda / QTableWidget / QDialog    note_ui.py（目錄第 3、4、12、14-B 節）
#   請款單、地址標籤、Word 模板、A4 排版                      note_print.py
#   SQL、sqlite3、commit / rollback、改欄位、新增資料表       note_database.py
#   bat 語法、update.bat / update.ps1 怎麼更新、local/、第一次部署給舅舅   note_bat.py（舅舅看的操作步驟在 ../使用說明.txt）
#   資料庫函式有哪些、回傳什麼                                note_database.py 第 8 節（UI 看到的版本在 note_ui.py 第 18 節）
#   合併兩台電腦的資料（merge/）                              note_merge.py（舅舅的操作說明：merge/合併說明.txt）
#   bat 語法、update.bat 怎麼更新、local/、第一次部署          note_bat.py（舅舅的操作步驟：使用說明.txt）
#   錯誤訊息看不懂                                            每份最後一節都有「常見錯誤與解法」表
#
#   一個建議的讀法：先讀這份第 2～4 節建立整體印象 → 想改某個功能時查第 7 節 → 再翻對應小抄查語法。

'''
local_config.json
{
  "export_dir": "~/OneDrive/Desktop"
}
'''
