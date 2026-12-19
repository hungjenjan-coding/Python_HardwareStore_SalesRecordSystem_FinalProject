from PyQt6.QtWidgets import QApplication, QWidget, QMainWindow, QLineEdit, QPushButton, QTextEdit, QVBoxLayout
from PyQt6.QtGui import QIcon
import sys
from PyQt6 import uic

##########
# when running in VSCode, change VSCode terminal working directory
# to the folder which this .py is in.  
# run this command in terminal and without { }
# C:xxxx\xxxx\xxxx> cd {paste the whole address of current folder }
##########
#  
UIPATH=".\\practice.ui"
ICONPATH='.\\icon.ico'
# everything is a module, module divided to classes
##建立.ui時選Main Window 範本，.ui 最外層就是 QMainWindow，
# class 就要繼承 QMainWindow。
# 如果選的是 Widget 範本，就要繼承 
# 在 Qt Designer 用 Main Window 範本開新檔時，
# 會看到上方已經有一條選單列，下方有狀態列。
# 你拉進去的按鈕、表格，其實都放在 centralwidget 裡面，
# 而不是直接放在視窗上。
# 物件檢視器（Object Inspector）裡可以看到這一層。
# QWidget：只有一個空白區域
class MyApp(QMainWindow): #QWidget 在連接.ui時會報錯
    def __init__(self):
        super().__init__()
        uic.loadUi(UIPATH,self)
        #這步把新增的所有東西，變成self.<variablename>
        #目前有sendButton,lineInput,label是定義在.ui裡
        self.setWindowTitle('AppName')
        self.sendButton.clicked.connect(self.youSaidSth)

    def youSaidSth(self):
        inputText = self.lineInput.text()
        self.label.setText(f'you said {inputText}.')


        
if __name__== '__main__':

#app = QApplication(sys.argv) # sys.argv 讓你在檔案執行在cmd時可以傳入參數
    app = QApplication([]) 

    # initial and show a winodw 
    window=MyApp()
    window.show()
    try:
        sys.exit(app.exec())
    except SystemExit:
        print('window closed')