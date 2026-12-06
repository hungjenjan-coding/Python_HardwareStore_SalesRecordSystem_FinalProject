### 1

你的main裡面有

```python
    if os.path.exists(ui_path):  # 若同資料夾存在 accounting.ui
        window = QMainWindow()  # 建立主視窗容器
        uic.loadUi(ui_path, window)  # 載入 Qt Designer 設計的介面到主視窗
    else:  # 若尚未建立 accounting.ui
        window = build_fallback_ui()  # 使用備用介面視窗
```

會用到window，還有這裡也會，

```python
class AccountingController:
    def __init__(self, window: QMainWindow):
        """控制器初始化：依序綁定元件、建立表格、連接事件訊號並載入初始查詢資料"""
        self.window = window  # 儲存主視窗物件參考，供後續尋找子元件與跳出提示視窗使用

        self._bind_widgets()  # 動作 1：從視窗中依 objectName 抓取所有需要的 UI 元件
```

研判window的作用應該是讓你可以在沒有.ui的時候用自己的，屬於測試資料的用途，最終版不會用到，所以我改成

```python
class MyApp(QMainWindow):
    def __init__(self):
        super().__init__()
        """控制器初始化：依序綁定元件、建立表格、連接事件訊號並載入初始查詢資料"""
        uic.loadUi(UI_DIR,self)

```

### 2

你寫

```python
        self.btn_add_row: QPushButton = self.findChild(QPushButton, "btn_add_row")  # 取得「新增品項列」按鈕
        self.table_items: QTableWidget = self.findChild(QTableWidget, "table_items")  # 取得品項明細表格
        self.label_grand_total: QLabel = self.findChild(QLabel, "label_grand_total")  # 取得整張單「總金額」顯示標籤
```

這種寫法是宣告前面的變數self.btn_add_row只能是QPushButton，但是self.findChild(QPushButton, "btn_add_row")可能是QPushButton或是None，其他行也是，會出錯，所以我把宣告的刪掉

### 3

```python
        company_name = database.get_company_name(cid)  # 向 database 查詢該公司編號對應的公司名稱
```

database.py裡面沒有這種東西
有的是get_company，回傳company物件，要自己取出來

### 4

```python
        company = database.get_company(cid)  # 向 database 查詢該公司編號對應的公司名稱
        if company:  # 若有查到公司名稱
            self.label_company_name.setText(company.name)  # 顯示查到的公司名稱
        else:  # 若查無此公司編號
            self.label_company_name.setText("查無此公司（將以編號紀錄）")  # 顯示提示文字
```

什麼是將以編號紀錄?

### 5

```python
    def add_item_row(self):
        """在品項明細表格新增一列輸入元件（品名選單、規格/數量/單價輸入框、唯讀金額、備註）"""
        row = self.table_items.rowCount()  # 取得目前列數，作為新列的索引
        self.table_items.insertRow(row)  # 在表格最下方插入一個空白列

        item_name_options = database.get_item_names()  # 向 database 取得品名下拉選單選項

```

database.get_item_names()沒有這種東西
只有get_catalog_items()

### 6

```python
        if not company_id:  # 檢查是否漏填公司編號
            QMessageBox.warning(self.window, "欄位未完整", "請先輸入「公司編號」。")  # 跳出警告視窗
            return  # 中止儲存流程
        if not (yyyy.isdigit() and mm.isdigit() and dd.isdigit() and len(yyyy) == 4):  # 檢查年/月/日是否皆為數字且年份為 4 碼
            QMessageBox.warning(self.window, "日期格式錯誤", "請確認日期為 YYYY - MM - DD 數字格式。")  # 跳出格式錯誤提示
            return  # 中止儲存流程
    #...
            if not packed_items:  # 若没有任何一列有填寫資料
            QMessageBox.warning(self.window, "無品項資料", "請至少填寫一列品項資訊再儲存。")  # 提醒使用者至少填一列
            return  # 中止儲存流程
    #...
            QMessageBox.information(self.window, "儲存成功", f"已整理 {len(packed_items)} 筆品項資訊並送入「查詢交易紀錄」。")  # 顯示儲存成功訊息


```

我把self.window改成None，因為window被我刪了

### 7

```python
        database.save_transaction_records(packed_items)  # 呼叫 database 模組將這組交易紀錄存入儲存區／資料庫
        self.receive_records_for_query(packed_items)  # 將這組紀錄丟給查詢交易紀錄流程並刷新顯示
```

沒有save_transaction_records這種東西，這段是什麼概念?

record是dict
packed_item是list裡面放dict
然後再呼叫database不太對勁

然後這段雖然不太合理，但他的意象是不是想用dict輸入資料庫？
是的話
要改成把東西放進自訂的class裡

### 8

```python
    def refresh_query_table(self):
        """向 database.query_transaction_records 查詢符合條件的紀錄，並填入查詢結果表格"""
        records = database.query_transaction_records(  # 呼叫 database 依目前篩選框條件查詢紀錄
            company_keyword=self.filter_company.text(),
            date_keyword=self.filter_date.text(),
```

這段其實有很多種篩選法
get_quotes_by_company
get_quotes_by_date
get_quotes_by_item
不能只用database.query_transaction_records替代

### 9

```python
def build_fallback_ui() -> QMainWindow:
    """當尚未建立 accounting.ui 時使用的備用視窗，方便直接測試程式"""
def main(){...}
if __name__==__main__:...

```

這個在最終版不會用到，我刪了
