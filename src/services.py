"""ZoClone Services - local hosting like Zo's zo.space"""
import os, json, asyncio, hashlib
from pathlib import Path
from typing import Dict, Optional, Callable

SERVICES = {}

class HostingService:
    """Local web hosting like zo.space"""
    def __init__(self, host: str = "localhost", port: int = 8080):
        self.host = host
        self.port = port
        self.routes = {}
        self.static_dir = Path.home() / ".zoclone" / "public"
        self.static_dir.mkdir(parents=True, exist_ok=True)
    
    def route(self, path: str, method: str = "GET"):
        def decorator(func: Callable):
            self.routes[f"{method}:{path}"] = func
            return func
        return decorator
    
    def add_route(self, path: str, handler: Callable, method: str = "GET"):
        self.routes[f"{method}:{path}"] = handler
    
    def list_routes(self) -> List[str]:
        return list(self.routes.keys())
    
    def get_status(self) -> Dict:
        return {"host": self.host, "port": self.port, "routes": len(self.routes)}

hosting = HostingService()

def register_service(name: str, handler: Any):
    SERVICES[name] = handler

def list_services() -> List[Dict]:
    return [{"name": n, "type": type(SERVICES[n]).__name__} for n in SERVICES]

# Register hosting as a service
SERVICES["hosting"] = hosting
SERVICES["compute_pool"] = __import__("compute_pool", fromlist=["pool"]).pool
