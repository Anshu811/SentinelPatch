import hashlib,hmac,json,tempfile,unittest,threading
from pathlib import Path
from unittest.mock import patch
from sentinel.config import redact
from sentinel.quarantine import QuarantineSanitizer as Q
from sentinel.kill_switch import CircuitBreaker,Halted
from sentinel.receipt_dispatch import dispatch
from sentinel.tracer import clean
from sentinel.jobs import run_fixture

class AccountingTests(unittest.TestCase):
    def test_zero_budget_blocks_even_zero_estimate(self):
        b=CircuitBreaker(0)
        with self.assertRaises(Halted): b.reserve(0)
    def test_one_reservation_concurrently(self):
        b=CircuitBreaker('0.10'); results=[]
        def f():
            try: b.reserve('0.03');results.append('reserved')
            except ValueError: results.append('blocked')
        threads=[threading.Thread(target=f) for _ in range(8)]
        for t in threads:t.start()
        for t in threads:t.join()
        self.assertEqual(results.count('reserved'),1);self.assertEqual(results.count('blocked'),7)
        b.settle('0.02');self.assertEqual(b.accounting()['usage_priced_requests'],1)
    def test_settle_twice_rejected(self):
        b=CircuitBreaker();b.reserve('0.02');b.settle();self.assertRaises(ValueError,b.settle,'0.01');self.assertEqual(b.accounting()['reservation_estimated_requests'],1)
    def test_provider_cost_overrun_halts(self):
        b=CircuitBreaker('0.02');b.reserve('0.01')
        with self.assertRaises(Halted):b.settle('0.03')
        self.assertEqual(b.accounting()['accounted_usd'],'0.03')
    def test_settlement_after_stop_records_cost(self):
        b=CircuitBreaker();b.reserve('0.02');b.halt()
        with self.assertRaises(Halted):b.settle()
        self.assertEqual(b.accounting()['accounted_usd'],'0.02')
    def test_fixture_accounting(self):
        with tempfile.TemporaryDirectory() as d:
            r=run_fixture('calculator',d);self.assertEqual(r['cost_accounting']['accounted_usd'],'0');self.assertFalse(r['cost_accounting']['provider_bill_verified'])

class RedactionTests(unittest.TestCase):
    def test_bearer_and_json(self):
        for value in ['Authorization: Bearer synthetic-value-123','{"token":"synthetic-value-123"}',"password='synthetic-value-123'"]:
            self.assertNotIn('synthetic-value-123',redact(value))
    def test_pem(self):
        self.assertNotIn('synthetic-key-data',redact('-----BEGIN PRIVATE KEY-----\nsynthetic-key-data\n-----END PRIVATE KEY-----'))
    def test_nested_keys(self):
        with patch.dict('os.environ',{'DEMO_PRIVATE_KEY':'synthetic-key-data'}):self.assertNotIn('synthetic-key-data',str(clean({'synthetic-key-data':['synthetic-key-data']})))
    def test_control_and_unicode_limit(self):
        self.assertTrue(Q.scan_for_injections('abc\0def')['is_hostile']);self.assertTrue(Q.scan_for_injections('😀'*13000)['is_hostile']);self.assertFalse(Q.scan_for_injections('AssertionError: expected 5')['is_hostile'])

class DispatchTests(unittest.TestCase):
    def signed(self):
        repo='demo/sentinelpatch-test';secret=b'synthetic-receipt-key-only';data={'action':'completed','repository':{'full_name':repo},'workflow_run':{'head_repository':{'full_name':repo},'status':'completed','conclusion':'failure','head_branch':'main','name':'SentinelPatch CI','event':'push','id':1,'run_attempt':1,'head_sha':'a'*40}};body=json.dumps(data).encode();sig='sha256='+hmac.new(secret,body,hashlib.sha256).hexdigest();return body,sig,'delivery-1','workflow_run',secret,repo
    def test_valid_receipt_dispatches_once(self):
        with tempfile.TemporaryDirectory() as d,patch('ci_trigger_demo.check_ci',return_value={'outcome':'VERIFIED_CANDIDATE','run_key':'ci-1-1'}) as check:
            args=self.signed();self.assertEqual(dispatch(*args,'.',d)['outcome'],'VERIFIED_CANDIDATE');self.assertEqual(check.call_args.kwargs['receipt']['commit'],'a'*40);self.assertEqual(dispatch(*args,'.',d)['outcome'],'DUPLICATE_RECEIPT');check.assert_called_once()
    def test_bad_signature_never_dispatches(self):
        with tempfile.TemporaryDirectory() as d,patch('ci_trigger_demo.check_ci') as check:
            args=list(self.signed());args[1]='invalid';self.assertRaises(ValueError,dispatch,*args,'.',d);check.assert_not_called()
    def test_stop_never_dispatches(self):
        with tempfile.TemporaryDirectory() as d,patch('ci_trigger_demo.check_ci') as check:
            b=CircuitBreaker(0);b.halt();self.assertRaises(Halted,dispatch,*self.signed(),'.',d,b);check.assert_not_called()
