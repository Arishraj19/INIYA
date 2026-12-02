"""Coworker project folder analyzer, file diff/apply tools, and prompt composer."""

import difflib
import re
import shutil
import subprocess
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

DEFAULT_IGNORED_DIRS = {
    ".git",
    ".venv",
    "node_modules",
    "__pycache__",
    "target",
    "dist",
    "build",
    "storage",
}

MAX_FILES_SCAN = 2000


def _build_tree(
    directory: Path,
    ignored_dirs: set[str],
    depth: int = 0,
    max_depth: int = 3,
    max_children: int = 40,
) -> list[dict[str, Any]]:
    if depth > max_depth or not directory.is_dir():
        return []

    nodes: list[dict[str, Any]] = []
    try:
        entries = sorted(directory.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))
    except OSError:
        return []

    for entry in entries[:max_children]:
        if entry.is_dir() and entry.name in ignored_dirs:
            continue
        node: dict[str, Any] = {
            "name": entry.name,
            "path": str(entry),
            "type": "dir" if entry.is_dir() else "file",
        }
        if entry.is_dir() and depth < max_depth:
            node["children"] = _build_tree(entry, ignored_dirs, depth + 1, max_depth, max_children)
        nodes.append(node)
    return nodes


def analyze_project_folder(
    folder_path: str | Path,
    ignored_dirs: Optional[list[str]] = None,
) -> dict[str, Any]:
    """Inspect a project directory for stacks, structure, entrypoints, and hygiene issues."""
    root = Path(folder_path).expanduser().resolve()
    if not root.exists() or not root.is_dir():
        raise FileNotFoundError(f"Project folder does not exist: {root}")

    ignored = set(ignored_dirs) if ignored_dirs is not None else set(DEFAULT_IGNORED_DIRS)

    ext_counts: Counter[str] = Counter()
    total_files = 0
    total_bytes = 0
    filenames: set[str] = set()
    rel_files: list[str] = []

    stack = [root]
    while stack and total_files < MAX_FILES_SCAN:
        current = stack.pop()
        try:
            entries = list(current.iterdir())
        except OSError:
            continue
        for entry in entries:
            if entry.is_dir():
                if entry.name not in ignored:
                    stack.append(entry)
            elif entry.is_file():
                total_files += 1
                filenames.add(entry.name)
                rel = entry.relative_to(root).as_posix()
                rel_files.append(rel)
                ext = entry.suffix.lower() or "<no-ext>"
                ext_counts[ext] += 1
                try:
                    total_bytes += entry.stat().st_size
                except OSError:
                    pass
                if total_files >= MAX_FILES_SCAN:
                    break

    detected_stacks: list[str] = []
    if ext_counts[".py"] > 0 or "pyproject.toml" in filenames or "requirements.txt" in filenames:
        detected_stacks.append("Python")
    if "package.json" in filenames or ext_counts[".ts"] > 0 or ext_counts[".tsx"] > 0:
        detected_stacks.append("Node / TypeScript")
    if "Cargo.toml" in filenames or ext_counts[".rs"] > 0:
        detected_stacks.append("Rust / Tauri")
    if ext_counts[".db"] > 0 or "database/db.py" in rel_files:
        detected_stacks.append("SQLite")

    findings: list[dict[str, str]] = []
    if ".gitignore" not in filenames:
        findings.append({
            "severity": "warning",
            "title": "Missing .gitignore",
            "detail": "Add a .gitignore to prevent committing secrets, caches, or build artifacts.",
        })
    if any(name in filenames for name in ("key.txt", ".env")) and ".gitignore" in filenames:
        findings.append({
            "severity": "info",
            "title": "Local secret file present",
            "detail": "Verify key.txt/.env remains excluded from version control and logs.",
        })
    backup_files = [f for f in rel_files if "backup" in f.lower() and f.endswith(".py")]
    if backup_files:
        findings.append({
            "severity": "warning",
            "title": "Backup Python files inside source tree",
            "detail": f"Found {len(backup_files)} backup script(s): {', '.join(backup_files[:5])}",
        })
    if not any(f.startswith("tests/") or "test_" in f for f in rel_files):
        findings.append({
            "severity": "info",
            "title": "No automated tests detected",
            "detail": "Add a tests/ folder with smoke or unit tests for safer coworker refactoring.",
        })

    entrypoints = [
        candidate
        for candidate in (
            "iniya_desktop.py",
            "app.py",
            "agent.py",
            "main.py",
            "backend/server.py",
            "desktop/package.json",
            "run_iniya_desktop.bat",
            "run_mycloudagent.bat",
        )
        if candidate in rel_files
    ]

    interconnections = build_file_interconnections(root, rel_files)

    return {
        "workspace": str(root),
        "total_files": total_files,
        "truncated": total_files >= MAX_FILES_SCAN,
        "total_bytes": total_bytes,
        "detected_stacks": detected_stacks,
        "extensions": dict(ext_counts.most_common(12)),
        "entrypoints": entrypoints,
        "interconnections": interconnections,
        "findings": findings,
        "tree": _build_tree(root, ignored),
    }


