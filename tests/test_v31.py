import json,tempfile,unittest
from unittest.mock import patch
from sentinel.jobs import Manager,run_fixture,run_local_model
from verify_passport import checks
class Tests(unittest.TestCase):
    def test_passport_and_modified_diff(self):
        with tempfile.TemporaryDirectory() as d:
            r=run_fixture('calculator',d);self.assertTrue(all(checks(r).values()));r['diff']+='changed';self.assertFalse(checks(r)['diff hash matches'])
    def test_passport_modified_status(self):
        with tempfile.TemporaryDirectory() as d:
            r=run_fixture('calculator',d);r['status']='BLOCKED';self.assertFalse(checks(r)['final status'])
    def test_model_disabled_default(self):
        with tempfile.TemporaryDirectory() as d:
            m=Manager(d);m.local_model='';self.assertRaises(ValueError,m.start_model,'calculator',True)
    def test_model_requires_confirmation(self):
        with tempfile.TemporaryDirectory() as d:
            m=Manager(d);m.local_model='local:latest';self.assertRaises(ValueError,m.start_model,'calculator')
    def test_local_model_docker_no_fallback(self):
        with tempfile.TemporaryDirectory() as d,patch('sentinel.sandbox.shutil.which',return_value=None),patch('sentinel.ai_backend.LocalProvider.propose') as propose:
            r=run_local_model('calculator','local:latest',d);self.assertEqual(r['mode'],'LOCAL_MODEL');self.assertEqual(r['sandbox'],'docker');self.assertEqual(r['status'],'UNVERIFIED');propose.assert_not_called()
    def test_model_dispatch(self):
        with tempfile.TemporaryDirectory() as d:
            m=Manager(d);m.local_model='local:latest'
            with patch('sentinel.jobs.run_local_model',return_value={'status':'VERIFIED_CANDIDATE'}) as run:
                m.start_model('calculator',True);m.active['thread'].join(3);self.assertEqual(m.state()['message'],'VERIFIED_CANDIDATE');self.assertEqual(run.call_args.args[3].budget,0)
