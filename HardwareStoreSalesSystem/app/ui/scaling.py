"""
讓 .ui 裡「用固定座標擺的元件」跟著視窗大小等比例縮放。

為什麼需要：
    userinterface.ui 每個分頁裡的元件都是用 x, y, 寬, 高 寫死的（沒有用 layout），
    所以視窗拉大、拉小時元件不會動，字也不會變。

做法（不用改 .ui，組員在 Qt Designer 裡照舊編輯就好）：
    1. 程式一開始先記下每個元件在 .ui 裡的原始位置和大小（基準）
    2. 分頁大小改變時，算出 寬的比例 sx = 現在寬 / 基準寬、高的比例 sy = 現在高 / 基準高
    3. 每個元件的 x、寬乘上 sx，y、高乘上 sy
    4. 字體大小（樣式表裡的 font-size: 24px 這種）、表格欄寬、列高、按鈕圖示也跟著縮放；
       字用 min(sx, sy)，視窗被拉成很扁或很瘦時字才不會被切掉

注意：
    - 樣式表在程式開始時記下原本的內容，之後每次縮放都是「從原本的內容重新算」。
      所以如果之後有程式碼用 setStyleSheet() 改了某個元件的樣式，
      下一次縮放時會被蓋回原本的樣子。真的要改的話，改完再呼叫 scaler.remember_style(元件)。
    - 分頁縮到基準的 min_scale（預設一半）以下就不再縮，改成出現捲軸（捲動區在 mainwindow.py）。
"""

import re

from PyQt6.QtCore import QEvent, QObject, QRect, QSize, Qt, QTimer
from PyQt6.QtWidgets import QAbstractButton, QFrame, QGroupBox, QTableView, QWidget

# 樣式表裡的「數字px」，例如 font-size: 24px、min-width: 300px、padding: 7px
PX_PATTERN = re.compile(r"(\d+(?:\.\d+)?)px")

# 這幾種是「單純的容器」：裡面的元件也是用座標擺的，要一起縮放。
# 其他元件（表格、下拉選單、日期框…）裡面的小零件是 Qt 自己排的，不能碰。
CONTAINER_TYPES = (QWidget, QFrame, QGroupBox)


class ProportionalScaler(QObject):
    """
    用法（mainwindow.py 裡）：
        self.scaler = ProportionalScaler(self.mainpage)
    一定要存成 self.xxx，不然會被 Python 回收、就不會縮放了。
    """

    def __init__(self, tab_widget, min_scale=0.5, margin=10):
        super().__init__(tab_widget)
        self.tab_widget = tab_widget
        self.pages = [tab_widget.widget(i) for i in range(tab_widget.count())]

        # 1. 記下每個要縮放的元件和它原本的位置大小：[(元件, QRect), ...]
        self.geometries = []
        for page in self.pages:
            self._collect(page)

        # 基準大小：所有分頁裡元件佔的最大範圍，右下再留一點邊。
        # 三個分頁共用同一個基準，切換分頁時字的大小才會一樣。
        self.base_width = max(rect.right() for _, rect in self.geometries) + margin
        self.base_height = max(rect.bottom() for _, rect in self.geometries) + margin
        for page in self.pages:
            page.setMinimumSize(int(self.base_width * min_scale), int(self.base_height * min_scale))

        # 2. 記下有寫 px 的樣式表：{元件: 原本的樣式表字串}
        self.styles = {}
        for widget in [tab_widget] + tab_widget.findChildren(QWidget):
            self.remember_style(widget)

        # 3. 記下表格原本的欄寬、列高
        self.tables = []
        for table in tab_widget.findChildren(QTableView):
            header = table.horizontalHeader()
            self.tables.append({
                "table": table,
                "column_widths": [header.sectionSize(c) for c in range(header.count())],
                "default_width": header.defaultSectionSize(),
                "row_height": table.verticalHeader().defaultSectionSize(),
            })

        # 4. 記下按鈕圖示（垃圾桶、鉛筆）原本的大小
        self.icons = [(button, QSize(button.iconSize()))
                      for button in tab_widget.findChildren(QAbstractButton)
                      if not button.icon().isNull()]

        self.current_sx = 1.0                # 表格欄寬用：上一次縮放的寬度比例
        self.current_font_scale = None       # 上一次套用的字體比例（沒變就不重設樣式表，比較快）

        # 拖曳視窗邊緣時 resize 事件會連續來很多次，用計時器等停下來 30 毫秒再一次縮放
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(30)
        self.timer.timeout.connect(self.apply)

        for page in self.pages:
            page.installEventFilter(self)

    def _collect(self, parent):
        """把 parent 底下用座標擺的元件（parent 沒有 layout 的）記下來；遇到容器就往裡面找"""
        if parent.layout() is not None:      # 有 layout 的話，裡面的位置由 layout 管
            return
        for child in parent.findChildren(QWidget, options=Qt.FindChildOption.FindDirectChildrenOnly):
            if child.isWindow():
                continue
            self.geometries.append((child, QRect(child.geometry())))
            if type(child) in CONTAINER_TYPES:
                self._collect(child)

    def remember_style(self, widget):
        """記下（或更新）某個元件現在的樣式表，當作之後縮放的基準"""
        style = widget.styleSheet()
        if PX_PATTERN.search(style):
            self.styles[widget] = style

    def eventFilter(self, obj, event):
        """分頁大小一變就排一次縮放"""
        if event.type() == QEvent.Type.Resize:
            self.timer.start()
        return False                          # 回傳 False：事件照常交給分頁自己處理

    def apply(self):
        """依照目前分頁的大小，重新算每個元件的位置、大小和字體"""
        page = self.tab_widget.currentWidget()
        sx = page.width() / self.base_width
        sy = page.height() / self.base_height
        font_scale = round(min(sx, sy), 2)   # 只取到小數第二位，避免一直重設樣式表

        # 字體：先改字，分頁標籤的高度可能會變，分頁大小變了會再觸發一次 apply
        if font_scale != self.current_font_scale:
            self.current_font_scale = font_scale
            for widget, style in self.styles.items():
                widget.setStyleSheet(_scale_px(style, font_scale))
            for button, size in self.icons:
                button.setIconSize(size * font_scale)
            for info in self.tables:
                info["table"].verticalHeader().setDefaultSectionSize(max(1, round(info["row_height"] * font_scale)))

        # 位置大小
        for widget, rect in self.geometries:
            widget.setGeometry(
                round(rect.x() * sx),
                round(rect.y() * sy),
                max(1, round(rect.width() * sx)),
                max(1, round(rect.height() * sy)),
            )

        # 表格欄寬：欄數跟一開始一樣 → 用原本的欄寬 × sx；
        # 程式中途改過欄數 → 只能用「現在的欄寬 × 這次跟上次的比例」
        ratio = sx / self.current_sx
        for info in self.tables:
            header = info["table"].horizontalHeader()
            header.setDefaultSectionSize(max(1, round(info["default_width"] * sx)))
            if header.count() == len(info["column_widths"]):
                for c, width in enumerate(info["column_widths"]):
                    header.resizeSection(c, max(1, round(width * sx)))
            elif abs(ratio - 1) > 0.001:
                for c in range(header.count()):
                    header.resizeSection(c, max(1, round(header.sectionSize(c) * ratio)))
        self.current_sx = sx


def _scale_px(style, scale):
    """把樣式表裡每個「數字px」乘上 scale。1px 的框線之類的不會被縮成 0"""
    def replace(match):
        value = float(match.group(1))
        if value == 0:
            return match.group(0)
        return f"{max(1, round(value * scale))}px"
    return PX_PATTERN.sub(replace, style)

