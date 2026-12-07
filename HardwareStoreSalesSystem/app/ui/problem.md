### 1

```python
        company = database.get_company(cid)  # 向 database 查詢該公司編號對應的公司名稱
        if company:  # 若有查到公司名稱
            self.label_company_name.setText(company.name)  # 顯示查到的公司名稱
        else:  # 若查無此公司編號
            self.label_company_name.setText("查無此公司（將以編號紀錄）")  # 顯示提示文字
```

line 109
什麼是將以編號紀錄?

### 2

```python
        database.save_transaction_records(packed_items)  # 呼叫 database 模組將這組交易紀錄存入儲存區／資料庫
        self.receive_records_for_query(packed_items)  # 將這組紀錄丟給查詢交易紀錄流程並刷新顯示
```

line 243
沒有save_transaction_records這種東西，這段是什麼概念?

record是dict
packed_item是list裡面放dict
然後再呼叫database不太對勁

然後這段雖然不太合理，但他的意象是不是想用dict輸入資料庫？
是的話
要改成把東西放進自訂的class裡。

再來，receive_records_for_query這個函式的意義是什麼？

```python
    def receive_records_for_query(self, new_records: list[dict]):
        """接收從記帳單整理好的一組交易紀錄，並觸發查詢交易紀錄表格重新整理"""
        _ = new_records  # 保留傳入的紀錄清單參數，供後續若需做額外提示或跳轉分頁使用
        self.refresh_query_table()  # 重新查詢並更新「查詢交易紀錄」表格畫面
```

line265
就是吃進資料，然後不存起來，然後呼叫refresh_query_table。
但是看起來refresh_query_table是操作有關查詢頁的東西。
所以會變成按下儲存鑑儲存之後經過一個沒用的函式，叫一個查詢列的函式，會用到查詢的輸入，但是我們現在還在新增頁，所以根本沒有道理。

```python
    def refresh_query_table(self):
        """向 database.query_transaction_records 查詢符合條件的紀錄，並填入查詢結果表格"""
        records = database.query_transaction_records(  # 呼叫 database 依目前篩選框條件查詢紀錄
            company_keyword=self.filter_company.text(),
            date_keyword=self.filter_date.text(),
            item_name_keyword=self.filter_name.text(),
        )

        row_keys = ["date", "company_id", "company_name"] + ITEM_KEYS  # 定義每一列要填入表格的欄位順序
        self.table_records.setRowCount(len(records))  # 依查詢到的筆數設定表格列數
        for r_idx, rec in enumerate(records):  # 逐筆交易紀錄填入表格
            for c_idx, key in enumerate(row_keys):  # 逐欄填入對應欄位值
                val = rec.get(key, "")  # 取出欄位值，若無則用空字串
                item = QTableWidgetItem("" if val is None else str(val))  # 轉成 QTableWidgetItem（None 轉空字串）
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)  # 查詢結果設為唯讀，避免誤改
                self.table_records.setItem(r_idx, c_idx, item)  # 將儲存格放入查詢表格
```

line277
那他呼叫的這個refresh_query_table，第一段裡面又呼叫了database.py的函式，但是那個函式不存在database.query_transaction_records。看他傳進去的參數是搜尋欄位的資訊，可能是想要查詢，但

這段其實有很多種篩選法
get_quotes_by_company
get_quotes_by_date
get_quotes_by_item
不能只用database.query_transaction_records替代

#val = rec.get(key, "") # 取出欄位值，若無則用空字串
這段開始完全抽象化了，照理來說向database要資料她應該會給我們自訂的class，但這裡的寫法用key，好像他當回傳是字典

#self.table_records.setItem(r_idx, c_idx, item) # 將儲存格放入查詢表格
這裡他先存起某種物件，在把物件依照行列放進去，而行列的長度取決於上面(他自己幻想的)'dict'，還有時間、公司id、公司名稱、品名、規格...之類的，這樣前面會時間、公司id、公司名稱這些一直重複，更重要的是，在.ui的畫面上沒有這些空間給他放。
