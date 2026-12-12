# 動作 → 呼叫鏈 → 終點

「終點」= 呼叫鏈最後做事的地方（資料庫函式、跳出的訊息框、或改了畫面上的某個元件）。
資料庫函式內部的小函式（`get_connection`、`_fetch_quotes` 等）沒有往下展開，資料庫函式就算終點。

## 查詢頁 `app/ui/search_page.py`

| 動作 | 呼叫鏈 | 終點 |
|---|---|---|
| 按「查詢」、改開始或結束日期、改品名 | `refresh_query_table` → `_collect_filtered_quotes` → `db.get_quotes_by_company`、`get_quotes_by_item` 或 `get_quotes_by_date`；再回到 `refresh_query_table` → `_append_header_row`、`_append_item_row`、`_clear_totals` | 表格重畫完、下方三個金額清空 |
| 打公司編號 | `on_company_id_changed` → `db.get_company`；有查到公司再接 `refresh_query_table`（鏈同上） | 公司名稱標籤更新，加上表格重畫 |
| 點表格某一列 | `_on_selection_changed` → `_selected_order_id`、`db.get_quote` → `split_tax` → `_show_totals` | 下方金額、稅、總計更新 |
| 按 🗑️ | `delete_order` → `_selected_order_id`、`db.get_quote` → 確認框 → `db.delete_quote` → `_end_edit` → `refresh_query_table` | 單被刪掉、表格重畫 |
| 按 ✏️ | `toggle_edit` → `start_edit` → `db.get_quote` → `_append_header_row`、`_append_item_row` → `_update_edit_totals` → `_show_totals` | 表格進入修改狀態、金額顯示 |
| 修改狀態下改格子 | `_on_item_changed` → `_update_edit_totals` → `_show_totals` | 該列總額、稅、總計重算 |
| 按「更新交易紀錄」 | `save_edit` → `collect_items` → `db.update_quote` → `_end_edit` → `refresh_query_table` | 資料庫更新、回到查詢狀態 |
| 按「匯出請款單」 | `print_invoice` → `invoice_printer.invoice_data` → `db.enqueue_invoice` → 選「全部列印」才接 `_print_pending_invoices` → `invoice_printer.print_pending_invoices` → `os.startfile` | 開啟 Word 檔 |

## 新增頁 `app/ui/add_page.py`

| 動作 | 呼叫鏈 | 終點 |
|---|---|---|
| 打公司編號 | `on_company_id_changed` → `db.get_company` | 公司名稱標籤更新 |
| 輸入列打數量或單價 | `recalculate_input_amount` → `_input_text`、`parse_number` | 金額格更新 |
| 輸入列選品名 | `on_item_name_changed` → 稅金時接 `_fill_input_tax` → `_calc_tax`；一般品項則接 `recalculate_input_amount` | 輸入格鎖住或解鎖、金額更新 |
| 輸入列按 Enter | `on_input_enter` → 跳到下一格；沒有下一格就接 `add_item_row` | 游標移動，或進入新增 |
| 按「新增」 | `add_item_row` → `_append_show_row`、`clear_input_row`、`update_tax_row`、`update_total`、`_focus_first_input` | 顯示表多一列、總金額更新 |
| 按 🗑️ | `remove_item_row` → `update_tax_row` → `update_total` | 該列刪掉、總金額更新 |
| 按「儲存」 | `save_entry` → `db.get_company` → `ask_sources` → `db.add_quote` → `on_quote_saved`（註解寫是 `searchpage.refresh_query_table`）→ `clear_entry_form` | 資料庫新增、查詢頁刷新、表單清空 |

## 公司頁 `app/ui/company_page.py`

| 動作 | 呼叫鏈 | 終點 |
|---|---|---|
| 新增區按 Enter | `_on_add_enter` → 跳下一格；沒有下一格就接 `add_company` | 游標移動，或進入新增 |
| 按「新增公司」 | `add_company` → `read_settle_day` → `db.add_company` | 資料庫新增、輸入框清空 |
| 打查詢編號 | `search_company` → `db.get_company` → `show_settle_day` | 右邊四格填入公司資料 |
| 按「修改客戶資料」 | `edit_company` → `db.update_company` | 資料庫更新 |
| 按「清除客戶資料」 | `delete_company` → 確認框 → `db.delete_company` → `_clear_edit_fields` | 公司刪掉、右邊清空 |

## 備註

- `refresh_query_table` 是查詢頁最大的匯集點：查詢鍵、兩個日期、品名、公司、刪除、修改完成都會走到它，新增頁存檔後也會通知它。
- `company_page.py` 第 152、307 行的註解提到 `_on_search_id_changed`，這個函式已不存在，現在是 `search_company` 直接接 `textChanged`。
- `delete_company` 清空編號框會再觸發一次 `search_company`（`textChanged` 的副作用），結果無害。
- 「存檔後通知查詢頁」的接線在 `mainwindow.py`，是依 `add_page.py` 的註解推斷，沒有核對。
