import base64, os, sys, unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import app, community as co, document_retrieval as dr, local_ai
from test_community import CommunityTests

class DocumentDeleteTests(unittest.TestCase):
    setUpClass=classmethod(CommunityTests.setUpClass.__func__)
    tearDownClass=classmethod(CommunityTests.tearDownClass.__func__)
    client=CommunityTests.client

    def test_remove_demo_document(self):
        from cryptography.fernet import Fernet
        with patch.dict(os.environ,{'CAREBRIDGE_DOCUMENT_KEY':Fernet.generate_key().decode()}):
            doctor=self.client('doctor');admin=self.client('admin');caregiver=self.client('caregiver');family=self.client('family')
            upload={'resident_id':1,'title':'Fictional test','kind':'Prescription','filename':'test.pdf','data':base64.b64encode(b'%PDF-1.4\nFictional').decode()}
            doctor('document',upload); first=doctor('state')['documents'][0]['id']
            doctor('document',upload); second=doctor('state')['documents'][0]['id']
            request={'id':second,'confirmed':True,'reason':'Uploaded by mistake'}
            caregiver('document_delete',request,400);family('document_delete',request,403)
            doctor('document_delete',{**request,'confirmed':False},400)
            doctor('document_delete',{**request,'reason':''},400)
            with patch.object(app.ops,'pilot',return_value=True), app.conn() as c:
                with self.assertRaisesRegex(ValueError,'fictional demo'):co.action(c,{'role':'doctor','username':'doctor'},'/document_delete',request)
            self.assertEqual(doctor('document?id='+str(second),raw=True),b'%PDF-1.4\nFictional')
            doctor('document_delete',request)
            self.assertEqual([d['id'] for d in admin('state')['documents']],[first])
            doctor('document?id='+str(second),expected=400); doctor('document_delete',request,400)
            with app.conn() as c:
                self.assertEqual([x['id'] for x in dr.encrypted_inputs(c,1)],[first])
                self.assertEqual(app.one(c,'SELECT payload FROM documents WHERE id=?',(second,))['payload'],b'')
                self.assertTrue(co.chain_verify(c)['valid'])
                self.assertIn('Uploaded by mistake',app.one(c,"SELECT detail FROM audit WHERE action='Document deleted'")['detail'])
            doctor('document',upload); third=doctor('state')['documents'][0]['id']; self.assertGreater(third,second)
            # Deletion while a simulated AI request is running must invalidate its result.
            def simulate(prepared):
                admin('document_delete',{'id':third,'confirmed':True,'reason':'In-flight removal'})
                return {'answer':'Old data','sources':'Old PDF'}
            with patch.object(local_ai,'generate',side_effect=simulate):
                doctor('chat-ai',{'question':'summarize records','resident_id':1,'include_documents':True},409)
            admin('document_delete',{'id':first,'confirmed':True,'reason':'Cleanup'})
            self.assertFalse(doctor('state')['documents'])
            app.init() # migrate/restart existing database safely
            self.assertFalse(doctor('state')['documents'])

del CommunityTests
if __name__=='__main__':unittest.main()
