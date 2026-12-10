class Company:
    def __init__(self, company_id, name, address, zip_code, settle_day):
        print('models.py Company.__init__()')
        self.company_id = company_id   # 舅舅自訂的編號，如 "2-3"
        self.name = name
        self.address = address
        self.zip_code = zip_code
        self.settle_day = settle_day
        


class Item:
    def __init__(self, item_name, quantity, unit_price, amount,
                 outer_diameter=None, thickness=None, angle=None,
                 inner_diameter=None, teeth=None, note="", item_id=None, source=None):
        print('models.py Item.__init__()')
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
        # 這一項是加工還是庫存（給之後的數據分析用）："加工" / "庫存" / None（不算，例如稅金、運費）
        self.source = source


class Quote:
    """一張銷貨單的完整內容：哪個公司、哪一天、裡面有哪些item"""
    def __init__(self, company_id, order_date, company_name, items=None, order_id=None):
        print('models.py Quote.__init__()')
        self.company_id = company_id
        self.order_date = order_date    # 'YYYY-MM-DD'
        self.company_name = company_name
        # 這裡不能寫成 items=[]，不然所有沒傳items，
        # 使用預設值的Quote會共用同一個list
        # 因為 item = [] 在編譯瞬間預設設好了，就不再動了
        # 好的寫法有條件句，每次實際跑到時都會做一個決定，然後設定，所以會新建
        # 防讀資料的時候
        # 先查單號，建立quote，讀一筆item加一筆item -> 建立時使用預設值
        self.items = items if items is not None else []
        self.order_id = order_id        # 存進DB前是None

class AllQuotesCurrentPeriod:   
    '''All Quotes in Current Period'''

    def __init__(self, quotes: list, p_start_d: str):
        print('models.py AllQuotesCurrentPeriod.__init__()')
        # period start date

        self.quotes=quotes
        self.quotes_count=len(quotes)
        self.month_name: str
        self.month_amount: int
        self.month_tax: int
        self.month_total: int

        ## p_start_d expect "YYYY-MM-DD", parse it
        self.periodStartDate=list(p_start_d.split('-'))

        self.month_name=self.get_periodStartDate()

        # calculate monthAmount monthTax monthTotal
        self.month_amount=0
        self.month_tax=0
        for quote in quotes:
            for item in quote.items:
                if '稅' not in item.item_name:
                    self.month_amount+=item.amount
                else:
                    self.month_tax+=item.amount
        self.month_total=self.month_amount+self.month_tax


    def get_periodStartDate(self):
        print('models.py AllQuotesCurrentPeriod.get_periodStartDate()')
        ## use date to determine which month is current accounting period
        ## month name
        monthName=[0,' 1',' 2',' 3',' 4',' 5',' 6',' 7',' 8',' 9','10','11','12']

        if int(self.periodStartDate[2])<=15:   # 15 號(含)以前開始，算當月
            return monthName[int(self.periodStartDate[1])]
        
        else: 
            ##counts as next month, but addition encounter issue like 12+1=1
            if int(self.periodStartDate[1])==12:
                return monthName[1]
            else:
                return monthName[int(self.periodStartDate[1])+1]




