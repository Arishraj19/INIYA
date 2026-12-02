export const BACKEND_URL =
  typeof window !== "undefined" &&
  window.location.protocol.startsWith("http") &&
  window.location.port !== "1420"
    ? ""
    : "http://127.0.0.1:8765";

export interface TreeNode {
  name: string;
  path: string;
  type: "dir" | "file";
  children?: TreeNode[];
}

export interface WorkspaceAnalysis {
  workspace: string;
  total_files: number;
  truncated: boolean;
  total_bytes: number;
  detected_stacks: string[];
  extensions: Record<string, number>;
  entrypoints: string[];
  interconnections?: string[];
  findings: { severity: string; title: string; detail: string }[];
  tree: TreeNode[];
}

export interface McpServerInfo {
  name: string;
  enabled: boolean;
  transport: string;
  command: string;
  command_available?: boolean;
  args?: string[];
  permissions: string[];
  description: string;
}

export async function apiGet<T>(path: string): Promise<T> {
  const res = await fetch(`${BACKEND_URL}${path}`);
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || `Request failed: ${res.status}`);
  return data as T;
}

export async function apiPost<T>(path: string, body: unknown): Promise<T> {
  const res = await fetch(`${BACKEND_URL}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || `Request failed: ${res.status}`);
  return data as T;
}
