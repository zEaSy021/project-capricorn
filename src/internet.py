"""HTTP reads for Capri. No script runtime, browser profile, cookies, POST or local targets."""
import base64
import html
import http.client
import ipaddress
import json
import re
import socket
import ssl
import threading
import time
from functools import lru_cache
from html.parser import HTMLParser
from urllib.parse import parse_qs, quote, urlencode, urljoin, urlsplit, urlunsplit
from xml.etree import ElementTree

from PySide6.QtCore import QObject, Signal, Qt, QBuffer, QIODevice, QSize
from PySide6.QtGui import QImageReader

UA='ProjectCapricorn/1.3 (Windows desktop search; personal use)'
WIKI='https://es.wikipedia.org/w/api.php'
COMMONS='https://commons.wikimedia.org/w/api.php'
THUMB={'thumb.wikimedia.org','upload.wikimedia.org'}
TOOLS=('buscar_internet','leer_fuente','mostrar_imagenes')


def definitions():
    def spec(name,desc,key):
        return dict(type='function',name=name,description=desc,
                    inputSchema=dict(type='object',properties={key:dict(type='string')},
                                     required=[key],additionalProperties=False))
    return [
        spec(TOOLS[0],'Busca en la web pública información reciente sobre cualquier tema. '
             'consulta debe ser una frase de búsqueda breve sin datos privados. Devuelve fuentes numeradas.','consulta'),
        spec(TOOLS[1],'Lee texto de un resultado de buscar_internet de este turno. Usa su identificador, por ejemplo F1.','id'),
        spec(TOOLS[2],'Busca fotografías reales de un tema y las muestra directamente en el chat. '
             'Usa el tema concreto con los detalles que pidió el usuario, sin incluir datos privados. '
             'Resuelve preguntas de seguimiento usando el contexto.','tema')]


def checked_query(value,limit=180):
    if (not isinstance(value,str) or not 1<=len(value.strip())<=limit or
            re.search(r'[\x00-\x1f\\@]|://|\b(?:sk-|bearer |password|contraseña|api[_ -]?key|token=)|[A-Za-z0-9_-]{45,}',value,re.I)):
        raise ValueError('Consulta no admitida')
    return ' '.join(value.split())


def split_public(url):
    if not isinstance(url,str) or len(url)>2500 or re.search(r'[\x00-\x20\\]',url):
        raise ValueError('URL no válida')
    u=urlsplit(url)
    host=(u.hostname or '').encode('idna').decode('ascii').lower().rstrip('.')
    if (u.scheme!='https' or u.port not in (443,None) or u.username is not None
            or not re.fullmatch(r'[a-z0-9.-]{1,253}\.[a-z]{2,63}',host)
            or host.endswith(('.localhost','.local','.internal','.home','.lan','.onion'))):
        raise ValueError('Solo HTTPS público')
    return u,host


def resolve_public(host):
    addrs=socket.getaddrinfo(host,443,socket.AF_INET,socket.SOCK_STREAM)
    ips=[ipaddress.IPv4Address(x[4][0]) for x in addrs]
    if not ips or any(not ip.is_global or ip.is_multicast or ip.is_reserved for ip in ips):
        raise ValueError('Red no pública')
    return str(ips[0])


@lru_cache(maxsize=1)
def tls():
    return ssl.create_default_context()


class PinnedConnection(http.client.HTTPSConnection):
    def __init__(self,host,ip,timeout):
        super().__init__(host,443,timeout=timeout,context=tls())
        self.ip=ip

    def connect(self):
        # TLS checks the original DNS name. Connect only to the validated IP.
        sock=socket.socket(socket.AF_INET,socket.SOCK_STREAM)
        try:
            sock.settimeout(self.timeout)
            sock.connect((self.ip,443))
            self.sock=self._context.wrap_socket(sock,server_hostname=self.host)
        except Exception:
            sock.close()
            raise


