import { useState } from "react";
import {
  BookOpen,
  Brain,
  Cpu,
  Download,
  KeyRound,
  Network,
  Palette,
  Plus,
  RefreshCw,
  Settings,
  Sparkles,
  Trash2,
  X,
} from "lucide-react";
import { McpServerInfo } from "../api";
import {
  ExecutionMode,
  MemoryGraphData,
  MemoryItem,
  ProviderStatus,
  SkillInfo,
  ThemeName,
} from "../types";

const THEMES: { id: ThemeName; label: string; desc: string }[] = [
  { id: "dark", label: "Dark", desc: "Warm charcoal" },
  { id: "light", label: "Light", desc: "Warm ivory" },
  { id: "modern", label: "Modern", desc: "Midnight indigo" },
  { id: "classic", label: "Classic", desc: "Crisp studio" },
];

export function MemoryModal({
  open,
  onClose,
  memories,
  graph,
  onAdd,
  onDelete,
  onAddRelation,
  onDeleteNode,
}: {
  open: boolean;
  onClose: () => void;
  memories: MemoryItem[];
  graph: MemoryGraphData;
  onAdd: (content: string, category: string) => Promise<void>;
  onDelete: (id: number) => Promise<void>;
  onAddRelation: (source: string, relation: string, target: string) => Promise<void>;
  onDeleteNode: (nodeId: number) => Promise<void>;
}) {
  const [tab, setTab] = useState<"graph" | "list">("graph");
  const [text, setText] = useState("");
  const [category, setCategory] = useState("project");
  const [src, setSrc] = useState("");
  const [rel, setRel] = useState("uses");
  const [tgt, setTgt] = useState("");

  if (!open) return null;

  async function submitMemory() {
    const trimmed = text.trim();
    if (!trimmed) return;
    await onAdd(trimmed, category);
    setText("");
  }

  async function submitEdge() {
    if (!src.trim() || !tgt.trim()) return;
    await onAddRelation(src.trim(), rel.trim() || "relates_to", tgt.trim());
    setSrc("");
    setTgt("");
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4">
      <div
        className="flex max-h-[85vh] w-full max-w-2xl flex-col rounded-2xl border border-[var(--border-strong)] bg-[var(--bg-app)] p-5 text-[var(--text-primary)]"
        style={{ boxShadow: "var(--shadow-card)" }}
      >
        <div className="mb-3 flex items-center justify-between">
          <div className="flex items-center gap-2 font-semibold">
            <Brain className="h-4 w-4 text-[var(--accent)]" />
            Memory & Knowledge Graph
          </div>
          <button
            onClick={onClose}
            className="rounded-lg bg-transparent p-1 text-[var(--text-muted)] hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)]"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="mb-3 flex gap-2 border-b border-[var(--border-subtle)] pb-2 text-xs">
          <button
            onClick={() => setTab("graph")}
            className="flex items-center gap-1.5 rounded-lg px-3 py-1.5 font-medium"
            style={{
              backgroundColor: tab === "graph" ? "var(--accent)" : "var(--bg-surface)",
              color: tab === "graph" ? "var(--accent-fg)" : "var(--text-secondary)",
            }}
          >
            <Network className="h-3.5 w-3.5" />
            Graph Map ({graph.nodes.length} nodes · {graph.edges.length} links)
          </button>
          <button
            onClick={() => setTab("list")}
            className="rounded-lg px-3 py-1.5 font-medium"
            style={{
              backgroundColor: tab === "list" ? "var(--accent)" : "var(--bg-surface)",
              color: tab === "list" ? "var(--accent-fg)" : "var(--text-secondary)",
            }}
          >
            Notes ({memories.length})
          </button>
        </div>

        {tab === "graph" ? (
          <div className="flex flex-1 flex-col overflow-hidden text-xs">
            <p className="mb-2 text-[var(--text-secondary)]">
              Graph memory stores compact Entity → Relation → Target triples so only matching context is sent to AI models, reducing token usage.
            </p>
            <div className="mb-3 flex flex-wrap gap-1.5">
              <input
                value={src}
                onChange={(e) => setSrc(e.target.value)}
                placeholder="Entity (e.g. INIYA)"
                className="flex-1 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-input)] px-2.5 py-1.5 text-[var(--text-primary)]"
              />
              <input
                value={rel}
                onChange={(e) => setRel(e.target.value)}
                placeholder="Relation (e.g. uses)"
                className="w-28 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-input)] px-2.5 py-1.5 text-[var(--text-primary)]"
              />
              <input
                value={tgt}
                onChange={(e) => setTgt(e.target.value)}
                placeholder="Target (e.g. SQLite)"
                className="flex-1 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-input)] px-2.5 py-1.5 text-[var(--text-primary)]"
              />
              <button
                onClick={submitEdge}
                className="rounded-lg bg-[var(--accent)] px-3 py-1.5 font-semibold text-[var(--accent-fg)] hover:bg-[var(--accent-hover)]"
              >
                Link
              </button>
            </div>

            <div className="flex-1 space-y-2 overflow-y-auto">
              {graph.edges.length === 0 && graph.nodes.length === 0 ? (
                <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-4 text-center text-[var(--text-muted)]">
                  No graph relations yet. Save a note or add a triple above.
                </div>
              ) : (
                <>
                  {graph.edges.map((e) => (
                    <div
                      key={e.id}
                      className="flex items-center justify-between rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-3 py-2"
                    >
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span className="rounded bg-[var(--accent-soft)] px-2 py-0.5 font-semibold text-[var(--accent)]">
                          {e.source_label}
                        </span>
                        <span className="text-[var(--text-muted)]">─[{e.relation}]→</span>
                        <span className="rounded border border-[var(--border-subtle)] px-2 py-0.5 font-medium text-[var(--text-primary)]">
                          {e.target_label}
                        </span>
                      </div>
                    </div>
                  ))}
                  {graph.nodes.length > 0 && (
                    <div className="pt-2">
                      <div className="mb-1 text-[11px] font-semibold text-[var(--text-muted)]">
                        Nodes (click × to remove)
                      </div>
                      <div className="flex flex-wrap gap-1.5">
                        {graph.nodes.map((n) => (
                          <span
                            key={n.id}
                            className="inline-flex items-center gap-1 rounded-full border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-2.5 py-1 text-[11px]"
                          >
                            {n.label}
                            <button
                              onClick={() => onDeleteNode(n.id)}
                              className="bg-transparent text-[var(--text-muted)] hover:text-[var(--text-primary)]"
                            >
                              ×
                            </button>
                          </span>
                        ))}
                      </div>
                    </div>
                  )}
                </>
              )}
            </div>
          </div>
        ) : (
          <div className="flex flex-1 flex-col overflow-hidden text-xs">
            <div className="mb-3 flex gap-2">
              <select
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-2 py-1.5 text-[var(--text-primary)]"
              >
                <option value="project">Project</option>
                <option value="preference">Preference</option>
                <option value="coursework">Coursework</option>
              </select>
              <input
                value={text}
                onChange={(e) => setText(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && submitMemory()}
                placeholder="Save a fact (auto-mapped into graph)"
                className="flex-1 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-input)] px-3 py-1.5 text-[var(--text-primary)]"
              />
              <button
                onClick={submitMemory}
                className="flex items-center gap-1 rounded-lg bg-[var(--accent)] px-3 py-1.5 font-semibold text-[var(--accent-fg)]"
              >
                <Plus className="h-3.5 w-3.5" />
                Save
              </button>
            </div>
            <div className="flex-1 space-y-2 overflow-y-auto">
              {memories.map((mem) => (
                <div
                  key={mem.id}
                  className="flex items-start justify-between gap-2 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-3"
                >
                  <div>
                    <span className="mr-2 rounded bg-[var(--accent-soft)] px-1.5 py-0.5 text-[10px] font-semibold uppercase text-[var(--accent)]">
                      {mem.category}
                    </span>
                    <span>{mem.content}</span>
                  </div>
                  <button
                    onClick={() => onDelete(mem.id)}
                    className="bg-transparent p-1 text-[var(--text-muted)] hover:text-[var(--text-primary)]"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

export function SkillsModal({
  open,
  onClose,
  skills,
  officeCaps,
  onCreateSkill,
}: {
  open: boolean;
  onClose: () => void;
  skills: SkillInfo[];
  officeCaps: Record<string, { installed?: boolean; install?: string }>;
  onCreateSkill: (name: string, desc: string, instructions: string) => Promise<void>;
}) {
  const [name, setName] = useState("");
  const [desc, setDesc] = useState("");
  const [instructions, setInstructions] = useState("");

  if (!open) return null;

  async function submit() {
    if (!name.trim() || !instructions.trim()) return;
    await onCreateSkill(name.trim(), desc.trim(), instructions.trim());
    setName("");
    setDesc("");
    setInstructions("");
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4">
      <div className="flex max-h-[85vh] w-full max-w-2xl flex-col rounded-2xl border border-[var(--border-strong)] bg-[var(--bg-app)] p-5 text-[var(--text-primary)]">
        <div className="mb-3 flex items-center justify-between">
          <div className="flex items-center gap-2 font-semibold">
            <Sparkles className="h-4 w-4 text-[var(--accent)]" />
            Claude Skills & Office / OCR Built-ins
          </div>
          <button
            onClick={onClose}
            className="rounded-lg bg-transparent p-1 text-[var(--text-muted)] hover:bg-[var(--bg-surface-hover)]"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="flex-1 space-y-4 overflow-y-auto text-xs">
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
            {Object.entries(officeCaps).map(([key, val]) => (
              <div
                key={key}
                className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-2.5"
              >
                <div className="font-semibold uppercase text-[var(--text-primary)]">
                  {key}
                </div>
                <div
                  className="mt-1 text-[11px]"
                  style={{
                    color: val.installed ? "var(--status-ok-text)" : "var(--text-muted)",
                  }}
                >
                  {val.installed ? "Library ready" : val.install || "Optional"}
                </div>
              </div>
            ))}
          </div>

          <div className="space-y-2">
            <div className="font-semibold text-[var(--text-secondary)]">
              Installed Skills (type command like /docx, /excel, /pptx, /ocr in prompt)
            </div>
            {skills.map((sk) => (
              <div
                key={sk.name}
                className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-3"
              >
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-[var(--accent)]">{sk.command}</span>
                  <span className="text-[11px] text-[var(--text-muted)]">{sk.name}</span>
                </div>
                <div className="mt-1 text-[var(--text-secondary)]">{sk.description}</div>
              </div>
            ))}
          </div>

          <div className="space-y-2 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-3">
            <div className="font-semibold text-[var(--text-primary)]">
              Add Custom Claude Skill (.md)
            </div>
            <div className="flex gap-2">
              <input
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="Skill name (e.g. sql-tutor)"
                className="w-40 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-input)] px-2.5 py-1.5 text-[var(--text-primary)]"
              />
              <input
                value={desc}
                onChange={(e) => setDesc(e.target.value)}
                placeholder="Short description"
                className="flex-1 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-input)] px-2.5 py-1.5 text-[var(--text-primary)]"
              />
            </div>
            <textarea
              rows={3}
              value={instructions}
              onChange={(e) => setInstructions(e.target.value)}
              placeholder="Markdown instructions for this skill..."
              className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-input)] p-2 text-[var(--text-primary)]"
            />
            <button
              onClick={submit}
              className="rounded-lg bg-[var(--accent)] px-3 py-1.5 font-semibold text-[var(--accent-fg)]"
            >
              Save Skill
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}

export function HelpModal({ open, onClose }: { open: boolean; onClose: () => void }) {
  if (!open) return null;
  const sections = [
    ["A-C · AI Providers & Modes", "Switch Local / Hybrid / Online mode in Settings. Supports Ollama, llama.cpp, Gemini, OpenRouter, NVIDIA NIM, Claude, and OpenAI."],
    ["D-G · Folder & Explorer", "Use Browse to pick any project folder via Windows dialog, Explorer to open it in File Explorer, and the Search icon to scan stacks & hygiene."],
    ["H-M · History, Pin & Memory Graph", "Pin important chats in the sidebar. Open Memory to store notes or Entity → Relation → Target graph links that save prompt tokens."],
    ["N-R · Ollama smollm:135m & Models", "In Settings, click 'Pull smollm:135m' for a tiny ~90MB offline model, or pick any installed/cloud model in the composer."],
    ["S-Z · Skills (/docx, /excel, /pptx, /ocr) & MCP", "Type /docx, /excel, /pptx, or /ocr in any prompt to auto-attach built-in skills. Manage MCP servers with 1-click Toggle & Test in the right panel."],
  ];

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4">
      <div className="flex max-h-[85vh] w-full max-w-xl flex-col rounded-2xl border border-[var(--border-strong)] bg-[var(--bg-app)] p-5 text-[var(--text-primary)]">
        <div className="mb-3 flex items-center justify-between">
          <div className="flex items-center gap-2 font-semibold">
            <BookOpen className="h-4 w-4 text-[var(--accent)]" />
            INIYA A-to-Z Feature Guide
          </div>
          <button
            onClick={onClose}
            className="rounded-lg bg-transparent p-1 text-[var(--text-muted)] hover:bg-[var(--bg-surface-hover)]"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
        <div className="space-y-2.5 overflow-y-auto text-xs">
          {sections.map(([title, desc]) => (
            <div
              key={title}
              className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-3"
            >
              <div className="font-semibold text-[var(--accent)]">{title}</div>
              <div className="mt-1 text-[var(--text-secondary)]">{desc}</div>
            </div>
          ))}
          <div className="text-[11px] text-[var(--text-muted)]">
            Full documentation is saved in docs/A_TO_Z_GUIDE.md.
          </div>
        </div>
      </div>
    </div>
  );
}

export function SettingsModal({
  open,
  onClose,
  theme,
  onThemeChange,
  mode,
  onModeChange,
  providers,
  ramInfo,
  mcpServers,
  onRefresh,
  onPullOllama,
  onSaveSecret,
}: {
  open: boolean;
  onClose: () => void;
  theme: ThemeName;
  onThemeChange: (t: ThemeName) => void;
  mode: ExecutionMode;
  onModeChange: (m: ExecutionMode) => void;
  providers: Record<string, ProviderStatus>;
  ramInfo: string;
  mcpServers: McpServerInfo[];
  onRefresh: () => void;
  onPullOllama: (modelTag: string) => Promise<string>;
  onSaveSecret: (envName: string, apiKey: string) => Promise<void>;
}) {
  const [pullTag, setPullTag] = useState("smollm:135m");
  const [pullStatus, setPullStatus] = useState("");
  const [pulling, setPulling] = useState(false);
  const [secretEnv, setSecretEnv] = useState("GEMINI_API_KEY");
  const [secretVal, setSecretVal] = useState("");
  const [secretMsg, setSecretMsg] = useState("");

  if (!open) return null;

  async function doPull(tag: string) {
    setPulling(true);
    setPullStatus(`Downloading ${tag} via Ollama...`);
    try {
      const msg = await onPullOllama(tag);
      setPullStatus(msg);
    } catch (err) {
      setPullStatus(`Pull failed: ${String(err)}`);
    } finally {
      setPulling(false);
    }
  }

  async function doSaveSecret() {
    if (!secretVal.trim()) return;
    await onSaveSecret(secretEnv, secretVal.trim());
    setSecretVal("");
    setSecretMsg(`Saved ${secretEnv} locally in storage/secrets.json (gitignored).`);
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4">
      <div
        className="flex max-h-[88vh] w-full max-w-xl flex-col rounded-2xl border border-[var(--border-strong)] bg-[var(--bg-app)] p-5 text-[var(--text-primary)]"
        style={{ boxShadow: "var(--shadow-card)" }}
      >
        <div className="mb-4 flex items-center justify-between">
          <div className="flex items-center gap-2 font-semibold">
            <Settings className="h-4 w-4 text-[var(--accent)]" />
            Settings, Models & API Keys
          </div>
          <button
            onClick={onClose}
            className="rounded-lg bg-transparent p-1 text-[var(--text-muted)] hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)]"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="space-y-4 overflow-y-auto pr-1 text-xs">
          <div>
            <div className="mb-1.5 flex items-center gap-1.5 font-semibold text-[var(--text-secondary)]">
              <Palette className="h-3.5 w-3.5 text-[var(--accent)]" />
              Theme
            </div>
            <div className="grid grid-cols-4 gap-2">
              {THEMES.map((t) => {
                const active = theme === t.id;
                return (
                  <button
                    key={t.id}
                    onClick={() => onThemeChange(t.id)}
                    className="rounded-xl border p-2 text-left transition"
                    style={{
                      backgroundColor: active ? "var(--accent-soft)" : "var(--bg-surface)",
                      borderColor: active ? "var(--accent)" : "var(--border-subtle)",
                    }}
                  >
                    <div className="font-semibold text-[var(--text-primary)]">{t.label}</div>
                    <div className="text-[10px] text-[var(--text-muted)]">{t.desc}</div>
                  </button>
                );
              })}
            </div>
          </div>

          <div>
            <div className="mb-1.5 font-semibold text-[var(--text-secondary)]">
              AI Execution Mode
            </div>
            <div className="grid grid-cols-3 gap-1.5 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-1">
              {(["local", "hybrid", "online"] as const).map((m) => (
                <button
                  key={m}
                  onClick={() => onModeChange(m)}
                  className="rounded-lg py-1.5 font-medium capitalize transition"
                  style={{
                    backgroundColor: mode === m ? "var(--accent)" : "transparent",
                    color: mode === m ? "var(--accent-fg)" : "var(--text-secondary)",
                  }}
                >
                  {m}
                </button>
              ))}
            </div>
          </div>

          {/* Ollama Model Download (smollm:135m) */}
          <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-3">
            <div className="mb-2 flex items-center justify-between font-semibold text-[var(--text-primary)]">
              <span className="flex items-center gap-1.5">
                <Download className="h-3.5 w-3.5 text-[var(--accent)]" />
                Ollama Local Model Download
              </span>
              <span className="text-[11px] text-[var(--text-muted)]">
                {providers.ollama?.running ? "Ollama Online" : "Ollama Offline"}
              </span>
            </div>
            <div className="flex gap-2">
              <input
                value={pullTag}
                onChange={(e) => setPullTag(e.target.value)}
                className="flex-1 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-input)] px-2.5 py-1.5 text-[var(--text-primary)]"
                placeholder="smollm:135m"
              />
              <button
                onClick={() => doPull(pullTag)}
                disabled={pulling}
                className="rounded-lg bg-[var(--accent)] px-3 py-1.5 font-semibold text-[var(--accent-fg)] disabled:opacity-50"
              >
                {pulling ? "Pulling..." : "Download"}
              </button>
              <button
                onClick={() => doPull("smollm:135m")}
                disabled={pulling}
                className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-app)] px-2.5 py-1.5 font-medium text-[var(--text-primary)] hover:border-[var(--accent)]"
              >
                smollm:135m
              </button>
            </div>
            {pullStatus && (
              <div className="mt-2 text-[11px] text-[var(--text-secondary)]">{pullStatus}</div>
            )}
          </div>

          {/* Cloud API Key Config (Gemini, OpenRouter, NVIDIA, Claude, OpenAI) */}
          <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-3">
            <div className="mb-2 flex items-center gap-1.5 font-semibold text-[var(--text-primary)]">
              <KeyRound className="h-3.5 w-3.5 text-[var(--accent)]" />
              API Keys (Gemini, OpenRouter, NVIDIA, Claude, OpenAI)
            </div>
            <div className="mb-2 flex gap-2">
              <select
                value={secretEnv}
                onChange={(e) => setSecretEnv(e.target.value)}
                className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-input)] px-2 py-1.5 text-[var(--text-primary)]"
              >
                <option value="GEMINI_API_KEY">GEMINI_API_KEY</option>
                <option value="OPENROUTER_API_KEY">OPENROUTER_API_KEY</option>
                <option value="NVIDIA_API_KEY">NVIDIA_API_KEY</option>
                <option value="ANTHROPIC_API_KEY">ANTHROPIC_API_KEY</option>
                <option value="OPENAI_API_KEY">OPENAI_API_KEY</option>
              </select>
              <input
                type="password"
                value={secretVal}
                onChange={(e) => setSecretVal(e.target.value)}
                placeholder="Paste API key (stored locally, gitignored)"
                className="flex-1 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-input)] px-2.5 py-1.5 text-[var(--text-primary)]"
              />
              <button
                onClick={doSaveSecret}
                className="rounded-lg bg-[var(--accent)] px-3 py-1.5 font-semibold text-[var(--accent-fg)]"
              >
                Save
              </button>
            </div>
            <div className="flex flex-wrap gap-1.5 text-[11px]">
              {(["gemini", "openrouter", "nvidia", "anthropic", "openai_compatible"] as const).map(
                (p) => (
                  <span
                    key={p}
                    className="rounded-full px-2 py-0.5"
                    style={{
                      backgroundColor: providers[p]?.configured
                        ? "var(--status-ok-bg)"
                        : "var(--bg-app)",
                      color: providers[p]?.configured
                        ? "var(--status-ok-text)"
                        : "var(--text-muted)",
                    }}
                  >
                    {p}: {providers[p]?.configured ? "ready" : "no key"}
                  </span>
                )
              )}
            </div>
            {secretMsg && (
              <div className="mt-1.5 text-[11px] text-[var(--status-ok-text)]">{secretMsg}</div>
            )}
          </div>

          <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-3">
            <div className="flex items-center justify-between">
              <span className="flex items-center gap-1.5 font-semibold text-[var(--text-primary)]">
                <Cpu className="h-3.5 w-3.5 text-[var(--accent)]" />
                RAM: {ramInfo} · MCP Servers: {mcpServers.length}
              </span>
              <button
                onClick={onRefresh}
                className="flex items-center gap-1 rounded-md border border-[var(--border-subtle)] bg-transparent px-2 py-1 text-[11px] text-[var(--text-secondary)] hover:border-[var(--accent)]"
              >
                <RefreshCw className="h-3 w-3" />
                Refresh
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
