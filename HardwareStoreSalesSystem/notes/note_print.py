"""
note_print.py —— app/print.py（請款單、地址標籤列印）的小抄

【範圍】print.py 用到的「非標準函式庫」東西：
        python-docx（import docx …）、docxtpl（Word 模板）、lxml 的元素操作（python-docx 底層），
        以及 print.py 呼叫的專案函式（app.database / app.models / app.paths）的形狀。
        標準函式庫（os、calendar、datetime、copy.deepcopy）不在這裡。

【怎麼讀】每一段是：形狀（中文是要你替換的部分）→ 說明 → 例（專案真實的一行）。 → 代表「回傳」。
        整份只有註解，可以用 Ctrl+F 搜關鍵字（例如 "DocxTemplate"、"tblPr"、"twip"）。

【目錄】
    1. 這個檔案在做什麼：資料 → 模板 → .docx
    2. 套件一覽與安裝
    3. docxtpl：用 Word 模板「填空」
         3-A 基本四步   3-B 模板裡怎麼寫（Jinja 語法）   3-C 餵給模板的資料形狀（本專案兩份）
         3-D 容易出事的地方（特殊字元、tag 被 Word 切開）
    4. python-docx：讀、改、存 Word 檔
         4-A 開檔存檔   4-B 頁面設定   4-C 表格   4-D 單位（twip / Cm / Pt）
    5. 底層 XML：python-docx 沒有的功能要自己動手（OxmlElement / qn / lxml）
         5-A 工具函式   5-B Word XML 名詞對照   5-C 本專案「A6 排進 A4」每一行在做什麼
    6. 專案函式（print.py 呼叫的）速查：database / models / paths
    7. print.py 自己的函式地圖（誰呼叫誰、輸入輸出）
    8. 組合食譜：想改某個地方時怎麼拼
    9. 常見錯誤與解法
"""

# =====================================================================================
# 1. 這個檔案在做什麼：資料 → 模板 → .docx
# =====================================================================================
#   【請款單】
#     資料庫的銷貨單 ──(依公司結算日分「期」)──> dict（公司名稱、前期、本月、總欠額）
#          ──(docxtpl 填進 請款單模板.docx，一張 A6)──> 好幾張 A6 的 XML
#          ──(python-docx + 手寫 XML 排成 2x2 表格)──> 一頁 A4 放 4 張的 .docx，存到 EXPORT_DIR
#   【地址標籤】
#     待印公司 list ──> {"rows": [[左格, 右格], ...]} ──(docxtpl 填進 標籤模板.docx)──> .docx
#
#   分兩段想：
#     (a) 算數字、分週期、整理資料  → 純 Python（period_of / split_by_settle_day / build_data / invoice_data）
#     (b) 把資料放進 Word          → docxtpl（填空）+ python-docx（排版）
#   要改「印出來的樣子」通常只改 .docx 模板；要改「算法」改 (a)；要改「一張 A4 怎麼排」改 (b) 的 merge 那段。


# =====================================================================================
# 2. 套件一覽與安裝
# =====================================================================================
#   import 寫法                               pip 套件名       用來做什麼
#   from docx import Document                 python-docx      開 / 建 / 存 .docx
#   from docx.shared import Twips             python-docx      長度單位
#   from docx.oxml import OxmlElement         python-docx      自己建一個 XML 元素
#   from docx.oxml.ns import qn               python-docx      把 "w:p" 轉成完整標籤名
#   from docxtpl import DocxTemplate          docxtpl          Word 模板填空（底層用 Jinja2）
#   （python-docx 底層是 lxml，所以元素有 findall / append / remove 等 lxml 方法）
#
#   安裝：  pip install python-docx docxtpl      （requirements.txt 已列：docxtpl、python-docx）
#   注意：  import 時叫 docx，但 pip 要裝的名字是 python-docx（不是 docx，那是另一個舊套件）。


