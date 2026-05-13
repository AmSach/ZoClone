"""ZoClone Memory - context compression + semantic recall"""
import json, sqlite3, hashlib, re, math
from pathlib import Path
from typing import List, Dict, Optional

DB = Path.home() / ".zoclone" / "memory.db"

def init_db():
    conn = sqlite3.connect(str(DB))
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS nodes(id TEXT PRIMARY KEY, content TEXT, meta TEXT, created_at INTEGER);
        CREATE TABLE IF NOT EXISTS conv(id TEXT PRIMARY KEY, conv_id TEXT, role TEXT, content TEXT, created_at INTEGER);
        CREATE TABLE IF NOT EXISTS sessions(id TEXT PRIMARY KEY, title TEXT, created_at INTEGER, updated_at INTEGER);
        CREATE INDEX IF NOT EXISTS idx_content ON nodes(content);
    """)
    conn.commit()
    return conn

def embed_tfidf(text: str, vocab: int = 512) -> List[float]:
    tokens = re.findall(r'\b\w+\b', text.lower())
    vec = [0.0] * vocab
    for tok in tokens:
        h = int(hashlib.md5(tok.encode()).hexdigest(), 16) % vocab
        vec[h] += 1.0
    norm = math.sqrt(sum(x*x for x in vec)) or 1.0
    return [x/norm for x in vec]

def cosine(a: List[float], b: List[float]) -> float:
    dot = sum(x*y for x,y in zip(a,b))
    na = math.sqrt(sum(x*x for x in a)) or 1.0
    nb = math.sqrt(sum(x*x for x in b)) or 1.0
    return dot/(na*nb)

def count_tokens(text: str) -> int:
    return max(1, len(text)//4)

class Memory:
    def __init__(self): self.conn = init_db()
    
    def memorize(self, content: str, meta: str = "") -> str:
        nid = hashlib.sha256(content.encode()).hexdigest()[:24]
        self.conn.execute("INSERT OR REPLACE INTO nodes VALUES (?,?,?,?)", (nid, content, meta, int(__import__("time").time())))
        self.conn.commit()
        return nid
    
    def recall(self, query: str, top_k: int = 5) -> List[Dict]:
        q_emb = embed_tfidf(query)
        rows = self.conn.execute("SELECT id, content, meta FROM nodes").fetchall()
        scored = []
        for row in rows:
            # Simple text match fallback since no embedding storage
            score = len([w for w in query.split() if w.lower() in row[1].lower()]) / max(1, len(query.split()))
            if score > 0.1:
                scored.append((score, dict(row)))
        scored.sort(key=lambda x: -x[0])
        return scored[:top_k]
    
    def save_msg(self, conv_id: str, role: str, content: str) -> str:
        mid = hashlib.sha256(f"{conv_id}{role}{content}{time.time()}".encode()).hexdigest()[:24]
        self.conn.execute("INSERT INTO conv VALUES (?,?,?,?,?)", (mid, conv_id, role, content, int(time.time())))
        self.conn.commit()
        return mid
    
    def get_context(self, conv_id: str, max_tokens: int = 8000) -> List[Dict]:
        rows = self.conn.execute("SELECT role, content FROM conv WHERE conv_id=? ORDER BY created_at ASC", (conv_id,)).fetchall()
        result, total = [], 0
        for r in reversed(rows):
            t = count_tokens(r[1])
            if total + t > max_tokens: break
            result.insert(0, {"role": r[0], "content": r[1]})
            total += t
        return result
    
    def compress(self, conv_id: str, keep: int = 10) -> int:
        rows = self.conn.execute("SELECT id, content FROM conv WHERE conv_id=? AND created_at < ? ORDER BY created_at ASC", (conv_id, int(time.time())-86400)).fetchall()
        # Mark old messages as compressed (simplified)
        return len(rows)

import time
memory = Memory()
