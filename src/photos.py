"""Inline gallery for validated image previews. No HTML or network access."""
import base64
import re
from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QPixmap, QIcon, QDesktopServices
from PySide6.QtWidgets import (QFrame,QPushButton,QLabel,QHBoxLayout,QVBoxLayout,QSizePolicy,
                               QDialog)
from art import source
from internet import split_public

CAT_PAGE='https://commons.wikimedia.org/wiki/File:Cat_August_2010-4.jpg'
LICENSE='https://creativecommons.org/licenses/by-sa/3.0/'


def subject(text):
    text=' '.join(text.lower().split()).strip(' ¿¡?.!,:')
    m=re.fullmatch(r'(?:(?:hola|capri|oye|por favor|capri por favor)[,!.: ¡]*\s*)*'
                   r'(?:(?:puedes|podrías|podrias|quiero que me|me|quiero)\s+)?'
                   r'(?:(?:ens[eé][nñ]a(?:me|rme|s|ses)?|mu[eé]stra(?:me|s)?|mostrarme|ver|buscarme|b[uú]sca(?:me)?|'
                   r'quiero ver|quiero|manda(?:me|s)?|m[aá]ndame|env[ií]ame|p[aá]same|dame)\s+)?'
                   r'(?:(?:unas?|las?|algunas|varias|dos|tres|otras?)\s+)?(?:fotos?|fotograf[ií]as?|im[aá]gen(?:es)?) (?:de |del )'
                   r'(?:(?:un|una|el|la) )?([\wáéíóúüñ -]{1,65})(?:,? por favor)?', text)
    if not m:
        return ''
    topic=re.sub(r' (?:por favor|porfa)$','',m[1]).strip()
    if not topic or len(topic.split())>7 or re.search(r'\b(?:mi|mis|nuestro|y|pero|para|que|contras[eñ]a|cuenta)\b',topic):
        return ''
    return topic


def requested_topic(text,previous):
    clean=' '.join(text.lower().split()).strip(' ¿¡?.!,:')
    clean=re.sub(r',? (?:por favor|porfa|porfi)$','',clean)
    name=subject(clean)
    if name and name not in ('lo mismo','esa','ese','eso','la misma','el mismo'):
        return name
    if len(previous)<2 or previous[-1].get('role')!='assistant':
        return ''
    last=previous[-1]
    if not (last.get('photos') or last.get('topic') or subject(previous[-2].get('content',''))):
        return ''
    follow=re.sub(r'^(?:(?:esa no|y|ahora|por favor|capri|me|puedes|quiero|ver|dame|ponme|'
                  r'ens[eé][nñ]a(?:me|rme|s)?|mu[eé]stra(?:me|s)?|mostrarme|m[aá]ndame|'
                  r'p[aá]same|env[ií]ame|b[uú]scame)[, ]+)+','',clean)
    if re.fullmatch(r'(?:otras?|m[aá]s|unas? (?:fotos?|im[aá]gen(?:es)?) m[aá]s)'
                    r'(?: (?:fotos?|fotograf[ií]as?|im[aá]gen(?:es)?|m[aá]s|diferentes?|distintas?|nuevas?))*'
                    r'(?: de (?:lo mismo|esa|ese|eso|la misma)| del mismo)?',follow):
        return last.get('topic') or subject(previous[-2].get('content',''))
    m=re.fullmatch(r'(?:(?:y|ahora|otra|otras|una|más|mejor)[, ]+)+(?:de |del )?(.{1,62})',clean)
    if m and not re.search(r'\b(?:es|son|cuánto|cuanto|qué|que|cómo|como|dime|dónde|donde|vive|come|por qué)\b',m[1]):
        return subject('foto de '+m[1])
    return ''


def is_cat(name):
    return bool(re.fullmatch(r'gat(?:it)?[oa](?: (?:atigrad[oa]|dom[eé]stic[oa]|bonit[oa]))?',name))


def cat_asset():
    return dict(local='cat.jpg',page=CAT_PAGE,author='Alvesgaspar',title='Gato atigrado',
                license='CC BY-SA 3.0',license_url=LICENSE)


def safe_link(url):
    return (url.isValid() and url.scheme()=='https' and bool(url.host())
            and not url.userInfo() and url.port(-1) in (-1,443))


def open_credit(url):
    link=QUrl(url)
    try:
        _,host=split_public(url)
    except ValueError:
        return
    if safe_link(link) and link.host().lower()==host:
        QDesktopServices.openUrl(link)


