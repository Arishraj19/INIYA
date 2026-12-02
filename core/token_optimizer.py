"""Cross-model token usage estimator and prompt context optimizer."""

from typing import Any, Optional


def estimate_tokens(text: str) -> int:
    """Approximate token count (~4 characters per token)."""
    if not text:
        return 0
    return max(1, (len(text) + 3) // 4)


def optimize_coworker_context(
    goal: str,
    *,
    workflow: str = "coworker",
    analysis: Optional[dict[str, Any]] = None,
    raw_memories: Optional[list[dict[str, Any]]] = None,
    graph_context: Optional[dict[str, Any]] = None,
    matched_skills: Optional[list[dict[str, Any]]] = None,
    history: Optional[list[dict[str, str]]] = None,
    token_budget: int = 1800,
) -> dict[str, Any]:
    """
    Build a compact, high-signal message list for any AI model (local or cloud),
    reporting estimated token usage and savings compared to unoptimized raw dumps.
    """
    # Baseline estimate: unoptimized prompt with full raw memories, full analysis dump, full history, and skills
    baseline_parts = [goal]
    if raw_memories:
        baseline_parts.extend(str(m.get("content", "")) for m in raw_memories)
    if analysis:
        baseline_parts.append(str(analysis))
    if history:
        baseline_parts.extend(str(m.get("content", "")) for m in history)
    if matched_skills:
        baseline_parts.extend(str(sk.get("body", "")) for sk in matched_skills)
    baseline_tokens = sum(estimate_tokens(p) for p in baseline_parts) + 45

    system_lines = [
        "You are INIYA, an AI engineering coworker operating via EXPLORE -> PLAN -> ACT -> VERIFY.",
        "Be concise, propose exact paths/diffs, and state verification steps.",
        "When creating or modifying a file, output a fenced code block tagged as ```lang:relative/path (for example ```python:app.py) ONLY with complete working code—never emit placeholder stubs or section tags with a file path.",
        f"Workflow: {workflow}.",
    ]

    # Attach compact graph triples (token-efficient) instead of dumping all memories
    triples = (graph_context or {}).get("triples") or []
    if triples:
        system_lines.append("Graph Memory: " + " | ".join(triples[:8]))

    # Compact workspace summary (omit full recursive file tree to save tokens)
    if analysis:
        stacks = ", ".join(analysis.get("detected_stacks", [])) or "Unknown"
        entries = ", ".join(analysis.get("entrypoints", [])[:6]) or "None"
        findings = "; ".join(f["title"] for f in analysis.get("findings", [])[:4]) or "None"
        links = "; ".join(analysis.get("interconnections", [])[:6]) or "None"
        system_lines.append(
            f"Workspace: {analysis.get('workspace')} | Stacks: {stacks} | "
            f"Files: {analysis.get('total_files')} | Entrypoints: {entries} | "
            f"Connections: {links} | Findings: {findings}"
        )

    # Attach matched built-in / Claude skills concisely
    if matched_skills:
        skill_blocks = []
        for sk in matched_skills[:3]:
            skill_blocks.append(f"[Skill {sk['command']}] {sk['description']}\n{sk['body'][:600]}")
        system_lines.append("\n".join(skill_blocks))

    system_prompt = "\n".join(system_lines)
    messages: list[dict[str, str]] = [{"role": "system", "content": system_prompt}]

    # Sliding window of last 4 conversation turns trimmed to stay inside token budget
    if history:
        char_cap = max(400, (token_budget // 2) * 4)
        used = 0
        window: list[dict[str, str]] = []
        for msg in reversed(history[-6:]):
            role = msg.get("role", "user")
            content = str(msg.get("content", ""))[:800]
            if role in ("user", "assistant") and used + len(content) <= char_cap:
                window.append({"role": role, "content": content})
                used += len(content)
        messages.extend(reversed(window))

    messages.append({"role": "user", "content": goal})

    optimized_tokens = sum(estimate_tokens(m["content"]) for m in messages)
    saved_tokens = max(0, baseline_tokens - optimized_tokens)

    return {
        "messages": messages,
        "token_stats": {
            "baseline_tokens": baseline_tokens,
            "optimized_tokens": optimized_tokens,
            "saved_tokens": saved_tokens,
            "token_budget": token_budget,
        },
    }
