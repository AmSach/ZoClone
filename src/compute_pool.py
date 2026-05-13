"""ZoClone Compute Pool - distributed compute like BitTorrent"""
import sqlite3, threading, time, asyncio, hashlib
from pathlib import Path
from typing import Dict, List, Optional

JOBS = {}
NODES = {}

class ComputePool:
    def __init__(self, db_path: str = ""):
        self.pool_id = hashlib.sha256(str(time.time()).encode()).hexdigest()[:16]
        self.jobs = {}  # job_id -> Job
        self.nodes = {}  # node_id -> Node
        self.lock = threading.Lock()
    
    def register_node(self, name: str, gpu_tier: str = "cpu", cpu_cores: int = 4, ram_gb: int = 8, owner_id: str = "") -> str:
        node_id = hashlib.sha256(f"{name}{time.time()}".encode()).hexdigest()[:16]
        with self.lock:
            self.nodes[node_id] = {"id": node_id, "name": name, "gpu_tier": gpu_tier, "cpu_cores": cpu_cores, "ram_gb": ram_gb, "owner_id": owner_id, "status": "online", "last_heartbeat": time.time()}
        return node_id
    
    def heartbeat(self, node_id: str) -> bool:
        with self.lock:
            if node_id in self.nodes:
                self.nodes[node_id]["last_heartbeat"] = time.time()
                return True
        return False
    
    def submit_job(self, job_type: str, script: str = "", slices: int = 1, submitter_id: str = "", priority: int = 0) -> str:
        job_id = hashlib.sha256(f"{job_type}{time.time()}".encode()).hexdigest()[:16]
        with self.lock:
            self.jobs[job_id] = {"id": job_id, "type": job_type, "status": "pending", "script": script, "slices": slices, "submitter_id": submitter_id, "assigned_node": None, "priority": priority, "created_at": time.time()}
        return job_id
    
    def assign_job(self, node_id: str) -> Optional[Dict]:
        with self.lock:
            pending = [j for j in self.jobs.values() if j["status"] == "pending"]
            if not pending:
                return None
            # Sort by priority descending
            pending.sort(key=lambda x: -x["priority"])
            job = pending[0]
            job["status"] = "assigned"
            job["assigned_node"] = node_id
            if node_id in self.nodes:
                self.nodes[node_id]["status"] = "busy"
            return job
    
    def complete_job(self, job_id: str, result_cid: str = "", error: str = "") -> bool:
        with self.lock:
            if job_id not in self.jobs:
                return False
            job = self.jobs[job_id]
            job["status"] = "failed" if error else "completed"
            job["result_cid"] = result_cid
            job["error"] = error
            job["completed_at"] = time.time()
            if job["assigned_node"] in self.nodes:
                self.nodes[job["assigned_node"]]["status"] = "online"
        return True
    
    def get_status(self) -> Dict:
        return {"pool_id": self.pool_id, "nodes": len(self.nodes), "jobs": len(self.jobs), "pending": sum(1 for j in self.jobs.values() if j["status"] == "pending")}

pool = ComputePool()
