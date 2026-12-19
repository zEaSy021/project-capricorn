import os
import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch
os.environ['QT_QPA_PLATFORM']='offscreen'
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QEventLoop,QTimer
from bridge import Codex,check_isolation,isolated_params,quota,describe,BLOCKED
from memory import Memory,restored_prompt
from local import on_disk,Ollama
app=QApplication.instance() or QApplication([])


class TestCapri(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.c=Codex(self.root)
        self.c.signed=self.c.ready=True
        self.addCleanup(self.c.timer.stop)
        self.sent=[]
        self.c.write=self.sent.append
        self.ends=[]
        self.c.finished.connect(lambda a,e:self.ends.append((a,e)))
        self.r=dict(isolatedDynamicTools=True,thread=dict(id='T',ephemeral=True,environments=[]),
                    modelProvider='openai',sandbox=dict(type='readOnly',networkAccess=False),
                    approvalPolicy='never')

    def ack(self,data):
        self.c.dispatch(0,{'id':self.sent[-1]['id'],'result':data})

    def begin(self):
        self.c.send([],'Hola','')
        self.ack({'account':{'type':'chatgpt'}})
        self.ack({'ordinaryUsageAllowed':True,'rateLimits':{'primary':{'usedPercent':7}}})
        self.assertEqual(self.sent[-1]['method'],'thread/start')
        self.assertEqual([x['name'] for x in self.sent[-1]['params']['dynamicTools']],
                         ['buscar_internet','leer_fuente','mostrar_imagenes'])

    def test_fresh_profile(self):
        with TemporaryDirectory() as temp:
            path=Path(temp)
            fresh=Codex(path)
            fresh.timer.stop()
            self.assertFalse(fresh.signed)
            self.assertFalse(fresh.login_id)
            self.assertEqual(fresh.home,path/'codex')
            self.assertEqual(list(fresh.home.iterdir()),[])
            db=Memory(path/'capri.sqlite3')
            try:
                self.assertEqual(db.list(),[])
            finally:
                db.db.close()

    def test_isolation(self):
        self.begin()
        self.r.pop('isolatedDynamicTools')
        self.ack(self.r)
        self.assertIn('aislamiento',self.ends[0][1])
        self.assertNotIn('turn/start',[o['method'] for o in self.sent])

    def test_approval(self):
        self.c.dispatch(0,{'method':'item/commandExecution/requestApproval','id':5})
        self.assertIn('error',self.sent[-1])

    def test_stream(self):
        self.begin()
        self.ack(self.r)
        self.assertEqual(self.sent[-1]['method'],'turn/start')
        self.assertEqual(self.sent[-1]['params']['environments'],[])
        self.ack({'turn':{'id':'1'}})
        for tid,text in [('1','¡Ho'),('2','NO'),('1','la!')]:
            self.c.dispatch(0,dict(method='item/agentMessage/delta',
                params=dict(threadId='T',turnId=tid,itemId='A',delta=text)))
        self.c.dispatch(0,dict(method='turn/completed',
                params=dict(threadId='T',turn=dict(id='1',status='completed'))))
        self.assertEqual(self.ends,[('¡Hola!','')])

    def test_no_payment(self):
        for r in [{},{'ordinaryUsageAllowed':False},
                  {'ordinaryUsageAllowed':True,'rateLimits':{'secondary':{'usedPercent':100}}}]:
            self.c.send([],'Hola','')
            self.ack({'account':{'type':'chatgpt'}})
            self.ack(r)
            self.assertFalse(self.c.busy)
        self.assertNotIn('thread/start',[x['method'] for x in self.sent])
        self.assertEqual(describe({'codexErrorInfo':'usageLimitExceeded'}),BLOCKED)

    def test_api_denied(self):
        self.c.send([],'Hola','')
        self.ack({'account':{'type':'apiKey'}})
        self.assertFalse(self.c.signed)
        self.assertEqual(len(self.sent),1)

    def test_cancel(self):
        self.begin()
        self.ack(self.r)
        self.ack({'turn':{'id':'u'}})
        with patch.object(self.c,'start'):
            self.c.stop()
        self.assertIn('turn/interrupt',[x['method'] for x in self.sent])
        self.assertFalse(self.c.busy)

    def test_login(self):
        with patch('bridge.QDesktopServices.openUrl',return_value=True) as browser:
            self.c.login()
            self.assertEqual(self.sent[-1]['params'],{'type':'chatgpt'})
            self.ack(dict(type='chatgpt',authUrl='https://auth.openai.com/authorize',loginId='a'))
            self.assertTrue(browser.called)
            self.c.dispatch(0,dict(method='account/login/completed',params=dict(loginId='a',success=True)))
            self.assertEqual(self.sent[-1]['method'],'account/read')

    def test_memory(self):
        db=Memory(self.root/'t.sqlite')
        messages=[dict(role='user',content='Buenas')]
        key=db.save(None,'ChatGPT',messages)
        db.db.close()
        db=Memory(self.root/'t.sqlite')
        self.assertIn('Buenas',restored_prompt(db.read(key)[1],'Seguimos'))
        db.remove(key)
        db.set('remember',False)
        db.save(None,'ChatGPT',messages)
        self.assertEqual(db.list(),[])
        db.db.close()

    def test_local(self):
        m=dict(name='qwen',details={'parameter_size':'4B'},size=123)
        self.assertTrue(on_disk(m))
        self.assertFalse(on_disk(dict(m,remote_host='remote')))
        self.assertFalse(on_disk(dict(m,name='qwen:cloud')))
        local=Ollama()
        local.busy=True
        local.answer=''
        local.finished.connect(lambda a,e:self.ends.append((a,e)))
        local.chunk(b'{"message":{"content":"hola"}}')
        local.chunk(b'{"message":{"content":"!"},"done":true}')
        self.assertEqual(self.ends,[('hola!','')])


if __name__=='__main__':
    unittest.main(verbosity=2)
