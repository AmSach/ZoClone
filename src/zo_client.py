#!/usr/bin/env python3
"""
ZoClone AI Client - BYOK support for Groq, OpenAI, Anthropic, Ollama, Custom
"""
import os, json, requests
from typing import List, Dict, Optional

PROVIDERS = {
    "groq": {"name": "Groq", "base_url": "https://api.groq.com/openai/v1",
             "models": ["llama-3.3-70b-versatile", "llama-3.1-70b-versatile",
                       "mixtral-8x7b-32768", "llama-3.2-90b-vision-preview"]},
    "openai": {"name": "OpenAI", "base_url": "https://api.openai.com/v1",
               "models": ["gpt-4o", "gpt-4o-mini", "gpt-4-turbo", "gpt-3.5-turbo"]},
    "anthropic": {"name": "Anthropic", "base_url": "https://api.anthropic.com/v1",
                  "models": ["claude-3-5-sonnet-20241022", "claude-3-opus-20240229",
                            "claude-3-haiku-20240307"]},
    "ollama": {"name": "Ollama (Local)", "base_url": os.getenv("OLLAMA_HOST", "http://localhost:11434/v1"),
               "models": ["llama3.2", "llama3.1", "codellama", "mistral", "qwen2.5"]},
    "custom": {"name": "Custom Endpoint", "base_url": "", "models": ["custom"]},
}

_ai_client = None

class AIClient:
    def __init__(self, provider="groq", model=None, api_key="", base_url=""):
        self.provider = provider
        self.model = model or PROVIDERS[provider]["models"][0]
        self.api_key = api_key or os.getenv(f"{provider.upper()}_API_KEY", "")
        cfg = PROVIDERS.get(provider, PROVIDERS["groq"])
        self.base_url = base_url or cfg["base_url"]

    def _headers(self) -> Dict:
        h = {"Content-Type": "application/json"}
        if self.provider == "anthropic":
            h["x-api-key"] = self.api_key
            h["anthropic-version"] = "2023-06-01"
        elif self.api_key:
            h["Authorization"] = f"Bearer {self.api_key}"
        return h

    def chat(self, messages: List[Dict], tools: List[Dict] = None,
             stream: bool = False, on_token=None) -> Dict:
        if self.provider == "anthropic":
            return self._chat_anthropic(messages, tools)
        return self._chat_openai(messages, tools, stream, on_token)

    def _chat_openai(self, messages, tools, stream, on_token) -> Dict:
        payload = {"model": self.model, "messages": messages,
                   "max_tokens": 4096, "temperature": 0.7}
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"
        try:
            resp = requests.post(f"{self.base_url}/chat/completions",
                                  headers=self._headers(), json=payload, timeout=60)
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            return {"error": str(e)}

    def _chat_anthropic(self, messages, tools) -> Dict:
        anthropic_msgs = [m for m in messages if m.get("role") != "system"]
        system_msg = next((m["content"] for m in messages if m.get("role") == "system"), None)
        payload = {"model": self.model, "messages": anthropic_msgs,
                   "max_tokens": 4096}
        if system_msg:
            payload["system"] = system_msg
        if tools:
            payload["tools"] = tools
        try:
            resp = requests.post(f"{self.base_url}/messages",
                                  headers=self._headers(), json=payload, timeout=60)
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            return {"error": str(e)}

    def get_models(self) -> List[str]:
        return PROVIDERS.get(self.provider, {}).get("models", [])

def get_ai_client() -> AIClient:
    global _ai_client
    if _ai_client is None:
        _ai_client = AIClient()
    return _ai_client

def set_ai_client(provider: str, model: str, api_key: str, base_url: str = ""):
    global _ai_client
    _ai_client = AIClient(provider, model, api_key, base_url)
    return _ai_client