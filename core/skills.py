"""Claude-compatible Markdown skill loader and slash-command matcher."""

import re
from pathlib import Path
from typing import Any, Optional

from core.config import PROJECT_ROOT

SKILLS_DIR = PROJECT_ROOT / "skills"


def _parse_frontmatter(raw: str) -> tuple[dict[str, Any], str]:
    match = re.match(r"^---\s*\n(.*?)\n---\s*\n?(.*)$", raw, re.DOTALL)
    if not match:
        return {}, raw.strip()

    meta: dict[str, Any] = {}
    for line in match.group(1).splitlines():
        if ":" not in line:
            continue
        key, val = line.split(":", 1)
        key = key.strip()
        val = val.strip()
        if val.startswith("[") and val.endswith("]"):
            items = [x.strip().strip("\"'") for x in val[1:-1].split(",") if x.strip()]
            meta[key] = items
        else:
            meta[key] = val.strip("\"'")
    return meta, match.group(2).strip()


def load_skills(skills_dir: Path = SKILLS_DIR) -> list[dict[str, Any]]:
    """Discover both `skills/*.md` and Claude-style `skills/*/SKILL.md` files."""
    if not skills_dir.is_dir():
        return []

    candidates: list[Path] = sorted(skills_dir.glob("*.md"))
    for sub in sorted(skills_dir.iterdir()):
        if sub.is_dir() and (sub / "SKILL.md").is_file():
            candidates.append(sub / "SKILL.md")

    skills: list[dict[str, Any]] = []
    for path in candidates:
        raw = path.read_text(encoding="utf-8", errors="replace")
        meta, body = _parse_frontmatter(raw)
        name = str(meta.get("name") or (path.parent.name if path.name == "SKILL.md" else path.stem))
        command = str(meta.get("command") or f"/{name}")
        triggers = meta.get("triggers")
        if not isinstance(triggers, list):
            triggers = [command]
        skills.append({
            "name": name,
            "command": command,
            "description": str(meta.get("description", "")),
            "triggers": [str(t).lower() for t in triggers],
            "body": body,
            "path": str(path),
        })
    return skills


def match_skills_for_prompt(
    prompt: str,
    explicit_names: Optional[list[str]] = None,
    skills_dir: Path = SKILLS_DIR,
) -> list[dict[str, Any]]:
    """Return skills triggered by slash commands/keywords in `prompt` or explicitly attached."""
    all_skills = load_skills(skills_dir)
    lowered = prompt.lower()
    explicit = {n.lower() for n in (explicit_names or [])}
    matched: list[dict[str, Any]] = []

    for skill in all_skills:
        if skill["name"].lower() in explicit or skill["command"].lower() in lowered:
            matched.append(skill)
            continue
        if any(t in lowered for t in skill["triggers"]):
            matched.append(skill)
    return matched


def save_custom_skill(
    name: str,
    description: str,
    instructions: str,
    command: Optional[str] = None,
    skills_dir: Path = SKILLS_DIR,
) -> dict[str, Any]:
    """Create or update a Claude-compatible `.md` skill file."""
    slug = re.sub(r"[^a-z0-9_-]+", "-", name.strip().lower()).strip("-")
    if not slug:
        raise ValueError("Valid skill name is required.")
    cmd = command.strip() if command else f"/{slug}"
    if not cmd.startswith("/"):
        cmd = f"/{cmd}"
    skills_dir.mkdir(parents=True, exist_ok=True)
    target = skills_dir / f"{slug}.md"
    content = (
        f"---\n"
        f"name: {slug}\n"
        f"command: {cmd}\n"
        f"description: {description.strip()}\n"
        f"triggers: [\"{cmd}\"]\n"
        f"---\n\n"
        f"{instructions.strip()}\n"
    )
    target.write_text(content, encoding="utf-8")
    return {"name": slug, "command": cmd, "path": str(target)}