class Gallery(QFrame):
    def __init__(self,parent,items):
        super().__init__(parent)
        self.items=[]
        self.pics=[]
        self.index=0
        self.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Fixed)
        root=QVBoxLayout(self)
        root.setContentsMargins(0,0,0,6)
        root.setSpacing(5)
        self.pic=QPushButton()
        self.pic.setStyleSheet('background:#090b12;border:0;padding:0;border-radius:8px;')
        self.pic.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Fixed)
        self.pic.setFixedHeight(196)
        self.pic.setToolTip('Ampliar foto')
        self.pic.setCursor(Qt.PointingHandCursor)
        self.pic.clicked.connect(self.enlarge)
        root.addWidget(self.pic)
        line=QHBoxLayout()
        line.setSpacing(5)
        self.prev=QPushButton('‹')
        self.next=QPushButton('›')
        self.prev.clicked.connect(lambda:self.select(self.index-1))
        self.next.clicked.connect(lambda:self.select(self.index+1))
        self.counter=QLabel()
        self.counter.setAlignment(Qt.AlignCenter)
        self.counter.setStyleSheet('color:#74f6c0;font-size:12px;')
        self.credit=QPushButton()
        self.credit.clicked.connect(lambda:open_credit(self.items[self.index]['page']))
        self.rights=QPushButton()
        self.rights.clicked.connect(lambda:open_credit(self.items[self.index]['license_url']))
        for btn in (self.prev,self.next):
            btn.setFixedSize(26,26)
            btn.setStyleSheet('font-size:20px;padding:0;border-radius:6px;')
        for btn in (self.credit,self.rights):
            btn.setStyleSheet('font-size:11px;padding:0;color:#a8adc5;background:transparent;border:0;')
            btn.setFixedHeight(26)
        self.credit.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Fixed)
        for btn in (self.prev,self.counter,self.next,self.credit,self.rights):
            line.addWidget(btn,1 if btn is self.credit else 0)
            btn.setCursor(Qt.PointingHandCursor if btn!=self.counter else Qt.ArrowCursor)
        root.addLayout(line)
        self.extend(items)

    def extend(self,items):
        for item in items:
            if len(self.items)>=3 or any(v['page']==item['page'] for v in self.items):
                continue
            if item.get('local')=='cat.jpg':
                pix=source('cat.jpg')
            else:
                pix=QPixmap()
                try:
                    pix.loadFromData(base64.b64decode(item['image'],validate=True),'JPEG')
                except (KeyError,ValueError,TypeError):
                    continue
            if pix.isNull():
                continue
            self.items.append(item)
            self.pics.append(pix)
        self.setVisible(bool(self.items))
        if self.items:
            self.select(self.index)

    def select(self,i):
        self.index=i%len(self.items)
        item=self.items[self.index]
        pm=self.pics[self.index].scaled(346,196,Qt.KeepAspectRatio,Qt.SmoothTransformation)
        self.pic.setIcon(QIcon(pm))
        self.pic.setIconSize(pm.size())
        self.pic.setAccessibleName(item['title'])
        self.pic.setToolTip('Ampliar · '+item['title'])
        self.counter.setText(f'{self.index+1} / {len(self.items)}')
        for button in (self.prev,self.next,self.counter):
            button.setVisible(len(self.items)>1)
        self.credit.setText(self.credit.fontMetrics().elidedText(item['author'],Qt.ElideRight,124))
        self.credit.setToolTip(item['author']+' · '+item.get('provider','Wikimedia Commons')+' · Abrir fuente')
        self.rights.setVisible(bool(item.get('license_url')))
        self.rights.setText(item['license'][:18])
        self.rights.setToolTip(item['license']+' · Vista reducida')

    def enlarge(self):
        dlg=QDialog(self.window(),Qt.Dialog|Qt.WindowStaysOnTopHint)
        dlg.setWindowTitle(self.items[self.index]['title'])
        dlg.setStyleSheet('QDialog{background:#0d0e18;}')
        layout=QVBoxLayout(dlg)
        label=QLabel()
        area=self.screen().availableGeometry().size()
        img=self.pics[self.index]
        label.setPixmap(img.scaled(img.size().boundedTo(area*.82),Qt.KeepAspectRatio,Qt.SmoothTransformation))
        layout.addWidget(label)
        dlg.exec()
