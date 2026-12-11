import base64, io, os, sys, unittest
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import app, drug_catalog as dc, label_scan, local_ai, document_retrieval as dr
from test_multilingual_chat import MultilingualChatTests

class CompactUpgradeTests(unittest.TestCase):
    setUpClass=classmethod(MultilingualChatTests.setUpClass.__func__)
    tearDownClass=classmethod(MultilingualChatTests.tearDownClass.__func__)
    client=MultilingualChatTests.client

    def test_synonym_search_and_ocr(self):
        with app.conn() as c:
            self.assertTrue(any('acetaminophen' in x['name'].lower() for x in dc.search(c,'paracetamol',source='RxNorm sample')['items']))
            self.assertTrue(any(x['ingredient']=='Paracetamol' for x in dc.search(c,'acetaminophen 650',source='Starter')['items']))
            self.assertFalse(dc.search(c,'%')['items'])
        r=label_scan.extract_fields('ACETAMINOPHEN 500 mg tablets',app.CATALOG)
        self.assertEqual(r['medicine'],'Paracetamol');self.assertIn('ACETAMINOPHEN',r['text'])

    def test_expiry_aware_restock(self):
        with app.conn() as c:
            c.execute('SAVEPOINT forecast_fixture')
            try:
                c.execute("UPDATE stock SET quantity=100,expiry=? WHERE medicine='Metformin'",(app.today(),))
                f=next(x for x in app.forecasts(c) if x['medicine']=='Metformin')
                self.assertEqual(f['days'],1);self.assertEqual(f['restock'],52)
            finally:c.execute('ROLLBACK TO forecast_fixture');c.execute('RELEASE forecast_fixture')

    def test_unverified_numbers_fallback(self):
        def reply(path,payload=None,timeout=3):
            return {'models':[{'name':local_ai.MODEL}]} if path=='/api/tags' else {'message':{'content':'There are 999999 tablets.'}}
        with patch.object(local_ai,'request',side_effect=reply):
            r=self.client('doctor')('chat-ai',{'question':'stock'})
            self.assertEqual(r['reason'],'unverified');self.assertIn('Metformin',r['answer']);self.assertNotIn('999999',r['answer'])
        self.assertEqual(local_ai.numeric_tokens('१२ ೧೨ 12'),{'12'})

    def test_mixed_language_clinical_filter(self):
        with patch.object(local_ai,'request') as m:
            r=self.client('doctor')('chat-ai',{'question':'Summarize records: ಸುರಕ್ಷಿತ  என்ன?'})
            self.assertEqual(r['reason'],'clinical');m.assert_not_called()

    def test_document_scope_and_real_pdf(self):
        try:
            from cryptography.fernet import Fernet
            from reportlab.pdfgen.canvas import Canvas
            import pypdf
        except ImportError:self.skipTest('Optional PDF dependencies not installed')
        def pdf(text):
            b=io.BytesIO();c=Canvas(b);c.drawString(30,700,text);c.save();return b.getvalue()
        doctor=self.client('doctor'); nurse=self.client('caregiver'); family=self.client('family')
        with patch.dict(os.environ,{'CAREBRIDGE_DOCUMENT_KEY':Fernet.generate_key().decode()}):
            for rid,text in [(1,'Fictional physiotherapy followup Wednesday'),(2,'Fictional physiotherapy OTHER RESIDENT SECRET')]:
                doctor('document',{'resident_id':rid,'title':'Test PDF','kind':'Other clinical document','filename':'sample.pdf','data':base64.b64encode(pdf(text)).decode()})
            def reply(path,payload=None,timeout=3):
                if path=='/api/tags':return {'models':[{'name':local_ai.MODEL}]}
                text=payload['messages'][1]['content'];self.assertIn('Wednesday',text);self.assertNotIn('OTHER RESIDENT SECRET',text)
                return {'message':{'content':'The source records mention a fictional physiotherapy followup.'}}
            args={'question':'physiotherapy followup','resident_id':1,'include_documents':True}
            with patch.object(local_ai,'request',side_effect=reply):
                nr=nurse('chat-ai',args);self.assertEqual(nr['engine'],'ollama');self.assertIn('Wednesday',nr['sources']);family('chat-ai',args,403);doctor('chat-ai',{**args,'resident_id':0},400);nurse('chat-ai',{**args,'resident_id':0},400)
                r=doctor('chat-ai',args);self.assertEqual(r['engine'],'ollama');self.assertIn('Wednesday',r['sources']);self.assertIn('page 1',r['sources']);self.assertNotIn('OTHER RESIDENT SECRET',r['sources'])
            with app.conn() as c:
                data=dr.encrypted_inputs(c,1); self.assertNotIn(b'Wednesday',data[0]['payload'])
                self.assertFalse(dr.retrieve(data,'nonexistentkeyword')[1]); self.assertFalse(dr.retrieve([{**data[0],'sha256':'bad'}],'physiotherapy')[1])
                with patch.object(dr,'extract_pdf',return_value=[]):self.assertFalse(dr.retrieve(data,'physiotherapy')[1])

del MultilingualChatTests
if __name__=='__main__':unittest.main()
