
from models import Quote,AllQuotesCurrentPeriod
from docxtpl import DocxTemplate


## when "print" button is pressed
## pop up window ask for accounting cycle explicit date
## take in a list of 'dates', a list of 'quotes', company name.
## split quotes by dates into  AllQuotesCurrentPeriod
## have a list of AQCP , len= month cnt

 
# company name
# total
# quote_past_month=(月份,金額,稅額,尚欠)
# qoute_this_month=(月份,金額,稅額,尚欠)#尚欠不影印
# total= sum尚欠





doc = DocxTemplate("f.docx")      # 和 .py 同一資料夾時，直接寫檔名
# doc = DocxTemplate(r"C:\Users\hzlio\Desktop\try.docx")   # 在別的位置就寫完整路徑

a= AllQuotesCurrentPeriod([],'2020-09-11')

companyname=a.quotes[0].company_name

data = {"公司":companyname,
        p:a,


}

doc.render(data)           # 把資料填進模板
doc.save("輸出.docx")