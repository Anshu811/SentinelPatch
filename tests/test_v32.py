import json,tempfile,unittest,subprocess
from pathlib import Path
from unittest.mock import patch
from sentinel.jobs import Manager,run_fixture,load_reports,review_requirement
from sentinel.publication import eligible,publish
from sentinel.tracer import digest,ZERO
from sentinel.kill_switch import CircuitBreaker,Halted
from sentinel.fixtures import make_case
from github_draft_demo import cmd

REMOTE='demo/sentinelpatch-test'
KEY='ci-1-1'
def report_for(root,base='a'*40):
    # Simulated Docker metadata for policy tests only, not a live Docker run.
    r=run_fixture('calculator',root,job_id=KEY); r['sandbox']='docker'; r['events'][0]['details']['runner']='docker'; prev=ZERO
    for event in r['events']:
        event['previous_hash']=prev; event['hash']=digest({k:v for k,v in event.items() if k!='hash'});prev=event['hash']
    r['checkpoint']['head']=prev
    d=Path(root)/KEY; (d/'passport.json').write_text(json.dumps(r)); (d/'audit.jsonl').write_text('\n'.join(json.dumps(e) for e in r['events'])+'\n'); (d/'ci_event.json').write_text(json.dumps(dict(repository=REMOTE,run_id=1,attempt=1,commit=base,mode='AUTHORED_FIXTURE')))
    return load_reports(root)[0]

class V32Tests(unittest.TestCase):
    def test_approval_scope(self):
        with tempfile.TemporaryDirectory() as d:
            r=report_for(d);self.assertTrue(eligible(r,REMOTE));self.assertFalse(eligible(r,'other/sentinelpatch-test'))
            for fields in [{'sandbox':'fixture'},{'audit_valid':False},{'mode':'LOCAL_MODEL'},{'publication_record':{'status':'STARTED'}},{'diff':'tampered'},{'run_key':'ci-2-1'}]:self.assertFalse(eligible({**r,**fields},REMOTE))
    def test_review_binding_and_dispatch(self):
        with tempfile.TemporaryDirectory() as d:
            r=report_for(d);m=Manager(d);m.repo=d;m.remote=REMOTE
            with patch('sentinel.publication.publish',return_value='mock draft') as p:
                self.assertRaises(ValueError,m.start_publish,KEY,'no',r['patch_hash']);self.assertRaises(ValueError,m.start_publish,KEY,'PUBLISH DRAFT','wrong');p.assert_not_called()
                m.start_publish(KEY,'PUBLISH DRAFT',r['patch_hash']);m.active['thread'].join(3);p.assert_called_once();self.assertIn('DRAFT CREATED',m.message)
    def test_stop_blocks_publish(self):
        with tempfile.TemporaryDirectory() as d:
            r=report_for(d);m=Manager(d);m.repo=d;m.remote=REMOTE;m.stop()
            with patch('sentinel.publication.publish') as p:
                self.assertRaises(ValueError,m.start_publish,KEY,'PUBLISH DRAFT',r['patch_hash']);p.assert_not_called()
    def test_tamper_and_incidents(self):
        with tempfile.TemporaryDirectory() as d:
            r=report_for(d); m=Manager(d); self.assertEqual(m.state()['incidents'][0]['docker_count'],1);self.assertEqual(m.state()['incidents'][0]['ci_count'],1)
            file=Path(d)/KEY/'passport.json';obj=json.loads(file.read_text());obj['diff']+='tampered';file.write_text(json.dumps(obj));self.assertFalse(load_reports(d)[0]['audit_valid']);self.assertEqual(m.state()['incidents'],[])
    def test_review_elevated(self):
        with tempfile.TemporaryDirectory() as d:
            r=report_for(d);self.assertEqual(review_requirement({**r,'attempts':2})['level'],'ELEVATED')
    def test_local_git_candidate_mock_remote(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'runs';root.mkdir();repo=Path(d)/'repo';repo.mkdir();make_case('calculator',repo)
            (repo/'.github/workflows').mkdir(parents=True);(repo/'.github/workflows/ci.yml').write_text('name: SentinelPatch CI\n')
            def git(*a):return cmd(['git',*a],repo)
            git('init','-b','main');git('add','.');git('-c','user.name=Test','-c','user.email=test@example.com','commit','-m','fixture');git('remote','add','origin','https://github.com/'+REMOTE+'.git');base=git('rev-parse','HEAD');r=report_for(root,base)
            from github_draft_demo import verify_fixture
            from sentinel.sandbox import SandboxRunner
            calls=[]
            def fake(args,cwd):
                if args[:2]==['git','ls-remote']:return base+'\trefs/heads/main'
                if args[:2]==['git','push']:
                    calls.append(args);self.assertEqual(cmd(['git','diff','--name-only',base,'HEAD'],cwd),'src/logic.py');return ''
                if args[:3]==['gh','pr','create']:calls.append(args);self.assertIn('--draft',args);return 'https://github.com/'+REMOTE+'/pull/1'
                return cmd(args,cwd)
            def mock_verify(repo,dest,runner,b):return verify_fixture(repo,dest,SandboxRunner('fixture',fixture='calculator'),b)
            with patch('sentinel.publication.cmd',side_effect=fake),patch('sentinel.publication.verify_fixture',side_effect=mock_verify):
                result=publish(repo,REMOTE,root,r,CircuitBreaker(0));self.assertTrue(result.endswith('/pull/1'));self.assertEqual(len(calls),2)
                self.assertRaises(ValueError,publish,repo,REMOTE,root,r,CircuitBreaker(0))
            self.assertEqual(git('rev-parse','HEAD'),base);self.assertEqual(git('status','--porcelain'),'');self.assertEqual(json.loads((root/KEY/'publication.json').read_text())['status'],'DRAFT_CREATED')
