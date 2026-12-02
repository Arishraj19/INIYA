import { useEffect, useState } from "react";
import {
  BookOpen,
  Brain,
  Check,
  CheckCircle2,
  Copy,
  ExternalLink,
  FolderOpen,
  FolderSearch,
  GitBranch,
  Loader2,
  MessageSquare,
  Palette,
  PanelLeftClose,
  PanelLeftOpen,
  PanelRightClose,
  PanelRightOpen,
  Pin,
  PinOff,
  Play,
  Plus,
  Send,
  Settings,
  Shield,
  Sparkles,
  Terminal,
  Trash2,
} from "lucide-react";
import {
  apiGet,
  apiPost,
  McpServerInfo,
  TreeNode,
  WorkspaceAnalysis,
} from "./api";
import { MarkdownMessage } from "./components/MarkdownMessage";
import {
  HelpModal,
  MemoryModal,
  SettingsModal,
  SkillsModal,
} from "./components/Modals";
import {
  AppliedEditResult,
  ChatMessage,
  ChatSession,
  ExecutionMode,
  MemoryGraphData,
  MemoryItem,
  PermissionMode,
  ProposedEdit,
  ProviderStatus,
  RightTab,
  SkillInfo,
  ThemeName,
  Workflow,
} from "./types";

const STARTER_PROMPTS = [
  "Analyze this project folder, file interconnections, and fix any bugs",
  "/docx Create a clean project architecture report",
  "/excel Design a project budget & task tracker sheet",
];

