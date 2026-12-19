"""Fixed-purpose public forecast lookup. Never pass a chat transcript to a data source."""
from datetime import datetime, timedelta, timezone
import json
import re
from urllib.parse import urlencode
from PySide6.QtCore import QObject, QUrl, Signal
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkRequest

GEOCODE='https://geocoding-api.open-meteo.com/v1/search'
FORECAST='https://api.open-meteo.com/v1/forecast'
AEMET='https://www.aemet.es/es/eltiempo/prediccion/municipios'
SKY={0:'cielo despejado',1:'cielo poco nuboso',2:'intervalos nubosos',3:'cielo cubierto',
     45:'niebla',48:'niebla helada',51:'llovizna débil',53:'llovizna',55:'llovizna intensa',
     56:'llovizna engelante',57:'llovizna engelante',61:'lluvia débil',63:'lluvia moderada',
     65:'lluvia intensa',66:'lluvia engelante',67:'lluvia engelante',71:'nieve débil',
     73:'nieve moderada',75:'nieve intensa',77:'nieve granulada',80:'chubascos débiles',
     81:'chubascos',82:'chubascos intensos',85:'chubascos de nieve',86:'chubascos de nieve',
     95:'tormenta',96:'tormenta con granizo',99:'tormenta con granizo'}


def forecast_request(text):
    s=' '.join(text.lower().split()).strip(' ¿?¡!,.')
    if len(s)>135 or re.search(r'[\d/@\\;:=\n]',text):
        return None
    s=re.sub(r'^(?:(?:hola|oye|capri|por favor|buenas)[,!.: ¡¿]*)+','',s)
    s=re.sub(r'[, ]+(?:por favor|porfa|gracias|capri)$','',s)
    s=re.sub(r'^(?:me puedes decir|puedes decirme|dime|dame|me dices|quiero saber|busca|consulta|'
             r'mira|sabes|enséñame|muestrame|muéstrame|podrías decirme|qué tal es) ','',s)
    day=2 if 'pasado mañana' in s else 1 if 'mañana' in s else 0
    s=' '.join(re.sub(r'\b(?:pasado mañana|para mañana|para hoy|mañana|ahora mismo|ahora|hoy|actualmente)\b',' ',s).split())
    m=re.fullmatch(r'(?:(?:el|en|la|qu[eé]|cuál es la|cual es la|c[oó]mo est[aá] el|c[oó]mo hace|'
                   r'c[oó]mo es el|cu[aá]l es el|c[oó]mo ser[aá] el|hay) )?'
                   r'(?:tiempo|clima|temperatura|grados|previsi[oó]n(?: del tiempo)?|pron[oó]stico(?: del tiempo)?|'
                   r'llueve|llover[aá]|va a llover|nieva|va a nevar|nevar[aá]|hace fr[ií]o|hace calor)'
                   r'(?: (?:que )?(?:hace|hay|va a hacer|har[aá]|tendremos|actual|hac[eé]is))? '
                   r'(?:(?:en|de|para) )?([a-záéíóúüñ][a-záéíóúüñ -]{1,48})(?:, españa)?',s)
    if not m:
        return None
    name=m[1].strip()
    if name.endswith(' españa'):
        name=name[:-7].strip()
    words=name.split()
    if not words or len(words)>5 or set(words)&{'y','mi','aquí','actual','cuenta','correo','para','delante','que','con','donde','mis','hace','en','por'}:
        return None
    return name,day


def number(value):
    return f'{float(value):.1f}'.replace('.',',')


def report(data,name,day,now=None):
    current=data['current']
    daily=data['daily']
    stamp=datetime.fromisoformat(current['time'])
    local=(now or datetime.now(timezone.utc)).astimezone(
        timezone(timedelta(seconds=data['utc_offset_seconds']))).replace(tzinfo=None)
    if abs((local-stamp).total_seconds())>5400:
        raise ValueError('stale weather')
    when=datetime.fromisoformat(daily['time'][day])
    if (when.date()-local.date()).days!=day:
        raise ValueError('forecast date mismatch')
    code=daily['weather_code'][day] if day else current['weather_code']
    desc=SKY.get(code,'')
    heading=f"**{name} · {when:%d/%m/%Y}**"
    if day==0:
        line=(f"A las {stamp:%H:%M}, **{number(current['temperature_2m'])} °C**"
              +(f' y {desc}.' if desc else '.')+
              f" Sensación de {number(current['apparent_temperature'])} °C. "
              f"Viento de {round(current['wind_speed_10m'])} km/h.")
    else:
        line='Se prevé '+desc+'.' if desc else 'Previsión del día.'
    lo,hi=number(daily['temperature_2m_min'][day]),number(daily['temperature_2m_max'][day])
    line+=f'\n\nMínima de {lo} °C y máxima de {hi} °C.'
    rain=daily['precipitation_probability_max'][day]
    if rain is not None:
        line+=f' Probabilidad máxima de precipitación del día: {rain} %.'
    links='[Open-Meteo](https://open-meteo.com/)'
    if name.endswith(', España'):
        links+=f' · [AEMET por municipios]({AEMET})'
    return f'{heading}\n\n{line}\n\nEstimación de {links}'


class Weather(QObject):
    finished=Signal(str,str)
    def __init__(self):
        super().__init__()
        self.net=QNetworkAccessManager(self)
        self.reply=None

    def start(self,query):
        self.city,self.day=query
        self.request(GEOCODE,dict(name=self.city,language='es',count=8,format='json'),self.located)

    def located(self,data):
        choices=data.get('results') or []
        if not choices:
            self.finished.emit('','No encuentro esa localidad. Prueba con el nombre del municipio.')
            return
        best=next((x for x in choices if x.get('country_code')=='ES'
                   and x.get('name','').casefold()==self.city.casefold()),choices[0])
        label=', '.join(filter(None,[best['name'],best.get('country')]))
        self.forecast(re.sub(r'[^\w ,áéíóúüñ.-]','',label),best['latitude'],best['longitude'])

    def forecast(self,name,lat,lon):
        params=dict(latitude=float(lat),longitude=float(lon),forecast_days=3,timezone='auto',
                    current='temperature_2m,weather_code,wind_speed_10m,apparent_temperature',
                    daily='weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max')
        self.request(FORECAST,params,lambda data:self.finished.emit(report(data,name,self.day),''))

    def request(self,endpoint,params,callback):
        req=QNetworkRequest(QUrl(endpoint+'?'+urlencode(params)))
        req.setAttribute(QNetworkRequest.RedirectPolicyAttribute,QNetworkRequest.ManualRedirectPolicy)
        req.setTransferTimeout(12000)
        req.setRawHeader(b'User-Agent',b'ProjectCapricorn/1.1 Windows desktop')
        reply=self.net.get(req)
        self.reply=reply
        reply.readyRead.connect(lambda:reply.abort() if reply.bytesAvailable()>262144 else None)
        def done():
            reply.deleteLater()
            if self.reply!=reply:
                return
            self.reply=None
            try:
                if reply.attribute(QNetworkRequest.HttpStatusCodeAttribute)!=200:
                    raise ValueError()
                callback(json.loads(bytes(reply.readAll())))
            except (TypeError,KeyError,IndexError,ValueError,OverflowError):
                self.finished.emit('','No se pudo obtener una previsión reciente. Vuelve a intentarlo.')
        reply.finished.connect(done)

    def stop(self):
        if self.reply:
            r,self.reply=self.reply,None
            r.abort()
            self.finished.emit('','Consulta cancelada.')