# =====================================================================================
# 3. docxtpl：用 Word 模板「填空」
# =====================================================================================
# 概念：你在 Word 裡把模板排得漂漂亮亮，需要變動的地方寫成 {{變數}}；程式只負責把資料塞進去。
#       版面（字型、表格、線條）全部由 Word 控制，程式碼不用管。
#
# ---------- 3-A 基本四步 ----------
#   from docxtpl import DocxTemplate
#   doc = DocxTemplate(模板.docx的路徑)       # 1. 開模板
#   doc.render(資料dict)                      # 2. 填空（資料的 key 對應模板裡的變數名）
#   doc.save(輸出路徑)                        # 3. 存成新檔（模板本身不會被改）
#   例：doc = DocxTemplate(LABEL_TEMPLATE_DIR); doc.render({"rows": rows}, autoescape=True); doc.save(out_path)
#   render 一律加 autoescape=True（原因見 3-D 第 1 點）。
#
#   doc.docx                                  # → 底下那個 python-docx 的 Document 物件（填完空後還想用 python-docx 改，就從這拿）
#   例：_render_invoice 把填好的內容「拿出來」而不存檔：
#       doc = DocxTemplate(INVOICE_TEMPLATE_DIR)
#       doc.render(data, autoescape=True)
#       body = doc.docx.element.body                      # 本文的 XML 根（第 5 節）
#       [deepcopy(el) for el in body if el.tag != qn("w:sectPr")]   # 複製所有內容，但不要「頁面設定」(sectPr)
#   每張請款單都「重新建一個 DocxTemplate」（本專案做法）；同一個物件重複 render，後一次會蓋掉前一次，不會累加。
#
# ---------- 3-B 模板裡怎麼寫（在 Word 裡直接打字，Jinja2 語法） ----------
#   {{變數名}}                      顯示一個值              請款單：{{公司名稱}}台照、{{總欠額}}
#   {{物件.屬性}}                   dict 的 key 或物件屬性   {{本月.金額}}（本月是個 dict，用 . 取 key）
#   {{串列[0].屬性}}                取 list 第幾個           標籤：{{row[0].zip_code}}
#   {% if 條件 %} ... {% endif %}   有條件才顯示             標籤：{{row[0].name}}{% if row[0].name %}　台啟{% endif %}
#                                                            （空白標籤 name 是 ""，所以不會印「台啟」）
#   {%tr for x in 串列 %}           「整列表格」重複，每個 x 產生一列
#   {%tr endfor %}                  重複範圍結束
#   例：請款單的前期表格：
#       ┌ {%tr for m in 前期 %}                      ← 這一列只放標記，印出來不會有
#       │ 前{{m.月份}}月份金額 {{m.金額}} 稅額 {{m.稅額}} 尚欠 {{m.尚欠}}   ← 這一列會重複 len(前期) 次
#       └ {%tr endfor %}                             ← 這一列也只放標記
#   {%tr ... %} 的規則：for 和 endfor 各自要「單獨佔一整列表格列」，中間夾的列才會被重複。
#   變數名可以是中文（Jinja2 支援），資料 dict 的 key 就要用一模一樣的中文。
#   其他 docxtpl 標記（本專案沒用到，需要時再查）：{%p ... %} 整段落重複、{%r ... %} 文字片段、
#       InlineImage 插圖、RichText 行內格式。
#
# ---------- 3-C 餵給模板的資料形狀（本專案兩份） ----------
#   【請款單模板.docx】  ← build_data() 產生，也是 invoice_data() 的回傳值
#   {
#     "公司名稱": "某某五金行",
#     "前期": [ {"月份": " 8", "金額": "12,000", "稅額": "600", "尚欠": "12,600"}, ... ],   # 可以是空 list
#     "本月": {"月份": "10", "金額": "5,000", "稅額": "250"},
#     "總欠額": "17,850",                      # 前期尚欠合計 + 本期金額 + 本期稅額
#   }
#   → 所有數字「已經轉成字串」（_fmt 加千分位），模板只管顯示，不做運算。
#
#   【標籤模板.docx】  ← print_labels() 產生
#   {"rows": [ [格1, 格2], [格3, 格4], ... ]}       # 每列兩格（模板是兩欄並排）
#   每一格： {"zip_code": "100", "address": "台北市…", "name": "某某五金行"}
#   空白格（跳過已用過的貼紙位置）：_BLANK = {"zip_code": "", "address": "", "name": ""}
#
# ---------- 3-D 容易出事的地方 ----------
#   1) 特殊字元會讓文字消失。 docxtpl 預設 autoescape=False，資料裡有 &、<、> 時，
#      產生的 XML 會壞掉，整段文字不見（實測：公司名 "A&B <公司>" 整行「台照」那段消失，而且沒有報錯）。
#      形狀：  doc.render(資料, autoescape=True)
#      原理：  .docx 裡的文字是 XML，& < > 在 XML 有特殊意思；autoescape=True 會先把它們轉成
#              &amp; &lt; &gt; 再放進去，Word 顯示時會還原成原本的字元。
#      本專案兩處 render 都已加上（_render_invoice、print_labels），程式碼旁有註解寫原因。
#      以後自己新增 render 時也要加，不然同樣的問題會再出現。
#   2) 在 Word 裡打 {{ }} 或 {% %} 時，Word 可能把它切成好幾段（拼字檢查、中途改格式會造成）。
#      切開後 docxtpl 認不出來，輸出會留著原樣或報 Jinja 語法錯誤。
#      解法：在記事本打好整串，再「純文字貼上」進 Word；或把那串字全選後清除格式。
#   3) 模板檔案不要在 Word 開著的時候讀（Windows 會鎖檔，PermissionError）；輸出的 .docx 也一樣，
#      同名檔案正被 Word 開著，save 會失敗。所以標籤檔名加時間戳（地址標籤_20261211_1530.docx）。


