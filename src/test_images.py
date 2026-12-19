import html
import json
import unittest
from pathlib import Path
from PySide6.QtCore import QBuffer, QIODevice
from PySide6.QtGui import QImage
from image_search import candidates, image_job, pictures, Seen, openverse
from photos import cat_asset, requested_topic
from internet import thumbnail

CAT=(Path(__file__).parent/'media'/'cat.jpg').read_bytes()


def result(title='Gato',url='https://ts2.mm.bing.net/th?id=OIP.12345678',page='https://site.example/cat'):
    metadata=dict(t=title,purl=page,turl=url)
    return '<a m="'+html.escape(json.dumps(metadata))+'"></a>'


class Images(unittest.TestCase):
    def test_follow_up(self):
        history=[dict(role='user',content='Fotos de la luna'),
                 dict(role='assistant',topic='luna',photos=[cat_asset()])]
        for text in ['Otra foto','¿Me enseñas otra?', 'Mándame otra diferente',
                     'Más imágenes','Otra foto de lo mismo','Otra foto distinta, por favor',
                     'Ponme otra','otra más','¿Y otra foto?']:
            self.assertEqual(requested_topic(text,history),'luna',text)
        self.assertEqual(requested_topic('Otra foto de un perro',history),'perro')
        self.assertEqual(requested_topic('¿Y de un gato?',history),'gato')
        self.assertFalse(requested_topic('Otra foto',[]))
        self.assertFalse(requested_topic('¿Y qué tamaño tiene?',history))

    def test_web_filter(self):
        self.assertEqual(len(list(candidates(result(),'gato'))),1)
        for doc in [result('Luna'),result('Infografía de gatos'),
                    result(url='https://ts2.mm.bing.net.fake.org/th?id=OIP.12345678'),
                    result(url='https://ts2.mm.bing.net/evil?id=OIP.12345678'),
                    result(page='https://localhost/'),'<a m="{bad}">']:
            self.assertFalse(list(candidates(doc,'gato')))
        self.assertFalse(list(candidates(result(),'gato naranja')))

    def test_recompressed_copy(self):
        buf=QBuffer()
        buf.open(QIODevice.WriteOnly)
        QImage.fromData(CAT).scaledToWidth(298).save(buf,'JPEG',70)
        seen=Seen([cat_asset()])
        self.assertFalse(seen.accept(dict(page='https://duplicate.example/',image=thumbnail(bytes(buf.data())))))

    def test_saved_history(self):
        class Fixture:
            def get(self,url,kind='text',hosts=None):
                if kind=='image':
                    return CAT
                if 'bing.com' in url:
                    return result()
                raise OSError()
            def wiki(self,*args,**kwargs):
                return []
        rows=pictures(Fixture(),'gato')
        self.assertEqual(rows[0]['author'],'site.example')
        saved=json.loads(json.dumps([dict(role='assistant',photos=rows)]))
        self.assertFalse(image_job(saved)(Fixture(),'gato'))
        self.assertTrue(image_job([])(Fixture(),'gato'))

    def test_openverse(self):
        class Fixture:
            def get(self,url,kind,hosts):
                if kind=='image':
                    self.url=url
                    return CAT
                row=dict(id='a'*36,title='Gato naranja',creator='Autor',license='by',
                         license_url='https://creativecommons.org/licenses/by/4.0/',
                         foreign_landing_url='https://flickr.com/photos/gato',mature=False,
                         thumbnail='https://untrusted.example/')
                return json.dumps(dict(results=[dict(row,mature=True,id='b'*36),row]))
        req=Fixture()
        found=openverse(req,'gatos naranjas',3,Seen())
        self.assertEqual(len(found),1)
        self.assertEqual(req.url,'https://api.openverse.org/v1/images/'+'a'*36+'/thumb/')

    def test_offline(self):
        class Offline:
            def get(self,*a,**kw):
                raise OSError()
            wiki=get
        self.assertEqual(pictures(Offline(),'gato')[0]['local'],'cat.jpg')
        self.assertEqual(pictures(Offline(),'gato',history=[cat_asset()]),[])
        self.assertEqual(pictures(Offline(),'perro'),[])


if __name__=='__main__':
    unittest.main()
