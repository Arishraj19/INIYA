import { useEffect, useState } from "react";
import {
  FolderSearch,
  Cpu,
  Send,
  Sparkles,
  Wrench,
  Layers,
  Terminal,
  RefreshCw,
  CheckCircle2,
} from "lucide-react";
import {
  apiGet,
  apiPost,
  McpServerInfo,
  TreeNode,
  WorkspaceAnalysis,
} from "./api";

type Workflow = "coworker" | "analyze" | "restructure" | "idea_to_app";
type RightTab = "analysis" | "artifact" | "mcp";

interface ChatMessage {
  role: "user" | "assistant" | "system";
  content: string;
  meta?: string;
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
    <ul className="space-y-0.5 text-xs text-[#c7c3ba]">
      {nodes.map((node) => (
        <li key={node.path}>
          <button
            type="button"
            onClick={() => node.type === "file" && onSelectFile(node.path)}
            className="w-full truncate rounded px-1.5 py-0.5 text-left hover:bg-[#2a2926]"
            style={{ paddingLeft: `${depth * 12 + 6}px` }}
          >
            <span className="mr-1.5 text-[#9c968b]">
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
  const [workspacePath, setWorkspacePath] = useState(".");
  const [workflow, setWorkflow] = useState<Workflow>("coworker");
  const [mode, setMode] = useState<"local" | "hybrid" | "online">("local");
  const [provider, setProvider] = useState("ollama");
  const [rightTab, setRightTab] = useState<RightTab>("analysis");

  const [prompt, setPrompt] = useState("");
  const [busy, setBusy] = useState(false);
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      role: "assistant",
      content:
        "INIYA Coworker ready. Open a project folder to analyze structure, restructure code, or build an app from an idea.",
    },
  ]);
  const [analysis, setAnalysis] = useState<WorkspaceAnalysis | null>(null);
  const [artifact, setArtifact] = useState<string>("");
  const [mcpServers, setMcpServers] = useState<McpServerInfo[]>([]);
  const [logs, setLogs] = useState<Record<string, unknown>[]>([]);
  const [ramInfo, setRamInfo] = useState<string>("8 GB budget");
  const [backendOnline, setBackendOnline] = useState(false);
  const [verifyOutput, setVerifyOutput] = useState<string>("");

  async function refreshState() {
    try {
      const [health, cfgResp, logsResp] = await Promise.all([
        apiGet<{ metrics?: { ram_used_gb?: number; ram_total_gb?: number } }>("/api/health"),
        apiGet<{
          config: { execution_mode: "local" | "hybrid" | "online" };
          mcp_servers: McpServerInfo[];
        }>("/api/config"),
        apiGet<{ logs: Record<string, unknown>[] }>("/api/logs"),
      ]);
      setBackendOnline(true);
      setMode(cfgResp.config.execution_mode);
      setMcpServers(cfgResp.mcp_servers || []);
      setLogs(logsResp.logs || []);
      if (health.metrics?.ram_used_gb && health.metrics?.ram_total_gb) {
        setRamInfo(`${health.metrics.ram_used_gb} / ${health.metrics.ram_total_gb} GB RAM`);
      }
    } catch {
      setBackendOnline(false);
    }
  }

  useEffect(() => {
    refreshState();
  }, []);

  async function handleModeChange(nextMode: "local" | "hybrid" | "online") {
    setMode(nextMode);
    try {
      await apiPost("/api/config", { execution_mode: nextMode });
      refreshState();
    } catch (err) {
      setMessages((m) => [
        ...m,
        { role: "system", content: `Config update failed: ${String(err)}` },
      ]);
    }
  }

  async function handleAnalyzeFolder() {
    setBusy(true);
    try {
      const res = await apiPost<WorkspaceAnalysis>("/api/workspace/analyze", {
        path: workspacePath,
      });
      setAnalysis(res);
      setRightTab("analysis");
      refreshState();
    } catch (err) {
      setMessages((m) => [
        ...m,
        { role: "system", content: `Analyze failed: ${String(err)}` },
      ]);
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
    } catch (err) {
      setMessages((m) => [
        ...m,
        { role: "system", content: `Read failed: ${String(err)}` },
      ]);
    }
  }