# =====================================================================================
# 4. python-docx：讀、改、存 Word 檔
# =====================================================================================
# 本專案用法的特色：不是「從零寫文件」，而是「拿模板當底，清掉內容，改成 A4，塞進表格」。
#
# ---------- 4-A 開檔存檔 ----------
#   from docx import Document
#   doc = Document(.docx路徑)       # 開現有檔（用模板當底，樣式、字型都會繼承）
#   doc = Document()                # 或建一份全新空白文件（本專案沒用）
#   doc.save(輸出路徑)               # 存檔（可以另存新檔）
#   doc.element.body                # → 本文的 XML 根元素（第 5 節）；底下依序是 段落 <w:p>、表格 <w:tbl>、頁面設定 <w:sectPr>
#   例：doc = Document(INVOICE_TEMPLATE_DIR)
#       body = doc.element.body
#       for el in list(body):                        # list(...) 先拷貝一份再刪，邊走邊刪才不會跳掉
#           if el.tag != qn("w:sectPr"):             # 留下頁面設定，其他內容全清掉
#               body.remove(el)
#
# ---------- 4-B 頁面設定 ----------
#   sec = doc.sections[0]                            # 第一節（沒有分節的文件就只有這一個）
#   sec.page_width = Twips(11906); sec.page_height = Twips(16838)         # 紙張大小
#   sec.top_margin = sec.bottom_margin = Twips(284)                        # 上下邊界（連續賦值：兩個都設）
#   sec.left_margin = sec.right_margin = Twips(284)                        # 左右邊界
#   例：A4 = 11906 x 16838 twip；A6 = 5953 x 8391 twip；A4 剛好放 2x2 張 A6。
#
# ---------- 4-C 表格 ----------
#   table = doc.add_table(rows=列數, cols=欄數)    # 在文件最後加表格 → Table
#   table.cell(列, 欄)                              # → 那一格 Cell（0 開始）
#   table.rows / table.columns                      # → 所有列 / 所有欄（可以 for、可以 enumerate）
#   row.cells                                       # → 這一列的所有 Cell
#   col.width = Twips(…) ; cell.width = Twips(…)    # 設定欄寬 / 格寬
#   table._tbl / row._tr / cell._tc                 # 底層 XML 元素（底線開頭＝「官方沒公開」，但要寫 python-docx 沒有的功能時只能走這條路）
#   table._tbl.tblPr                                # → 表格屬性元素（<w:tblPr>）
#   row._tr.get_or_add_trPr()                       # → 列屬性（<w:trPr>），沒有就建立
#   cell._tc.get_or_add_tcPr()                      # → 格屬性（<w:tcPr>），沒有就建立
#   例：「第 i 張請款單放第 (i//2) 列、第 (i%2) 欄」
#       cell = table.cell(i // 2, i % 2)
#       // 是整數除法（5//2=2），% 是餘數（5%2=1）：由左到右、由上到下填滿 2 欄的表格
#
# ---------- 4-D 單位 ----------
#   from docx.shared import Twips            # 還有 Cm、Mm、Pt、Inches 可用，用法一樣：Cm(1)、Pt(12)
#   twip = 1/20 點(pt) = Word 內部真正的單位。  1 公分 = 567 twip；  5 mm ≈ 283 twip；  1 pt = 20 twip
#   Twips(567).cm → 1.0     Cm(1).twips → 567     Pt(1).twips → 20     （都是 python-docx 的 Length 物件）
#   直接寫在 XML 屬性裡的數字（w:w、w:val…）是 twip 的整數（dxa 單位），不用經過 Twips()。


