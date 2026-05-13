"""ZoClone Automation - scheduled automations like Zo's agents"""
import json, time, threading, hashlib, sqlite3
from pathlib import Path
from datetime import datetime, timedelta
from typing import List, Dict, Callable, Optional

DB = Path.home() / ".zoclone" / "automations.db"

def init_db():
    conn = sqlite3.connect(str(DB))
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS automations(id TEXT PRIMARY KEY, name TEXT, instruction TEXT, rrule TEXT, enabled INTEGER, last_run INTEGER, next_run INTEGER, created_at INTEGER);
    """)
    conn.commit()
    return conn

def parse_rrule(rrule: str) -> Dict:
    """Parse iCal-style rrule to next run time"""
    result = {"interval": 86400, "count": 0}  # default daily
    if "FREQ=DAILY" in rrule: result["interval"] = 86400
    elif "FREQ=HOURLY" in rrule: result["interval"] = 3600
    elif "FREQ=MINUTELY" in rrule: result["interval"] = 60
    if "COUNT=" in rrule:
        import re
        m = re.search(r"COUNT=(\d+)", rrule)
        if m: result["count"] = int(m.group(1))
    return result

class AutomationScheduler:
    def __init__(self): self.conn = init_db(); self.lock = threading.Lock(); self.handlers = {}; self.running = False
    
    def create(self, name: str, instruction: str, rrule: str, handler: Callable = None) -> str:
        aid = hashlib.sha256(f"{name}{time.time()}".encode()).hexdigest()[:16]
        rule = parse_rrule(rrule)
        next_run = int(time.time()) + rule["interval"]
        self.conn.execute("INSERT INTO automations VALUES (?,?,?,?,?,?,?,?)", (aid, name, instruction, rrule, 1, None, next_run, int(time.time())))
        self.conn.commit()
        if handler: self.handlers[aid] = handler
        return aid
    
    def list(self) -> List[Dict]:
        return [dict(r) for r in self.conn.execute("SELECT * FROM automations ORDER BY next_run")]
    
    def enable(self, aid: str, enabled: bool):
        self.conn.execute("UPDATE automations SET enabled=? WHERE id=?", (1 if enabled else 0, aid))
        self.conn.commit()
    
    def delete(self, aid: str):
        self.conn.execute("DELETE FROM automations WHERE id=?", (aid,))
        self.conn.commit()
        self.handlers.pop(aid, None)
    
    def get_due(self) -> List[Dict]:
        now = int(time.time())
        return [dict(r) for r in self.conn.execute("SELECT * FROM automations WHERE enabled=1 AND next_run <= ?", (now,))]
    
    def mark_run(self, aid: str):
        rule = parse_rrule(self.conn.execute("SELECT rrule FROM automations WHERE id=?", (aid,)).fetchone()[0])
        self.conn.execute("UPDATE automations SET last_run=?, next_run=? WHERE id=?", (int(time.time()), int(time.time())+rule["interval"], aid))
        self.conn.commit()
    
    def start(self, executor_fn: Callable):
        self.running = True
        def loop():
            while self.running:
                due = self.get_due()
                for auto in due:
                    try:
                        if auto["id"] in self.handlers:
                            self.handlers[auto["id"]](auto)
                        executor_fn(auto)
                        self.mark_run(auto["id"])
                    except Exception as e:
                        print(f"Automation error: {e}")
                time.sleep(60)
        t = threading.Thread(target=loop, daemon=True)
        t.start()
    
    def stop(self):
        self.running = False

scheduler = AutomationScheduler()
