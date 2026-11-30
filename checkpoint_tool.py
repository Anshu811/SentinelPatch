"""Export a passport checkpoint or compare with an independently retained checkpoint."""
import argparse, json
from pathlib import Path
from sentinel.evidence import bounded_json, checkpoint, matches_checkpoint

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('passport',type=Path)
    g=p.add_mutually_exclusive_group(required=True); g.add_argument('--save',type=Path); g.add_argument('--compare',type=Path); a=p.parse_args()
    try:
        report=bounded_json(a.passport)
        if a.save:
            with a.save.open('x',encoding='utf-8') as f: json.dump(checkpoint(report),f,indent=2)
            print('Checkpoint saved. Retain separately in a trusted location.'); return 0
        ok=matches_checkpoint(report,bounded_json(a.compare,4096)); print('MATCH' if ok else 'MISMATCH'); return 0 if ok else 1
    except (OSError,ValueError,TypeError,KeyError,AttributeError) as e: print('Checkpoint operation failed:',type(e).__name__); return 1
if __name__=='__main__': raise SystemExit(main())