def build_file_interconnections(root: Path, rel_files: list[str], max_files: int = 40) -> list[str]:
    """Map local import/module connections between project files."""
    rel_set = set(rel_files)
    connections: list[str] = []

    for rel in rel_files[:max_files]:
        if not rel.endswith((".py", ".ts", ".tsx", ".js", ".jsx")):
            continue
        file_path = root / rel
        try:
            text = file_path.read_text(encoding="utf-8", errors="replace")[:8000]
        except OSError:
            continue

        targets: list[str] = []
        if rel.endswith(".py"):
            for mod in re.findall(r"^\s*(?:from|import)\s+([A-Za-z0-9_.]+)", text, re.MULTILINE):
                mod_path = mod.replace(".", "/")
                for cand in (f"{mod_path}.py", f"{mod_path}/__init__.py"):
                    if cand in rel_set and cand != rel and cand not in targets:
                        targets.append(cand)
        else:
            parent = Path(rel).parent
            for imp in re.findall(r"""from\s+["'](\.[^"']+)["']""", text):
                joined = (parent / imp).as_posix()
                for ext in ("", ".ts", ".tsx", ".js", ".jsx", "/index.ts", "/index.tsx"):
                    cand = Path(joined + ext).as_posix()
                    if cand in rel_set and cand != rel and cand not in targets:
                        targets.append(cand)

        if targets:
            connections.append(f"{rel} -> {', '.join(targets[:5])}")

    return connections[:20]


def _is_valid_edit_path(candidate: str) -> bool:
    """Require a relative file path with an extension or directory separator (ignores section tags like EXPLORE)."""
    if not candidate or any(ch in candidate for ch in ("*", "?", "<", ">", "|")):
        return False
    p = Path(candidate)
    if p.is_absolute():
        return False
    return bool(p.suffix) or ("/" in candidate) or ("\\" in candidate)


def extract_proposed_edits(reply_text: str) -> list[dict[str, str]]:
    """Parse `lang:path` or `FILE: path` fenced code blocks from AI replies."""
    edits: list[dict[str, str]] = []
    seen_paths: set[str] = set()

    # Pattern 1: ```python:path/to/file.py
    pattern_colon = re.compile(r"```([A-Za-z0-9_+-]+):([^\r\n`]+)\r?\n(.*?)```", re.DOTALL)
    for lang, raw_path, content in pattern_colon.findall(reply_text):
        clean_path = raw_path.strip().strip("`\"'")
        if _is_valid_edit_path(clean_path) and clean_path not in seen_paths:
            seen_paths.add(clean_path)
            edits.append({"path": clean_path, "language": lang.strip(), "content": content})

    # Pattern 2: FILE: path/to/file.py\n```lang\n...```
    pattern_file = re.compile(
        r"(?:^|\n)(?:FILE|Path):\s*`?([^\r\n`]+)`?\s*\r?\n```([A-Za-z0-9_+-]*)\r?\n(.*?)```",
        re.DOTALL | re.IGNORECASE,
    )
    for raw_path, lang, content in pattern_file.findall(reply_text):
        clean_path = raw_path.strip().strip("`\"'")
        if _is_valid_edit_path(clean_path) and clean_path not in seen_paths:
            seen_paths.add(clean_path)
            edits.append({"path": clean_path, "language": lang.strip() or "text", "content": content})

    return edits


def build_coworker_messages(
    goal: str,
    *,
    workflow: str = "coworker",
    analysis: Optional[dict[str, Any]] = None,
    memories: Optional[list[dict[str, Any]]] = None,
) -> list[dict[str, str]]:
    """Build structured messages for project analysis, restructuring, or idea-to-app workflows."""
    system_prompt = (
        "You are INIYA, an engineering coworker operating via EXPLORE -> PLAN -> ACT -> VERIFY. "
        "Propose concrete file paths, clean modular structure, diffs/code blocks as artifacts, "
        "and explicit verification commands. Never invent files that were not observed."
    )
    context_lines = [f"Workflow: {workflow}"]
    if memories:
        mem_items = "; ".join(str(m.get("content", "")) for m in memories[:10] if m.get("content"))
        if mem_items:
            context_lines.append(f"Saved User Memory: {mem_items}")
    if analysis:
        context_lines.append(
            f"Workspace: {analysis.get('workspace')} | Stacks: {', '.join(analysis.get('detected_stacks', [])) or 'Unknown'} "
            f"| Files: {analysis.get('total_files')} | Entrypoints: {', '.join(analysis.get('entrypoints', []))}"
        )
        if analysis.get("findings"):
            findings_str = "; ".join(f"[{f['severity']}] {f['title']}" for f in analysis["findings"])
            context_lines.append(f"Findings: {findings_str}")

    return [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": "\n".join(context_lines) + f"\n\nGoal:\n{goal}"},
    ]


def _resolve_safe_path(workspace_root: str | Path, relative_path: str) -> Path:
    """Resolve a path strictly inside `workspace_root`, blocking directory traversal."""
    root = Path(workspace_root).expanduser().resolve()
    target = (root / relative_path).resolve()
    try:
        target.relative_to(root)
    except ValueError as exc:
        raise PermissionError(f"Path escapes workspace root: {relative_path}") from exc
    return target