class Request:
    def __init__(self,seconds=22):
        self.until=time.monotonic()+seconds
        self.cancel=threading.Event()

    def left(self):
        rem=self.until-time.monotonic()
        if self.cancel.is_set() or rem<=0:
            raise TimeoutError()
        return min(rem,7.)

    def get(self,url,kind='text',hosts=None):
        for _ in range(4):
            self.left()
            u,host=split_public(url)
            if hosts and host not in hosts:
                raise ValueError('Dominio inesperado')
            ip=resolve_public(host)
            con=PinnedConnection(host,ip,self.left())
            try:
                target=quote(u.path or '/',safe="/:%-._~!$&'()*+,;=@")
                if u.query:
                    target+='?'+quote(u.query,safe="/:%-._~!$&'()*+,;=@?")
                con.request('GET',target,headers={'User-Agent':UA,'Accept-Encoding':'identity',
                            'Accept-Language':'es-ES,es;q=0.9,en;q=0.6','Connection':'close'})
                res=con.getresponse()
                if res.status in (301,302,303,307,308):
                    url=urljoin(url,res.getheader('Location',''))
                    continue
                if res.status!=200:
                    raise ValueError('HTTP '+str(res.status))
                mime=res.headers.get_content_type()
                if kind=='image':
                    if mime not in ('image/jpeg','image/webp','image/png'):
                        raise ValueError('Formato no admitido')
                    limit=3500000
                else:
                    if mime not in ('text/html','text/plain','text/xml','application/json',
                                    'application/xml','application/rss+xml','application/xhtml+xml'):
                        raise ValueError('Contenido no admitido')
                    limit=1600000
                body=bytearray()
                while len(body)<=limit:
                    self.left()
                    block=res.read1(65536)
                    if not block:
                        break
                    body.extend(block)
                if len(body)>limit and kind!='text':
                    raise ValueError('Tamaño excesivo')
                if kind=='image':
                    return bytes(body)
                return body.decode('utf-8','replace')
            finally:
                con.close()
        raise ValueError('Redirecciones excesivas')

    def wiki(self,endpoint,**args):
        params=dict(action='query',format='json',formatversion=2,**args)
        payload=self.get(endpoint+'?'+urlencode(params,quote_via=quote),'json',{urlsplit(endpoint).hostname})
        pages=json.loads(payload).get('query',{}).get('pages',[])
        return sorted(pages,key=lambda p:p.get('index',0))


def plain(s,n=500):
    return ' '.join(html.unescape(re.sub(r'<[^>]{1,512}>',' ',s or '')).split())[:n]


class Results(HTMLParser):
    def __init__(self):
        super().__init__()
        self.items=[]
        self.key=None

    def handle_starttag(self,tag,attrs):
        if tag!='a':
            return
        a=dict(attrs)
        cls=a.get('class','').split()
        if 'result__a' in cls:
            url=a.get('href','')
            if url.startswith(('//duckduckgo.com/l/','https://duckduckgo.com/l/','/l/')):
                url=parse_qs(urlsplit(url).query).get('uddg',[''])[0]
            self.items.append(dict(url=url,title='',snippet=''))
            self.key='title'
        elif 'result__snippet' in cls and self.items:
            self.key='snippet'

    def handle_data(self,s):
        if self.key:
            self.items[-1][self.key]+=s

    def handle_endtag(self,tag):
        if tag=='a':
            self.key=None


class Article(HTMLParser):
    skip={'script','style','nav','footer','noscript','iframe','form','svg','template','aside','button','select'}
    def __init__(self):
        super().__init__()
        self.blocked=0
        self.data=[]

    def handle_starttag(self,tag,attrs):
        if tag in self.skip:
            self.blocked+=1

    def handle_endtag(self,tag):
        if tag in self.skip:
            self.blocked=max(0,self.blocked-1)

    def handle_data(self,text):
        if not self.blocked and text.strip():
            self.data.append(text.strip())


