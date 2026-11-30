import json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from sentinel.jobs import Manager,run_fixture,review_requirement,load_reports
from sentinel.state_store import StateStore
from sentinel.sandbox import SandboxRunner
from sentinel.kill_switch import CircuitBreaker
from test_v32 import report_for,KEY

class V36Tests(unittest.TestCase):
    def test_settings_persist(self):
        with tempfile.TemporaryDirectory() as d:
            Manager(d).save_preferences(5,3)
            self.assertEqual(Manager(d).history_limit(),5)
            self.assertEqual(Manager(d).memory_limit(),3)
    def test_invalid_settings(self):
        with tempfile.TemporaryDirectory() as d:
            m=Manager(d)
            for a,b in ((0,1),(101,1),(True,2),(4,'3'),(4,0)):
                with self.assertRaises(ValueError):m.save_preferences(a,b)
            self.assertEqual(m.memory_limit(),25)
    def test_review_reference_persists_no_write(self):
        with tempfile.TemporaryDirectory() as d:
            r=report_for(d);m=Manager(d)
            with patch('sentinel.publication.publish') as p:
                m.remember_review(KEY,r['patch_hash'],'SAVE REVIEW');p.assert_not_called()
            rows=Manager(d).state()['reviewed_repairs'];self.assertEqual(len(rows),1)
            self.assertEqual(rows[0]['patch_hash'],r['patch_hash']);self.assertNotIn('diff',rows[0]);self.assertNotIn('source',rows[0])
            self.assertFalse((Path(d)/KEY/'publication.json').exists())
    def test_review_requires_matching_hash_and_confirmation(self):
        with tempfile.TemporaryDirectory() as d:
            r=report_for(d);m=Manager(d)
            for h,c in [('bad','SAVE REVIEW'),(r['patch_hash'],'no')]:
                with self.assertRaises(ValueError):m.remember_review(KEY,h,c)
            self.assertEqual(m.store.reviewed_repairs(),[])
    def test_review_rejects_tampered_report(self):
        with tempfile.TemporaryDirectory() as d:
            r=report_for(d);m=Manager(d);p=Path(d)/KEY/'passport.json';obj=json.loads(p.read_text());obj['diff']+='changed';p.write_text(json.dumps(obj))
            with self.assertRaises(ValueError):m.remember_review(KEY,r['patch_hash'],'SAVE REVIEW')
    def test_review_requires_docker(self):
        with tempfile.TemporaryDirectory() as d:
            r=run_fixture('calculator',d);m=Manager(d)
            with self.assertRaises(ValueError):m.remember_review(r['job_id'],r['patch_hash'],'SAVE REVIEW')
    def test_review_stop(self):
        with tempfile.TemporaryDirectory() as d:
            r=report_for(d);m=Manager(d);m.stop()
            with self.assertRaises(ValueError):m.remember_review(KEY,r['patch_hash'],'SAVE REVIEW')
    def test_retention_only_metadata(self):
        with tempfile.TemporaryDirectory() as d:
            s=StateStore(d);r=dict(run_key='one',patch_hash='hash',diagnosis='example',mode='fixture',repository='LOCAL_FIXTURE',checkpoint='head')
            s.remember_review(r,10);s.remember_review(dict(r,run_key='two'),10);s.save_preferences(10,1)
            self.assertEqual([r['run_key'] for r in s.reviewed_repairs()],['two'])
    def test_risk_policy_evidence(self):
        with tempfile.TemporaryDirectory() as d:
            r=report_for(d)
            self.assertEqual(review_requirement(dict(r,events=[]))['level'],'BLOCKED')
            self.assertEqual(review_requirement(dict(r,diff='x'*2001))['level'],'ELEVATED')
    def test_docker_command_restrictions_mock(self):
        # Command construction only: no Docker engine or external process used.
        with tempfile.TemporaryDirectory() as d, patch('sentinel.sandbox.shutil.which',return_value='docker'),patch('sentinel.sandbox.subprocess.Popen',side_effect=OSError) as start,patch('sentinel.sandbox.subprocess.run'):
            self.assertEqual(SandboxRunner('docker').run_tests(d,CircuitBreaker()).status,'INFRA_ERROR')
            args=start.call_args.args[0]
            for flag in ['--pull=never','--network=none','--read-only','--user=65534:65534','--cap-drop=ALL','--security-opt=no-new-privileges','--memory=256m','--pids-limit=64']:
                self.assertIn(flag,args)
            self.assertIn('readonly',args[args.index('--mount')+1]);self.assertNotIn('--privileged',args)
