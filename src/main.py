import os
import sys
import time
from datetime import datetime
from pathlib import Path
from PySide6.QtCore import Qt, QTimer, QSize, QLockFile, QStandardPaths
from PySide6.QtGui import QPainter, QPen, QColor, QLinearGradient, QIcon, QPainterPath, QDesktopServices
from PySide6.QtWidgets import (QApplication,QWidget,QVBoxLayout,QStackedWidget,QCheckBox,
                               QComboBox,QMessageBox,QFrame,QProgressBar)
from art import avatar, MINT
from bridge import Codex
from local import Ollama
from memory import Memory
from photos import requested_topic, is_cat, cat_asset
from internet import Research
from image_search import image_job, Seen
from weather import Weather, forecast_request
from desktop import Pet, Shortcut, auto_launch
from widgets import (STYLE,icon,button,label,box,scroll,clear,Message,Radar,Editor)

CLOUD='ChatGPT'
LOCAL='Ollama'
BOOT=['INITIALIZING CAPRICORN...','LOADING NEURAL CORE...','ESTABLISHING CONNECTION...',
      'PERSONALITY MODULE ONLINE','CAPRI IS AWAKE.']


class Panel(QWidget):
    def __init__(self,base,db,pet):
        super().__init__(None,Qt.Tool|Qt.FramelessWindowHint|Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setWindowTitle('Capri  ·  Project Capricorn')
        self.db,self.pet=db,pet
        self.codex,self.local=Codex(base),Ollama()
        self.photo_search=Research()
        self.topic=''
        self.photos=[]
        self.progress=''
        self.codex.researching.connect(self.search_status)
        self.codex.gallery.connect(self.attach_results)
        self.weather=Weather()
        self.weather.finished.connect(self.finish)
        self.codex.model=db.get('model_'+CLOUD,'')
        self.provider=CLOUD
        self.history=[]
        self.key=None
        self.busy=False
        self.delta=''
        self.current=None
        self.last_error=''
        self.drag=None
        self.hot=Shortcut(self.invoke)
        self.hot.bind(db.get('hotkey','C'))
        self.first=not self.db.get('started',False)
        hour=datetime.now().hour
        self.greeting='¡Hola!' if self.first else (
            '¡Buenos días!' if 6<=hour<13 else '¡Buenas tardes!' if 13<=hour<21
            else '¡Buenas noches!')
        self.db.set('started',True)
        self.build()
        pet.clicked.connect(self.toggle)
        pet.preferences.connect(self.prefs)
        pet.moved.connect(self.dock)
        for engine in (self.codex,self.local):
            engine.changed.connect(self.sync)
            engine.partial.connect(self.stream)
            engine.finished.connect(self.finish)
        self.codex.notice.connect(self.warn)
        self.pulse=QTimer(self,timeout=self.animate)
        self.pulse.setInterval(55)
        self.sync()
        self.dock()
        self.codex.start()

    @property
    def engine(self):
        return self.codex if self.provider==CLOUD else self.local

    def build(self):
        root=QVBoxLayout(self)
        root.setContentsMargins(21,17,21,17)
        root.setSpacing(12)
        top,row=box(True,space=3)
        logo=label('')
        logo.setPixmap(icon('mark','#ff316b').pixmap(32,32))
        row.addWidget(logo)
        row.addSpacing(3)
        branding,column=box(space=0)
        column.addWidget(label('CAPRI','brand'))
        column.addWidget(label('PROJECT CAPRICORN','micro'))
        row.addWidget(branding)
        row.addStretch()
        self.new_btn=button('',self.new,'plus','icon','Nueva conversación')
        self.hist_btn=button('',self.library,'history','icon','Historial')
        self.prefs_btn=button('',self.prefs,'tune','icon','Ajustes')
        for b in (self.new_btn,self.hist_btn,self.prefs_btn,
                  button('',self.hide,'close','icon','Ocultar conversación')):
            row.addWidget(b)
        root.addWidget(top)
        line=QFrame()
        line.setObjectName('line')
        line.setFixedHeight(1)
        root.addWidget(line)
        self.stack=QStackedWidget()
        root.addWidget(self.stack,1)
        self.chat,col=box(space=10)
        self.stack.addWidget(self.chat)
        bar,row=box(True,space=6)
        self.dot=label('●')
        self.state=label('','sub')
        self.usage_label=button('Cuota',self.show_quota,kind='quota')
        self.usage_label.setFixedHeight(27)
        self.usage_label.setMinimumHeight(27)
        self.local_model=label('','micro')
        row.addWidget(self.dot)
        row.addWidget(self.state)
        row.addStretch()
        row.addWidget(self.usage_label)
        row.addWidget(self.local_model)
        self.reload=button('',self.reconnect,'reload','icon','Actualizar conexión y cuota')
        self.reload.setFixedSize(26,26)
        row.addWidget(self.reload)
        col.addWidget(bar)
        self.tabs,tabs=box(True,4,3,'rail')
        self.cloud_btn=button('ChatGPT',lambda:self.switch(CLOUD),kind='tab')
        self.local_btn=button('Ollama local',lambda:self.switch(LOCAL),kind='tab')
        for b in (self.cloud_btn,self.local_btn):
            b.setCheckable(True)
            tabs.addWidget(b,1)
        col.addWidget(self.tabs)
        self.warning=label('','warn')
        self.warning.setWordWrap(True)
        col.addWidget(self.warning)
        self.welcome,home=box(space=7)
        self.radar=Radar()
        home.addWidget(self.radar,1)
        home.addWidget(label(self.greeting,'title',True))
        self.intro=label('¿Qué necesitas?','sub',True)
        self.intro.setWordWrap(True)
        home.addWidget(self.intro)
        home.addSpacing(10)
        col.addWidget(self.welcome,1)
        self.transcript,self.bubbles=scroll()
        col.addWidget(self.transcript,1)
        self.action=button('  Iniciar sesión con ChatGPT',self.access,'login','primary')
        self.action.setFixedHeight(46)
        col.addWidget(self.action)
        self.alternative=button('  Usar Ollama local',lambda:self.switch(LOCAL),'local')
        self.alternative.setFixedHeight(43)
        col.addWidget(self.alternative)
        self.compose,write=box(True,9,8,'compose')
        self.editor=Editor()
        self.editor.setAcceptRichText(False)
        self.editor.setPlaceholderText('Escribe a Capri…')
        self.editor.setFixedHeight(49)
        self.editor.submit.connect(self.submit)
        self.editor.textChanged.connect(self.typing)
        self.send=button('',self.submit,'send','primary','Enviar')
        self.send.setFixedSize(40,40)
        write.addWidget(self.editor,1)
        write.addWidget(self.send)
        col.addWidget(self.compose)
        foot,rail=box(True,space=6)
        rail.addStretch()
        lock=label('')
        lock.setPixmap(icon('lock','#81869f').pixmap(14,14))
        rail.addWidget(lock)
        self.foot=label('SOLO TEXTO   /   SIN HERRAMIENTAS','micro')
        rail.addWidget(self.foot)
        rail.addStretch()
        col.addWidget(foot)
        self.page,self.page_col=box(space=12)
        self.stack.addWidget(self.page)
        self.boot,bl=box()
        bl.addStretch()
        self.boot_text=label('','micro')
        self.boot_text.setStyleSheet('color:#51ffae;font-size:14px;')
        bl.addWidget(self.boot_text)
        bl.addStretch()
        self.stack.addWidget(self.boot)

    def launch(self):
        self.show()
        self.stack.setCurrentWidget(self.boot)
        for i in range(len(BOOT)):
            QTimer.singleShot(165*i,lambda i=i:self.boot_text.setText('\n\n'.join(BOOT[:i+1])))
        QTimer.singleShot(1050,self.awake)

    def awake(self):
        self.pet.born=time.monotonic()
        self.pet.react('joy',1.25)
        self.pet.show()
        if self.stack.currentWidget()==self.boot:
            self.back()

    def paintEvent(self,e):
        p=QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w,h=self.width(),self.height()
        poly=QPainterPath()
        poly.moveTo(16,1)
        for x,y in [(w-14,1),(w-1,14),(w-1,h-22),(w-22,h-1),(13,h-1),(1,h-13),(1,16)]:
            poly.lineTo(x,y)
        poly.closeSubpath()
        g=QLinearGradient(0,0,w,h)
        g.setColorAt(0,QColor('#fc171625'))
        g.setColorAt(.5,QColor('#fb0c0d16'))
        g.setColorAt(1,QColor('#fc121621'))
        p.setBrush(g)
        p.setPen(QPen(QColor('#49475e'),1.4))
        p.drawPath(poly)
        p.setClipPath(poly)
        p.setPen(QColor('#041da9fa'))
        for y in range(5,h,5):
            p.drawLine(1,y,w-1,y)
        p.setPen(QPen(QColor('#ff2267'),3))
        p.drawLine(0,17,16,1)
        p.drawLine(16,1,118,1)
        for i in range(3):
            p.drawLine(w-29-i*7,h-8,w-23-i*7,h-15)
        p.setPen(QPen(QColor('#36efce'),2))
        p.drawLine(w-21,h-1,w-1,h-21)
        p.end()

    def dock(self):
        a=self.pet.area()
        w,h=min(436,a.width()-12),min(642,a.height()-16)
        self.setFixedSize(w,h)
        x=self.pet.x()-w-4
        if x<a.left()+5:
            x=self.pet.x()+self.pet.width()+4
        y=self.pet.geometry().bottom()-h+6
        self.move(max(a.left()+3,min(x,a.right()-w-4)),max(a.top()+4,min(a.bottom()-h-4,y)))

    def mousePressEvent(self,e):
        if e.button()==Qt.LeftButton and e.position().y()<73:
            self.drag=e.globalPosition().toPoint()-self.pos()

    def mouseMoveEvent(self,e):
        if self.drag is not None:
            self.move(e.globalPosition().toPoint()-self.drag)

    def mouseReleaseEvent(self,e):
        self.drag=None

    def keyPressEvent(self,e):
        if e.key()==Qt.Key_Escape:
            self.hide() if self.stack.currentWidget()==self.chat else self.back()

    def toggle(self):
        if self.isVisible():
            self.hide()
        else:
            self.reveal()

    def reveal(self):
        self.dock()
        self.show()
        self.raise_()
        self.activateWindow()
        if self.compose.isVisible():
            self.editor.setFocus()

    def invoke(self):
        if self.isVisible() and self.isActiveWindow():
            self.hide()
        else:
            self.pet.hidden=False
            self.pet.show()
            self.back()
            self.reveal()

    def warn(self,s):
        self.last_error=s
        self.sync()

    def reconnect(self):
        self.last_error=''
        if self.provider==LOCAL:
            self.local.refresh()
        elif self.codex.signed and self.codex.status!='Error de conexión':
            self.codex.account()
        else:
            self.codex.start()
        self.sync()

    def access(self):
        self.last_error=''
        if self.provider==LOCAL:
            self.local.refresh()
        elif self.codex.ready:
            self.codex.login()
        else:
            self.codex.start()

    def model(self):
        models=self.engine.models
        chosen=self.db.get('model_'+self.provider,'')
        if chosen in [m[1] for m in models]:
            return chosen
        return models[0][1] if self.provider==LOCAL and models else ''

    def sync(self):
        cloud=self.provider==CLOUD
        c=self.codex
        online=c.signed if cloud else bool(self.local.models)
        fresh=not self.history
        guest=cloud and not c.signed and fresh
        limit=cloud and c.signed and c.allowed is not True and bool(c.usage)
        self.welcome.setVisible(fresh)
        self.transcript.setVisible(not fresh)
        self.tabs.setVisible(not guest)
        self.cloud_btn.setChecked(cloud)
        self.local_btn.setChecked(not cloud)
        self.state.setText(('Codex  ·  ' if cloud else '')+self.engine.status)
        self.dot.setStyleSheet('color:'+ (MINT if online and not limit else '#ffba6b'))
        self.usage_label.setVisible(cloud and c.signed)
        self.local_model.setVisible(not cloud)
        self.local_model.setText(self.local_model.fontMetrics().elidedText(self.model(),Qt.ElideRight,139))
        self.local_model.setToolTip(self.model())
        detail=c.usage if c.allowed else 'Cuota agotada' if c.allowed is False else 'Ver cuota'
        self.usage_label.setText(detail+'  ›')
        self.usage_label.setEnabled(not self.busy)
        hint='Cuota de Codex incluida en tu plan. Pulsa para ver el detalle.'
        if c.windows:
            w=c.windows[0]
            hint=f"{w['used']} % consumido. Queda el {100-w['used']} %."
            if w['reset']:
                hint+=' Se renueva el '+w['reset']+'.'
        self.usage_label.setToolTip(hint)
        self.warning.setText(self.last_error or (c.usage if limit else ''))
        self.warning.setVisible(bool(self.warning.text()))
        self.action.setVisible(not online)
        self.action.setIcon(icon('login' if cloud else 'local','#081c16'))
        self.alternative.setVisible(guest or limit)
        self.action.setText('  Buscar modelos locales' if not cloud else '  Cancelar inicio de sesión'
                            if c.login_id else '  Iniciar sesión con ChatGPT' if c.ready else '  Reconectar Codex')
        self.action.setEnabled(not self.busy and self.engine.status not in
                               ('Abriendo acceso…','Conectando…','Buscando modelos…'))
        self.compose.setVisible(online or self.busy)
        self.send.setEnabled(self.busy or (online and (not limit or self.direct_request())))
        self.send.setIcon(icon('stop' if self.busy else 'send','#081c16'))
        self.send.setToolTip('Detener respuesta' if self.busy else 'Enviar · Intro')
        self.editor.setReadOnly(self.busy)
        self.foot.setText(('LOCAL   /   '+self.model()[:25]) if online and not cloud else
                          ('WEB   /   '+(self.model() or 'SOLO LECTURA')[:26]))
        for w in (self.new_btn,self.hist_btn,self.prefs_btn,self.tabs,self.reload):
            w.setEnabled(not self.busy)
        if not cloud and not online:
            intro='Abre Ollama con un modelo descargado en este PC y vuelve a buscar.'
        elif guest:
            intro='Autoriza el acceso en tu navegador.' if c.login_id else '¿Qué necesitas?'
        else:
            intro='¿Qué hacemos hoy?'
        self.intro.setText(intro)

    def switch(self,provider):
        if self.busy or self.provider==provider:
            return
        self.provider=provider
        self.new()
        if provider==LOCAL:
            self.local.refresh()

    def back(self):
        self.stack.setCurrentWidget(self.chat)
        self.sync()

    def new(self):
        if self.busy:
            return
        self.codex.reset()
        self.key=None
        self.history=[]
        self.photos=[]
        self.topic=''
        self.last_error=''
        self.editor.clear()
        clear(self.bubbles)
        self.back()

    def direct_request(self):
        text=self.editor.toPlainText().strip()
        return bool(requested_topic(text,self.history) or (self.provider==CLOUD and forecast_request(text)))

    def typing(self):
        if not self.busy:
            if self.provider==CLOUD and self.codex.signed and self.codex.allowed is not True:
                self.send.setEnabled(self.direct_request() or not self.codex.usage)
            self.pet.react('listen',1)

    def bottom(self):
        bar=self.transcript.verticalScrollBar()
        QTimer.singleShot(12,lambda:bar.setValue(bar.maximum()))

    def submit(self):
        if self.busy:
            if self.photo_search.pending:
                self.photo_search.cancel()
                self.finish('','Búsqueda cancelada.')
            elif self.weather.reply:
                self.weather.stop()
            else:
                self.engine.stop()
            return
        text=self.editor.toPlainText().strip()
        if not text or not self.send.isEnabled() or not self.compose.isVisible():
            return
        if len(text)>32000:
            return self.warn('El mensaje supera los 32 000 caracteres.')
        self.busy=True
        self.photos=[]
        self.topic=self.progress=''
        self.last_error=''
        self.editor.clear()
        self.pet.activity=time.monotonic()
        self.pet.until=0
        self.pet.mood='think'
        previous=self.history[:]
        self.history.append(dict(role='user',content=text))
        self.bubbles.addWidget(Message('user',text))
        self.current=Message('assistant','Pensando…')
        self.bubbles.addWidget(self.current)
        self.delta=''
        self.sync()
        self.bottom()
        query=forecast_request(text) if self.provider==CLOUD else None
        if query:
            self.codex.reset()
            self.current.set_text('Consultando Open-Meteo…')
            self.pulse.start()
            self.weather.start(query)
            return
        topic=requested_topic(text,previous)
        if topic and (self.provider==CLOUD or is_cat(topic)):
            if self.provider==CLOUD:
                self.codex.reset()
            self.topic=topic
            if self.provider==LOCAL:
                seen=Seen(p for m in previous for p in m.get('photos',()))
                item=cat_asset()
                self.images_done([item] if seen.accept(item) else [])
                return
            self.search_status('Buscando imágenes')
            self.pulse.start()
            self.photo_search.submit(image_job(previous),topic,self.images_done)
            return
        self.pulse.start()
        self.engine.send(previous,text,self.model())

    def images_done(self,items):
        if not self.busy:
            return
        if not items:
            self.finish('','No encontré fotos nuevas. Prueba con otro término.' if self.provider==CLOUD
                        else 'Ya has visto la foto local. Usa ChatGPT para buscar más en Internet.')
            return
        self.attach_results(self.topic,items)
        title=self.topic[0].upper()+self.topic[1:]
        self.finish(title,'')

    def attach_results(self,topic,items):
        if self.busy and self.current:
            self.topic=topic
            self.current.attach(items)
            self.photos=list(self.current.photo.items)
            self.bottom()

    def search_status(self,status):
        self.progress=status
        if self.busy and self.current and status:
            self.current.set_text(status+'…')

    def animate(self):
        if not self.current:
            return
        status=self.progress or ('Consultando Open-Meteo' if self.weather.reply else 'Pensando')
        txt=(status+'.'*(1+int(time.monotonic()*3)%3)) if self.progress or not self.delta else self.delta
        if txt!=self.current.raw:
            bar=self.transcript.verticalScrollBar()
            stick=bar.maximum()-bar.value()<60
            self.current.set_text(txt)
            if stick:
                self.bottom()

    def stream(self,text):
        self.pet.speak(text[len(self.delta):])
        self.delta=text

    def finish(self,text,err):
        self.pulse.stop()
        self.busy=False
        if text:
            self.pet.finish_speech(text)
        self.pet.mood='idle'
        self.last_error='' if err==self.codex.usage and self.provider==CLOUD else err
        if err:
            self.pet.full_until=self.pet.speaking_tail=0
            self.pet.react('error',2)
        if text:
            self.current.set_text(text,True)
            reply=dict(role='assistant',content=text)
            if self.photos:
                reply.update(photos=self.photos,topic=self.topic)
            self.history.append(reply)
            self.key=self.db.save(self.key,self.provider,self.history)
            if not err:
                tail=max(0,self.pet.speaking_tail-time.monotonic())
                self.pet.react('joy' if '!' in text else 'curious',tail+.85)
        else:
            self.editor.setPlainText(self.history.pop()['content'])
            for _ in range(2):
                w=self.bubbles.takeAt(self.bubbles.count()-1).widget()
                w.hide()
                w.deleteLater()
        self.current=None
        self.sync()
        self.bottom()

    def subpage(self,title):
        clear(self.page_col)
        bar,top=box(True)
        top.addWidget(button('',self.back,'back','icon','Volver'))
        top.addWidget(label(title,'title'))
        top.addStretch()
        self.page_col.addWidget(bar)
        area,body=scroll()
        self.page_col.addWidget(area)
        self.stack.setCurrentWidget(self.page)
        return body

    def show_quota(self):
        if self.busy or self.provider!=CLOUD or not self.codex.signed:
            return
        body=self.subpage('Cuota de Codex')
        intro=label('Los porcentajes indican cuánto te queda del uso incluido en tu plan. '
                    'El consumo puede incluir otras sesiones de tu cuenta.','sub')
        intro.setWordWrap(True)
        body.addWidget(intro)
        rows=self.codex.windows
        if not rows or self.codex.allowed is not True:
            msg=label(self.codex.usage or 'Aún no se ha recibido la cuota.','warn')
            msg.setWordWrap(True)
            body.addWidget(msg)
        for w in rows:
            card,col=box(False,12,7,'rail')
            col.addWidget(label(w['scope']+'  ·  '+(w['period'] or 'Periodo sin especificar'),'sub'))
            used=w['used']
            line=label(f"Queda el {100-used} %     ·     {used} % consumido")
            col.addWidget(line)
            gauge=QProgressBar()
            gauge.setTextVisible(False)
            gauge.setFixedHeight(6)
            gauge.setValue(100-used)
            color=MINT if used<85 else '#ffae65'
            gauge.setStyleSheet('QProgressBar{border:0;background:#36384b;border-radius:3px;}'
                                'QProgressBar::chunk{border-radius:3px;background:'+color+';}')
            col.addWidget(gauge)
            col.addWidget(label('Se renueva el '+w['reset'] if w['reset'] else
                                'Hora de renovación sin confirmar','sub'))
            body.addWidget(card)
        note=('Arriba ves el periodo con menos porcentaje disponible. ' if len(rows)>1 else '')
        note+='El porcentaje mide uso, no euros. Capri no compra créditos.'
        foot=label(note,'sub')
        foot.setWordWrap(True)
        body.addWidget(foot)

    def library(self):
        body=self.subpage('Historial')
        info=label('Capri guarda estos chats en este PC. ChatGPT responde a través de Codex y Ollama responde en local.','sub')
        info.setWordWrap(True)
        body.addWidget(info)
        rows=self.db.list()
        if not rows:
            body.addWidget(label('No hay conversaciones guardadas.','sub'))
        for key,provider,title,ts in rows:
            w,row=box(True,5,4,'rail')
            date=datetime.fromtimestamp(ts).strftime('%d/%m  %H:%M')
            b=button('',lambda k=key:self.restore(k),kind='icon')
            b.setMinimumWidth(276)
            b.setFixedHeight(57)
            b.setText(f'{provider}   ·   {date}\n'+b.fontMetrics().elidedText(title.replace('&','&&'),Qt.ElideRight,273))
            b.setStyleSheet('text-align:left;padding-left:9px;')
            row.addWidget(b,1)
            row.addWidget(button('',lambda k=key:self.remove(k),'del','icon','Eliminar'))
            body.addWidget(w)
        if rows:
            self.page_col.addWidget(button('Borrar todo el historial',self.remove,kind='danger'))

    def remove(self,key=None):
        msg='¿Borrar esta conversación?' if key else '¿Borrar todas las conversaciones de Capri?'
        if QMessageBox.question(self,'Capri',msg,QMessageBox.Yes|QMessageBox.No,
                                QMessageBox.No)==QMessageBox.Yes:
            self.db.remove(key)
            if key is None or self.key==key:
                self.new()
            self.library()

    def restore(self,key):
        self.new()
        self.key=key
        self.provider,self.history=self.db.read(key)
        for m in self.history:
            text=m['content']
            items=m.get('photos') or []
            bubble=Message(m['role'],text)
            if items:
                bubble.attach(items)
            self.bubbles.addWidget(bubble)
        if self.provider==LOCAL:
            self.local.refresh()
        self.sync()
        self.bottom()

    def prefs(self):
        if self.busy:
            return
        self.reveal()
        body=self.subpage('Ajustes')
        body.addWidget(label('CONEXIÓN   /   '+self.provider.upper(),'micro'))
        combo=QComboBox()
        if self.provider==CLOUD:
            combo.addItem('Modelo predeterminado de Codex','')
        for title,name in self.engine.models:
            combo.addItem(title,name)
        combo.setCurrentIndex(max(0,combo.findData(self.model())))
        combo.currentIndexChanged.connect(lambda _:self.select_model(combo.currentData()))
        body.addWidget(combo)
        if self.provider==CLOUD:
            if self.codex.signed:
                body.addWidget(label('ChatGPT  ·  '+self.codex.plan,'sub'))
                body.addWidget(button('Cerrar sesión en Capri',self.signout))
            info=label('Búsqueda web de solo lectura. Para imágenes se consulta Bing Imágenes y, si hace falta, Openverse y Wikimedia. '
                        'Capri no compra créditos ni activa recargas. '
                        'Si ya tienes créditos o recargas activas, se aplican las condiciones de tu cuenta.','sub')
        else:
            info=label('Solo se usan modelos instalados en 127.0.0.1:11434. Los chats locales se mantienen separados.','sub')
            body.addWidget(button('Abrir la descarga oficial de Ollama',
                lambda:QDesktopServices.openUrl(QUrl('https://ollama.com/download/windows'))))
        info.setWordWrap(True)
        body.addWidget(info)
        body.addWidget(label('PRIVACIDAD Y ESCRITORIO','micro'))
        for k,title,default in [('remember','Guardar conversaciones en este equipo',True),
                               ('eco','Reducir el consumo de la mascota',False),
                               ('fullscreen','Ocultar a Capri en pantalla completa',True)]:
            c=QCheckBox(title)
            c.setChecked(self.db.get(k,default))
            c.toggled.connect(lambda v,k=k:self.db.set(k,v))
            body.addWidget(c)
        launch=QCheckBox('Iniciar con Windows')
        try:
            launch.setChecked(auto_launch())
            launch.toggled.connect(auto_launch)
        except OSError:
            launch.setEnabled(False)
        body.addWidget(launch)
        row,r=box(True)
        r.addWidget(label('Atajo   ·   Ctrl + Alt +','sub'))
        hot=QComboBox()
        hot.addItems(list('ABCDEFGHIJKLMNOPQRSTUVWXYZ'))
        hot.setCurrentText(self.hot.key or self.db.get('hotkey','C'))
        hot.currentTextChanged.connect(self.change_hotkey)
        r.addWidget(hot)
        body.addWidget(row)
        if not self.hot.key:
            body.addWidget(label('El atajo está ocupado. Elige otra letra.','warn'))
        self.page_col.addWidget(button('Salir de Capri',QApplication.quit,kind='danger'))

    def change_hotkey(self,key):
        if self.hot.bind(key):
            self.db.set('hotkey',key)
        else:
            QMessageBox.warning(self,'Capri','Atajo ocupado. Se conserva el anterior.')
            self.prefs()

    def select_model(self,name):
        self.db.set('model_'+self.provider,name)
        self.codex.reset()
        if self.provider==CLOUD:
            self.codex.model=name or ''
            self.codex.refresh()

    def signout(self):
        self.new()
        self.codex.logout()

    def shutdown(self):
        self.hot.close()
        self.pet.tray.hide()
        self.pet.save()
        self.photo_search.cancel()
        self.weather.stop()
        self.codex.close()
        self.local.stop()
        self.db.db.close()


def main():
    app=QApplication(sys.argv)
    if app.platformName()=='offscreen':
        from PySide6.QtGui import QFontDatabase
        for font in ['segoeui','segoeuib','seguisb','seguibli','consola','consolab']:
            QFontDatabase.addApplicationFont('C:/Windows/Fonts/'+font+'.ttf')
    app.setApplicationName('ProjectCapricorn')
    app.setQuitOnLastWindowClosed(False)
    app.setWindowIcon(QIcon(avatar()))
    app.setStyleSheet(STYLE)
    probe='--smoke-test' in sys.argv
    base=Path.cwd()/'smoke-data' if probe else Path(QStandardPaths.writableLocation(QStandardPaths.AppLocalDataLocation))
    base.mkdir(exist_ok=True,parents=True)
    lock=QLockFile(str(base/'app.lock'))
    if not lock.tryLock(0):
        QMessageBox.information(None,'Capri','Capri ya está activa. Puedes abrirla desde la bandeja del sistema.')
        return 0
    db=Memory(base/'capri.sqlite3')
    pet=Pet(db)
    panel=Panel(base,db,pet)
    app.aboutToQuit.connect(panel.shutdown)
    panel.launch()
    if probe:
        def report():
            panel.grab().save(str(base/'panel.png'))
            pet.grab().save(str(base/'pet.png'))
            app.exit(0 if panel.codex.ready and panel.isVisible() and pet.isVisible() else 2)
        QTimer.singleShot(2450,report)
    return app.exec()


if __name__=='__main__':
    sys.exit(main())
