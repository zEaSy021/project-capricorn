import math
import re
from photos import Gallery, safe_link
import time

from PySide6.QtCore import Qt, QTimer, QSize, QRectF, QUrl, Signal
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTextEdit, QTextBrowser, QFrame, QScrollArea, QApplication, QSizePolicy)
from PySide6.QtGui import (QDesktopServices,QPainter, QColor, QPen, QPixmap, QIcon, QFont,
    QTextDocument, QLinearGradient, QRadialGradient, QPainterPath)
from art import path, source, MINT, ICE, PINK

STYLE="""
* { font-family: 'Segoe UI'; color: #f7f6ff; font-size: 14px; }
QWidget { background: transparent; }
QLabel#brand { font-size: 21px; font-weight: 900; font-style: italic; letter-spacing: 1px; }
QLabel#micro { color: #9c9fb8; font: bold 11px 'Consolas'; letter-spacing: 1px; }
QLabel#title { font-size: 27px; font-weight: 700; }
QLabel#sub { color: #bdbdd3; font-size: 14px; }
QLabel#warn { color: #ffb6c8; background: #351827; border-radius: 9px; padding: 8px; font-size:13px; }
QPushButton, QComboBox { background:#202132; border: 1px solid #35364b; border-radius: 9px;
 padding: 7px 12px; font-weight:600; }
QPushButton:hover, QComboBox:hover {background:#323448; border-color:#616781;}
QPushButton:pressed {background:#383d53;}
QPushButton#primary {background:#40f9ab; color:#051811; border:none; font-weight: 700;}
QPushButton#primary:hover {background:#83ffca;}
QPushButton#primary:disabled, QPushButton:disabled {background:#202233; color:#86869c;}
QPushButton#icon {border:none; padding:0; background:transparent;}
QPushButton#icon:hover {background:#2b2b42;}
QPushButton#tab {background:transparent; color:#a9acc5; padding:5px 9px; border:none; font-size:13px;}
QPushButton#tab:checked {background:#303149; color:white;}
QPushButton#tab:hover {color:#59ffb8;}
QPushButton#quota {color:#81ffd1;background:#142b2e;border:1px solid #28504c; padding:2px 9px; font-size:12px;}
QPushButton#quota:hover {color:white; border-color:#4bc69b;}
QPushButton#quota:disabled {color:#a7abbd; border-color:#393d56;}
QPushButton#danger {color:#ff749f;}
QFrame#rail {background:#141521; border:1px solid #292a3c; border-radius:11px;}
QFrame#compose {background:#181927; border:1px solid #393b54; border-radius:14px;}
QFrame#user {background:#25203a; border:1px solid #423257; border-radius:13px;}
QFrame#bot {background:#151824; border:1px solid #252b3a; border-radius:13px;}
QFrame#line {background:#2b2b40;}
QTextEdit, QTextBrowser {border:none; padding:0; selection-background-color:#703658;}
QComboBox {min-height:20px; padding-right:21px;}
QComboBox QAbstractItemView, QMenu {background:#191927; color:white; border:1px solid #393950;
 selection-background-color:#303451; padding:5px;}
QMenu::item {padding:8px 20px; border-radius:5px;}
QMenu::item:selected {background:#303451; color:#63ffbc;}
QScrollArea {border:0;}
QScrollBar:vertical {width:5px; background:transparent;}
QScrollBar::handle:vertical {background:#424560; border-radius:2px; min-height:20px;}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0;}
QCheckBox {spacing:10px;}
QCheckBox::indicator {width:16px; height:16px; background:#26283d; border:1px solid #4b5066; border-radius:4px;}
QCheckBox::indicator:checked {background:#24ec9d; border:3px solid #255242; width:12px; height:12px;}
QToolTip {color:white; background:#272738; border:1px solid #484863; padding:4px;}
"""
ICONS={
 'plus':'M12 4 L12 20 M4 12 L20 12',
 'close':'M5 5 L19 19 M19 5 L5 19',
 'history':'M3 5 L3 10 L8 10 M3 10 C6 -1 21 2 21 12 C21 22 8 25 4 16 M12 7 L12 12 L16 14',
 'tune':'M3 6 L8 6 M12 6 L21 6 M3 17 L14 17 M18 17 L21 17 M8 3 L12 3 L12 9 L8 9 Z M14 14 L18 14 L18 20 L14 20 Z',
 'send':'M12 20 L12 4 M5 11 L12 4 L19 11',
 'stop':'M6 6 L18 6 L18 18 L6 18 Z',
 'copy':'M9 8 L20 8 L20 21 L9 21 Z M15 5 L15 3 L4 3 L4 16 L6 16',
 'back':'M20 12 L4 12 M11 5 L4 12 L11 19',
 'local':'M4 5 L20 5 L20 17 L4 17 Z M8 21 L16 21 M12 17 L12 21 M8 10 L10 12 L8 14 M13 14 L16 14',
 'lock':'M5 10 L19 10 L19 21 L5 21 Z M8 10 L8 7 C8 1 16 1 16 7 L16 10 M12 14 L12 17',
 'login':'M4 12 L16 12 M11 7 L16 12 L11 17 M14 3 L21 3 L21 21 L14 21',
 'reload':'M20 4 L20 10 L14 10 M20 10 C17 -1 3 2 3 12 C3 23 18 24 20 15',
 'del':'M4 6 L20 6 M9 6 L9 3 L15 3 L15 6 M6 6 L7 21 L17 21 L18 6 M10 10 L10 17 M14 10 L14 17',
 'mark':'M3 6 L8 6 L12 12 L16 6 L21 6 L12 20 Z M3 12 L8 20 M21 12 L16 20',
}


