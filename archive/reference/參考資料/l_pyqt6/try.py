from PyQt6.QtWidgets import QApplication, QWidget, QMainWindow, QLineEdit, QPushButton, QTextEdit, QVBoxLayout
from PyQt6.QtGui import QIcon
import sys
##########
# when running in VSCode, change VSCode terminal working directory
# to the folder which this .py is in.  
# run this command in terminal and without { }
# C:xxxx\xxxx\xxxx> cd {paste the whole address of current folder }
##########
ICONPATH='.\\icon.ico'
# everything is a module, module divided to classes

class MyApp(QWidget): ###not connecting external .ui
    def __init__(self):
        super().__init__()
        self.setWindowTitle('AppName')
        self.setWindowIcon(QIcon(ICONPATH))
        self.resize(500,350) #width, height

        layout = QVBoxLayout()
        self.setLayout(layout)

        # widgets
        self.inputField = QLineEdit()
        button = QPushButton('&Say something') # 快捷鍵 
        button.clicked.connect(self.youSaidSth) # 設定點擊後動作
        self.output = QTextEdit()

        #這裡加上前面宣告的東西
        layout.addWidget(self.inputField)
        layout.addWidget(button)
        layout.addWidget(self.output)

    def youSaidSth(self):
        inputText = self.inputField.text()
        self.output.setText(f'you said {inputText}.')


#######################

#https://www.youtube.com/watch?v=Rj-s0l4zP8k&list=PL3JVwFmb_BnSOj_OtnKlsc2c7Jcs6boyB&index=3
#echo 有關輸入時字元遮罩的

#https://www.youtube.com/watch?v=qCrU6VZToTw&list=PL3JVwFmb_BnSOj_OtnKlsc2c7Jcs6boyB&index=7
#tablewidget 有關表格
#######################

#app = QApplication(sys.argv) # sys.argv 讓你在檔案執行在cmd時可以傳入參數
app = QApplication([]) 
app.setStyleSheet('''
    QWidget{
        font-size: 25px;
    }

    QPushButton{
        font-size:  20px;
    }

''')

# initial and show a winodw 
window=MyApp()
window.show()
sys.exit(app.exec())