"""No paid calls, no GitHub writes. Optional Docker checks use authored fixtures only."""
import argparse,json,statistics,tempfile,time,threading
from pathlib import Path
from sentinel.jobs import run_fixture
from sentinel.fixtures import CASES
from sentinel.kill_switch import CircuitBreaker
from verify_passport import checks

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--docker',action='store_true');a=p.parse_args();mode='docker' if a.docker else 'fixture'; results=[]
    with tempfile.TemporaryDirectory() as d:
        for case in CASES:
            r=run_fixture(case,d,runner_mode=mode); result={'case':case,'status':r['status'],'seconds':r['seconds'],'passport_consistent':all(checks(r).values()),'reason':r['reason']};results.append(result);print(case,result['status'],result['seconds'],flush=True)
        q=run_fixture('calculator',d,hostile=True,runner_mode=mode)
        b=CircuitBreaker(0);b.halt();h=run_fixture('calculator',d,breaker=b,runner_mode=mode)
    summary={'mode':'AUTHORED_FIXTURE','runner':mode,'cases':results,'verified':sum(r['status']=='VERIFIED_CANDIDATE' and r['passport_consistent'] for r in results),'quarantine':q['status'],'preflight_stop':h['status'],'paid_ai_calls':0,'limitations':'No live AI, active cancellation, or external PR writes tested.'}
    Path('FINAL_CHECK_RESULTS.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8');print(json.dumps(summary,indent=2));return 0 if summary['verified']==len(CASES) and q['status']=='BLOCKED' and h['status']=='HALTED' else 1
if __name__=='__main__':raise SystemExit(main())
