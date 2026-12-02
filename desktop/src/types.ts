export type Workflow = "coworker" | "analyze" | "restructure" | "idea_to_app";
export type RightTab = "analysis" | "artifact" | "mcp";
export type ThemeName = "dark" | "light" | "modern" | "classic";
export type ExecutionMode = "local" | "hybrid" | "online";
export type PermissionMode = "manual" | "auto";

export interface ProposedEdit {
  path: string;
  language: string;
  content: string;
}

export interface AppliedEditResult {
  path: string;
  written: boolean;
  backup_path?: string | null;
  error?: string;
}

export interface ChatMessage {
  role: "user" | "assistant" | "system";
  content: string;
  meta?: string;
  proposedEdits?: ProposedEdit[];
  appliedEdits?: AppliedEditResult[];
  verificationPassed?: boolean | null;
}

export interface ChatSession {
  id: string;
  title: string;
  pinned: boolean;
  workflow: Workflow;
  messages: ChatMessage[];
  updatedAt: string;
}

export interface MemoryItem {
  id: number;
  content: string;
  category: string;
  created_at: string;
}

export interface MemoryGraphNode {
  id: number;
  label: string;
  kind: string;
  summary: string;
}

export interface MemoryGraphEdge {
  id: number;
  source_id: number;
  source_label: string;
  relation: string;
  target_id: number;
  target_label: string;
}

export interface MemoryGraphData {
  nodes: MemoryGraphNode[];
  edges: MemoryGraphEdge[];
}

export interface SkillInfo {
  name: string;
  command: string;
  description: string;
  triggers: string[];
  body: string;
}

export interface ProviderStatus {
  enabled: boolean;
  running?: boolean;
  configured?: boolean;
  default_model?: string;
  models?: string[];
  installed_models?: string[];
  api_key_env?: string;
  error?: string | null;
}
