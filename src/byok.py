"""ZoClone BYOK - bring your own API keys"""
import os, json
from pathlib import Path

KEYS = {}
KEYS_FILE = Path.home() / ".zoclone" / "keys.json"

def load_keys():
    global KEYS
    if KEYS_FILE.exists():
        try:
            KEYS = json.loads(KEYS_FILE.read_text())
        except:
            KEYS = {}

def save_keys():
    KEYS_FILE.write_text(json.dumps(KEYS, indent=2))

def set_key(provider: str, api_key: str):
    KEYS[provider] = api_key
    save_keys()

def get_key(provider: str) -> Optional[str]:
    return KEYS.get(provider) or os.getenv(f"{provider.upper()}_API_KEY", "")

def list_providers() -> List[str]:
    return list(KEYS.keys())

def remove_key(provider: str):
    if provider in KEYS:
        del KEYS[provider]
        save_keys()

load_keys()