  async function handleVerifyWorkspace() {
    setBusy(true);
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
      refreshState();
    } catch (err) {
      setVerifyOutput(`Verify error: ${String(err)}`);
    } finally {
      setBusy(false);
    }
  }

  async function handleSend() {
    const goal = prompt.trim();
    if (!goal || busy) return;
    setPrompt("");
    setMessages((m) => [...m, { role: "user", content: goal }]);
    setBusy(true);

    try {
      const res = await apiPost<{ provider: string; model: string; reply: string }>(
        "/api/coworker/chat",
        {
          goal,
          workflow,
          workspace: workspacePath,
          provider,
        }
      );
      setMessages((m) => [
        ...m,
        {
          role: "assistant",
          content: res.reply,
          meta: `${res.provider} · ${res.model}`,
        },
      ]);
      setArtifact(res.reply);
      setRightTab("artifact");
      refreshState();
    } catch (err) {
      setMessages((m) => [
        ...m,
        { role: "system", content: `Error: ${String(err)}` },
      ]);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="flex h-screen w-screen overflow-hidden bg-[#1b1a18] text-[#eceae4]">
      {/* Left Sidebar (Claude Desktop style) */}
      <aside className="flex w-72 flex-col border-r border-[#2e2c28] bg-[#161513] p-4">
        <div className="mb-5 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Sparkles className="h-5 w-5 text-[#d97757]" />
            <span className="text-base font-semibold tracking-tight">INIYA</span>
          </div>
          <span
            className={`rounded-full px-2 py-0.5 text-[11px] ${
              backendOnline
                ? "bg-emerald-950 text-emerald-300"
                : "bg-rose-950 text-rose-300"
            }`}
          >
            {backendOnline ? "Connected" : "Offline"}
          </span>
        </div>

        <label className="mb-1 text-xs font-medium text-[#9c968b]">
          Project Folder
        </label>
        <div className="mb-3 flex gap-1.5">
          <input
            value={workspacePath}
            onChange={(e) => setWorkspacePath(e.target.value)}
            className="w-full rounded-lg border border-[#32302c] bg-[#22211e] px-2.5 py-1.5 text-xs focus:border-[#d97757] focus:outline-none"
            placeholder="D:\MyProject"
          />
          <button
            onClick={handleAnalyzeFolder}
            disabled={busy}
            title="Analyze Project Folder"
            className="rounded-lg bg-[#2a2824] p-1.5 text-[#d97757] hover:bg-[#35322d]"
          >
            <FolderSearch className="h-4 w-4" />
          </button>
        </div>

        <div className="mb-4 space-y-1">
          <div className="mb-1 text-xs font-medium text-[#9c968b]">
            Coworker Workflows
          </div>
          {(
            [
              ["coworker", "Coworker Chat", Sparkles],
              ["analyze", "Analyze & Maintain", FolderSearch],
              ["restructure", "Restructure Codebase", Wrench],
              ["idea_to_app", "Idea → Real-Time App", Layers],
            ] as const
          ).map(([id, label, Icon]) => (
            <button
              key={id}
              onClick={() => setWorkflow(id)}
              className={`flex w-full items-center gap-2 rounded-lg px-2.5 py-2 text-left text-xs transition ${
                workflow === id
                  ? "bg-[#2b2925] text-[#eceae4]"
                  : "text-[#a6a197] hover:bg-[#22211e]"
              }`}
            >
              <Icon className="h-3.5 w-3.5 text-[#d97757]" />
              {label}
            </button>
          ))}
        </div>

        <div className="mb-4">
          <div className="mb-1.5 text-xs font-medium text-[#9c968b]">
            Execution Mode
          </div>
          <div className="grid grid-cols-3 gap-1 rounded-lg bg-[#22211e] p-1 text-xs">
            {(["local", "hybrid", "online"] as const).map((m) => (
              <button
                key={m}
                onClick={() => handleModeChange(m)}
                className={`rounded-md py-1 capitalize ${
                  mode === m
                    ? "bg-[#d97757] font-medium text-[#161513]"
                    : "text-[#a6a197] hover:text-[#eceae4]"
                }`}
              >
                {m}
              </button>
            ))}
          </div>
        </div>

        <div className="mt-auto rounded-xl border border-[#2e2c28] bg-[#1e1d1a] p-3 text-xs text-[#a6a197]">
          <div className="flex items-center justify-between">
            <span className="flex items-center gap-1.5 text-[#eceae4]">
              <Cpu className="h-3.5 w-3.5 text-[#d97757]" />
              {ramInfo}
            </span>
            <button onClick={refreshState} title="Refresh status">
              <RefreshCw className="h-3.5 w-3.5 hover:text-[#eceae4]" />
            </button>
          </div>
          <div className="mt-1 text-[11px]">
            EXPLORE → PLAN → ACT → VERIFY
          </div>
        </div>
      </aside>

      {/* Center Conversation & Coworker Stream */}
      <main className="flex flex-1 flex-col bg-[#1b1a18]">
        <header className="flex items-center justify-between border-b border-[#2e2c28] px-6 py-3">
          <div className="text-sm font-medium">
            Workflow:{" "}
            <span className="text-[#d97757]">{workflow.replaceAll("_", " ")}</span>
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={handleVerifyWorkspace}
              disabled={busy}
              className="flex items-center gap-1 rounded-lg border border-[#32302c] bg-[#22211e] px-2.5 py-1 text-xs text-[#c7c3ba] hover:border-[#d97757] hover:text-[#eceae4]"
            >
              <CheckCircle2 className="h-3.5 w-3.5 text-[#d97757]" />
              Verify
            </button>
            <select
              value={provider}
              onChange={(e) => setProvider(e.target.value)}
              className="rounded-lg border border-[#32302c] bg-[#22211e] px-2.5 py-1 text-xs focus:outline-none"
            >
              <option value="ollama">Ollama (Local)</option>
              <option value="llama_cpp">llama.cpp (Local GGUF)</option>
              <option value="anthropic">Claude API (Online)</option>
              <option value="openai_compatible">OpenAI-Compatible (Online)</option>
            </select>
          </div>
        </header>

        <div className="flex-1 space-y-4 overflow-y-auto px-6 py-5">
          {messages.map((msg, idx) => (
            <div
              key={idx}
              className={`max-w-3xl rounded-2xl px-4 py-3 text-sm leading-relaxed ${
                msg.role === "user"
                  ? "ml-auto bg-[#2b2925] text-[#eceae4]"
                  : msg.role === "system"
                  ? "border border-rose-800/60 bg-rose-950/30 text-rose-200"
                  : "bg-[#22211e] text-[#e3e0d8]"
              }`}
            >
              <div className="whitespace-pre-wrap">{msg.content}</div>
              {msg.meta && (
                <div className="mt-2 text-[11px] text-[#8d887e]">{msg.meta}</div>
              )}
            </div>
          ))}
        </div>

        <div className="border-t border-[#2e2c28] p-4">
          <div className="mx-auto flex max-w-3xl items-end gap-2 rounded-2xl border border-[#35332e] bg-[#242320] p-2.5">
            <textarea
              rows={2}
              value={prompt}
              onChange={(e) => setPrompt(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && (e.ctrlKey || !e.shiftKey)) {
                  e.preventDefault();
                  handleSend();
                }
              }}
              placeholder="Ask INIYA to analyze your project, restructure modules, or build an app..."
              className="flex-1 resize-none bg-transparent text-sm text-[#eceae4] placeholder-[#7f7a71] focus:outline-none"
            />
            <button
              onClick={handleSend}
              disabled={busy}
              className="rounded-xl bg-[#d97757] p-2 text-[#161513] transition hover:bg-[#e58565] disabled:opacity-50"
            >
              <Send className="h-4 w-4" />
            </button>
          </div>
        </div>
      </main>

      {/* Right Artifacts & Workspace Inspector */}
      <aside className="flex w-96 flex-col border-l border-[#2e2c28] bg-[#181715]">
        <div className="flex border-b border-[#2e2c28] text-xs">
          {(
            [
              ["analysis", "Folder Analysis"],
              ["artifact", "Artifacts"],
              ["mcp", "MCP & Logs"],
            ] as const
          ).map(([id, label]) => (
            <button
              key={id}
              onClick={() => setRightTab(id)}
              className={`flex-1 py-3 font-medium ${
                rightTab === id
                  ? "border-b-2 border-[#d97757] text-[#eceae4]"
                  : "text-[#8d887e] hover:text-[#eceae4]"
              }`}
            >
              {label}
            </button>
          ))}
        </div>

        <div className="flex-1 overflow-y-auto p-4 text-xs">
          {rightTab === "analysis" && (
            <div className="space-y-4">
              {!analysis ? (
                <p className="text-[#8d887e]">
                  Click the folder icon on the left to inspect files, stacks, and
                  codebase hygiene.
                </p>
              ) : (
                <>
                  <div className="rounded-xl border border-[#2e2c28] bg-[#201f1c] p-3">
                    <div className="font-medium text-[#eceae4]">
                      {analysis.workspace}
                    </div>
                    <div className="mt-1 text-[#9c968b]">
                      {analysis.total_files} files ·{" "}
                      {analysis.detected_stacks.join(", ") || "Unknown stack"}
                    </div>
                  </div>

                  {analysis.findings.length > 0 && (
                    <div className="space-y-1.5">
                      <div className="font-medium text-[#9c968b]">Findings</div>
                      {analysis.findings.map((f, i) => (
                        <div
                          key={i}
                          className="rounded-lg border border-[#32302c] bg-[#22211e] p-2.5"
                        >
                          <div className="font-medium text-[#d97757]">
                            {f.title}
                          </div>
                          <div className="mt-0.5 text-[#b5b0a6]">{f.detail}</div>
                        </div>
                      ))}
                    </div>
                  )}

                  <div>
                    <div className="mb-1.5 font-medium text-[#9c968b]">
                      Workspace Tree (click file to inspect)
                    </div>
                    <FileTree
                      nodes={analysis.tree}
                      onSelectFile={handleInspectFile}
                    />
                  </div>
                  {verifyOutput && (
                    <pre className="whitespace-pre-wrap rounded-lg border border-[#2e2c28] bg-[#201f1c] p-2.5 text-[11px] text-[#c7c3ba]">
                      {verifyOutput}
                    </pre>
                  )}
                </>
              )}
            </div>
          )}

          {rightTab === "artifact" && (
            <pre className="whitespace-pre-wrap rounded-xl border border-[#2e2c28] bg-[#201f1c] p-3 font-mono text-xs text-[#e0ddd5]">
              {artifact || "Generated plans, diffs, and app blueprints appear here."}
            </pre>
          )}

          {rightTab === "mcp" && (
            <div className="space-y-4">
              <div>
                <div className="mb-2 flex items-center gap-1.5 font-medium text-[#9c968b]">
                  <Terminal className="h-3.5 w-3.5" /> Configured MCP Servers
                </div>
                <div className="space-y-2">
                  {mcpServers.map((s) => (
                    <div
                      key={s.name}
                      className="rounded-lg border border-[#2e2c28] bg-[#201f1c] p-2.5"
                    >
                      <div className="flex items-center justify-between">
                        <span className="font-medium text-[#eceae4]">
                          {s.name}
                        </span>
                        <span className="text-[11px] text-[#9c968b]">
                          {s.enabled ? "enabled" : "disabled"} ·{" "}
                          {s.permissions.join(",")}
                        </span>
                      </div>
                      <div className="mt-1 text-[#9c968b]">{s.description}</div>
                    </div>
                  ))}
                </div>
              </div>

              <div>
                <div className="mb-2 font-medium text-[#9c968b]">
                  Recent Audit Logs
                </div>
                <div className="space-y-1.5">
                  {logs.slice(0, 10).map((entry, idx) => (
                    <div
                      key={idx}
                      className="rounded border border-[#2e2c28] bg-[#201f1c] px-2.5 py-1.5 text-[11px]"
                    >
                      <span className="text-[#d97757]">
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
    </div>
  );
}
