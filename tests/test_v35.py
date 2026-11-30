import tempfile,threading,unittest
from sentinel.state_store import StateStore
from sentinel.kill_switch import CircuitBreaker,Halted
from sentinel.jobs import Manager

class PersistentStateTests(unittest.TestCase):
    def test_zero_budget(self):
        with tempfile.TemporaryDirectory() as d:
            s=StateStore(d)
            with self.assertRaises(Halted):s.reserve('0',0)
            self.assertEqual(s.budget(0)['pending_requests'],0)
    def test_budget_survives_reopen(self):
        with tempfile.TemporaryDirectory() as d:
            key=StateStore(d).reserve('0.03','0.05')
            s=StateStore(d)
            self.assertEqual(s.budget('0.05')['remaining_usd'],'0.02')
            with self.assertRaises(Halted):s.reserve('0.03','0.05')
            s.settle(key,'0.02')
            self.assertEqual(StateStore(d).budget('0.05')['settled_usd'],'0.02')
    def test_reservations_across_instances(self):
        with tempfile.TemporaryDirectory() as d:
            stores=[StateStore(d) for _ in range(5)]; results=[]
            def f(s):
                try:s.reserve('0.02','0.05');results.append(True)
                except Halted:results.append(False)
            threads=[threading.Thread(target=f,args=(s,)) for s in stores]
            for t in threads:t.start()
            for t in threads:t.join()
            self.assertEqual(results.count(True),2)
            self.assertEqual(results.count(False),3)
    def test_breaker_shared_budget(self):
        with tempfile.TemporaryDirectory() as d:
            b=CircuitBreaker('0.10',shared_store=StateStore(d),shared_limit='0.04')
            b.reserve('0.03');b.settle('0.03')
            c=CircuitBreaker('0.10',shared_store=StateStore(d),shared_limit='0.04')
            with self.assertRaises(Halted):c.reserve('0.02')
    def test_no_double_settlement(self):
        with tempfile.TemporaryDirectory() as d:
            s=StateStore(d);k=s.reserve('0.01','0.05');s.settle(k)
            with self.assertRaises(ValueError):s.settle(k)
    def test_interrupted_job_no_replay(self):
        with tempfile.TemporaryDirectory() as d:
            s=StateStore(d);s.start_job('synthetic-job')
            m=Manager(d);self.assertEqual(m.recover(),1);self.assertIsNone(m.active)
            self.assertEqual(m.state()['job_lifecycle'][0]['status'],'INTERRUPTED')
            self.assertEqual(m.recover(),0)
    def test_second_job_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            s=StateStore(d);s.start_job('one')
            with self.assertRaises(ValueError):StateStore(d).start_job('two')
            s.finish_job('one','DONE');s.start_job('two')
    def test_fixture_job_lifecycle(self):
        with tempfile.TemporaryDirectory() as d:
            m=Manager(d);key=m.start('calculator');m.active['thread'].join(20)
            self.assertFalse(m.active['thread'].is_alive())
            row=StateStore(d).history()[0]
            self.assertEqual((row['id'],row['status'],row['outcome']),(key,'FINISHED','VERIFIED_CANDIDATE'))
            self.assertEqual(StateStore(d).budget(0)['pending_requests'],0)
    def test_shared_settlement_after_cancel(self):
        with tempfile.TemporaryDirectory() as d:
            s=StateStore(d);b=CircuitBreaker('0.10',shared_store=s,shared_limit='0.04');b.reserve('0.02');b.halt()
            with self.assertRaises(Halted):b.settle()
            self.assertEqual(s.budget('0.04')['settled_usd'],'0.02')
