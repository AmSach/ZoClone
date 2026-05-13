"""ZoClone Browser - Playwright automation"""
from playwright.sync_api import sync_playwright
from pathlib import Path
import os

BROWSER = None

def get_browser(headless: bool = True):
    global BROWSER
    if BROWSER is None:
        pw = sync_playwright().start()
        BROWSER = pw.chromium.launch(headless=headless)
    return BROWSER

def navigate(url: str, headless: bool = True) -> Dict:
    try:
        browser = get_browser(headless)
        ctx = browser.new_context()
        page = ctx.new_page()
        page.goto(url, timeout=30000)
        return {"success": True, "title": page.title(), "url": page.url}
    except Exception as e:
        return {"success": False, "error": str(e)}

def click(selector: str, url: str = "") -> Dict:
    try:
        browser = get_browser()
        ctx = browser.new_context()
        page = ctx.new_page()
        if url:
            page.goto(url, timeout=30000)
        page.click(selector, timeout=10000)
        return {"success": True}
    except Exception as e:
        return {"success": False, "error": str(e)}

def screenshot(url: str, path: str = "", full: bool = True) -> Dict:
    try:
        browser = get_browser()
        ctx = browser.new_context(viewport={"width": 1920, "height": 1080})
        page = ctx.new_page()
        page.goto(url, timeout=30000)
        sleep(2)
        out_path = path or f"/tmp/screenshot_{int(time.time())}.png"
        page.screenshot(path=out_path, full_page=full)
        return {"success": True, "path": out_path}
    except Exception as e:
        return {"success": False, "error": str(e)}

def evaluate_js(url: str, js: str) -> Dict:
    try:
        browser = get_browser()
        ctx = browser.new_context()
        page = ctx.new_page()
        page.goto(url, timeout=30000)
        result = page.evaluate(js)
        return {"success": True, "result": result}
    except Exception as e:
        return {"success": False, "error": str(e)}

def search(query: str, engine: str = "duckduckgo") -> Dict:
    url = f"https://{engine}.com/?q={query.replace(' ', '+')}"
    return navigate(url)

from time import sleep
