"""Local SQLite lifecycle and conservative shared budget (no third-party dependencies).

Pending reservations survive restart and remain counted until settled. This is
accounting, not a provider billing guarantee. Do not delete the database to reset
an active budget. Job recovery is intentionally report-only, never replay.
"""
import sqlite3, time, uuid
from contextlib import contextmanager
from pathlib import Path
from decimal import Decimal
from sentinel.kill_switch import money, Halted

class StateStore:
    def __init__(self, root):
        root=Path(root); root.mkdir(parents=True,exist_ok=True)
        self.path=root/'state.sqlite3'
        if self.path.is_symlink(): raise ValueError('Invalid state database path')
        with self.tx() as db:
            db.execute('CREATE TABLE IF NOT EXISTS reservations (id TEXT PRIMARY KEY, amount TEXT NOT NULL, status TEXT NOT NULL, source TEXT NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS jobs (id TEXT PRIMARY KEY, status TEXT NOT NULL, outcome TEXT, run_key TEXT, updated REAL NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS preferences (key TEXT PRIMARY KEY, value INTEGER NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS reviewed_repairs (run_key TEXT PRIMARY KEY, patch_hash TEXT NOT NULL, diagnosis TEXT NOT NULL, mode TEXT NOT NULL, repository TEXT NOT NULL, checkpoint TEXT NOT NULL, reviewed REAL NOT NULL)')
    def preference(self,key,default):
        with self.tx() as db:
            row=db.execute('SELECT value FROM preferences WHERE key=?',(key,)).fetchone()
        return row[0] if row else default
    def save_preferences(self,history_limit,memory_limit):
        if type(history_limit) is not int or not 1<=history_limit<=100 or type(memory_limit) is not int or not 1<=memory_limit<=100:
            raise ValueError('History and memory limits must be integers from 1 to 100')
        with self.tx() as db:
            db.executemany('INSERT OR REPLACE INTO preferences VALUES (?,?)',[('history_limit',history_limit),('memory_limit',memory_limit)])
            db.execute('DELETE FROM reviewed_repairs WHERE run_key NOT IN (SELECT run_key FROM reviewed_repairs ORDER BY reviewed DESC,run_key DESC LIMIT ?)',(memory_limit,))
    def remember_review(self,record,limit):
        with self.tx() as db:
            db.execute('INSERT OR REPLACE INTO reviewed_repairs VALUES (?,?,?,?,?,?,?)',tuple(record[k] for k in ('run_key','patch_hash','diagnosis','mode','repository','checkpoint'))+(time.time(),))
            db.execute('DELETE FROM reviewed_repairs WHERE run_key NOT IN (SELECT run_key FROM reviewed_repairs ORDER BY reviewed DESC,run_key DESC LIMIT ?)',(limit,))
    def reviewed_repairs(self):
        with self.tx() as db:
            return [dict(zip(('run_key','patch_hash','diagnosis','mode','repository','checkpoint','reviewed'),row)) for row in db.execute('SELECT run_key,patch_hash,diagnosis,mode,repository,checkpoint,reviewed FROM reviewed_repairs ORDER BY reviewed DESC LIMIT 100')]
    @contextmanager
    def tx(self):
        db=sqlite3.connect(self.path,timeout=5,isolation_level=None)
        try:
            db.execute('BEGIN IMMEDIATE'); yield db; db.commit()
        except BaseException:
            db.rollback(); raise
        finally: db.close()
    @staticmethod
    def _totals(db):
        totals={'pending':Decimal(0),'settled':Decimal(0)}; counts={'pending':0,'settled':0}
        for amount,status in db.execute('SELECT amount,status FROM reservations'):
            totals[status]+=money(amount); counts[status]+=1
        return totals,counts
    def reserve(self, amount, limit):
        amount=money(amount); limit=money(limit)
        with self.tx() as db:
            totals,_=self._totals(db)
            if limit==0 or sum(totals.values())+amount>limit: raise Halted('Application budget exhausted before request')
            key=uuid.uuid4().hex
            db.execute('INSERT INTO reservations VALUES (?, ?, ?, ?)',(key,str(amount),'pending','estimate'))
            return key
    def settle(self,key,actual=None):
        with self.tx() as db:
            row=db.execute('SELECT amount,status FROM reservations WHERE id=?',(key,)).fetchone()
            if not row or row[1]!='pending': raise ValueError('Unknown or settled reservation')
            amount=money(row[0] if actual is None else actual)
            db.execute('UPDATE reservations SET amount=?,status=?,source=? WHERE id=?',(str(amount),'settled','estimate' if actual is None else 'usage-priced',key))
    def budget(self,limit):
        limit=money(limit)
        with self.tx() as db: totals,counts=self._totals(db)
        return {'limit_usd':str(limit),'settled_usd':str(totals['settled']),'pending_usd':str(totals['pending']),'remaining_usd':str(max(Decimal(0),limit-sum(totals.values()))),'pending_requests':counts['pending'],'provider_bill_verified':False}
    def start_job(self,key):
        with self.tx() as db:
            if db.execute("SELECT 1 FROM jobs WHERE status='RUNNING'").fetchone(): raise ValueError('A job is already recorded as running')
            db.execute('INSERT INTO jobs VALUES (?, ?, ?, ?, ?)',(key,'RUNNING',None,None,time.time()))
    def finish_job(self,key,outcome,run_key=None):
        with self.tx() as db:
            db.execute("UPDATE jobs SET status='FINISHED', outcome=?, run_key=?, updated=? WHERE id=? AND status='RUNNING'",(outcome,run_key,time.time(),key))
    def recover(self):
        """Call only after acquiring the dashboard's exclusive listening port."""
        with self.tx() as db:
            return db.execute("UPDATE jobs SET status='INTERRUPTED',outcome='Inspect evidence and remote state before retry',updated=? WHERE status='RUNNING'",(time.time(),)).rowcount
    def history(self):
        with self.tx() as db:
            return [dict(zip(('id','status','outcome','run_key','updated'),row)) for row in db.execute('SELECT id,status,outcome,run_key,updated FROM jobs ORDER BY updated DESC LIMIT 100')]