# =====================================================================================
# 5. 底層 XML：python-docx 沒有的功能要自己動手
# =====================================================================================
# 為什麼需要：python-docx 沒有提供「固定列高」「隱藏框線」「格子內邊界」「固定版面」等設定，
#             只能自己往 XML 裡加 <w:...> 元素。.docx 本質上是 zip 包著一堆 XML，
#             Word 的版面設定都是 XML 標籤與屬性（可以把 .docx 改副檔名成 .zip 解壓，看 word/document.xml）。
#
# ---------- 5-A 工具函式 ----------
#   from docx.oxml import OxmlElement
#   from docx.oxml.ns import qn
#
#   qn("w:p")                      → "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}p"
#                                    把「w:標籤」轉成 lxml 認得的完整標籤名；找標籤、設屬性都要先 qn。
#   OxmlElement("w:tblBorders")    → 建一個全新的 XML 元素（還沒掛到任何地方）
#   el.set(qn("w:val"), "nil")     → 設定屬性（值一定要是字串，所以用 str(v)）
#   parent.append(el)              → 把 el 加到 parent 的「最後面」
#   parent.insert(位置, el)        → 插在第幾個子元素的位置
#   parent.remove(el)              → 拿掉子元素
#   parent.findall(qn("w:tblW"))   → 找出「直接子元素」中標籤符合的（list）
#   el.tag                         → 這個元素的完整標籤名；比對：  el.tag != qn("w:sectPr")
#   list(parent)                   → 所有子元素（list，可以 .index(元素)）
#   deepcopy(el)                   → 完整複製（標準庫 copy）：把元素放進別的地方前先複製，不然會從原處「被搬走」
#
#   本專案的小工具（print.py 的 _set）：建元素 + 設屬性 + 掛上去 + 回傳它，一行完成
#       def _set(parent, tag, **attrs):
#           el = OxmlElement(tag)
#           for k, v in attrs.items():
#               el.set(qn(f"w:{k}"), str(v))
#           parent.append(el)
#           return el
#       用法： _set(tblPr, "w:tblW", w=11338, type="dxa")    等於加上  <w:tblW w:w="11338" w:type="dxa"/>
#              mar = _set(tblPr, "w:tblCellMar")             回傳元素，所以可以接著往它裡面再 _set
#
# ---------- 5-B Word XML 名詞對照（w: 開頭） ----------
#   w:p          段落                      w:tbl        表格          w:tr   表格列        w:tc   儲存格
#   w:sectPr     頁面設定（紙張、邊界）    w:tblPr      表格屬性       w:trPr 列屬性        w:tcPr 格屬性
#   w:tblW       表格總寬度                w:tblInd     表格整體往右縮排
#   w:tblBorders 表格框線（子元素 top/left/bottom/right/insideH/insideV，val="nil" = 不畫）
#   w:tblLayout  type="fixed" 固定欄寬（不隨內容伸縮）
#   w:tblCellMar 全表預設的格子內邊界；  w:tcMar 單一格子的內邊界（子元素 top/left/bottom/right）
#   w:trHeight   列高：val=twip、hRule="exact"（固定高度，超過就切掉）；"atLeast" = 至少這麼高
#   w:cantSplit  這一列不准被分頁切開
#   w:spacing    段落間距：before/after = 段前段後、line = 行高、lineRule="exact" = 固定行高（line=20 → 1pt）
#   w:rPr        文字格式；其下 w:sz val = 字體大小，單位是「半點」（val=2 → 1pt）
#   dxa          屬性 type 的值，意思是 twip。
#   ⚠ Word 對子元素的「順序」很嚴格（例如 tblPr 內要依 tblStyle, tblW, tblInd, tblBorders, tblLayout, tblCellMar, tblLook 排），
#     順序錯了 Word 開檔會說檔案毀損。所以 print.py 先把 python-docx 預設放的 tblW、tblLook 刪掉，再照順序一個個加。
#
# ---------- 5-C 本專案「A6 排進 A4」每一行在做什麼（merge_invoices_to_a4） ----------
#   1. doc = Document(INVOICE_TEMPLATE_DIR)           用模板當底（樣式、字型一致）
#   2. 清掉 body 裡除了 sectPr 以外的東西
#   3. 改頁面成 A4、四邊 5 mm 邊界
#   4. rows = (len(data_list) + 1) // 2               幾張單就幾列（每列 2 張，奇數張要進位）
#      table = doc.add_table(rows=rows, cols=2)
#   5. _setup_sheet_table(table)：固定欄寬 → 每格寬 = A4 一半減邊界；不畫框線；每列固定高度；
#      每格的內邊界調成「讓每張 A6 的內容離自己四邊都是 1 公分」。
#   6. 對每張單：清掉新格子預設的空段落 → _render_invoice(data) 取回該單的 XML 元素 → append 進格子。
#      Word 規定「格子的最後一個東西必須是段落」，所以最後不是 w:p 就補一個空的。
#   7. 在表格後面補一個縮到 1pt 的段落：Word 規定表格後必須有段落，否則自動補一個正常大小的，
#      會被擠到下一頁，變成多一頁空白。
#   8. doc.save(out_path)
#   【常數】_A4_W/_A4_H、_PAGE_MARGIN=284(5mm)、_CELL_MARGIN=283、_A6_MARGIN=567(1cm)、
#          _CELL_W = A4 寬一半 − 邊界、_ROW_H_TOP = A4 高一半 − 邊界、_ROW_H_BOTTOM=8000（比一半略小，避免多一頁）
#   【踩過的坑（程式註解有寫）】
#     - Word 的「固定列高」不含格子下邊界，設了下邊界整列會變高被擠到下一頁 → 下邊界一律 0。
#     - Word 預設把表格往左推「格子左邊界」那麼多 → 用 tblInd 往右推回來，格子邊才會對齊頁邊界。


