class Company:
    def __init__(self, company_id, name, address, zip_code):
        self.company_id = company_id   # 舅舅自訂的編號，如 "2-3"
        self.name = name
        self.address = address
        self.zip_code = zip_code


class Item:
    def __init__(self, item_name, quantity, unit_price, amount,
                 outer_diameter=None, thickness=None, angle=None,
                 inner_diameter=None, teeth=None, note="", item_id=None):
        self.item_name = item_name     # 若為 '稅'，判斷為這張單的稅額那一列
        self.quantity = quantity
        self.unit_price = unit_price
        self.amount = amount
        self.outer_diameter = outer_diameter   # 外徑，特殊項目(運費/稅)可以不填，留 None
        self.thickness = thickness             # 厚度
        self.angle = angle                     # 角度
        self.inner_diameter = inner_diameter   # 內徑
        self.teeth = teeth                     # 齒數
        self.note = note
        self.item_id = item_id          # 存進DB前是None，存完DB會補上真正的id


class Quote:
    """一張銷貨單的完整內容：哪個公司、哪一天、裡面有哪些item"""
    def __init__(self, company_id, order_date, items=None, order_id=None):
        self.company_id = company_id
        self.order_date = order_date    # 'YYYY-MM-DD'
        # 這裡不能寫成 items=[]，不然所有沒傳items，
        # 使用預設值的Quote會共用同一個list
        # 因為 item = [] 在編譯瞬間預設設好了，就不再動了
        # 好的寫法有條件句，每次實際跑到時都會做一個決定，然後設定，所以會新建
        # 防讀資料的時候
        # 先查單號，建立quote，讀一筆item加一筆item -> 建立時使用預設值
        self.items = items if items is not None else []
        self.order_id = order_id        # 存進DB前是None