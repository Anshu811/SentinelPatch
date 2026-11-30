import json, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from sentinel.ai_backend import LocalProvider
from sentinel.kill_switch import CircuitBreaker, Halted
from sentinel.jobs import Manager, run_fixture, load_reports, review_requirement
from ci_trigger_demo import eligible,test_step_failed,check_ci

class V3Tests(unittest.TestCase):
    def test_local_model_mock(self):
        p=LocalProvider('local:latest'); b=CircuitBreaker(0)
        with patch.object(p,'_request',side_effect=[{'models':[{'name':'local:latest','size':1000}]},{'done':True,'message':{'content':'{}'}}]) as req:
            self.assertEqual(p.propose({'test':'data'},b),'{}'); self.assertEqual(req.call_args_list[0].args,('/api/tags',)); self.assertEqual(req.call_args_list[1].args[0],'/api/chat'); self.assertEqual(b.spent,0)
    def test_uninstalled_model_no_chat(self):
        p=LocalProvider('local:latest')
        with patch.object(p,'_request',return_value={'models':[]}) as req:
            with self.assertRaises(ValueError): p.propose({},CircuitBreaker(0))
            self.assertEqual(req.call_count,1)
    def test_cloud_model_rejected(self):
        for name in ('demo-cloud','https://example.org/model','../model'):
            with self.assertRaises(ValueError): LocalProvider(name)
    def test_ci_failure_matching(self):
        r=dict(headSha='x',headBranch='main',workflowName='SentinelPatch CI',event='push',status='completed',conclusion='failure')
        self.assertTrue(eligible(r,'x')); self.assertFalse(eligible(r,'y')); self.assertFalse(eligible({**r,'conclusion':'success'},'x'))
        self.assertTrue(test_step_failed([{'name':'test','conclusion':'failure','steps':[{'name':'Run unit tests','conclusion':'failure'}]}]))
        self.assertFalse(test_step_failed([{'name':'test','conclusion':'failure','steps':[{'name':'Setup','conclusion':'failure'}]}]))
    def test_ci_cancellation_before_network(self):
        b=CircuitBreaker(0); b.halt()
        with patch('ci_trigger_demo.cmd') as cmd:
            with self.assertRaises(Halted): check_ci('.', 'demo/sentinelpatch-test', breaker=b)
            cmd.assert_not_called()
    def test_ci_manager_requires_configuration(self):
        with tempfile.TemporaryDirectory() as d:
            m=Manager(d); m.repo=''; m.remote=''
            with self.assertRaises(ValueError): m.start_ci()
    def test_ci_manager_read_only_mock(self):
        with tempfile.TemporaryDirectory() as d:
            m=Manager(d); m.repo=d; m.remote='demo/sentinelpatch-test'
            with patch('ci_trigger_demo.check_ci',return_value={'outcome':'ALREADY_RECORDED','run_key':'ci-1-1'}) as check:
                m.start_ci(); m.active['thread'].join(3); self.assertEqual(m.state()['latest_key'],'ci-1-1'); self.assertEqual(m.state()['message'],'ALREADY_RECORDED'); self.assertEqual(check.call_args.kwargs['breaker'].budget,0)
    def test_non_uuid_evidence_history(self):
        with tempfile.TemporaryDirectory() as d:
            key='ci-1-1'; run_fixture('calculator',d,job_id=key)
            # Older CI runs used a different internal job_id; directory key still works.
            r=load_reports(d)[0]; self.assertEqual(r['run_key'],key); self.assertEqual(r['review']['level'],'ELEVATED')
    def test_review_invalid_evidence(self):
        self.assertEqual(review_requirement({'status':'VERIFIED_CANDIDATE','audit_valid':False})['level'],'BLOCKED')
    def test_docker_unavailable_no_fallback(self):
        with tempfile.TemporaryDirectory() as d:
            with patch('sentinel.sandbox.shutil.which',return_value=None): r=run_fixture('calculator',d,runner_mode='docker')
            self.assertEqual(r['status'],'UNVERIFIED'); self.assertEqual(r['sandbox'],'docker')
    def test_persistent_stop(self):
        with tempfile.TemporaryDirectory() as d:
            Manager(d).stop(); m=Manager(d)
            with self.assertRaises(ValueError): m.start('calculator')
            m.reset(); self.assertFalse(m.state()['halted'])