# =====================================================================================
# 6. 專案函式（print.py 呼叫的）速查：database / models / paths
# =====================================================================================
# 【app.paths】（都是絕對路徑字串，來自 paths.py 的常數）
#   EXPORT_DIR            輸出的 .docx 放哪（使用者「文件」資料夾底下的 HardwareStore匯出，程式會自動建立）
#   INVOICE_TEMPLATE_DIR  請款單模板.docx 的完整路徑（名字有 DIR 但其實是「檔案」路徑）
#   LABEL_TEMPLATE_DIR    標籤模板.docx 的完整路徑
#
# 【app.database】  from app.database import ...
#   get_company(公司編號)                                  → Company 或 None
#   get_quotes_by_company(公司編號, 開始日期, 結束日期)     → [Quote, ...]（日期是 'YYYY-MM-DD' 字串；每張單含 items）
#   MONTH_END                                              → 0，公司 settle_day = 0 代表「月底結算」
#   --- 請款單待印佇列 ---
#   get_pending_invoices()                                 → [(queue_id, company_id, start_date, end_date), ...]
#   mark_invoices_printed([queue_id, ...])                 → 標記為已印（印完才呼叫，失敗的不標，下次還會印）
#   --- 標籤待印佇列 ---
#   enqueue_label(公司編號)                                → "Success" / "AlreadyQueued" / "IntegrityError"
#   get_pending_labels()                                   → [(queue_id, Company), ...]，照加入順序
#   get_next_label_cell()                                  → int 0~11：貼紙這一張的下一個空格位置（由左到右、由上到下）
#   mark_labels_printed([queue_id, ...], next_cell)        → 標記已印 + 更新下一個空格位置（同一次寫入）
#
# 【app.models】
#   Company：company_id, name, address, zip_code（可能 None）, settle_day
#   Quote：company_id, order_date('YYYY-MM-DD'), company_name, items[list of Item], order_id
#   Item：item_name, quantity, unit_price, amount, ...（品名含「稅」字的那列是稅金）
#   AllQuotesCurrentPeriod(quotes, 週期開始日字串) —— 一個會計週期的彙總：
#       .quotes / .quotes_count            這一期的單 / 幾張
#       .month_name                        月份名稱（開始日 15 號含以前算當月，之後算下個月；例 " 8"、"10"）
#       .month_amount / .month_tax / .month_total     金額（不含稅）/ 稅額 / 兩者加總
#   建立時就會自動算好金額與稅額（品名含「稅」的歸稅額）。


