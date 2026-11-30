import hashlib,hmac,json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from sentinel.evidence import bounded_json, checkpoint,matches_checkpoint,analytics
from sentinel.ci_event import validate_receipt,retain_receipt
from sentinel.jobs import run_fixture,load_reports,Manager

class EvidenceTests(unittest.TestCase):
    def test_checkpoint_binds_report(self):
        with tempfile.TemporaryDirectory() as d:
            r=run_fixture('calculator',d);c=checkpoint(r);self.assertTrue(matches_checkpoint(r,c));r['diagnosis']='changed';self.assertFalse(matches_checkpoint(r,c))
    def test_bounded_json(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'r.json';p.write_text('{}');self.assertEqual(bounded_json(p),{});self.assertRaises(ValueError,bounded_json,p,1);p.write_text('[]');self.assertRaises(ValueError,bounded_json,p)
    def test_history_limit(self):
        with tempfile.TemporaryDirectory() as d:
            run_fixture('calculator',d);run_fixture('boundary',d)
            with patch.dict('os.environ',{'SENTINEL_HISTORY_LIMIT':'1'}): self.assertEqual(len(load_reports(d)),1)
    def test_analytics_separates_modes_and_invalid_evidence(self):
        r={'status':'VERIFIED_CANDIDATE','mode':'AUTHORED_FIXTURE','seconds':2,'attempts':1,'estimated_cost_usd':'0','audit_valid':True}
        a=analytics([r,{**r,'audit_valid':False},{**r,'mode':'LIVE_AI','estimated_cost_usd':'0.01'}]);self.assertEqual(a['AUTHORED_FIXTURE']['verified'],1);self.assertEqual(a['AUTHORED_FIXTURE']['other'],1);self.assertEqual(a['LIVE_AI']['estimated_cost_usd'],'0.01')
    def test_settings_zero_budget(self):
        with tempfile.TemporaryDirectory() as d: self.assertEqual(Manager(d).state()['settings']['dashboard_ai_budget_usd'],'0')

class ReceiptTests(unittest.TestCase):
    secret=b'test-only-synthetic-secret';repo='demo/sentinelpatch-test'
    def payload(self): return {'action':'completed','repository':{'full_name':self.repo},'workflow_run':{'head_repository':{'full_name':self.repo},'status':'completed','conclusion':'failure','head_branch':'main','name':'SentinelPatch CI','event':'push','id':1,'run_attempt':1,'head_sha':'a'*40}}
    def signed(self,payload):
        raw=json.dumps(payload).encode();return raw,'sha256='+hmac.new(self.secret,raw,hashlib.sha256).hexdigest()
    def check(self,payload):
        b,s=self.signed(payload);return validate_receipt(b,s,'delivery-1','workflow_run',self.secret,self.repo)
    def test_valid_and_duplicate(self):
        r=self.check(self.payload());self.assertEqual(r['status'],'RECEIVED_NOT_EXECUTED')
        with tempfile.TemporaryDirectory() as d:
            self.assertTrue(retain_receipt(d,r));self.assertFalse(retain_receipt(d,{**r,'delivery':'different'}));self.assertTrue(retain_receipt(d,{**r,'attempt':2}))
    def test_signature(self):
        b,s=self.signed(self.payload());self.assertRaises(ValueError,validate_receipt,b+b' ',s,'d','workflow_run',self.secret,self.repo)
    def test_scope(self):
        for key,value in [('head_branch','dev'),('conclusion','success'),('head_sha','wrong'),('id',True),('head_repository',{'full_name':'other/sentinelpatch-test'})]:
            p=self.payload();p['workflow_run'][key]=value;self.assertRaises(ValueError,self.check,p)
    def test_malformed(self): self.assertRaises(ValueError,self.check,[])
