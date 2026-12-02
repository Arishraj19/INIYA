"""Graph-based memory mapping for compact, token-efficient context retrieval."""

import re
from typing import Any

from database.db import add_memory_edge, get_memory_graph, list_memories, upsert_memory_node


def link_memory_relation(
    source_label: str,
    relation: str,
    target_label: str,
    *,
    source_kind: str = "entity",
    target_kind: str = "concept",
    summary: str = "",
) -> dict[str, Any]:
    """Create two nodes and a directed edge in the SQLite memory graph."""
    src_id = upsert_memory_node(source_label, kind=source_kind, summary=summary)
    tgt_id = upsert_memory_node(target_label, kind=target_kind)
    edge_id = add_memory_edge(src_id, relation, tgt_id)
    return {"edge_id": edge_id, "source_id": src_id, "target_id": tgt_id}


def index_memory_to_graph(content: str, category: str = "general") -> None:
    """Automatically extract compact keywords/relations from a saved memory note."""
    clean = content.strip()
    if not clean:
        return
    cat_id = upsert_memory_node(category or "general", kind="category")
    # Extract capitalized/code/path tokens or short key phrases as entity nodes
    tokens = re.findall(r"[A-Za-z0-9_./:-]{3,32}", clean)
    keywords = [t for t in dict.fromkeys(tokens) if len(t) >= 4][:4]
    if not keywords:
        node_id = upsert_memory_node(clean[:48], kind="fact", summary=clean)
        add_memory_edge(cat_id, "stores", node_id)
        return

    anchor_id = upsert_memory_node(keywords[0], kind="entity", summary=clean[:140])
    add_memory_edge(cat_id, "tracks", anchor_id)
    for kw in keywords[1:]:
        tgt_id = upsert_memory_node(kw, kind="concept")
        add_memory_edge(anchor_id, "links", tgt_id)


def query_memory_graph(query: str, max_tokens: int = 220) -> dict[str, Any]:
    """Retrieve only query-relevant graph triples within a strict token budget."""
    graph = get_memory_graph()
    raw_memories = list_memories(50)
    full_chars = sum(len(m.get("content", "")) for m in raw_memories)

    terms = {t.lower() for t in re.findall(r"[A-Za-z0-9_.-]{3,}", query)}
    scored_edges: list[tuple[int, str]] = []

    for edge in graph["edges"]:
        triple = f"{edge['source_label']} -[{edge['relation']}]-> {edge['target_label']}"
        lower_triple = triple.lower()
        score = sum(1 for term in terms if term in lower_triple)
        if score > 0 or not terms:
            scored_edges.append((score, triple))

    scored_edges.sort(key=lambda item: item[0], reverse=True)

    max_chars = max(120, max_tokens * 4)
    selected: list[str] = []
    used_chars = 0
    for _, triple in scored_edges:
        if used_chars + len(triple) + 2 > max_chars:
            break
        selected.append(triple)
        used_chars += len(triple) + 2

    # Fallback: include matching node summaries if no edges matched
    if not selected and graph["nodes"]:
        for node in graph["nodes"]:
            label = node["label"]
            if any(term in label.lower() or term in node.get("summary", "").lower() for term in terms):
                snippet = f"{label}: {node.get('summary', '')[:80]}".strip(": ")
                if used_chars + len(snippet) + 2 <= max_chars:
                    selected.append(snippet)
                    used_chars += len(snippet) + 2

    full_tokens = max(0, full_chars // 4)
    used_tokens = max(0, used_chars // 4)
    saved_tokens = max(0, full_tokens - used_tokens)

    return {
        "triples": selected,
        "full_memory_tokens": full_tokens,
        "graph_context_tokens": used_tokens,
        "tokens_saved": saved_tokens,
    }
