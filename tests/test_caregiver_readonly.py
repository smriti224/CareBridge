"""Caregiver access to existing prescriptions and encrypted documents is read-only."""
import base64, os, unittest
from unittest.mock import patch
from test_community import CommunityTests
import app

class CaregiverReadOnlyTests(unittest.TestCase):
    setUpClass=classmethod(CommunityTests.setUpClass.__func__)
    tearDownClass=classmethod(CommunityTests.tearDownClass.__func__)
    client=CommunityTests.client

    def test_read_only_and_deleted_documents(self):
        from cryptography.fernet import Fernet
        doctor=self.client('doctor'); nurse=self.client('caregiver'); family=self.client('family')
        with patch.dict(os.environ,{'CAREBRIDGE_DOCUMENT_KEY':Fernet.generate_key().decode()}):
            raw=b'%PDF-1.4\nFictional caregiver test'
            b={'resident_id':1,'title':'Test file','kind':'Prescription','filename':'test.pdf','data':base64.b64encode(raw).decode()}
            doctor('document',b); d=doctor('state')['documents'][0]; path='document?id='+str(d['id'])
            self.assertEqual(nurse(path,raw=True),raw)
            self.assertEqual(nurse('state')['documents'][0]['id'],d['id'])
            family(path,expected=403)
            nurse('document',b,400); nurse('document_delete',{'id':d['id'],'reason':'Denied','confirmed':True},400)
            before=doctor('state')['prescriptions']; rx=next(x for x in before if x['active'])
            self.assertEqual(nurse('state')['prescriptions'],before)
            self.assertTrue(rx['instructions'])
            nurse('prescription',{},400); nurse('stop',{'id':rx['id']},400); nurse('review_rx',{'id':rx['id']},400)
            self.assertEqual(doctor('state')['prescriptions'],before)
            with app.conn() as c:
                self.assertTrue(app.one(c,"SELECT id FROM audit WHERE actor='caregiver' AND action='Document downloaded' AND detail=?",(str(d['id']),)))
                self.assertNotIn(raw,app.one(c,'SELECT payload FROM documents WHERE id=?',(d['id'],))['payload'])
            doctor('document_delete',{'id':d['id'],'reason':'Test cleanup','confirmed':True})
            nurse(path,expected=400); self.assertFalse(nurse('state')['documents'])

del CommunityTests
if __name__=='__main__':unittest.main()
