"""ZoClone Agent Manager - spawns parallel agents like Zo's orchestrator"""
import asyncio, aiohttp, os, json, threading
from concurrent.futures import ThreadPoolExecutor

AGENTS = []

class AgentManager:
    def __init__(self, api_token: str = ""):
        self.api_token = api_token or os.getenv("ZO_CLIENT_IDENTITY_TOKEN", "")
        self.model = "vercel:minimax/minimax-m2.7"
        self.executor = ThreadPoolExecutor(max_workers=10)
        self.active_agents = {}
    
    async def spawn(self, agent_id: str, prompt: str, callback=None):
        """Spawn a parallel agent like Zo's orchestrator"""
        if not self.api_token:
            return {"error": "No Zo API token"}
        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    "https://api.zo.computer/zo/ask",
                    headers={"authorization": self.api_token, "content-type": "application/json"},
                    json={"input": prompt, "model_name": self.model}
                ) as resp:
                    result = await resp.json()
                    output = result.get("output", "")
                    return {"agent_id": agent_id, "output": output}
        except Exception as e:
            return {"agent_id": agent_id, "error": str(e)}
    
    async def spawn_all(self, agents: list) -> list:
        """Spawn multiple agents in parallel"""
        results = await asyncio.gather(*[self.spawn(a["id"], a["prompt"]) for a in agents])
        return results
    
    def register_agent_type(self, name: str, handler: Callable):
        """Register a reusable agent type"""
        AGENTS.append({"name": name, "handler": handler})
    
    def list_agents(self) -> List[Dict]:
        return [{"id": a["id"], "name": a.get("name", ""), "type": a.get("type", "custom")}
                for a in self.active_agents.values()] + [{"name": "build-agent", "type": "build"}, {"name": "test-agent", "type": "test"}, {"name": "deploy-agent", "type": "deploy"}]

agent_manager = AgentManager()
