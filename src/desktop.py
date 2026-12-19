import ctypes
import ctypes.wintypes as wt
import math
import sys
import time
from pathlib import Path
import winreg

from PySide6.QtCore import Qt, QTimer, QPoint, Signal, QAbstractNativeEventFilter
from PySide6.QtGui import QCursor, QPainter, QIcon
from PySide6.QtWidgets import QApplication, QMenu, QWidget, QSystemTrayIcon
from art import draw, avatar
from motion import Motion, Spring, SPEED, clamp

user32 = ctypes.windll.user32
HOT_ID = 0x43CA
RUN_KEY = r'Software\Microsoft\Windows\CurrentVersion\Run'


def auto_launch(enable=None):
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER,RUN_KEY) as key:
        if enable is True:
            exe = Path(sys.executable)
            cmd = f'"{exe}"' if getattr(sys,'frozen',False) else (
                f'"{exe.with_name("pythonw.exe")}" "{Path(__file__).with_name("main.py")}"')
            winreg.SetValueEx(key,'ProjectCapricorn',0,winreg.REG_SZ,cmd)
        elif enable is False:
            try:
                winreg.DeleteValue(key,'ProjectCapricorn')
            except FileNotFoundError:
                pass
        try:
            return bool(winreg.QueryValueEx(key,'ProjectCapricorn')[0])
        except OSError:
            return False


class Shortcut(QAbstractNativeEventFilter):
    def __init__(self, callback):
        super().__init__()
        self.callback = callback
        self.key = ''
        QApplication.instance().installNativeEventFilter(self)

    def bind(self,key):
        old = self.key
        if old:
            user32.UnregisterHotKey(None,HOT_ID)
        if user32.RegisterHotKey(None,HOT_ID,0x4003,ord(key)):
            self.key = key
            return True
        if old:
            user32.RegisterHotKey(None,HOT_ID,0x4003,ord(old))
        return False

    def nativeEventFilter(self, kind, message):
        msg = wt.MSG.from_address(int(message))
        if msg.message==0x312 and msg.wParam==HOT_ID:
            QTimer.singleShot(0,self.callback)
            return True,0
        return False,0

    def close(self):
        user32.UnregisterHotKey(None,HOT_ID)


def fullscreen():
    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return False
    label = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(hwnd,label,256)
    if label.value in ('WorkerW','Progman','Shell_TrayWnd'):
        return False
    rect = wt.RECT()
    if not user32.GetWindowRect(hwnd,ctypes.byref(rect)):
        return False
    class MonitorInfo(ctypes.Structure):
        _fields_=[('size',wt.DWORD),('monitor',wt.RECT),('work',wt.RECT),('flags',wt.DWORD)]
    info = MonitorInfo()
    info.size = ctypes.sizeof(info)
    if not user32.GetMonitorInfoW(user32.MonitorFromWindow(hwnd,2),ctypes.byref(info)):
        return False
    return tuple(getattr(rect,k) for k,_ in rect._fields_) == tuple(
        getattr(info.monitor,k) for k,_ in rect._fields_)