# =====================================================================================
# 7. print.py 自己的函式地圖（誰呼叫誰、輸入輸出）
# =====================================================================================
#   ---- 請款單：算資料 ----
#   _to_date("2026-12-11")            → date           字串轉日期
#   _fmt(12345)                       → "12,345"       千分位字串
#   _prev_month / _next_month(年, 月) → (年, 月)       上一個月 / 下一個月（跨年處理）
#   _settle_date(年, 月, settle_day)  → date           那個月的結算日；月底或超過當月天數 → 當月最後一天
#   period_of(date, settle_day)       → (開始date, 結束date)    這個日期屬於哪一期
#   split_by_settle_day(quotes, settle_day, 開始date, 結束date)
#                                     → [AllQuotesCurrentPeriod, ...] 由舊到新，最後一個是本期
#   build_data(company, periods)      → 模板 dict（第 3-C 節）   前期只放「有單的」；本期不印尚欠
#   invoice_data(公司編號, 開始, 結束)  → 模板 dict；查不到公司 / 日期顛倒 / 沒有單 → ValueError（訊息可直接給使用者看）
#
#   ---- 請款單：排版輸出 ----
#   _render_invoice(data)             → [XML 元素]   填好一張 A6 的內容（第 3-A 節）
#   _set(parent, tag, **屬性)         → 元素         建 XML 元素的小工具（第 5-A 節）
#   _setup_sheet_table(table)         → None         設定 2x2 表格的格式（第 5-C 節）
#   merge_invoices_to_a4(data_list, out_path)  → out_path   多張排進 A4 並存檔
#   print_invoice(公司編號, 開始, 結束)          → .docx 路徑  單獨一張（測試用）
#   print_pending_invoices()          → (請款單路徑, 標籤路徑, 失敗清單)；佇列空 → (None, None, [])
#                                       做的事：讀佇列 → 每筆 invoice_data（失敗的記到失敗清單）→ 合併存檔
#                                              → mark_invoices_printed → 把這些公司加進標籤佇列 → print_pending_labels
#   approve_invoice(公司編號)         → enqueue_label 的結果   「請款單審核通過」時把公司加進標籤佇列
#
#   ---- 地址標籤 ----
#   print_labels(companies, skip=0, out_name=...)  → .docx 路徑
#        cells = [空白] * skip + 每家公司一格；補成偶數；每兩格一列 → {"rows": rows} 填模板
#        常用切片：  [cells[i:i+2] for i in range(0, len(cells), 2)]  → 每 2 個一組（range 第三個參數是步長）
#   print_pending_labels()            → .docx 路徑 或 None（佇列空）
#        next_cell = (skip + 這次印幾張) % 12    % 12：滿 12 張一頁就回到 0
#   常數：INVOICES_PER_SHEET = 4（一張 A4 幾張請款單）、LABELS_PER_SHEET = 12（一頁幾格標籤）
#
#   ---- 與 UI 的接點 ----
#   search_page.py 用 invoice_data（先檢查）→ db.enqueue_invoice → 使用者按「全部列印」→ print_pending_invoices()
#   小提醒：請款單是「按一次加一張進佇列，最後一次印出」，所以輸出檔名是時間戳（請款單_20261211_153045.docx），
#           而不是用公司名稱（公司名稱可能含 \ / : * ? 這些檔名不能用的符號）。


