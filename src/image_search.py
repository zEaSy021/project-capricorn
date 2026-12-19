"""Image retrieval for both direct requests and model tool calls."""
import base64
import html
import http.client
import json
import random
import re
import unicodedata
from functools import partial
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlencode

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, qGray

from internet import checked_query, commons_pictures, plain, split_public, thumbnail
from photos import cat_asset, is_cat

PREVIEWS={f'ts{prefix}{n}.mm.bing.net' for prefix in ('','e') for n in range(1,5)}
ERRORS=(ValueError,TypeError,KeyError,AttributeError,OSError,http.client.HTTPException)


def signature(item):
    """Compare local, resized and recompressed copies without sending them anywhere."""
    if item.get('local')=='cat.jpg':
        image=QImage(str(Path(__file__).parent/'media'/'cat.jpg'))
    else:
        image=QImage.fromData(base64.b64decode(item['image'],validate=True),'JPEG')
    if image.isNull():
        raise ValueError('Miniatura no válida')
    small=image.scaled(9,8,Qt.IgnoreAspectRatio,Qt.SmoothTransformation)
    bits=0
    for y in range(8):
        row=[qGray(small.pixel(x,y)) for x in range(9)]
        for a,b in zip(row,row[1:]):
            bits=(bits<<1) | (a>b)
    rgb=small.scaled(1,1,Qt.IgnoreAspectRatio,Qt.SmoothTransformation).pixelColor(0,0)
    return [bits,rgb.red(),rgb.green(),rgb.blue()]


class Seen:
    def __init__(self,items=()):
        self.ids=set()
        self.pages=set()
        self.visual=[]
        for item in items:
            try:
                self.remember(item,item.get('visual') or signature(item))
            except ERRORS:
                self.pages.add(item.get('page'))

    def remember(self,item,visual):
        self.pages.add(item['page'])
        if item.get('id'):
            self.ids.add(item['id'])
        self.visual.append(visual)

    def accept(self,item):
        if item['page'] in self.pages or item.get('id') in self.ids:
            return False
        key=item.get('visual') or signature(item)
        for old in self.visual:
            if ((old[0]^key[0]).bit_count()<=6 and
                    sum(abs(a-b) for a,b in zip(old[1:],key[1:]))<=65):
                return False
        item['visual']=key
        self.remember(item,key)
        return True


def words(s):
    s=''.join(c for c in unicodedata.normalize('NFKD',unquote(s).lower())
              if not unicodedata.combining(c))
    return {w.rstrip('s') if len(w)>3 else w for w in re.findall(r'[^\W_]+',s)
            if w not in ('de','del','la','el','los','las','en','un','una','con','the','of','a','y')}


def illustration(title,term):
    labels={'infografia','infographic','pinterest','diagrama','cartel','dibujo','ilustracion',
            'pintura','vector','logo','icono','poster','twitter','collage','meme','clipart','youtube'}
    return bool((words(title) & labels)-words(term))


def candidates(doc,term):
    required=words(term)
    rows=[]
    for raw in re.findall(r'\bm="(\{[^"]*\})"',doc):
        try:
            data=json.loads(html.unescape(raw))
            title=plain(data['t'],120)
            page=data['purl']
            _,host=split_public(page)
            preview=data['turl']
            u,server=split_public(preview)
            ident=parse_qs(u.query).get('id',[''])[0]
            if (server not in PREVIEWS or u.path!='/th' or
                    not re.fullmatch(r'OIP\.[\w-]{8,100}',ident)):
                continue
            # Search engines may insert unrelated trending pictures, even with a matching page title.
            terms=words(' '.join([title,page,data.get('desc',''),data.get('murl','')]))
            if illustration(title,term) or not required or not required.issubset(terms):
                continue
            item=dict(id=ident,title=title or term,page=page,author=host.removeprefix('www.'),
                      provider='Bing Imágenes',license='',license_url='')
            rows.append((preview,item))
        except ERRORS:
            continue
    # Keep search ranking within small groups and vary the first picture across chats.
    for i in range(0,len(rows),5):
        group=rows[i:i+5]
        random.shuffle(group)
        rows[i:i+5]=group
    used=set()
    later=[]
    for entry in rows:
        host=entry[1]['author']
        if host in used:
            later.append(entry)
        else:
            used.add(host)
            yield entry
    yield from later


def openverse(req,term,limit,seen):
    hosts={'api.openverse.org'}
    api='https://api.openverse.org/v1/images/'
    results=[]
    for page in (1,2):
        query=urlencode(dict(q=term))+('&page=2' if page==2 else '')
        try:
            data=json.loads(req.get(api+'?'+query,'json',hosts))
            rows=data['results']
            if not isinstance(rows,list):
                break
        except ERRORS:
            break
        rows=[row for row in rows[:20] if isinstance(row,dict) and isinstance(row.get('title'),str)]
        rows.sort(key=lambda row:len(words(row['title'])-words(term)))
        for row in rows:
            try:
                if row['mature'] is not False or not re.fullmatch(r'[a-f0-9-]{36}',row['id']):
                    continue
                title=plain(row['title'],120)
                if (not words(term).issubset(words(title)) or illustration(title,term)
                        or len(words(title)-words(term))>4):
                    continue
                source=row['foreign_landing_url']
                _,host=split_public(source)
                if source in seen.pages or split_public(row['license_url'])[1]!='creativecommons.org':
                    continue
                blob=req.get(api+row['id']+'/thumb/','image',hosts)
                item=dict(id='ov:'+row['id'],title=title,page=source,author=plain(row['creator'],65) or host,
                          provider='Openverse · '+host,license='CC '+row['license'].upper()+' '+str(row.get('license_version') or ''),
                          license_url=row['license_url'],image=thumbnail(blob))
                if seen.accept(item):
                    results.append(item)
                    if len(results)>=limit:
                        return results
            except ERRORS:
                continue
        if not rows or int(data.get('page_count',1))<=page:
            break
    return results


def pictures(req,topic,limit=3,history=()):
    term=checked_query(topic,86)
    seen=Seen(history)
    result=[]
    attempted=set()
    for first in (1,36):
        params=urlencode(dict(q=term,adlt='strict',setlang='es-ES',first=first,count=35))
        try:
            doc=req.get('https://www.bing.com/images/search?'+params,hosts={'www.bing.com'})
        except ERRORS:
            break
        for url,item in candidates(doc,term):
            if item['id'] in seen.ids or item['id'] in attempted or item['page'] in seen.pages:
                continue
            if len(attempted)>=14:
                break
            attempted.add(item['id'])
            try:
                item['image']=thumbnail(req.get(url,'image',PREVIEWS))
                if seen.accept(item):
                    result.append(item)
                    if len(result)>=limit:
                        return result
            except ERRORS:
                continue
    # A single word may also be a place or surname. Prefer an encyclopedic
    # match for ambiguous topics, and exact photo titles for detailed searches.
    providers=(commons_pictures,openverse) if len(words(term))==1 else (openverse,commons_pictures)
    for provider in providers:
        if len(result)>=limit:
            break
        try:
            result.extend(provider(req,term,limit-len(result),seen))
        except ERRORS:
            continue
    if not result and is_cat(term):
        local=cat_asset()
        if seen.accept(local):
            result.append(local)
    return result


def image_job(previous,extra=()):
    history=tuple(p for m in previous for p in m.get('photos',()))+tuple(extra)
    return partial(pictures,history=history)
