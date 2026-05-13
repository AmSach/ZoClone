"""ZoClone Skills - modular skill system like Zo's agent skills"""
import os, json, re, importlib.util, traceback
from pathlib import Path
from typing import Dict, List, Callable, Any

SKILL_DIR = Path(__file__).parent.parent / "skills"
SKILLS = {}

@dataclass
class Skill:
    name: str
    description: str
    triggers: List[str]
    handler: Callable
    enabled: bool = True

def load_skill(name: str, path: Path) -> Skill:
    """Load a skill from its SKILL.md"""
    if not path.exists():
        return None
    try:
        md_content = path.read_text()
        # Parse frontmatter
        frontmatter = {}
        if md_content.startswith("---"):
            end = md_content.find("---", 3)
            if end > 0:
                fm_text = md_content[3:end].strip()
                for line in fm_text.split("\n"):
                    if ":" in line:
                        k, v = line.split(":", 1)
                        frontmatter[k.strip()] = v.strip()
        desc = frontmatter.get("description", "")
        triggers = [t.strip() for t in frontmatter.get("triggers", "").split(",")]
        # Find corresponding Python file
        py_file = path.parent / "scripts" / f"{name}.py"
        if not py_file.exists():
            py_file = path.parent / f"{name}.py"
        if py_file.exists():
            spec = importlib.util.spec_from_file_location(name, py_file)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            handler = getattr(module, "run", getattr(module, "execute", None))
            if handler:
                skill = Skill(name=name, description=desc, triggers=triggers, handler=handler)
                return skill
    except Exception:
        traceback.print_exc()
    return None

def load_all_skills():
    """Auto-discover and load all skills"""
    global SKILLS
    SKILLS = {}
    if not SKILL_DIR.exists():
        return
    for item in SKILL_DIR.iterdir():
        if item.is_dir() and (item / "SKILL.md").exists():
            skill = load_skill(item.name, item / "SKILL.md")
            if skill:
                SKILLS[skill.name] = skill

def execute_skill(name: str, context: Dict[str, Any]) -> Dict:
    if name not in SKILLS:
        return {"success": False, "error": f"Skill '{name}' not found"}
    skill = SKILLS[name]
    try:
        result = skill.handler(context)
        return {"success": True, "result": result}
    except Exception as e:
        return {"success": False, "error": str(e)}

def list_skills() -> List[Dict]:
    return [{"name": s.name, "description": s.description, "triggers": s.triggers, "enabled": s.enabled} for s in SKILLS.values()]

def register_skill(name: str, description: str, triggers: List[str], handler: Callable):
    SKILLS[name] = Skill(name=name, description=description, triggers=triggers, handler=handler)

load_all_skills()