function createNewSession(workflow: Workflow = "coworker"): ChatSession {
  return {
    id: `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
    title: "New chat",
    pinned: false,
    workflow,
    messages: [],
    updatedAt: new Date().toISOString(),
  };
}

function loadInitialSessions(): ChatSession[] {
  try {
    const raw = localStorage.getItem("iniya_sessions");
    if (raw) {
      const parsed = JSON.parse(raw) as ChatSession[];
      if (Array.isArray(parsed) && parsed.length > 0) {
        // Always start on a fresh empty "New chat" when launching the app
        if (parsed[0].messages && parsed[0].messages.length === 0) {
          return parsed;
        }
        return [createNewSession(), ...parsed.slice(0, 29)];
      }
    }
  } catch {
    // ignore invalid storage
  }
  return [createNewSession()];
}

function FileTree({
  nodes,
  depth = 0,
  onSelectFile,
}: {
  nodes: TreeNode[];
  depth?: number;
  onSelectFile: (absPath: string) => void;
}) {
  return (
    <ul className="space-y-0.5 text-xs text-[var(--text-secondary)]">
      {nodes.map((node) => (
        <li key={node.path}>
          <button
            type="button"
            onClick={() => node.type === "file" && onSelectFile(node.path)}
            className="w-full truncate rounded-md bg-transparent px-1.5 py-1 text-left text-[var(--text-secondary)] transition hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)]"
            style={{ paddingLeft: `${depth * 12 + 8}px` }}
          >
            <span className="mr-1.5 text-[var(--text-muted)]">
              {node.type === "dir" ? "▸" : "•"}
            </span>
            {node.name}
          </button>
          {node.children && node.children.length > 0 && (
            <FileTree
              nodes={node.children}
              depth={depth + 1}
              onSelectFile={onSelectFile}
            />
          )}
        </li>
      ))}
    </ul>
  );
}

export default function App() {
  const [theme, setTheme] = useState<ThemeName>(() => {
    const saved =
      typeof window !== "undefined" ? localStorage.getItem("iniya_theme") : null;
    if (
      saved === "dark" ||
      saved === "light" ||
      saved === "modern" ||
      saved === "classic"
    ) {
      return saved;
    }
    return "dark";
  });

  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [rightOpen, setRightOpen] = useState(false);

  const [sessions, setSessions] = useState<ChatSession[]>(loadInitialSessions);
  const [activeId, setActiveId] = useState<string>(() => sessions[0]?.id || "");

  const [workspacePath, setWorkspacePath] = useState(".");
  const [mode, setMode] = useState<ExecutionMode>("hybrid");
  const [permissionMode, setPermissionMode] = useState<PermissionMode>("manual");
  const [provider, setProvider] = useState("ollama");
  const [selectedModel, setSelectedModel] = useState("smollm:135m");
  const [launchTarget, setLaunchTarget] = useState("");
  const [pendingAction, setPendingAction] = useState<{
    kind: "apply" | "launch";
    label: string;
    path?: string;
    content?: string;
  } | null>(null);

  const [rightTab, setRightTab] = useState<RightTab>("analysis");
  const [prompt, setPrompt] = useState("");
  const [busy, setBusy] = useState(false);
  const [statusText, setStatusText] = useState("Thinking...");
  const [copied, setCopied] = useState(false);
  const [copiedMsgIdx, setCopiedMsgIdx] = useState<number | null>(null);

  const [providers, setProviders] = useState<Record<string, ProviderStatus>>({});
  const [analysis, setAnalysis] = useState<WorkspaceAnalysis | null>(null);
  const [artifact, setArtifact] = useState<string>("");
  const [mcpServers, setMcpServers] = useState<McpServerInfo[]>([]);
  const [mcpTestMsg, setMcpTestMsg] = useState("");
  const [newMcpName, setNewMcpName] = useState("");
  const [newMcpCmd, setNewMcpCmd] = useState("");
  const [newMcpArgs, setNewMcpArgs] = useState("");
  const [logs, setLogs] = useState<Record<string, unknown>[]>([]);
  const [memories, setMemories] = useState<MemoryItem[]>([]);
  const [memoryGraph, setMemoryGraph] = useState<MemoryGraphData>({
    nodes: [],
    edges: [],
  });
  const [skills, setSkills] = useState<SkillInfo[]>([]);
  const [officeCaps, setOfficeCaps] = useState<
    Record<string, { installed?: boolean; install?: string }>
  >({});
  const [ramInfo, setRamInfo] = useState<string>("8 GB budget");
  const [backendOnline, setBackendOnline] = useState(false);
  const [verifyOutput, setVerifyOutput] = useState<string>("");

  const [memoryModalOpen, setMemoryModalOpen] = useState(false);
  const [skillsModalOpen, setSkillsModalOpen] = useState(false);
  const [settingsModalOpen, setSettingsModalOpen] = useState(false);
  const [helpModalOpen, setHelpModalOpen] = useState(false);

  const activeSession = sessions.find((s) => s.id === activeId) || sessions[0];
  const messages = activeSession?.messages || [];
  const workflow = activeSession?.workflow || "coworker";

  const providerModels =
    providers[provider]?.models ||
    (providers[provider]?.default_model ? [providers[provider].default_model!] : []);

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
    localStorage.setItem("iniya_theme", theme);
  }, [theme]);

  useEffect(() => {
    localStorage.setItem("iniya_sessions", JSON.stringify(sessions.slice(0, 30)));
  }, [sessions]);

  useEffect(() => {
    const pInfo = providers[provider];
    if (!pInfo) return;
    const list = pInfo.models || [];
    if (selectedModel && list.includes(selectedModel)) return;
    if (pInfo.default_model) {
      setSelectedModel(pInfo.default_model);
    } else if (list.length > 0) {
      setSelectedModel(list[0]);
    }
  }, [provider, providers, selectedModel]);

  async function refreshState() {
    try {
      const [health, cfgResp, logsResp, memResp] = await Promise.all([
        apiGet<{ metrics?: { ram_used_gb?: number; ram_total_gb?: number } }>(
          "/api/health"
        ),
        apiGet<{
          config: { execution_mode: ExecutionMode };
          providers: Record<string, ProviderStatus>;
          mcp_servers: McpServerInfo[];
          skills: SkillInfo[];
          office: Record<string, { installed?: boolean; install?: string }>;
        }>("/api/config"),
        apiGet<{ logs: Record<string, unknown>[] }>("/api/logs"),
        apiGet<{ memories: MemoryItem[]; graph: MemoryGraphData }>("/api/memory"),
      ]);
      setBackendOnline(true);
      setMode(cfgResp.config.execution_mode);
      setProviders(cfgResp.providers || {});
      setMcpServers(cfgResp.mcp_servers || []);
      setSkills(cfgResp.skills || []);
      setOfficeCaps(cfgResp.office || {});
      setLogs(logsResp.logs || []);
      setMemories(memResp.memories || []);
      setMemoryGraph(memResp.graph || { nodes: [], edges: [] });
      if (health.metrics?.ram_used_gb && health.metrics?.ram_total_gb) {
        setRamInfo(
          `${health.metrics.ram_used_gb} / ${health.metrics.ram_total_gb} GB`
        );
      }
    } catch {
      setBackendOnline(false);
    }
  }

  useEffect(() => {
    refreshState();
  }, []);

  function updateSession(id: string, updater: (s: ChatSession) => ChatSession) {
    setSessions((prev) => prev.map((s) => (s.id === id ? updater(s) : s)));
  }

  function handleNewChat() {
    const fresh = createNewSession(workflow);
    setSessions((prev) => [fresh, ...prev]);
    setActiveId(fresh.id);
    setPrompt("");
  }

  function handleTogglePin(id: string) {
    updateSession(id, (s) => ({ ...s, pinned: !s.pinned }));
  }

  function handleDeleteSession(id: string) {
    setSessions((prev) => {
      const remaining = prev.filter((s) => s.id !== id);
      if (remaining.length === 0) {
        const fresh = createNewSession();
        setActiveId(fresh.id);
        return [fresh];
      }
      if (activeId === id) setActiveId(remaining[0].id);
      return remaining;
    });
  }

  function setWorkflow(next: Workflow) {
    if (!activeSession) return;
    updateSession(activeSession.id, (s) => ({ ...s, workflow: next }));
  }

  async function handleModeChange(nextMode: ExecutionMode) {
    setMode(nextMode);
    try {
      await apiPost("/api/config", { execution_mode: nextMode });
      refreshState();
    } catch (err) {
      appendMessage({ role: "system", content: `Config error: ${String(err)}` });
    }
  }

  function appendMessage(msg: ChatMessage, titleFallback?: string) {
    if (!activeSession) return;
    updateSession(activeSession.id, (s) => ({
      ...s,
      title:
        s.title === "New chat" && titleFallback
          ? titleFallback.slice(0, 36)
          : s.title,
      updatedAt: new Date().toISOString(),
      messages: [...s.messages, msg],
    }));
  }

  async function handleBrowseFolder() {
    try {
      const res = await apiPost<{ path: string }>("/api/workspace/browse", {
        initial_dir: workspacePath,
      });
      if (res.path) {
        setWorkspacePath(res.path);
        const analyzed = await apiPost<WorkspaceAnalysis>("/api/workspace/analyze", {
          path: res.path,
        });
        setAnalysis(analyzed);
        if (analyzed.entrypoints?.length) setLaunchTarget(analyzed.entrypoints[0]);
        setRightTab("analysis");
        setRightOpen(true);
      }
    } catch (err) {
      appendMessage({ role: "system", content: `Browse failed: ${String(err)}` });
    }
  }

  async function handleOpenExplorer() {
    try {
      await apiPost("/api/workspace/open_explorer", { path: workspacePath });
    } catch (err) {
      appendMessage({ role: "system", content: `Explorer error: ${String(err)}` });
    }
  }

  async function handleAnalyzeFolder() {
    setBusy(true);
    setStatusText("Analyzing project folder & file interconnections...");
    try {
      const res = await apiPost<WorkspaceAnalysis>("/api/workspace/analyze", {
        path: workspacePath,
      });
      setAnalysis(res);
      if (res.entrypoints?.length && !launchTarget) {
        setLaunchTarget(res.entrypoints[0]);
      }
      setRightTab("analysis");
      setRightOpen(true);
      refreshState();
    } catch (err) {
      appendMessage({ role: "system", content: `Analyze failed: ${String(err)}` });
    } finally {
      setBusy(false);
    }
  }

  async function handleInspectFile(absPath: string) {
    if (!analysis) return;
    const prefix = analysis.workspace.replace(/[\\/]+$/, "");
    const rel = absPath.startsWith(prefix)
      ? absPath.slice(prefix.length).replace(/^[\\/]+/, "")
      : absPath;
    try {
      const res = await apiPost<{ path: string; content: string }>(
        "/api/workspace/file",
        { workspace: analysis.workspace, path: rel }
      );
      setArtifact(`// ${res.path}\n\n${res.content}`);
      setRightTab("artifact");
      setRightOpen(true);
    } catch (err) {
      appendMessage({ role: "system", content: `Read failed: ${String(err)}` });
    }
  }

  async function handlePreviewDiff(path: string, content: string) {
    try {
      const res = await apiPost<{ path: string; has_changes: boolean; diff: string }>(
        "/api/workspace/diff",
        { workspace: workspacePath, path, content }
      );
      setArtifact(
        res.has_changes
          ? res.diff
          : `No changes detected for ${res.path}.`
      );
      setRightTab("artifact");
      setRightOpen(true);
    } catch (err) {
      appendMessage({ role: "system", content: `Diff error: ${String(err)}` });
    }
  }

  async function executeApplyEdit(path: string, content: string) {
    setBusy(true);
    setStatusText(`Applying edit to ${path} & verifying...`);
    try {
      const applied = await apiPost<AppliedEditResult>("/api/workspace/apply", {
        workspace: workspacePath,
        path,
        content,
      });
      const verify = await apiPost<{ passed: boolean; checks: { check: string; passed: boolean; output: string }[] }>(
        "/api/workspace/verify",
        { workspace: workspacePath }
      );
      const summary = verify.checks
        .map((c) => `[${c.passed ? "PASS" : "FAIL"}] ${c.check}\n${c.output}`)
        .join("\n\n");
      setArtifact(
        `Applied ${applied.path}${applied.backup_path ? `\nBackup: ${applied.backup_path}` : ""}\n\n${summary}`
      );
      setRightTab("artifact");
      setRightOpen(true);
      refreshState();
    } catch (err) {
      appendMessage({ role: "system", content: `Apply failed: ${String(err)}` });
    } finally {
      setBusy(false);
    }
  }

  function requestApplyEdit(path: string, content: string) {
    if (permissionMode === "auto") {
      executeApplyEdit(path, content);
      return;
    }
    setPendingAction({
      kind: "apply",
      label: `Apply changes to ${path} (creates backup in storage/backups/)`,
      path,
      content,
    });
  }

  async function executeLaunchApp(entry?: string) {
    setBusy(true);
    setStatusText(`Opening application ${entry || launchTarget || "entrypoint"}...`);
    try {
      const res = await apiPost<{ launched: string; pid: number; command: string }>(
        "/api/workspace/launch",
        { workspace: workspacePath, entry: entry ?? (launchTarget || undefined) }
      );
      appendMessage({
        role: "assistant",
        content: `Launched **${res.launched}** (PID \`${res.pid}\`).\n\n\`${res.command}\``,
      });
      refreshState();
    } catch (err) {
      appendMessage({ role: "system", content: `Launch failed: ${String(err)}` });
    } finally {
      setBusy(false);
    }
  }

  function requestLaunchApp() {
    if (permissionMode === "auto") {
      executeLaunchApp();
      return;
    }
    setPendingAction({
      kind: "launch",
      label: `Launch application (${launchTarget || "auto-detected entrypoint"}) in ${workspacePath}`,
    });
  }

  async function handleVerifyWorkspace() {
    setBusy(true);
    setStatusText("Running project syntax & unit test verification...");
    try {
      const res = await apiPost<{
        passed: boolean;
        checks: { check: string; passed: boolean; output: string }[];
      }>("/api/workspace/verify", { workspace: workspacePath });
      const summary = res.checks
        .map((c) => `[${c.passed ? "PASS" : "FAIL"}] ${c.check}\n${c.output}`)
        .join("\n\n");
      setVerifyOutput(summary);
      setArtifact(summary);
      setRightTab("artifact");
      setRightOpen(true);
      refreshState();
    } catch (err) {
      setVerifyOutput(`Verify error: ${String(err)}`);
    } finally {
      setBusy(false);
    }
  }

  async function handleSend(customGoal?: string) {
    const goal = (customGoal ?? prompt).trim();
    if (!goal || busy || !activeSession) return;
    if (!customGoal) setPrompt("");
    const historySnapshot = messages.slice(-6).map((m) => ({
      role: m.role,
      content: m.content,
    }));
    appendMessage({ role: "user", content: goal }, goal);
    setBusy(true);
    setStatusText(`Analyzing interconnections & querying ${provider} (${selectedModel})...`);

    try {
      const res = await apiPost<{
        provider: string;
        model: string;
        reply: string;
        attached_skills?: string[];
        proposed_edits?: ProposedEdit[];
        applied_edits?: AppliedEditResult[];
        verification?: { passed: boolean } | null;
        token_stats?: {
          optimized_tokens: number;
          saved_tokens: number;
        };
      }>("/api/coworker/chat", {
        goal,
        workflow,
        workspace: workspacePath,
        provider,
        model: selectedModel,
        history: historySnapshot,
        permission_mode: permissionMode,
      });
      const skillBadge =
        res.attached_skills && res.attached_skills.length > 0
          ? ` · Skills: ${res.attached_skills.join(" ")}`
          : "";
      const tokenBadge = res.token_stats
        ? ` · ${res.token_stats.optimized_tokens} tok (saved ${res.token_stats.saved_tokens})`
        : "";
      const autoBadge =
        res.applied_edits && res.applied_edits.length > 0
          ? ` · Auto-applied ${res.applied_edits.filter((e) => e.written).length} file(s)`
          : "";

      appendMessage({
        role: "assistant",
        content: res.reply,
        meta: `${res.provider} · ${res.model}${skillBadge}${tokenBadge}${autoBadge}`,
        proposedEdits: res.proposed_edits,
        appliedEdits: res.applied_edits,
        verificationPassed: res.verification ? res.verification.passed : null,
      });
      setArtifact(res.reply);
      refreshState();
    } catch (err) {
      appendMessage({ role: "system", content: `Error: ${String(err)}` });
    } finally {
      setBusy(false);
    }
  }

  async function handlePullOllama(modelTag: string): Promise<string> {
    const res = await apiPost<{ pulled: string }>("/api/ollama/pull", {
      model: modelTag,
    });
    await refreshState();
    return `Downloaded ${res.pulled} successfully.`;
  }

  async function handleSaveSecret(envName: string, apiKey: string) {
    await apiPost("/api/config/secret", { env_name: envName, api_key: apiKey });
    await refreshState();
  }

  async function handleAddMemory(content: string, category: string) {
    const res = await apiPost<{ memories: MemoryItem[]; graph: MemoryGraphData }>(
      "/api/memory",
      { content, category }
    );
    setMemories(res.memories || []);
    setMemoryGraph(res.graph || { nodes: [], edges: [] });
  }

  async function handleDeleteMemory(id: number) {
    const res = await apiPost<{ memories: MemoryItem[]; graph: MemoryGraphData }>(
      "/api/memory/delete",
      { id }
    );
    setMemories(res.memories || []);
    setMemoryGraph(res.graph || { nodes: [], edges: [] });
  }

  async function handleAddRelation(
    source: string,
    relation: string,
    target: string
  ) {
    const res = await apiPost<{ graph: MemoryGraphData }>("/api/memory/graph", {
      source,
      relation,
      target,
    });
    setMemoryGraph(res.graph || { nodes: [], edges: [] });
  }

  async function handleDeleteNode(nodeId: number) {
    const res = await apiPost<{ graph: MemoryGraphData }>(
      "/api/memory/graph/delete",
      { node_id: nodeId }
    );
    setMemoryGraph(res.graph || { nodes: [], edges: [] });
  }

  async function handleCreateSkill(
    name: string,
    description: string,
    instructions: string
  ) {
    const res = await apiPost<{ skills: SkillInfo[] }>("/api/skills", {
      name,
      description,
      instructions,
    });
    setSkills(res.skills || []);
  }

  async function handleToggleMcp(name: string, enabled: boolean) {
    const res = await apiPost<{ mcp_servers: McpServerInfo[] }>("/api/mcp/toggle", {
      name,
      enabled,
    });
    setMcpServers(res.mcp_servers || []);
  }

  async function handleTestMcp(name: string) {
    const res = await apiPost<{
      name: string;
      ready: boolean;
      executable_path?: string;
    }>("/api/mcp/test", { name });
    setMcpTestMsg(
      res.ready
        ? `${res.name}: ready (${res.executable_path})`
        : `${res.name}: command not found on PATH`
    );
  }

  async function handleAddMcp() {
    if (!newMcpName.trim() || !newMcpCmd.trim()) return;
    const res = await apiPost<{ mcp_servers: McpServerInfo[] }>("/api/mcp/add", {
      name: newMcpName.trim(),
      command: newMcpCmd.trim(),
      args: newMcpArgs.trim(),
    });
    setMcpServers(res.mcp_servers || []);
    setNewMcpName("");
    setNewMcpCmd("");
    setNewMcpArgs("");
  }

  async function handleCopyArtifact() {
    if (!artifact) return;
    try {
      await navigator.clipboard.writeText(artifact);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      // clipboard unavailable
    }
  }

  async function handleCopyMessage(text: string, idx: number) {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedMsgIdx(idx);
      setTimeout(() => setCopiedMsgIdx(null), 1500);
    } catch {
      // clipboard unavailable
    }
  }

  function cycleTheme() {
    const order: ThemeName[] = ["dark", "light", "modern", "classic"];
    const next = order[(order.indexOf(theme) + 1) % order.length];
    setTheme(next);
  }

  function insertSkillCommand(cmd: string) {
    setPrompt((prev) => (prev.includes(cmd) ? prev : `${cmd} ${prev}`.trimStart()));
  }

  const pinnedChats = sessions.filter((s) => s.pinned);
  const recentChats = sessions.filter((s) => !s.pinned);

  const composerBox = (
    <div
      className="w-full rounded-2xl border border-[var(--border-strong)] bg-[var(--bg-input)] p-3 focus-within:border-[var(--accent)]"
      style={{ boxShadow: "var(--shadow-card)" }}
    >
      <textarea
        rows={messages.length === 0 ? 3 : 2}
        value={prompt}
        onChange={(e) => setPrompt(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Enter" && (e.ctrlKey || !e.shiftKey)) {
            e.preventDefault();
            handleSend();
          }
        }}
        placeholder="Ask INIYA to analyze, fix bugs, or type /docx, /excel, /pptx, /ocr..."
        className="w-full resize-none bg-transparent text-sm text-[var(--text-primary)] focus:outline-none"
      />
      {skills.length > 0 && (
        <div className="mt-1.5 flex flex-wrap gap-1">
          {skills.slice(0, 6).map((sk) => (
            <button
              key={sk.name}
              type="button"
              onClick={() => insertSkillCommand(sk.command)}
              title={sk.description}
              className="rounded-md border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-2 py-0.5 text-[11px] font-medium text-[var(--text-secondary)] hover:border-[var(--accent)] hover:text-[var(--accent)]"
            >
              {sk.command}
            </button>
          ))}
        </div>
      )}
      <div className="mt-2 flex flex-wrap items-center justify-between gap-2 border-t border-[var(--border-subtle)] pt-2">
        <div className="flex flex-wrap items-center gap-1.5">
          <select
            value={provider}
            onChange={(e) => setProvider(e.target.value)}
            className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-2 py-1 text-xs font-medium text-[var(--text-primary)] focus:border-[var(--accent)] focus:outline-none"
          >
            <option value="ollama">Ollama (Local)</option>
            <option value="llama_cpp">llama.cpp (Local)</option>
            <option value="gemini">Gemini API</option>
            <option value="openrouter">OpenRouter API</option>
            <option value="nvidia">NVIDIA NIM API</option>
            <option value="anthropic">Claude API</option>
            <option value="openai_compatible">OpenAI API</option>
          </select>
          <select
            value={selectedModel}
            onChange={(e) => setSelectedModel(e.target.value)}
            className="max-w-[185px] rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-2 py-1 text-xs font-medium text-[var(--text-primary)] focus:border-[var(--accent)] focus:outline-none"
          >
            {providerModels.map((m) => (
              <option key={m} value={m}>
                {m}
              </option>
            ))}
          </select>
          <select
            value={workflow}
            onChange={(e) => setWorkflow(e.target.value as Workflow)}
            className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-2 py-1 text-xs font-medium text-[var(--text-primary)] focus:border-[var(--accent)] focus:outline-none"
          >
            <option value="coworker">Coworker</option>
            <option value="analyze">Analyze</option>
            <option value="restructure">Restructure</option>
            <option value="idea_to_app">Idea → App</option>
          </select>
        </div>
        <button
          type="button"
          onClick={() => handleSend()}
          disabled={busy}
          className="flex items-center gap-1.5 rounded-xl bg-[var(--accent)] px-3 py-1.5 text-xs font-semibold text-[var(--accent-fg)] transition hover:bg-[var(--accent-hover)] disabled:opacity-50"
        >
          {busy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Send className="h-3.5 w-3.5" />}
          {busy ? "Working..." : "Send"}
        </button>
      </div>
    </div>
  );

  return (
    <div className="flex h-screen w-screen overflow-hidden bg-[var(--bg-app)] text-[var(--text-primary)]">
      {/* Collapsible Left Sidebar */}
      {sidebarOpen && (
        <aside className="flex h-full min-h-0 w-64 shrink-0 flex-col border-r border-[var(--border-subtle)] bg-[var(--bg-sidebar)] p-3">
          <div className="mb-3 flex shrink-0 items-center justify-between">
            <div className="flex items-center gap-2">
              <div
                className="flex h-7 w-7 items-center justify-center rounded-lg"
                style={{ backgroundColor: "var(--accent-soft)" }}
              >
                <Sparkles className="h-4 w-4 text-[var(--accent)]" />
              </div>
              <span className="text-sm font-semibold tracking-tight text-[var(--text-primary)]">
                INIYA
              </span>
            </div>
            <button
              type="button"
              onClick={() => setSidebarOpen(false)}
              title="Collapse sidebar"
              className="rounded-lg bg-transparent p-1.5 text-[var(--text-secondary)] hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)]"
            >
              <PanelLeftClose className="h-4 w-4" />
            </button>
          </div>

          <button
            type="button"
            onClick={handleNewChat}
            className="mb-3 flex w-full shrink-0 items-center gap-2 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-3 py-2 text-xs font-semibold text-[var(--text-primary)] transition hover:border-[var(--accent)]"
          >
            <Plus className="h-3.5 w-3.5 text-[var(--accent)]" />
            New chat
          </button>

          {/* Workspace Folder Picker + Explorer */}
          <div className="mb-3 shrink-0">
            <div className="mb-1 text-[10px] font-semibold uppercase tracking-wider text-[var(--text-muted)]">
              Project Folder
            </div>
            <div className="flex gap-1">
              <input
                value={workspacePath}
                onChange={(e) => setWorkspacePath(e.target.value)}
                className="min-w-0 flex-1 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-input)] px-2 py-1 text-xs text-[var(--text-primary)] focus:border-[var(--accent)] focus:outline-none"
                placeholder="."
              />
              <button
                type="button"
                onClick={handleBrowseFolder}
                title="Browse folder (Windows Dialog)"
                className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-1.5 text-[var(--text-primary)] hover:border-[var(--accent)]"
              >
                <FolderOpen className="h-3.5 w-3.5 text-[var(--accent)]" />
              </button>
              <button
                type="button"
                onClick={handleOpenExplorer}
                title="Open in Windows Explorer"
                className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-1.5 text-[var(--text-secondary)] hover:border-[var(--accent)] hover:text-[var(--text-primary)]"
              >
                <ExternalLink className="h-3.5 w-3.5" />
              </button>
              <button
                type="button"
                onClick={handleAnalyzeFolder}
                disabled={busy}
                title="Analyze Project Folder"
                className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-1.5 text-[var(--accent)] hover:border-[var(--accent)]"
              >
                <FolderSearch className="h-3.5 w-3.5" />
              </button>
            </div>
          </div>

          {/* Pinned & Recent Chat History */}
          <div className="min-h-0 flex-1 space-y-3 overflow-y-auto pr-1">
            {pinnedChats.length > 0 && (
              <div>
                <div className="mb-1 text-[10px] font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                  Pinned
                </div>
                <div className="space-y-0.5">
                  {pinnedChats.map((chat) => (
                    <ChatRow
                      key={chat.id}
                      chat={chat}
                      active={chat.id === activeSession?.id}
                      onSelect={() => setActiveId(chat.id)}
                      onPin={() => handleTogglePin(chat.id)}
                      onDelete={() => handleDeleteSession(chat.id)}
                    />
                  ))}
                </div>
              </div>
            )}

            <div>
              <div className="mb-1 text-[10px] font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                Recents
              </div>
              <div className="space-y-0.5">
                {recentChats.map((chat) => (
                  <ChatRow
                    key={chat.id}
                    chat={chat}
                    active={chat.id === activeSession?.id}
                    onSelect={() => setActiveId(chat.id)}
                    onPin={() => handleTogglePin(chat.id)}
                    onDelete={() => handleDeleteSession(chat.id)}
                  />
                ))}
              </div>
            </div>
          </div>

          {/* Sidebar Footer */}
          <div className="mt-2 shrink-0 space-y-1 border-t border-[var(--border-subtle)] pt-2 text-xs">
            <button
              type="button"
              onClick={() => setMemoryModalOpen(true)}
              className="flex w-full items-center justify-between rounded-lg bg-transparent px-2.5 py-1.5 text-[var(--text-secondary)] hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)]"
            >
              <span className="flex items-center gap-2">
                <Brain className="h-3.5 w-3.5 text-[var(--accent)]" />
                Memory Graph
              </span>
              <span className="rounded-full bg-[var(--bg-surface)] px-1.5 py-0.5 text-[10px] text-[var(--text-muted)]">
                {memoryGraph.edges.length}
              </span>
            </button>
            <button
              type="button"
              onClick={() => setSkillsModalOpen(true)}
              className="flex w-full items-center justify-between rounded-lg bg-transparent px-2.5 py-1.5 text-[var(--text-secondary)] hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)]"
            >
              <span className="flex items-center gap-2">
                <Sparkles className="h-3.5 w-3.5 text-[var(--accent)]" />
                Claude Skills
              </span>
              <span className="rounded-full bg-[var(--bg-surface)] px-1.5 py-0.5 text-[10px] text-[var(--text-muted)]">
                {skills.length}
              </span>
            </button>
            <button
              type="button"
              onClick={() => setSettingsModalOpen(true)}
              className="flex w-full items-center justify-between rounded-lg bg-transparent px-2.5 py-1.5 text-[var(--text-secondary)] hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)]"
            >
              <span className="flex items-center gap-2">
                <Settings className="h-3.5 w-3.5 text-[var(--accent)]" />
                Settings
              </span>
              <span
                className="rounded-full px-2 py-0.5 text-[10px] font-medium"
                style={{
                  backgroundColor: backendOnline
                    ? "var(--status-ok-bg)"
                    : "var(--status-err-bg)",
                  color: backendOnline
                    ? "var(--status-ok-text)"
                    : "var(--status-err-text)",
                }}
              >
                {backendOnline ? mode : "offline"}
              </span>
            </button>
          </div>
        </aside>
      )}

      {/* Main Claude Desktop Canvas */}
      <main className="flex min-w-0 flex-1 flex-col bg-[var(--bg-app)]">
        <header className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border-subtle)] px-4 py-2.5">
          <div className="flex items-center gap-2">
            {!sidebarOpen && (
              <button
                type="button"
                onClick={() => setSidebarOpen(true)}
                title="Expand sidebar"
                className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-1.5 text-[var(--text-primary)] hover:border-[var(--accent)]"
              >
                <PanelLeftOpen className="h-4 w-4" />
              </button>
            )}
            <span className="truncate text-xs font-semibold text-[var(--text-primary)]">
              {activeSession?.title || "New chat"}
            </span>
          </div>

          <div className="flex flex-wrap items-center gap-1.5">
            {/* Permission Toggle: Manual vs Auto */}
            <div
              className="flex items-center rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-0.5 text-[11px]"
              title="Agent Permission Mode: Manual asks before edits/launches; Auto applies & verifies automatically"
            >
              <Shield className="mx-1.5 h-3 w-3 text-[var(--accent)]" />
              {(["manual", "auto"] as const).map((pm) => (
                <button
                  key={pm}
                  type="button"
                  onClick={() => setPermissionMode(pm)}
                  className="rounded-md px-2 py-0.5 font-medium capitalize transition"
                  style={{
                    backgroundColor:
                      permissionMode === pm ? "var(--accent)" : "transparent",
                    color:
                      permissionMode === pm
                        ? "var(--accent-fg)"
                        : "var(--text-secondary)",
                  }}
                >
                  {pm}
                </button>
              ))}
            </div>

            {/* Direct Open Application Control */}
            <button
              type="button"
              onClick={requestLaunchApp}
              disabled={busy}
              title="Directly open/run the project application"
              className="flex items-center gap-1 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-2.5 py-1 text-xs font-medium text-[var(--text-secondary)] hover:border-[var(--accent)] hover:text-[var(--text-primary)]"
            >
              <Play className="h-3.5 w-3.5 text-[var(--accent)]" />
              Run App
            </button>

            <button
              type="button"
              onClick={handleVerifyWorkspace}
              disabled={busy}
              className="flex items-center gap-1 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-2.5 py-1 text-xs font-medium text-[var(--text-secondary)] hover:border-[var(--accent)] hover:text-[var(--text-primary)]"
            >
              <CheckCircle2 className="h-3.5 w-3.5 text-[var(--accent)]" />
              Verify
            </button>

            <button
              type="button"
              onClick={cycleTheme}
              title={`Theme: ${theme}`}
              className="flex items-center gap-1 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-2.5 py-1 text-xs font-medium capitalize text-[var(--text-secondary)] hover:border-[var(--accent)] hover:text-[var(--text-primary)]"
            >
              <Palette className="h-3.5 w-3.5 text-[var(--accent)]" />
              {theme}
            </button>

            <button
              type="button"
              onClick={() => setHelpModalOpen(true)}
              className="flex items-center gap-1 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-2 py-1 text-xs font-medium text-[var(--text-secondary)] hover:border-[var(--accent)] hover:text-[var(--text-primary)]"
            >
              <BookOpen className="h-3.5 w-3.5 text-[var(--accent)]" />
            </button>

            <button
              type="button"
              onClick={() => setRightOpen((v) => !v)}
              title={rightOpen ? "Hide workspace panel" : "Show workspace panel"}
              className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-1.5 text-[var(--text-secondary)] hover:border-[var(--accent)] hover:text-[var(--text-primary)]"
            >
              {rightOpen ? (
                <PanelRightClose className="h-4 w-4" />
              ) : (
                <PanelRightOpen className="h-4 w-4" />
              )}
            </button>
          </div>
        </header>

        {/* Manual Permission Approval Banner */}
        {pendingAction && (
          <div className="flex items-center justify-between gap-3 border-b border-[var(--border-strong)] bg-[var(--accent-soft)] px-4 py-2 text-xs">
            <span className="font-medium text-[var(--text-primary)]">
              Permission Required (Manual): {pendingAction.label}
            </span>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => {
                  const act = pendingAction;
                  setPendingAction(null);
                  if (act.kind === "apply" && act.path && act.content !== undefined) {
                    executeApplyEdit(act.path, act.content);
                  } else if (act.kind === "launch") {
                    executeLaunchApp();
                  }
                }}
                className="rounded-lg bg-[var(--accent)] px-3 py-1 font-semibold text-[var(--accent-fg)]"
              >
                Approve
              </button>
              <button
                type="button"
                onClick={() => setPendingAction(null)}
                className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-3 py-1 text-[var(--text-secondary)]"
              >
                Cancel
              </button>
            </div>
          </div>
        )}

        {messages.length === 0 ? (
          <div className="flex flex-1 flex-col items-center justify-center px-6">
            <div className="w-full max-w-2xl space-y-5">
              <div className="text-center">
                <div
                  className="mx-auto mb-3 flex h-11 w-11 items-center justify-center rounded-2xl"
                  style={{ backgroundColor: "var(--accent-soft)" }}
                >
                  <Sparkles className="h-6 w-6 text-[var(--accent)]" />
                </div>
                <h1 className="text-2xl font-semibold tracking-tight text-[var(--text-primary)]">
                  What are we building today?
                </h1>
                <p className="mt-1 text-xs text-[var(--text-muted)]">
                  Mode: {mode} · Permission: {permissionMode} · Model: {selectedModel}
                </p>
              </div>

              {composerBox}

              <div className="flex flex-wrap justify-center gap-2">
                {STARTER_PROMPTS.map((sample) => (
                  <button
                    key={sample}
                    type="button"
                    onClick={() => handleSend(sample)}
                    disabled={busy}
                    className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-3 py-1.5 text-xs text-[var(--text-secondary)] transition hover:border-[var(--accent)] hover:text-[var(--text-primary)]"
                  >
                    {sample}
                  </button>
                ))}
              </div>
            </div>
          </div>
        ) : (
          <>
            <div className="min-h-0 flex-1 space-y-4 overflow-y-auto px-6 py-5">
              {messages.map((msg, idx) => {
                const isUser = msg.role === "user";
                const isSystem = msg.role === "system";
                return (
                  <div
                    key={idx}
                    className={`max-w-3xl rounded-2xl border px-4 py-3 text-sm leading-relaxed ${
                      isUser ? "ml-auto" : "mx-auto"
                    }`}
                    style={{
                      backgroundColor: isUser
                        ? "var(--bg-user-msg)"
                        : isSystem
                        ? "var(--status-err-bg)"
                        : "var(--bg-assistant-msg)",
                      borderColor: isSystem
                        ? "var(--status-err-text)"
                        : "var(--border-subtle)",
                      color: isSystem
                        ? "var(--status-err-text)"
                        : "var(--text-primary)",
                      boxShadow: "var(--shadow-card)",
                    }}
                  >
                    <div className="mb-1.5 flex items-center justify-between text-[10px] font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                      <span>{isUser ? "You" : isSystem ? "System" : "INIYA"}</span>
                      {!isUser && !isSystem && (
                        <button
                          type="button"
                          onClick={() => handleCopyMessage(msg.content, idx)}
                          className="flex items-center gap-1 rounded bg-transparent px-1.5 py-0.5 text-[10px] text-[var(--text-muted)] hover:text-[var(--text-primary)]"
                        >
                          {copiedMsgIdx === idx ? (
                            <>
                              <Check className="h-3 w-3 text-[var(--accent)]" />
                              Copied
                            </>
                          ) : (
                            <>
                              <Copy className="h-3 w-3" />
                              Copy
                            </>
                          )}
                        </button>
                      )}
                    </div>

                    {isUser || isSystem ? (
                      <div className="whitespace-pre-wrap">{msg.content}</div>
                    ) : (
                      <MarkdownMessage
                        content={msg.content}
                        onPreviewDiff={handlePreviewDiff}
                        onApplyEdit={requestApplyEdit}
                      />
                    )}

                    {msg.appliedEdits && msg.appliedEdits.length > 0 && (
                      <div className="mt-2 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-2 text-xs">
                        <div className="font-semibold text-[var(--accent)]">
                          Auto-Applied Edits
                          {msg.verificationPassed !== null &&
                            msg.verificationPassed !== undefined &&
                            ` · Verification: ${msg.verificationPassed ? "PASSED" : "FAILED"}`}
                        </div>
                        {msg.appliedEdits.map((ae, i) => (
                          <div key={i} className="text-[11px] text-[var(--text-secondary)]">
                            {ae.path}: {ae.written ? "written (backup saved)" : `failed (${ae.error})`}
                          </div>
                        ))}
                      </div>
                    )}

                    {msg.meta && (
                      <div className="mt-2 text-[11px] text-[var(--text-muted)]">
                        {msg.meta}
                      </div>
                    )}
                  </div>
                );
              })}

              {/* Loading / Processing Bubble */}
              {busy && (
                <div
                  className="mx-auto flex max-w-3xl items-center gap-3 rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-assistant-msg)] px-4 py-3 text-xs text-[var(--text-secondary)]"
                  style={{ boxShadow: "var(--shadow-card)" }}
                >
                  <Loader2 className="h-4 w-4 animate-spin text-[var(--accent)]" />
                  <span>{statusText}</span>
                </div>
              )}
            </div>
            <div className="shrink-0 border-t border-[var(--border-subtle)] p-4">
              <div className="mx-auto max-w-3xl">{composerBox}</div>
            </div>
          </>
        )}
      </main>

      {/* Collapsible Right Artifacts, Analysis & Simplified MCP Panel */}
      {rightOpen && (
        <aside className="flex h-full min-h-0 w-96 shrink-0 flex-col border-l border-[var(--border-subtle)] bg-[var(--bg-panel)]">
          <div className="flex shrink-0 border-b border-[var(--border-subtle)] text-xs">
            {(
              [
                ["analysis", "Folder Analysis"],
                ["artifact", "Artifacts"],
                ["mcp", "MCP & Logs"],
              ] as const
            ).map(([id, label]) => (
              <button
                key={id}
                type="button"
                onClick={() => setRightTab(id)}
                className={`flex-1 bg-transparent py-3 font-medium transition ${
                  rightTab === id
                    ? "border-b-2 border-[var(--accent)] text-[var(--text-primary)]"
                    : "text-[var(--text-muted)] hover:text-[var(--text-primary)]"
                }`}
              >
                {label}
              </button>
            ))}
          </div>

          <div className="min-h-0 flex-1 overflow-y-auto p-4 text-xs">
            {rightTab === "analysis" && (
              <div className="space-y-4">
                {!analysis ? (
                  <p className="text-[var(--text-muted)]">
                    Use Browse or Analyze in the sidebar to inspect stacks, file
                    interconnections, and codebase hygiene.
                  </p>
                ) : (
                  <>
                    <div className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-3">
                      <div className="font-semibold text-[var(--text-primary)]">
                        {analysis.workspace}
                      </div>
                      <div className="mt-1 text-[var(--text-secondary)]">
                        {analysis.total_files} files ·{" "}
                        {analysis.detected_stacks.join(", ") || "Unknown stack"}
                      </div>
                      {analysis.entrypoints.length > 0 && (
                        <div className="mt-2 flex items-center gap-1.5">
                          <select
                            value={launchTarget}
                            onChange={(e) => setLaunchTarget(e.target.value)}
                            className="flex-1 rounded border border-[var(--border-subtle)] bg-[var(--bg-input)] px-2 py-1 text-[11px]"
                          >
                            {analysis.entrypoints.map((ep) => (
                              <option key={ep} value={ep}>
                                {ep}
                              </option>
                            ))}
                          </select>
                          <button
                            type="button"
                            onClick={requestLaunchApp}
                            className="rounded bg-[var(--accent)] px-2.5 py-1 text-[11px] font-semibold text-[var(--accent-fg)]"
                          >
                            Launch
                          </button>
                        </div>
                      )}
                    </div>

                    {analysis.interconnections &&
                      analysis.interconnections.length > 0 && (
                        <div className="space-y-1.5">
                          <div className="flex items-center gap-1 font-semibold text-[var(--text-muted)]">
                            <GitBranch className="h-3.5 w-3.5 text-[var(--accent)]" />
                            File Interconnections
                          </div>
                          <div className="space-y-1 rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-2.5 font-mono text-[11px] text-[var(--text-secondary)]">
                            {analysis.interconnections.map((edge, idx) => (
                              <div key={idx} className="truncate" title={edge}>
                                {edge}
                              </div>
                            ))}
                          </div>
                        </div>
                      )}

                    {analysis.findings.length > 0 && (
                      <div className="space-y-1.5">
                        <div className="font-semibold text-[var(--text-muted)]">
                          Findings
                        </div>
                        {analysis.findings.map((f, i) => (
                          <div
                            key={i}
                            className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-2.5"
                          >
                            <div className="font-semibold text-[var(--accent)]">
                              {f.title}
                            </div>
                            <div className="mt-0.5 text-[var(--text-secondary)]">
                              {f.detail}
                            </div>
                          </div>
                        ))}
                      </div>
                    )}

                    <div>
                      <div className="mb-1.5 font-semibold text-[var(--text-muted)]">
                        Workspace Tree (click file to inspect)
                      </div>
                      <FileTree
                        nodes={analysis.tree}
                        onSelectFile={handleInspectFile}
                      />
                    </div>
                    {verifyOutput && (
                      <pre className="whitespace-pre-wrap rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-code)] p-2.5 text-[11px] text-[var(--text-secondary)]">
                        {verifyOutput}
                      </pre>
                    )}
                  </>
                )}
              </div>
            )}

            {rightTab === "artifact" && (
              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-[var(--text-muted)]">
                    Output / File Preview
                  </span>
                  {artifact && (
                    <button
                      type="button"
                      onClick={handleCopyArtifact}
                      className="flex items-center gap-1 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-2 py-1 text-[11px] text-[var(--text-secondary)] hover:border-[var(--accent)]"
                    >
                      {copied ? (
                        <>
                          <Check className="h-3 w-3 text-[var(--accent)]" />
                          Copied
                        </>
                      ) : (
                        <>
                          <Copy className="h-3 w-3" />
                          Copy
                        </>
                      )}
                    </button>
                  )}
                </div>
                <pre className="whitespace-pre-wrap rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-code)] p-3 font-mono text-xs text-[var(--text-primary)]">
                  {artifact ||
                    "Generated plans, diffs, and inspected files appear here."}
                </pre>
              </div>
            )}

            {rightTab === "mcp" && (
              <div className="space-y-4">
                <div>
                  <div className="mb-2 flex items-center gap-1.5 font-semibold text-[var(--text-muted)]">
                    <Terminal className="h-3.5 w-3.5 text-[var(--accent)]" />{" "}
                    Simplified MCP Connections
                  </div>
                  <div className="space-y-2">
                    {mcpServers.map((s) => (
                      <div
                        key={s.name}
                        className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-2.5"
                      >
                        <div className="flex items-center justify-between">
                          <span className="font-semibold text-[var(--text-primary)]">
                            {s.name}
                          </span>
                          <div className="flex items-center gap-1">
                            <button
                              type="button"
                              onClick={() => handleTestMcp(s.name)}
                              className="rounded border border-[var(--border-subtle)] px-2 py-0.5 text-[10px] text-[var(--text-secondary)] hover:border-[var(--accent)]"
                            >
                              Test
                            </button>
                            <button
                              type="button"
                              onClick={() => handleToggleMcp(s.name, !s.enabled)}
                              className="rounded px-2 py-0.5 text-[10px] font-semibold"
                              style={{
                                backgroundColor: s.enabled
                                  ? "var(--status-ok-bg)"
                                  : "var(--bg-app)",
                                color: s.enabled
                                  ? "var(--status-ok-text)"
                                  : "var(--text-muted)",
                              }}
                            >
                              {s.enabled ? "Enabled" : "Disabled"}
                            </button>
                          </div>
                        </div>
                        <div className="mt-1 text-[var(--text-secondary)]">
                          {s.description}
                        </div>
                      </div>
                    ))}
                  </div>
                  {mcpTestMsg && (
                    <div className="mt-2 rounded bg-[var(--bg-surface)] p-2 text-[11px] text-[var(--accent)]">
                      {mcpTestMsg}
                    </div>
                  )}

                  <div className="mt-3 space-y-1.5 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-2.5">
                    <div className="font-semibold text-[var(--text-primary)]">
                      Quick Add MCP Server
                    </div>
                    <input
                      value={newMcpName}
                      onChange={(e) => setNewMcpName(e.target.value)}
                      placeholder="Name (e.g. fetch)"
                      className="w-full rounded border border-[var(--border-subtle)] bg-[var(--bg-input)] px-2 py-1 text-[var(--text-primary)]"
                    />
                    <div className="flex gap-1">
                      <input
                        value={newMcpCmd}
                        onChange={(e) => setNewMcpCmd(e.target.value)}
                        placeholder="Command (npx/uvx)"
                        className="w-28 rounded border border-[var(--border-subtle)] bg-[var(--bg-input)] px-2 py-1 text-[var(--text-primary)]"
                      />
                      <input
                        value={newMcpArgs}
                        onChange={(e) => setNewMcpArgs(e.target.value)}
                        placeholder="Args"
                        className="flex-1 rounded border border-[var(--border-subtle)] bg-[var(--bg-input)] px-2 py-1 text-[var(--text-primary)]"
                      />
                    </div>
                    <button
                      type="button"
                      onClick={handleAddMcp}
                      className="rounded bg-[var(--accent)] px-2.5 py-1 text-[11px] font-semibold text-[var(--accent-fg)]"
                    >
                      Add Server
                    </button>
                  </div>
                </div>

                <div>
                  <div className="mb-2 font-semibold text-[var(--text-muted)]">
                    Recent Audit Logs
                  </div>
                  <div className="space-y-1.5">
                    {logs.slice(0, 10).map((entry, idx) => (
                      <div
                        key={idx}
                        className="rounded-md border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-2.5 py-1.5 text-[11px] text-[var(--text-secondary)]"
                      >
                        <span className="font-medium text-[var(--accent)]">
                          {String(entry.action)}
                        </span>{" "}
                        · {String(entry.provider || "local")}
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            )}
          </div>
        </aside>
      )}

      <MemoryModal
        open={memoryModalOpen}
        onClose={() => setMemoryModalOpen(false)}
        memories={memories}
        graph={memoryGraph}
        onAdd={handleAddMemory}
        onDelete={handleDeleteMemory}
        onAddRelation={handleAddRelation}
        onDeleteNode={handleDeleteNode}
      />
      <SkillsModal
        open={skillsModalOpen}
        onClose={() => setSkillsModalOpen(false)}
        skills={skills}
        officeCaps={officeCaps}
        onCreateSkill={handleCreateSkill}
      />
      <HelpModal
        open={helpModalOpen}
        onClose={() => setHelpModalOpen(false)}
      />
      <SettingsModal
        open={settingsModalOpen}
        onClose={() => setSettingsModalOpen(false)}
        theme={theme}
        onThemeChange={setTheme}
        mode={mode}
        onModeChange={handleModeChange}
        providers={providers}
        ramInfo={ramInfo}
        mcpServers={mcpServers}
        onRefresh={refreshState}
        onPullOllama={handlePullOllama}
        onSaveSecret={handleSaveSecret}
      />
    </div>
  );
}

function ChatRow({
  chat,
  active,
  onSelect,
  onPin,
  onDelete,
}: {
  chat: ChatSession;
  active: boolean;
  onSelect: () => void;
  onPin: () => void;
  onDelete: () => void;
}) {
  return (
    <div
      className="group flex items-center justify-between rounded-lg px-2 py-1.5 text-xs transition"
      style={{
        backgroundColor: active ? "var(--bg-surface)" : "transparent",
        color: active ? "var(--text-primary)" : "var(--text-secondary)",
      }}
    >
      <button
        type="button"
        onClick={onSelect}
        className="flex min-w-0 flex-1 items-center gap-2 bg-transparent text-left"
        style={{
          color: active ? "var(--text-primary)" : "var(--text-secondary)",
        }}
      >
        <MessageSquare className="h-3.5 w-3.5 shrink-0 text-[var(--text-muted)]" />
        <span className="truncate">{chat.title}</span>
      </button>
      <div className="ml-1 flex shrink-0 items-center gap-0.5 opacity-75 group-hover:opacity-100">
        <button
          type="button"
          onClick={onPin}
          title={chat.pinned ? "Unpin chat" : "Pin chat"}
          className="rounded bg-transparent p-1 text-[var(--text-muted)] hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)]"
        >
          {chat.pinned ? (
            <PinOff className="h-3 w-3 text-[var(--accent)]" />
          ) : (
            <Pin className="h-3 w-3" />
          )}
        </button>
        <button
          type="button"
          onClick={onDelete}
          title="Delete chat"
          className="rounded bg-transparent p-1 text-[var(--text-muted)] hover:bg-[var(--bg-surface-hover)] hover:text-[var(--text-primary)]"
        >
          <Trash2 className="h-3 w-3" />
        </button>
      </div>
    </div>
  );
}