# =====================================================================================
# 8. 組合食譜：想改某個地方時怎麼拼
# =====================================================================================
# ---- 食譜 A：請款單上多印一個欄位（例：「業務員」）----
#   1. 用 Word 開 請款單模板.docx，在想放的位置打  {{業務員}}（照 3-D 注意事項，用純文字貼上）
#   2. build_data() 回傳的 dict 加一行  "業務員": company.xxx   （資料從哪來要先有）
#   3. 重新執行；若新增的是前期表格的欄位，要放在 {%tr for m in 前期 %} 夾住的那一列，
#      並在 build_data 的前期每一筆 dict 加對應的 key。
#
# ---- 食譜 B：改一張 A4 放幾張（例：2 張，左右並排）----
#   模板是 A6，A4 能放的數量由 _CELL_W、_ROW_H_*、表格 2x2 這幾個決定：
#     - INVOICES_PER_SHEET 只是給 UI 顯示用的說明文字，改它不會改排版
#     - 真正的排版在 merge_invoices_to_a4：cols=2、rows=(n+1)//2、_ROW_H_TOP/_ROW_H_BOTTOM
#     - 換紙張尺寸要同時改 _A4_W/_A4_H 與模板（模板本身是 A6）
#
# ---- 食譜 C：換一種新的單據（例：出貨單）----
#   1. 在 Word 做 出貨單模板.docx（用 {{ }}、{%tr for %}），放進 app/assets/
#   2. paths.py 加  SHIPPING_TEMPLATE_DIR = os.path.join(ASSETS_DIR, "出貨單模板.docx")
#   3. 新函式：  doc = DocxTemplate(SHIPPING_TEMPLATE_DIR); doc.render(資料dict, autoescape=True); doc.save(輸出路徑)
#   4. 若要一頁多張，照 merge_invoices_to_a4 的作法（_render_invoice 取元素 → 放進表格格子）
#
# ---- 食譜 D：輸出後想自己再用 python-docx 微調 ----
#   doc = DocxTemplate(模板); doc.render(資料, autoescape=True)
#   d = doc.docx                         # 拿到 python-docx 的 Document
#   d.paragraphs[0].text                  # 之後就是 python-docx 的世界（讀文字、加段落…）
#   doc.save(輸出)                         # 存檔仍然由 DocxTemplate 的 save 做
#
# ---- 食譜 E：列印後想直接用 Word 打開 ----（search_page.py）
#   open_path(.docx路徑)                  # search_page.py 的跨平台函式：Windows 用 os.startfile，Mac 用 open；沒程式可開會丟 OSError / CalledProcessError
#
# ---- 食譜 F：貼紙用過一部分，從中間開始印 ----
#   標籤佇列會記住「下一個空格」（get_next_label_cell）。印之前 cells = [_BLANK] * skip + 公司們，
#   前面的空白格就會對應「已經被撕掉的貼紙」。要手動調整就改資料庫裡那個位置（set_next_label_cell）。


# =====================================================================================
# 9. 常見錯誤與解法
# =====================================================================================
# 錯誤訊息 / 現象                                  原因                                          解法
# ModuleNotFoundError: No module named 'docx'     裝的套件名不對 / 沒裝                          pip install python-docx（不是 pip install docx）
# 公司名稱含 & < > 時，那行文字整個消失            docxtpl 預設不跳脫特殊字元（新寫的 render 忘了加）  render(資料, autoescape=True)
# 輸出檔裡看到原樣的 {{變數}}                      變數被 Word 切成多段 / 打錯名字 / key 對不上   模板重新純文字貼上；核對 dict 的 key
# jinja2.exceptions.TemplateSyntaxError            {% %} 沒成對（少 endfor / endif）或被切開       檢查模板；每個 for/if 都要有結尾
# PermissionError ... .docx                        檔案正被 Word 開著                            關掉 Word；或換檔名（本專案用時間戳）
# 輸出多出一頁空白頁                               表格後面沒有縮小的段落 / 列高加總超過頁高       保留 tail 段落；下邊界設 0；_ROW_H_BOTTOM 不要頂滿
# Word 說檔案毀損、無法開啟                        tblPr 等子元素順序錯、屬性值不是字串           照 5-B 的順序；_set 的屬性值用 str()
# 一張請款單的內容被切掉                           列高是 exact，前期太多放不下                   少印幾期（縮短日期範圍）或把模板字縮小
# AttributeError: 'NoneType' ... (company.xxx)    get_company 查不到回傳 None                    invoice_data 已經先檢查，自己呼叫時要判斷
# ValueError: 查不到公司編號 / 沒有任何銷貨單       invoice_data 的正常錯誤                       把 str(e) 顯示給使用者（search_page.py 就是這樣做）
# 要在 import 時 python app/print.py 失敗           檔案用 from app.xxx import（絕對 import）      在 HardwareStoreSalesSystem/（main.py 旁邊）執行 python -m app.print
