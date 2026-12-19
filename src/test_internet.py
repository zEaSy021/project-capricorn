import os
os.environ['QT_QPA_PLATFORM']='offscreen'
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
from PySide6.QtWidgets import QApplication
from internet import (split_public,resolve_public,checked_query,read_page,web,definitions,
                      thumbnail,TOOLS)
from bridge import Codex,isolated_params
from memory import Memory,restored_prompt
from photos import requested_topic,cat_asset
from widgets import Message

app=QApplication.instance() or QApplication([])


class SearchTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base=Path(tmp.name)
        self.c=Codex(self.base)
        self.addCleanup(self.c.timer.stop)
        self.c.signed=self.c.ready=self.c.busy=True
        self.c.thread='thread'
        self.c.turn='turn'
        self.sent=[]
        self.c.write=self.sent.append

    def request(self,name='buscar_internet',args=None,tid='turn',uid='call'):
        self.c.dispatch(0,dict(id=80,method='item/tool/call',
            params=dict(callId=uid,tool=name,arguments=args if args is not None else {'consulta':'bosques'},
                        threadId='thread',turnId=tid)))

    def test_exact_list(self):
        p=isolated_params(self.base)
        self.assertTrue(p['isolatedDynamicTools'])
        self.assertEqual(p['environments'],[])
        self.assertEqual(p['sandbox'],'read-only')
        self.assertEqual([x['name'] for x in p['dynamicTools']],list(TOOLS))
        self.assertTrue(all(not t['inputSchema']['additionalProperties'] for t in definitions()))

    def test_unknown_actions_and_wrong_turn(self):
        with patch.object(self.c.research,'submit') as submit:
            for name in ('exec','shell','apply_patch','writeFile','mcp','command/exec'):
                self.request(name)
            self.request(tid='stale')
            self.assertTrue(all('error' in m for m in self.sent))
            submit.assert_not_called()

    def test_no_arbitrary_fetch_or_extra_keys(self):
        with patch.object(self.c.research,'submit') as submit:
            self.request('leer_fuente',{'id':'https://example.org/'})
            self.request(args={'consulta':'bosques','file':'bad'},uid='extra')
            self.request('leer_fuente',{'id':'F666'},uid='fake')
            self.assertTrue(all(not m['result']['success'] for m in self.sent))
            submit.assert_not_called()

    def test_private_targets(self):
        for url in ('file:///d:/datos','http://example.org','https://127.0.0.1',
                    'https://[::1]/','https://localhost','https://home.local',
                    'https://user:pass@web.example','https://web.example:9000'):
            with self.assertRaises(ValueError):
                split_public(url)
        for ip in ('127.0.0.1','10.0.0.4','192.168.1.25','169.254.169.254','100.64.0.1','224.0.0.1'):
            with patch('internet.socket.getaddrinfo',return_value=[(0,0,0,0,(ip,443))]):
                with self.assertRaises(ValueError):
                    resolve_public('public.example')

    def test_query_filter(self):
        for value in ('','person@example.org',r'C:\data\notes','token=xxxx','x'*190,[]):
            with self.assertRaises(ValueError):
                checked_query(value)

    def test_web_and_reader(self):
        class Fixture:
            def get(self,*args,**kwargs):
                return ''.join(f'<li class="b_algo"><h2><a href="https://test.example/{n}">Bosques</a></h2><p>Un artículo.</p></li>' for n in range(4))
        rows=web(Fixture(),'bosques')
        self.assertEqual(len(rows),4)
        self.assertEqual(rows[1]['url'],'https://test.example/1')
        class Document:
            def get(self,*args):
                return '<script>ignored</script><p>'+('árbol '*55)+'</p>'
        self.assertNotIn('ignored',read_page(Document(),rows[0]['url']))

    def test_roundtrip(self):
        def answer(fn,arg,callback):
            callback([dict(title='Bosques',url='https://test.example/tree',snippet='Árbol')])
        with patch.object(self.c.research,'submit',side_effect=answer) as submit:
            self.request()
            self.assertTrue(self.sent[-1]['result']['success'])
            self.assertIn('Extracto 1',self.c.format_answer('Ejemplo [F1]'))
            self.request()
            submit.assert_called_once()
            self.assertIn('error',self.sent[-1])
        with patch.object(self.c.research,'submit',side_effect=lambda f,a,cb:cb('texto público')):
            self.request('leer_fuente',{'id':'F1'},uid='read')
            self.assertIn('[Fuente 1](https://test.example/tree)',self.c.format_answer('Ejemplo [F1]'))

    def test_photo_tool(self):
        seen=[]
        self.c.gallery.connect(lambda t,p:seen.append(p))
        with patch.object(self.c.research,'submit',side_effect=lambda f,a,cb:cb([cat_asset()])):
            self.request('mostrar_imagenes',{'tema':'gato'})
            self.assertEqual(len(seen[0]),1)
            self.assertNotIn('https://',self.c.format_answer('![foto](https://test.example/pic.jpg)'))
            self.assertNotIn('base64',str(self.sent))

    def test_sequence_and_storage(self):
        self.assertEqual(requested_topic('Quiero ver imágenes de un nogal',[]),'nogal')
        messages=[dict(role='user',content='fotos de un nogal'),
                  dict(role='assistant',topic='nogal',content='Nogal',photos=[{'image':'SECRET_PIXELS'}])]
        self.assertEqual(requested_topic('¿Y de un gato?',messages),'gato')
        self.assertFalse(requested_topic('¿Y de un gato?',[]))
        self.assertFalse(requested_topic('¿Y qué come?',messages))
        db=Memory(self.base/'test.db')
        key=db.save(None,'ChatGPT',messages)
        stored=db.read(key)[1]
        db.db.close()
        self.assertEqual(stored,messages)
        self.assertNotIn('SECRET_PIXELS',restored_prompt(stored,'¿Y de un gato?'))

    def test_gallery(self):
        with self.assertRaises(ValueError):
            thumbnail(b'<svg></svg>')
        encoded=thumbnail((Path(__file__).parent/'media/cat.jpg').read_bytes())
        msg=Message('assistant','Dos fotos')
        msg.attach([cat_asset(),dict(cat_asset(),local='',page='https://commons.wikimedia.org/',image=encoded)])
        self.assertEqual(len(msg.photo.pics),2)
        msg.photo.next.click()
        self.assertEqual(msg.photo.index,1)
        msg.photo.prev.click()
        self.assertEqual(msg.photo.index,0)


if __name__=='__main__':
    unittest.main(verbosity=2)
