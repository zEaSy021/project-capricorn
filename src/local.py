"""Explicit loopback only. No pulls, cloud models, redirects, proxy or tools."""
import json
from PySide6.QtCore import QObject, QUrl, Signal
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkRequest, QNetworkProxy
from memory import PERSONA, context


def on_disk(model):
    name = model.get('name','').lower()
    return (bool(name) and 'cloud' not in name and not model.get('remote_model')
            and not model.get('remote_host') and (model.get('size') or 0)>0
            and bool((model.get('details') or {}).get('parameter_size')))


class Ollama(QObject):
    changed = Signal()
    partial = Signal(str)
    finished = Signal(str,str)
    def __init__(self):
        super().__init__()
        self.net = QNetworkAccessManager(self)
        self.net.setProxy(QNetworkProxy(QNetworkProxy.NoProxy))
        self.models = []
        self.status = 'Sin comprobar'
        self.busy = False
        self.reply = self.scan = None

    def request(self, route, timeout):
        req = QNetworkRequest(QUrl('http://127.0.0.1:11434/api/'+route))
        req.setAttribute(QNetworkRequest.RedirectPolicyAttribute,QNetworkRequest.ManualRedirectPolicy)
        req.setHeader(QNetworkRequest.ContentTypeHeader,'application/json')
        req.setTransferTimeout(timeout)
        return req

    def refresh(self):
        if self.scan or self.busy:
            return
        self.models = []
        self.status = 'Buscando modelos…'
        self.changed.emit()
        self.scan = self.net.get(self.request('tags',3500))
        self.scan.finished.connect(self.scanned)

    def scanned(self):
        r,self.scan = self.scan,None
        r.deleteLater()
        try:
            if r.attribute(QNetworkRequest.HttpStatusCodeAttribute)!=200:
                raise ValueError()
            items = json.loads(bytes(r.readAll()))['models']
            self.models = [(m['name'],m['name']) for m in items if on_disk(m)]
            self.status = 'Conectado' if self.models else 'Sin modelos locales'
        except (ValueError,TypeError,KeyError,AttributeError):
            self.status = 'Ollama sin conexión'
        self.changed.emit()

    def send(self,previous,question,model):
        if self.busy or model not in [v for _,v in self.models]:
            return
        self.busy = True
        self.buf,self.answer = b'',''
        messages = [dict(role='system',content=PERSONA),*context(previous),dict(role='user',content=question)]
        body = json.dumps(dict(model=model,messages=messages,stream=True,think=False)).encode()
        self.reply = self.net.post(self.request('chat',180000),body)
        self.reply.readyRead.connect(self.read)
        self.reply.finished.connect(self.done)

    def read(self):
        if not self.busy or self.sender()!=self.reply:
            return
        self.buf += bytes(self.reply.readAll())
        while b'\n' in self.buf:
            line,self.buf = self.buf.split(b'\n',1)
            if line.strip() and self.chunk(line):
                return

    def chunk(self,line):
        try:
            data = json.loads(line)
            if 'error' in data:
                raise ValueError()
            self.answer += data.get('message',{}).get('content','')
            self.partial.emit(self.answer)
            if data.get('done'):
                self.finish('' if self.answer else 'El modelo no devolvió texto.')
                return True
        except (ValueError,TypeError,AttributeError):
            self.finish('Ollama no pudo generar la respuesta. Revisa el modelo.')
            return True

    def done(self):
        if self.busy and self.sender()==self.reply:
            if self.buf.strip() and self.chunk(self.buf):
                return
            self.finish('Se ha perdido la conexión con Ollama.')

    def finish(self,err):
        self.busy = False
        r,self.reply = self.reply,None
        if r:
            if not r.isFinished():
                r.abort()
            r.deleteLater()
        self.finished.emit(self.answer,err)

    def stop(self):
        if self.busy:
            self.finish('Respuesta interrumpida.')
