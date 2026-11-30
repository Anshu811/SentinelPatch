"""Verify internal consistency of a local exported passport; not a signature or attestation."""
import argparse, json
from pathlib import Path
from sentinel.tracer import verify
from sentinel.patch_policy import sha_bytes

def checks(r):
    events=r.get('events',[])
    final=events[-1] if events else {}
    base=r.get('baseline') or {}; candidate=r.get('verification') or {}
    result={
        'hash chain and checkpoint': bool(events) and verify(events,r.get('checkpoint')) and isinstance(r.get('checkpoint'),dict),
        'job identity': bool(events) and all(e.get('job_id')==r.get('job_id') for e in events),
        'final status': final.get('event_type')=='FINAL' and final.get('status')==r.get('status'),
        'runner and mode': bool(events) and events[0].get('details',{}).get('runner')==r.get('sandbox') and events[0].get('details',{}).get('mode')==r.get('mode'),
    }
    if r.get('status')=='VERIFIED_CANDIDATE':
        result.update({'baseline failure':base.get('status')=='FAIL' and base.get('exit_code')==1 and any(e.get('event_type')=='BASELINE' and e.get('status')=='FAIL' for e in events),
            'candidate pass':candidate.get('status')=='PASS' and candidate.get('exit_code')==0 and any(e.get('event_type')=='VERIFICATION' and e.get('status')=='PASS' for e in events),
            'test and workspace integrity recorded':r.get('test_integrity') is True and r.get('original_unchanged') is True,
            'diff hash matches':bool(r.get('diff')) and sha_bytes(r['diff'].encode())==r.get('patch_hash')})
    if r.get("independent_challenges_required") and r.get("status") == "VERIFIED_CANDIDATE":
        rows = r.get("independent_challenges") or []
        result["independent challenge passed"] = bool(rows) and rows[-1].get("result", {}).get("status") == "PASS" and rows[-1].get("attempt") == r.get("attempts") and any(e.get("event_type") == "INDEPENDENT_CHALLENGE" and e.get("status") == "PASS" and e.get("details", {}).get("attempt") == r.get("attempts") for e in events)
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('passport',type=Path);a=p.parse_args()
    if a.passport.stat().st_size>1000000: p.error('Passport exceeds size limit')
    r=json.loads(a.passport.read_text(encoding='utf-8'));c=checks(r)
    for k,v in c.items():print(('PASS' if v else 'FAIL')+' | '+k)
    print('Internal consistency only; cannot prove origin or complete software safety.')
    return 0 if all(c.values()) else 1
if __name__=='__main__':raise SystemExit(main())
