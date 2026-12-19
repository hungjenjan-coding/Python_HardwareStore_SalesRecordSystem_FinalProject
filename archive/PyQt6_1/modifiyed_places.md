### 1

```python
from PyQt6.QtWidgets import (
    QComboBox,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QTableWidgetItem,
    QTabWidget,
)
...
class ...
        self.company_comboBox = self.findChild(object, "company_comboBox")  # 公司選單 / 顯示區
        self.dateEdit = self.findChild(object, "dateEdit")  # 估價單日期元件

        self.additem_lineedit = self.findChild(QLineEdit, "additem_lineedit")  # 品名輸入框
```

這裡gemini全部都用object來代替，但實際上它們都有他們的特殊的Qobject
例如QtabWidget等