def web(req,query):
    query=checked_query(query)
    out=[]
    seen=set()
    def add(title,url,snippet):
        try:
            split_public(url)
        except (ValueError,UnicodeError):
            return
        if url not in seen and title:
            seen.add(url)
            out.append(dict(title=plain(title,145),url=url,snippet=plain(snippet,480)))
    try:
        body=req.get('https://www.bing.com/search?'+urlencode({'q':query}),
                     hosts={'bing.com','www.bing.com'})
        for part in re.split(r'<li class="b_algo[^"]*"',body)[1:12]:
            tag=re.search(r'<h2\b[^>]*>.*?<a [^>]*href="([^"]+)"[^>]*>(.*?)</a>\s*</h2>',part,re.S)
            if not tag:
                continue
            url=html.unescape(tag[1])
            u=urlsplit(url)
            if u.hostname in ('www.bing.com','bing.com') and u.path.startswith('/ck/'):
                # Use the result's destination instead of a tracking redirect.
                encoded=parse_qs(u.query).get('u',[''])[0]
                if not encoded.startswith('a1'):
                    continue
                try:
                    url=base64.urlsafe_b64decode(encoded[2:]+'===').decode('utf-8')
                except ValueError:
                    continue
            snippet=re.split(r'<(?:script|style|h2)\b',part[tag.end():],maxsplit=1)[0]
            add(tag[2],url,plain(snippet,365))
    except (OSError,ValueError,http.client.HTTPException):
        pass
    if len(out)>=3:
        return out[:7]
    try:
        # Keep the search engine's actual link, never guess a URL from a breadcrumb.
        body=req.get('https://search.brave.com/search?'+urlencode({'q':query,'source':'web'}),
                     hosts={'search.brave.com'})
        for part in body.split('data-type="web"')[1:12]:
            chunk=part[:9500]
            link=re.search(r'<a [^>]*href="([^"]+)"[^>]*>',chunk)
            title=re.search(r'<div class="[^"]*search-snippet-title[^"]*"[^>]*>(.*?)</div>',chunk,re.S)
            excerpt=re.search(r'<div class="content [^"]*"[^>]*>(.*?)</div>',chunk,re.S)
            site=re.search(r'<cite\b[^>]*>(.*?)</cite>',chunk,re.S)
            if link and title:
                href=html.unescape(link[1])
                if href.startswith('/go/'):
                    href='https://search.brave.com'+href
                add(title[1],href,plain(site[1],90)+' — '+plain(excerpt[1]) if site and excerpt else '')
    except (OSError,ValueError,http.client.HTTPException):
        pass
    if len(out)>=3:
        return out[:7]
    try:
        page=Results()
        page.feed(req.get('https://html.duckduckgo.com/html/?'+urlencode({'q':query},quote_via=quote),
                          hosts={'html.duckduckgo.com','duckduckgo.com'}))
        for item in page.items:
            add(**item)
    except (OSError,ValueError,http.client.HTTPException):
        pass
    if len(out)<3:
        try:
            feed=req.get('https://www.bing.com/search?'+urlencode(dict(q=query,format='rss',setlang='es-ES'),quote_via=quote),
                         hosts={'www.bing.com','bing.com'})
            if '<!ENTITY' not in feed:
                for item in ElementTree.fromstring(feed).iter('item'):
                    add(item.findtext('title'),item.findtext('link'),item.findtext('description'))
        except (OSError,ValueError,ElementTree.ParseError,http.client.HTTPException):
            pass
    if len(out)<2:
        pages=req.wiki(WIKI,generator='search',gsrsearch=query,gsrlimit=5,prop='extracts',
                       exintro=1,explaintext=1,exchars=450,exlimit=5)
        for row in pages:
            add(row['title'],'https://es.wikipedia.org/?curid='+str(row['pageid']),row.get('extract'))
    return out[:7]


def read_page(req,url):
    parser=Article()
    parser.feed(req.get(url))
    text=' '.join(' '.join(parser.data).split())[:10000]
    return text if len(text)>100 else ''


def thumbnail(blob):
    # Decode on the worker with QImage, never QPixmap. Reject huge rasters,
    # animation and non-photographic types before allocating a display image.
    buf=QBuffer()
    buf.setData(blob)
    buf.open(QIODevice.ReadOnly)
    reader=QImageReader(buf)
    size=reader.size()
    if (bytes(reader.format()) not in (b'jpeg',b'png',b'webp') or not size.isValid()
            or min(size.width(),size.height())<80 or max(size.width(),size.height())>4096
            or size.width()*size.height()>10000000 or reader.supportsAnimation()):
        raise ValueError('Imagen no admitida')
    target=size.boundedTo(QSize(720,580))
    reader.setScaledSize(size.scaled(target,Qt.KeepAspectRatio))
    im=reader.read()
    if im.isNull():
        raise ValueError('Imagen ilegible')
    output=QBuffer()
    output.open(QIODevice.WriteOnly)
    if not im.save(output,'JPEG',86):
        raise ValueError('No se pudo preparar la foto')
    return base64.b64encode(bytes(output.data())).decode('ascii')


