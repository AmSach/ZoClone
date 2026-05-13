"""ZoClone Core - main module combining all Zo features"""
import os, sys, json, time, hashlib, sqlite3, traceback
from pathlib import Path
from typing import Dict, List, Optional, Any
from concurrent.futures import ThreadPoolExecutor

# Import all subsystems
from .zo_client import AIClient, PROVIDERS
from .compute_pool import ComputePool, pool
from .skills import list_skills, execute_skill, register_skill, SKILLS
from .services import HostingService, hosting, SERVICES
from .byok import set_key, get_key, list_providers
from .browser import navigate, click, screenshot, search
from .memory import memory, Memory
from .automation import scheduler

DB_PATH = Path.home() / ".zoclone" / "zo.db"
DB_PATH.parent.mkdir(exist_ok=True)

def init_db():
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS conversations(id TEXT PRIMARY KEY, title TEXT, updated_at INTEGER);
        CREATE TABLE IF NOT EXISTS messages(id TEXT PRIMARY KEY, conv_id TEXT, role TEXT, content TEXT, tools TEXT, created_at INTEGER);
        CREATE TABLE IF NOT EXISTS memory(id TEXT PRIMARY KEY, key TEXT UNIQUE, value TEXT, updated_at INTEGER);
        CREATE TABLE IF NOT EXISTS files(id TEXT PRIMARY KEY, path TEXT UNIQUE, content TEXT, encoding TEXT, updated_at INTEGER);
    """)
    conn.commit()
    return conn

class ZoClone:
    def __init__(self):
        self.db = init_db()
        self.executor = ThreadPoolExecutor(max_workers=10)
        self.ai_client = None
        self.pool = pool
        self.hosting = hosting
        self.memory = memory
        self.scheduler = scheduler
    
    # ── Conversations ─────────────────────────
    def create_conv(self, title: str = "New Chat") -> str:
        cid = hashlib.sha256(f"{time.time()}".encode()).hexdigest()[:16]
        self.db.execute("INSERT INTO conversations VALUES (?,?,?)", (cid, title, int(time.time())))
        self.db.commit()
        return cid
    
    def list_convs(self) -> List[Dict]:
        return [dict(r) for r in self.db.execute("SELECT * FROM conversations ORDER BY updated_at DESC LIMIT 50")]
    
    def delete_conv(self, cid: str):
        self.db.execute("DELETE FROM messages WHERE conv_id=?", (cid,))
        self.db.execute("DELETE FROM conversations WHERE id=?", (cid,))
        self.db.commit()
    
    # ── Messages ──────────────────────────────
    def save_msg(self, conv_id: str, role: str, content: str, tools: str = "") -> str:
        mid = hashlib.sha256(f"{conv_id}{role}{content}{time.time()}".encode()).hexdigest()[:24]
        self.db.execute("INSERT INTO messages VALUES (?,?,?,?,?,?)", (mid, conv_id, role, content, tools, int(time.time())))
        self.db.execute("UPDATE conversations SET updated_at=? WHERE id=?", (int(time.time()), conv_id))
        self.db.commit()
        self.memory.save_msg(conv_id, role, content)
        return mid
    
    def get_conv(self, conv_id: str) -> List[Dict]:
        return [dict(r) for r in self.db.execute("SELECT * FROM messages WHERE conv_id=? ORDER BY created_at", (conv_id,))]
    
    # ── AI Chat ────────────────────────────────
    def ask(self, conv_id: str, message: str, provider: str = "groq", model: str = "", tools: List[Dict] = None) -> Dict:
        if not self.ai_client:
            key = get_key(provider)
            m = model or PROVIDERS[provider]["models"][0]
            self.ai_client = AIClient(provider, m, key)
        
        # Get context from memory + conversation
        messages = self.memory.get_context(conv_id)
        messages.append({"role": "user", "content": message})
        
        # Build system prompt
        system = f"You are Sentience, an advanced AI running locally. Workspace: {os.getcwd()}. Use tools when needed."
        
        # Call AI
        resp = self.ai_client.chat([{"role": "system", "content": system}] + messages[-20:], tools or [])
        
        if "error" in resp:
            return resp
        
        # Extract response
        if "choices" in resp:
            msg = resp["choices"][0]["message"]
            content = msg.get("content", "")
            tool_calls = msg.get("tool_calls", [])
        elif "content" in resp:
            content = resp.get("content", [[{}]])[0].get("text", "")
            tool_calls = []
        else:
            content = str(resp)
            tool_calls = []
        
        # Save to history
        self.save_msg(conv_id, "user", message)
        self.save_msg(conv_id, "assistant", content)
        
        return {"content": content, "tool_calls": tool_calls}
    
    def set_provider(self, provider: str, model: str = "", api_key: str = ""):
        if api_key:
            set_key(provider, api_key)
        key = get_key(provider)
        m = model or PROVIDERS[provider]["models"][0]
        self.ai_client = AIClient(provider, m, key)
        return {"success": True, "provider": provider, "model": m}
    
    # ── File Operations ────────────────────────
    def read_file(self, path: str) -> Dict:
        try:
            p = Path(path)
            if p.exists():
                return {"success": True, "content": p.read_text(errors="replace")[:50000]}
            return {"success": False, "error": "File not found"}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def write_file(self, path: str, content: str) -> Dict:
        try:
            p = Path(path)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(content)
            return {"success": True, "path": str(p)}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    def list_dir(self, path: str = ".") -> Dict:
        try:
            p = Path(path)
            if not p.exists(): return {"success": False, "error": "Path not found"}
            items = [{"name": i.name, "type": "dir" if i.is_dir() else "file"} for i in sorted(p.iterdir())][:100]
            return {"success": True, "items": items}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    # ── Shell ─────────────────────────────────
    def run_command(self, cmd: str, cwd: str = ".") -> Dict:
        import subprocess
        try:
            r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=60, cwd=cwd)
            return {"success": True, "stdout": r.stdout[:10000], "stderr": r.stderr[:2000], "exit_code": r.returncode}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    # ── Browser ────────────────────────────────
    def browse_url(self, url: str) -> Dict:
        return navigate(url)
    
    def browse_screenshot(self, url: str, path: str = "") -> Dict:
        return screenshot(url, path)
    
    def browse_search(self, query: str, engine: str = "duckduckgo") -> Dict:
        return search(query, engine)
    
    # ── Skills ────────────────────────────────
    def run_skill(self, name: str, context: Dict = None) -> Dict:
        return execute_skill(name, context or {})
    
    def list_all_skills(self) -> List[Dict]:
        return list_skills()
    
    # ── Memory ────────────────────────────────
    def memorize(self, content: str) -> str:
        return self.memory.memorize(content)
    
    def recall(self, query: str) -> List[Dict]:
        return self.memory.recall(query)
    
    # ── Automations ───────────────────────────
    def create_automation(self, name: str, instruction: str, rrule: str) -> str:
        return self.scheduler.create(name, instruction, rrule)
    
    def list_automations(self) -> List[Dict]:
        return self.scheduler.list()
    
    # ── Compute Pool ─────────────────────────
    def pool_status(self) -> Dict:
        return self.pool.get_status()
    
    # ── Services ───────────────────────────────
    def service_status(self, name: str) -> Dict:
        svc = SERVICES.get(name)
        if not svc: return {"error": "Service not found"}
        return svc.get_status() if hasattr(svc, "get_status") else {"running": True}

zo = ZoClone()