def read_workspace_file(workspace_root: str | Path, relative_path: str, max_chars: int = 50000) -> dict[str, Any]:
    """Read a UTF-8 text file safely inside the workspace."""
    target = _resolve_safe_path(workspace_root, relative_path)
    if not target.is_file():
        raise FileNotFoundError(f"File not found: {relative_path}")
    text = target.read_text(encoding="utf-8", errors="replace")
    truncated = len(text) > max_chars
    return {
        "path": relative_path,
        "content": text[:max_chars],
        "truncated": truncated,
    }


def preview_file_diff(workspace_root: str | Path, relative_path: str, new_content: str) -> dict[str, Any]:
    """Generate a unified diff against the existing file (or empty if creating new)."""
    target = _resolve_safe_path(workspace_root, relative_path)
    exists = target.is_file()
    old_content = target.read_text(encoding="utf-8", errors="replace") if exists else ""
    diff_lines = list(
        difflib.unified_diff(
            old_content.splitlines(keepends=True),
            new_content.splitlines(keepends=True),
            fromfile=f"a/{relative_path}" if exists else "/dev/null",
            tofile=f"b/{relative_path}",
        )
    )
    return {
        "path": relative_path,
        "exists": exists,
        "has_changes": bool(diff_lines),
        "diff": "".join(diff_lines),
    }


def apply_file_change(
    workspace_root: str | Path,
    relative_path: str,
    new_content: str,
    backup_dir: Optional[str | Path] = None,
) -> dict[str, Any]:
    """Safely write a file inside the workspace, backing up any existing version first."""
    root = Path(workspace_root).expanduser().resolve()
    target = _resolve_safe_path(root, relative_path)
    backup_path: Optional[str] = None

    if target.is_file():
        existing_size = target.stat().st_size
        stripped_lines = [
            ln.strip()
            for ln in new_content.splitlines()
            if ln.strip() and not ln.strip().startswith("#")
        ]
        if existing_size > 200 and not stripped_lines:
            raise ValueError(f"Refusing to overwrite {relative_path} with a comment-only placeholder.")
        b_dir = Path(backup_dir) if backup_dir else (root / "storage" / "backups")
        b_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        dest = b_dir / f"{stamp}_{target.name}.bak"
        shutil.copy2(target, dest)
        backup_path = str(dest)

    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(new_content, encoding="utf-8")
    return {
        "path": relative_path,
        "written": True,
        "backup_path": backup_path,
    }


def run_workspace_verification(workspace_root: str | Path) -> dict[str, Any]:
    """Run safe syntax and unit test verification inside the workspace."""
    root = Path(workspace_root).expanduser().resolve()
    results: list[dict[str, Any]] = []

    checks = [
        (
            "compileall",
            [
                sys.executable,
                "-m",
                "compileall",
                "-q",
                "-x",
                r"(\.git|\.venv|node_modules|storage|target|dist|build)",
                ".",
            ],
        ),
    ]
    if (root / "tests").is_dir():
        checks.append(("unittest", [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"]))

    all_passed = True
    for name, cmd in checks:
        proc = subprocess.run(cmd, cwd=str(root), capture_output=True, text=True, timeout=60)
        passed = proc.returncode == 0
        if not passed:
            all_passed = False
        results.append({
            "check": name,
            "returncode": proc.returncode,
            "passed": passed,
            "output": (proc.stdout + proc.stderr).strip()[:4000],
        })

    return {"passed": all_passed, "checks": results}


def launch_workspace_app(workspace_root: str | Path, entry: Optional[str] = None) -> dict[str, Any]:
    """Launch an application entrypoint inside the workspace in its own process."""
    root = Path(workspace_root).expanduser().resolve()
    if not root.is_dir():
        raise FileNotFoundError(f"Workspace not found: {root}")

    selected = (entry or "").strip()
    if not selected:
        for candidate in ("iniya_desktop.py", "app.py", "main.py", "agent.py", "run_iniya_desktop.bat", "run_mycloudagent.bat"):
            if (root / candidate).is_file():
                selected = candidate
                break
    if not selected:
        raise FileNotFoundError("No runnable entrypoint found in workspace.")

    target = _resolve_safe_path(root, selected)
    if not target.is_file():
        raise FileNotFoundError(f"Entrypoint not found: {selected}")

    if target.suffix.lower() == ".py":
        cmd = [sys.executable, str(target)]
    elif target.suffix.lower() in (".bat", ".cmd"):
        cmd = ["cmd.exe", "/c", str(target)]
    else:
        raise ValueError(f"Unsupported launch target type: {target.suffix}")

    creation_flags = getattr(subprocess, "CREATE_NEW_CONSOLE", 0)
    proc = subprocess.Popen(cmd, cwd=str(root), creationflags=creation_flags)
    return {"launched": selected, "pid": proc.pid, "command": " ".join(cmd)}
