import hashlib, json, time, threading
from pathlib import Path
from sentinel.config import redact
ZERO = '0'*64

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode('utf-8')

def digest(value): return hashlib.sha256(canonical(value)).hexdigest()

def clean(value):
    if isinstance(value, dict): return {redact(str(k)): clean(v) for k,v in value.items()}
    if isinstance(value, list): return [clean(v) for v in value]
    if isinstance(value, str): return redact(value)
    return value

def verify(records, checkpoint=None):
    prev = ZERO
    try:
        for i, rec in enumerate(records, 1):
            body = {k:v for k,v in rec.items() if k != 'hash'}
            if body['sequence'] != i or body['previous_hash'] != prev or digest(body) != rec['hash']:
                return False
            prev = rec['hash']
        return checkpoint is None or (checkpoint['count'] == len(records) and checkpoint['head'] == prev)
    except (KeyError, TypeError, ValueError, AttributeError): return False

class AuditTracer:
    def __init__(self, trace_path, job_id):
        self.path=Path(trace_path); self.path.parent.mkdir(parents=True,exist_ok=True)
        self.job_id=job_id; self.lock=threading.Lock(); self.records=[]
        # Each job owns a new ledger; never silently replace or extend old files.
        self.path.touch(exist_ok=False)
    def log_event(self, event_type, status, details):
        with self.lock:
            body={'sequence':len(self.records)+1,'job_id':self.job_id,'timestamp':time.time(),
                  'event_type':event_type,'status':status,'details':clean(details),
                  'previous_hash':self.records[-1]['hash'] if self.records else ZERO}
            rec={**body,'hash':digest(body)}
            with self.path.open('a',encoding='utf-8') as f: f.write(json.dumps(rec,ensure_ascii=False)+'\n')
            self.records.append(rec); return rec
    def checkpoint(self):
        with self.lock: return {'count':len(self.records),'head':self.records[-1]['hash'] if self.records else ZERO}
    def snapshot(self):
        with self.lock: return list(self.records)
    def verify_disk(self):
        try: return verify([json.loads(x) for x in self.path.read_text(encoding='utf-8').splitlines()],self.checkpoint())
        except (OSError, ValueError): return False
