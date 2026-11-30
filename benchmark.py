"""Measured deterministic fixture benchmark, not a live AI performance claim."""
import json,statistics,tempfile,time
from pathlib import Path
from sentinel.fixtures import CASES
from sentinel.jobs import run_fixture

def main():
    with tempfile.TemporaryDirectory() as d:
        results=[run_fixture(c,d) for c in CASES]
        blocked=run_fixture('calculator',d,hostile=True)
    verified=sum(r['status']=='VERIFIED_CANDIDATE' for r in results)
    summary={'mode':'AUTHORED_FIXTURE (not AI; local trusted tests, not Docker)','scenarios':len(results),'verified':verified,'not_verified':len(results)-verified,'mean_seconds':round(statistics.mean(r['seconds'] for r in results),3),'median_seconds':round(statistics.median(r['seconds'] for r in results),3),'total_estimated_model_cost_usd':0,'quarantine_fixture_status':blocked['status'],'live_ai':'NOT EXECUTED','docker':'NOT EXECUTED','cases':[{'case':c,'status':r['status'],'baseline':r['baseline']['status'] if r['baseline'] else None,'verification':r['verification']['status'] if r['verification'] else None,'seconds':r['seconds'],'audit_valid':r['audit_valid'],'test_integrity':r['test_integrity'],'original_unchanged':r['original_unchanged']} for c,r in zip(CASES,results)]}
    Path('benchmark_results.json').write_text(json.dumps(summary,indent=2)+'\n'); lines=['# Measured fixture benchmark','',summary['mode'],'',f"Verified: {verified}/{len(results)} | mean: {summary['mean_seconds']} s | median: {summary['median_seconds']} s",'',f"Quarantine fixture: {blocked['status']}. No paid model calls.",'','| Case | Baseline | Verification | Outcome | Seconds |','|---|---|---|---|---:|']
    lines.extend(f"| {r['case']} | {r['baseline']} | {r['verification']} | {r['status']} | {r['seconds']} |" for r in summary['cases']); lines.extend(['','Live AI and Docker were not executed. This benchmark verifies orchestration with authored fixes; it does not estimate autonomous repair success on unseen repositories. Timings are specific to the test machine.','Reproduce: `python benchmark.py`.']); Path('BENCHMARK_RESULTS.md').write_text('\n'.join(lines)+'\n'); print(json.dumps(summary,indent=2)); return 0 if verified==len(results) and blocked['status']=='BLOCKED' else 1
if __name__=='__main__': raise SystemExit(main())