def icon(name,color='#bec2de',size=19):
    pix=QPixmap(48,48)
    pix.fill(Qt.transparent)
    p=QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(2,2)
    p.setPen(QPen(QColor(color),1.85,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
    if name in ('mark','stop'):
        p.setBrush(QColor(color))
    p.drawPath(path(ICONS[name]))
    p.end()
    return QIcon(pix)


def label(text,kind='',center=False):
    a=QLabel(text)
    a.setTextFormat(Qt.PlainText)
    a.setObjectName(kind)
    if center:
        a.setAlignment(Qt.AlignCenter)
    return a


def button(text,cb,sym='',kind='',tip=''):
    b=QPushButton(text)
    b.setCursor(Qt.PointingHandCursor)
    b.setObjectName(kind)
    b.setMinimumHeight(34)
    if sym:
        b.setIcon(icon(sym,'#091c19' if kind=='primary' else '#bcc0d8'))
        b.setIconSize(QSize(19,19))
        if not text:
            b.setFixedSize(34,34)
    if tip:
        b.setToolTip(tip)
        b.setAccessibleName(tip)
    b.clicked.connect(lambda _:cb())
    return b


def box(horizontal=False,margin=0,space=8,kind=''):
    w=QFrame()
    w.setObjectName(kind)
    layout=(QHBoxLayout if horizontal else QVBoxLayout)(w)
    layout.setContentsMargins(margin,margin,margin,margin)
    layout.setSpacing(space)
    return w,layout


def clear(layout):
    while layout.count():
        item=layout.takeAt(0)
        if item.widget():
            item.widget().hide()
            item.widget().deleteLater()


def scroll():
    area=QScrollArea()
    area.setWidgetResizable(True)
    area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    w,layout=box(space=12)
    layout.setAlignment(Qt.AlignTop)
    area.setWidget(w)
    return area,layout


class Radar(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumHeight(92)
        self.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Expanding)
        self.born=time.monotonic()
        self.timer=QTimer(self,timeout=self.update)

    def showEvent(self,e):
        self.timer.start(65)

    def hideEvent(self,e):
        self.timer.stop()

    def paintEvent(self,e):
        w,h=self.width(),self.height()
        t=time.monotonic()-self.born
        p=QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        outline=QPainterPath()
        outline.moveTo(0,18)
        for x,y in [(18,1),(w-64,1),(w-54,9),(w,9),(w,h-24),(w-24,h),(46,h),(37,h-8),(0,h-8)]:
            outline.lineTo(x,y)
        outline.closeSubpath()
        p.setClipPath(outline)
        zoom=1.07+.026*math.sin(t*1.35)
        width=min(820,525*w/h)/zoom
        height=width*h/w
        src=QRectF(516-width/2+9*math.sin(t*.8),259-height/2+6*math.cos(t),width,height)
        p.drawPixmap(QRectF(0,0,w,h),source('sky.png'),src)
        shade=QLinearGradient(0,0,0,h)
        shade.setColorAt(0,QColor('#44100a20'))
        shade.setColorAt(.46,QColor('#00100a20'))
        shade.setColorAt(.82,QColor('#20100a20'))
        shade.setColorAt(1,QColor('#ed0d0e1a'))
        p.fillRect(self.rect(),shade)
        p.setPen(QColor('#11090a17'))
        for y in range(0,h,4):
            p.drawLine(0,y,w,y)
        p.setPen(QPen(QColor('#77ffffff'),1))
        p.drawPath(outline)
        p.setPen(QPen(QColor('#ff0055'),3))
        p.drawLine(1,h-8,37,h-8)
        p.drawLine(37,h-8,45,h-1)
        p.setPen(QPen(QColor('#eeff36'),2))
        for i in range(4):
            p.drawLine(w-58+i*6,h-13,w-54+i*6,h-19)
        p.end()


class Editor(QTextEdit):
    submit=Signal()
    def keyPressEvent(self,e):
        if e.key() in (Qt.Key_Return,Qt.Key_Enter) and not e.modifiers()&Qt.ShiftModifier:
            if not e.isAutoRepeat():
                self.submit.emit()
            return
        super().keyPressEvent(e)


class SafeDoc(QTextDocument):
    def loadResource(self,kind,name):
        return None


class Message(QFrame):
    def __init__(self,role,text):
        super().__init__()
        user=role=='user'
        self.setObjectName('user' if user else 'bot')
        layout=QVBoxLayout(self)
        layout.setContentsMargins(13,7,13,13)
        layout.setSpacing(3)
        row,rail=box(True)
        tag=label('TÚ' if user else 'CAPRI','micro')
        tag.setStyleSheet('color:'+('#ff82ac' if user else MINT))
        rail.addWidget(tag)
        rail.addStretch()
        self.copy=button('',self.copy_text,'copy','icon','Copiar mensaje')
        self.copy.setFixedSize(26,26)
        rail.addWidget(self.copy)
        layout.addWidget(row)
        self.body=QTextBrowser()
        self.body.setOpenExternalLinks(False)
        self.body.setOpenLinks(False)
        self.body.anchorClicked.connect(self.open_link)
        self.photo=None
        self.body.setReadOnly(True)
        self.body.setContextMenuPolicy(Qt.NoContextMenu)
        self.body.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.body.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.doc=SafeDoc(self)
        self.doc.setDocumentMargin(0)
        self.body.setDocument(self.doc)
        self.doc.documentLayout().documentSizeChanged.connect(self.reflow)
        self.body.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Fixed)
        layout.addWidget(self.body)
        self.set_text(text,not user)

    def open_link(self,url):
        if safe_link(url):
            QDesktopServices.openUrl(url)

    def attach(self,items):
        if not items:
            return
        if self.photo:
            self.photo.extend(items)
            return
        self.photo=Gallery(self,items)
        self.layout().insertWidget(1,self.photo)

    def reflow(self,sz):
        self.body.setFixedHeight(max(22,math.ceil(sz.height())+4))

    def set_text(self,text,markdown=False):
        self.raw=text
        if markdown:
            flags=QTextDocument.MarkdownDialectGitHub|QTextDocument.MarkdownNoHTML
            # Only the gallery may render pixels, never the URLs in model Markdown.
            rendered=re.sub(r'!\[([^\]]*)\]\((https://[^\s)]+)\)',r'[Ver imagen \1](\2)',text)
            self.doc.setMarkdown(rendered,flags)
            from PySide6.QtGui import QTextCursor,QTextCharFormat
            fmt=QTextCharFormat()
            fmt.setForeground(QColor('#5ef4cb'))
            fmt.setFontUnderline(True)
            cursor=QTextCursor(self.doc)
            block=self.doc.begin()
            while block.isValid():
                it=block.begin()
                spans=[]
                while not it.atEnd():
                    frag=it.fragment()
                    if frag.isValid() and frag.charFormat().anchorHref():
                        spans.append((frag.position(),frag.length(),frag.charFormat().anchorHref()))
                    it+=1
                for pos,size,href in spans:
                    if safe_link(QUrl(href)):
                        cursor.setPosition(pos)
                        cursor.setPosition(pos+size,QTextCursor.KeepAnchor)
                        fmt.setToolTip(href)
                        cursor.mergeCharFormat(fmt)
                block=block.next()
        else:
            self.doc.setPlainText(text)
        self.reflow(self.doc.size())

    def copy_text(self):
        QApplication.clipboard().setText(self.raw)
        self.copy.setIcon(icon('copy',MINT))
        QTimer.singleShot(900,self.copy,lambda:self.copy.setIcon(icon('copy')))
