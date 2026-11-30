"""Thread-safe cooperative cancellation and conservative request accounting."""
from threading import Event, RLock
from decimal import Decimal, InvalidOperation
from pathlib import Path
import time

class Halted(Exception): pass

def money(value):
    try: value = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError): raise ValueError('Invalid cost') from None
    if not value.is_finite() or value < 0: raise ValueError('Invalid cost')
    return value

class CircuitBreaker:
    def __init__(self, budget='0.50', attempts=3, kill_file=None, shared_store=None, shared_limit=0):
        self.budget = money(budget); self.spent = Decimal('0'); self.reserved = Decimal('0')
        if type(attempts) is not int or not 1 <= attempts <= 10: raise ValueError('Invalid limits')
        self.max_attempts = attempts; self.attempts = 0
        self.event = Event(); self.lock = RLock(); self.reason = ''; self.halted_at = None
        self.kill_file = Path(kill_file) if kill_file else None
        self.shared_store=shared_store; self.shared_limit=money(shared_limit); self.shared_key=None
        self.pending = False; self.estimated_requests = 0; self.reported_requests = 0
    def halt(self, reason='Operator stop'):
        with self.lock:
            if not self.event.is_set():
                self.reason = reason; self.halted_at = time.monotonic(); self.event.set()
    def check(self):
        with self.lock:
            if self.kill_file and self.kill_file.exists(): self.halt('Stop file present')
            if self.event.is_set(): raise Halted(self.reason)
    def step(self):
        with self.lock:
            self.check()
            if self.attempts >= self.max_attempts:
                self.halt('Attempt limit reached'); self.check()
            self.attempts += 1
    def reserve(self, cost):
        with self.lock:
            self.check(); cost = money(cost)
            if self.pending: raise ValueError('A request reservation is already outstanding')
            if self.budget == 0 or self.spent + cost > self.budget:
                self.halt('Budget limit reached before request'); self.check()
            if self.shared_store is not None:
                try: self.shared_key=self.shared_store.reserve(cost,self.shared_limit)
                except Halted as exc: self.halt(str(exc)); self.check()
            self.reserved = cost; self.pending = True
    def settle(self, actual=None):
        with self.lock:
            if not self.pending: raise ValueError('No outstanding reservation')
            try: charged = money(actual) if actual is not None else self.reserved
            except ValueError: charged = self.reserved; actual = None
            if self.shared_store is not None:
                self.shared_store.settle(self.shared_key,charged if actual is not None else None)
                self.shared_key=None
            if actual is None: self.estimated_requests += 1
            else: self.reported_requests += 1
            self.spent += charged; self.reserved = Decimal('0'); self.pending = False
            if self.spent > self.budget: self.halt('Reported cost exceeded budget')
            if self.shared_store is not None:
                totals=self.shared_store.budget(self.shared_limit)
                if money(totals['settled_usd'])+money(totals['pending_usd'])>self.shared_limit: self.halt('Accounted cost exceeded application budget')
            self.check()
    def accounting(self):
        with self.lock:
            return {'budget_usd':str(self.budget),'accounted_usd':str(self.spent),'reserved_usd':str(self.reserved),'usage_priced_requests':self.reported_requests,'reservation_estimated_requests':self.estimated_requests,'provider_bill_verified':False}