class Pet(QWidget):
    clicked = Signal()
    moved = Signal()
    preferences = Signal()
    def __init__(self,db):
        super().__init__(None,Qt.Tool|Qt.FramelessWindowHint|Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setWindowTitle('Capri')
        self.setCursor(Qt.PointingHandCursor)
        self.db = db
        self.mode = db.get('mode','quiet')
        self.mood = 'idle'
        self.reaction = ''
        self.until = 0
        self.born = self.last = self.activity = time.monotonic()
        self.rig=Motion(self.mode)
        self.mini=db.get('mini',True)
        self.zoom=Spring(.46 if self.mini else 1.)
        self.full_until=0.
        self.speaking_tail=0.
        self.direction=-1
        self.motion=0.
        self.pull=0.
        self.edge_target=None
        self.edge_offset=Spring()
        self.drop_target=None
        self.press = None
        self.offset = None
        self.hidden = self.auto = False
        self.gone = 0
        self.size_for(db.get('scale',272),False)
        area = QApplication.primaryScreen().availableGeometry()
        initial = [area.right()-self.width()-24,area.bottom()-self.height()-16]
        self.move(*db.get('position',initial))
        self.constrain()
        self.timer=QTimer(self,timeout=self.step)
        self.timer.setTimerType(Qt.PreciseTimer)
        self.timer.start(16)
        self.guard=QTimer(self,timeout=self.check_screen)
        self.guard.start(1400)
        self.tray = QSystemTrayIcon(QIcon(avatar()),self)
        self.tray.setToolTip('Capri  ·  Project Capricorn')
        self.tray.activated.connect(self.tray_action)
        self.menu = QMenu()
        self.tray.setContextMenu(self.menu)
        self.menu.aboutToShow.connect(self.populate)
        self.tray.show()
        QApplication.instance().screenRemoved.connect(lambda *_:self.constrain())

    def populate(self):
        self.menu.clear()
        self.menu.addAction('Mostrar conversación',self.summon)
        self.menu.addAction('Mostrar a Capri' if self.hidden else 'Ocultar a Capri',self.toggle)
        self.menu.addSeparator()
        pos=self.menu.addMenu('Posición')
        for label,x,y in [('Arriba a la izquierda',0,0),('Arriba a la derecha',1,0),
                          ('Abajo a la izquierda',0,1),('Abajo a la derecha',1,1)]:
            pos.addAction(label,lambda checked=False,x=x,y=y:self.corner(x,y))
        screens=self.menu.addMenu('Monitor')
        for i,s in enumerate(QApplication.screens()):
            screens.addAction(f'{i+1}   {s.name()}',lambda checked=False,s=s:self.corner(1,1,s))
        for title,values,selected,cb in (
            ('Tamaño',[('Pequeña',175),('Normal',272),('Grande',325),('XL',375)],self.width(),self.size_for),
            ('Movimiento',[('Flotar','quiet'),('Pasear','walk'),('Sentarse','sit'),('Asomarse','peek')],self.mode,self.set_mode)):
            sub=self.menu.addMenu(title)
            for label,val in values:
                a=sub.addAction(label,lambda checked=False,v=val,f=cb:f(v))
                a.setCheckable(True)
                a.setChecked(val==selected)
        self.menu.addSeparator()
        mini=self.menu.addAction('Miniatura en reposo')
        mini.setCheckable(True)
        mini.setChecked(self.mini)
        mini.triggered.connect(self.set_mini)
        self.menu.addAction('Ajustes',self.preferences.emit)
        self.menu.addAction('Salir de Capri',QApplication.quit)

    def tray_action(self,reason):
        if reason==QSystemTrayIcon.Trigger:
            self.summon()

    def summon(self):
        self.hidden=self.auto=False
        self.show()
        self.clicked.emit()

    def toggle(self):
        if self.hidden:
            self.born = time.monotonic()
            self.hidden = False
            self.show()
        else:
            self.gone = time.monotonic()
            self.hidden = True
            QTimer.singleShot(350,lambda:self.hide() if self.hidden else None)

    def area(self):
        s = QApplication.screenAt(self.geometry().center()) or self.screen() or QApplication.primaryScreen()
        return s.availableGeometry()

    def size_for(self,w,save=True):
        center=self.geometry().center()
        self.setFixedSize(w,int(w*716/400))
        if save:
            self.move(center-QPoint(w//2,self.height()//2))
            self.db.set('scale',w)
            self.constrain()
            self.save()

    def constrain(self):
        a=self.area()
        self.move(max(a.left(),min(a.right()-self.width()+1,self.x())),
                  max(a.top(),min(a.bottom()-self.height()+1,self.y())))
        self.moved.emit()

    def corner(self,x,y,screen=None):
        self.set_mode('quiet')
        a=screen.availableGeometry() if screen else self.area()
        self.move(a.right()-self.width()-10 if x else a.left()+10,
                  a.bottom()-self.height() if y else a.top()+10)
        self.save()
        self.moved.emit()

    def set_mini(self,enabled):
        self.mini=enabled
        self.db.set('mini',enabled)

    def set_mode(self,m):
        self.mode=m
        self.db.set('mode',m)
        self.motion=0.
        self.edge_target=None
        self.drop_target=None
        if m in ('walk','sit'):
            self.drop_target=Spring(self.y())
        self.constrain()
        self.save()

    def save(self):
        self.db.set('position',[self.x(),self.y()])

    def check_screen(self):
        auto = self.db.get('fullscreen',True) and fullscreen()
        if self.auto!=auto:
            self.auto=auto
            self.setVisible(not auto and not self.hidden)
        ms=250 if not self.isVisible() else 42 if self.db.get('eco',False) else 16
        if self.timer.interval()!=ms:
            self.timer.setInterval(ms)

    def react(self,name,seconds=1.5):
        self.reaction=name
        self.activity=time.monotonic()
        self.until=self.activity+seconds

    def speak(self,delta):
        self.mood='talk'
        self.activity=time.monotonic()
        self.full_until=max(self.full_until,self.activity+1.6)
        self.rig.words(delta)

    def finish_speech(self,text):
        # A local answer can arrive before the first frame.
        now=time.monotonic()
        spoken=text.split('](')[0]
        if self.mood!='talk':
            self.speaking_tail=now+clamp(.05*len(spoken),1.25,2.75)
            self.full_until=self.speaking_tail+.55
            self.rig.mouth_until=self.rig.t+(self.speaking_tail-now)
            self.activity=now
        else:
            self.speaking_tail=now+.25

    def step(self):
        now=time.monotonic()
        dt=clamp(now-self.last,0.,.08)
        self.last=now
        if not self.isVisible():
            return
        state=self.mood
        if state=='idle':
            if now<self.speaking_tail:
                state='talk'
            elif now<self.until:
                state=self.reaction
            elif self.mode=='quiet':
                state='sleep' if now-self.activity>300 else 'bored' if now-self.activity>90 else 'idle'
        speaking=self.mood=='talk' or now<self.full_until
        target=1. if speaking or not self.mini else .46
        z=self.zoom.follow(target,16 if target==1 else 9,dt)
        eye=self.geometry().bottomLeft()+QPoint(self.width()//2,-round(self.height()*z*(.46 if self.mode=='sit' else .65)))
        d=QCursor.pos()-eye
        look=(math.tanh(d.x()/200),math.tanh(d.y()/200))
        speed=0.
        if self.mode in ('walk','peek','sit') and self.press is None:
            a=self.area()
            x,y=self.x(),self.y()
            if self.drop_target:
                floor=a.bottom()-self.height()+1
                y=round(self.drop_target.follow(floor,9,dt))
                if y==floor:
                    self.drop_target=None
            if self.mode=='walk':
                low,high=a.left(),a.right()-self.width()+1
                if x<=low+9:
                    self.direction=1
                elif x>=high-9:
                    self.direction=-1
                space=high-x if self.direction>0 else x-low
                if self.mood=='idle' and not speaking and now>self.until:
                    speed=self.direction*clamp(space/52,.22,1.)
                self.motion+=self.rig.velocity*SPEED*dt*1.38*self.width()/400*z
                dx=round(self.motion)
                self.motion-=dx
                x=clamp(x+dx,low,high)
            elif self.mode=='peek':
                if self.edge_target is None:
                    self.edge_target=self.geometry().center().x()<a.center().x()
                    self.edge_offset=Spring(x)
                hidden=self.width()*(.5-z*(.18+.1*math.sin(self.rig.t*1.43)))
                if speaking:
                    hidden=0.
                dest=a.left()-hidden if self.edge_target else a.right()-self.width()+hidden
                x=round(self.edge_offset.follow(dest,9,dt))
            if (self.x(),self.y())!=(x,y):
                self.move(x,y)
                self.moved.emit()
        self.rig.update(dt,state,self.mode,look,speed,self.pull)
        self.pull*=math.exp(-dt*12)
        self.update()

    def paintEvent(self,e):
        now=time.monotonic()
        phase=min(1.,(now-self.born)/.55)
        if self.hidden:
            phase=max(0.,1-(now-self.gone)/.35)
        p=QPainter(self)
        z=self.zoom.x
        p.translate(self.width()*(1-z)*.5,self.height()*(1-z))
        p.scale(self.width()*z/400,self.height()*z/716)
        draw(p,self.rig,phase)
        p.end()

    def mousePressEvent(self,e):
        if e.button()==Qt.RightButton:
            self.menu.popup(e.globalPosition().toPoint())
        elif e.button()==Qt.LeftButton:
            self.press=e.globalPosition().toPoint()
            self.offset=self.press-self.pos()
            self.dragged=False
            self.react('surprise',.4)

    def mouseMoveEvent(self,e):
        if self.press is not None:
            pt=e.globalPosition().toPoint()
            if (pt-self.press).manhattanLength()>5 or self.dragged:
                if not self.dragged:
                    self.set_mode('quiet')
                self.dragged=True
                self.pull=clamp((pt.x()-self.offset.x()-self.x())/24,-1,1)
                self.move(pt-self.offset)
                self.moved.emit()

    def mouseReleaseEvent(self,e):
        if self.press is not None and e.button()==Qt.LeftButton:
            self.press=None
            if self.dragged:
                self.constrain()
                self.save()
            else:
                self.react('joy',1.2)
                self.clicked.emit()

    def enterEvent(self,e):
        if self.mood=='idle':
            self.react('curious',1)

    def wheelEvent(self,e):
        self.size_for(max(130,min(375,self.width()+(15 if e.angleDelta().y()>0 else -15))))
