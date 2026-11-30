"""Authored, deterministic demo cases. Not an AI benchmark."""
from sentinel.patch_policy import copy_snapshot

CASES = {
    'calculator': (
        'def divide(a,b):\n    return a*b\n',
        'def divide(a,b):\n    if b == 0: raise ValueError("zero divisor")\n    return a/b\n',
        'self.assertEqual(divide(10,2),5); self.assertRaises(ValueError,divide,1,0)',
        'Division uses multiplication and misses zero handling.',
    ),
    'boundary': (
        'def eligible(age):\n    return age>18\n',
        'def eligible(age):\n    return age>=18\n',
        'self.assertTrue(eligible(18)); self.assertFalse(eligible(17))',
        'Inclusive eligibility boundary.',
    ),
    'empty_average': (
        'def average(xs):\n    return sum(xs)/len(xs)\n',
        'def average(xs):\n    return sum(xs)/len(xs) if xs else 0\n',
        'self.assertEqual(average([]),0); self.assertEqual(average([2,4]),3)',
        'Handle empty collections.',
    ),
    'validation': (
        'def valid(s):\n    return bool(s)\n',
        'def valid(s):\n    return bool(s.strip())\n',
        'self.assertFalse(valid("  ")); self.assertTrue(valid("abc"))',
        'Reject whitespace-only input.',
    ),
    'return_value': (
        'def total(items):\n    sum(items)\n',
        'def total(items):\n    return sum(items)\n',
        'self.assertEqual(total([2,3]),5); self.assertEqual(total([]),0)',
        'Return computed value.',
    ),
    'normalize': (
        'def normalize(s):\n    return s.lower()\n',
        'def normalize(s):\n    return s.strip().lower()\n',
        'self.assertEqual(normalize(" ABC "),"abc")',
        'Trim surrounding whitespace.',
    ),
    'list_filter': (
        'def positives(xs):\n    return [x for x in xs if x>=0]\n',
        'def positives(xs):\n    return [x for x in xs if x>0]\n',
        'self.assertEqual(positives([-1,0,2]),[2])',
        'Exclude zero from positives.',
    ),
    'parse': (
        'def parse(s):\n    return int(s)\n',
        'def parse(s):\n    try: return int(s)\n    except ValueError: return None\n',
        'self.assertIsNone(parse("bad")); self.assertEqual(parse("7"),7)',
        'Handle invalid integer input.',
    ),
    'discount': (
        'def price(amount):\n    return amount*0.2\n',
        'def price(amount):\n    return amount*0.8\n',
        'self.assertEqual(price(100),80)',
        'Return net price after discount.',
    ),
    'multi_file': (
        'from rates import RATE\ndef total(x):\n    return x*RATE\n',
        'from rates import RATE\ndef total(x):\n    return x*(1+RATE)\n',
        'self.assertAlmostEqual(total(100),110.0)',
        'Include base amount plus tax.',
    ),
    'multi_file_edit': (
        'from rates import tax_rate\ndef total(x):\n    return x*tax_rate()\n',
        'from rates import tax_rate\ndef total(x):\n    return round(x*(1+tax_rate()), 2)\n',
        'self.assertAlmostEqual(total(100),118.0)',
        'Fix rate module constant and total calculation across both modules.',
    ),
}


def case_data(name):
    bad, good, assertion, diagnosis = CASES[name]
    test = (
        'import unittest,sys\nfrom pathlib import Path\n'
        'sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))\n'
        'from logic import *\nclass Case(unittest.TestCase):\n    def test_behavior(self):\n        '
        + assertion
        + '\n'
    )
    files = {'src/logic.py': bad.encode(), 'tests/test_logic.py': test.encode()}
    changes = [{'path': 'src/logic.py', 'content': good}]
    if name == 'multi_file':
        files['src/rates.py'] = b'RATE=0.10\n'
    elif name == 'multi_file_edit':
        files['src/rates.py'] = b'def tax_rate():\n    return 0.0\n'
        changes.append({'path': 'src/rates.py', 'content': 'def tax_rate():\n    return 0.18\n'})
    proposal = {'diagnosis': diagnosis, 'changes': changes}
    return files, proposal


def approved_files_for(name):
    _, proposal = case_data(name)
    return {c['path'] for c in proposal['changes']}


def make_case(name, dest):
    files, proposal = case_data(name)
    copy_snapshot(files, dest)
    return proposal


def independent_challenge_for(name):
    """Separately authored hidden behavioral assertions for all 11 staged cases."""
    assertions = {
        'calculator': 'self.assertEqual(divide(20,4),5); self.assertEqual(divide(9,2),4.5); self.assertEqual(divide(-12,3),-4)',
        'boundary': 'self.assertTrue(eligible(19)); self.assertTrue(eligible(100)); self.assertFalse(eligible(0)); self.assertFalse(eligible(-5))',
        'empty_average': 'self.assertEqual(average([10,20,30]),20); self.assertEqual(average([-4,4]),0)',
        'validation': 'self.assertFalse(valid("")); self.assertFalse(valid("\\t\\n")); self.assertTrue(valid(" a "))',
        'return_value': 'self.assertEqual(total([10,-3,2]),9); self.assertEqual(total([42]),42)',
        'normalize': 'self.assertEqual(normalize("  HeLLo\\t"),"hello"); self.assertEqual(normalize(""),"")',
        'list_filter': 'self.assertEqual(positives([0,1,-5,10,0]),[1,10]); self.assertEqual(positives([-3,-1]),[])',
        'parse': 'self.assertEqual(parse("-42"),-42); self.assertEqual(parse("0"),0); self.assertIsNone(parse("12.5")); self.assertIsNone(parse(""))',
        'discount': 'self.assertAlmostEqual(price(200),160); self.assertAlmostEqual(price(0),0)',
        'multi_file': 'self.assertAlmostEqual(total(200),220.0); self.assertAlmostEqual(total(0),0.0)',
        'multi_file_edit': 'self.assertAlmostEqual(total(200),236.0); self.assertAlmostEqual(total(50),59.0)',
    }
    if name not in assertions:
        return {}
    test = ('import unittest,sys\nfrom pathlib import Path\n'
            'sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))\n'
            'from logic import *\nclass IndependentChallenge(unittest.TestCase):\n'
            '    def test_behavior(self):\n        ' + assertions[name] + '\n')
    return {'tests/test_independent_challenge.py': test.encode()}