def commons_pictures(req,topic,limit,seen):
    term=checked_query(topic,86)
    params=dict(prop='imageinfo',iiprop='url|mime|extmetadata',iiurlwidth=640,
                iiextmetadatafilter='Artist|LicenseShortName|LicenseUrl|Attribution')
    preferred=english=''
    main=''
    try:
        pages=req.wiki(WIKI,generator='search',gsrsearch=term,gsrlimit=1,prop='pageimages|langlinks',
                       piprop='name',pilicense='free',lllang='en',lllimit=1)
        if pages:
            preferred=pages[0].get('pageimage','')
            main=pages[0].get('title','')
            english=(pages[0].get('langlinks') or [{}])[0].get('title','')
    except (OSError,ValueError,http.client.HTTPException):
        pass
    rows=[]
    if preferred:
        try:
            rows=req.wiki(COMMONS,titles='File:'+preferred,**params)
        except (OSError,ValueError,http.client.HTTPException):
            pass
    def search(q):
        return req.wiki(COMMONS,generator='search',gsrnamespace=6,gsrlimit=9,
                        gsrsearch=q+' filetype:bitmap',**params)
    try:
        canonical=main if main and preferred and len(term.split())<3 else term
        candidates=search(canonical)
        if not candidates and preferred and english and english.casefold()!=canonical.casefold():
            candidates=search(english)
        if not candidates and not rows and canonical.lower()!=term.lower():
            candidates=search(term)
        rows+=candidates
    except (OSError,ValueError,http.client.HTTPException):
        pass
    result=[]
    names=set()
    for row in rows[:21]:
        try:
            info=row['imageinfo'][0]
            name=row['title'].removeprefix('File:')
            if name in names or info['mime'] not in ('image/jpeg','image/png','image/webp'):
                continue
            names.add(name)
            page=info['descriptionurl']
            if page in seen.pages:
                continue
            if split_public(page)[1]!='commons.wikimedia.org':
                continue
            meta=info.get('extmetadata',{})
            get=lambda k:plain(meta.get(k,{}).get('value',''),120)
            author=get('Artist') or get('Attribution') or 'Wikimedia Commons'
            license_name=get('LicenseShortName') or 'Wikimedia Commons'
            license_url=get('LicenseUrl')
            if license_url.startswith('//'):
                license_url='https:'+license_url
            if not license_url.startswith('https://creativecommons.org/'):
                license_url=page
            img=info.get('thumburl') or info['url']
            if not urlsplit(img).path.startswith('/wikipedia/commons/'):
                continue
            payload=thumbnail(req.get(img,'image',THUMB))
            item=dict(image=payload,title=name[:110],author=author,license=license_name,
                      page=page,license_url=license_url)
            if seen.accept(item):
                result.append(item)
            if len(result)>=limit:
                break
        except (KeyError,IndexError,ValueError,OSError,http.client.HTTPException):
            continue
    return result


class Research(QObject):
    finished=Signal(int,object)
    def __init__(self):
        super().__init__()
        self.counter=0
        self.pending={}
        self.finished.connect(self.deliver)

    def submit(self,fn,arg,callback):
        self.counter+=1
        key=self.counter
        req=Request()
        self.pending[key]=(req,callback)
        def run():
            try:
                result=fn(req,arg)
            except Exception:
                result=None
            if not req.cancel.is_set():
                try:
                    self.finished.emit(key,result)
                except RuntimeError:
                    pass
        threading.Thread(target=run,daemon=True).start()

    def deliver(self,key,result):
        task=self.pending.pop(key,None)
        if task:
            task[1](result)

    def cancel(self):
        for req,_ in self.pending.values():
            req.cancel.set()
        self.pending.clear()
