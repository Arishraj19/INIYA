import { useState } from "react";
import { Check, Copy, FileDiff, Play } from "lucide-react";

interface Segment {
  type: "text" | "code";
  content: string;
  lang?: string;
  filePath?: string;
}

function splitMarkdownSegments(raw: string): Segment[] {
  const segments: Segment[] = [];
  const fenceRegex = /```([^\r\n`]*)\r?\n([\s\S]*?)```/g;
  let lastIndex = 0;
  let match: RegExpExecArray | null;

  while ((match = fenceRegex.exec(raw)) !== null) {
    if (match.index > lastIndex) {
      segments.push({ type: "text", content: raw.slice(lastIndex, match.index) });
    }
    const header = match[1].trim();
    const colonIdx = header.indexOf(":");
    const lang = colonIdx >= 0 ? header.slice(0, colonIdx).trim() : header;
    const filePath = colonIdx >= 0 ? header.slice(colonIdx + 1).trim() : undefined;
    segments.push({
      type: "code",
      content: match[2],
      lang: lang || "code",
      filePath: filePath || undefined,
    });
    lastIndex = fenceRegex.lastIndex;
  }

  if (lastIndex < raw.length) {
    segments.push({ type: "text", content: raw.slice(lastIndex) });
  }
  return segments;
}

function renderInline(line: string, keyPrefix: string) {
  const tokens = line.split(/(`[^`]+`|\*\*[^*]+\*\*)/g);
  return tokens.map((tok, i) => {
    if (tok.startsWith("`") && tok.endsWith("`") && tok.length >= 2) {
      return (
        <code
          key={`${keyPrefix}-${i}`}
          className="rounded border border-[var(--border-subtle)] bg-[var(--bg-code)] px-1.5 py-0.5 font-mono text-[12px] text-[var(--accent)]"
        >
          {tok.slice(1, -1)}
        </code>
      );
    }
    if (tok.startsWith("**") && tok.endsWith("**") && tok.length >= 4) {
      return (
        <strong key={`${keyPrefix}-${i}`} className="font-semibold text-[var(--text-primary)]">
          {tok.slice(2, -2)}
        </strong>
      );
    }
    return <span key={`${keyPrefix}-${i}`}>{tok}</span>;
  });
}

function CodeBlock({
  lang,
  filePath,
  code,
  onPreviewDiff,
  onApplyEdit,
}: {
  lang: string;
  filePath?: string;
  code: string;
  onPreviewDiff?: (path: string, content: string) => void;
  onApplyEdit?: (path: string, content: string) => void;
}) {
  const [copied, setCopied] = useState(false);

  async function handleCopy() {
    try {
      await navigator.clipboard.writeText(code);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      // ignore clipboard restriction
    }
  }

  return (
    <div className="my-3 overflow-hidden rounded-xl border border-[var(--border-strong)] bg-[var(--bg-code)]">
      <div className="flex items-center justify-between border-b border-[var(--border-subtle)] bg-[var(--bg-surface)] px-3 py-1.5 text-[11px]">
        <span className="font-mono font-medium text-[var(--text-secondary)]">
          {filePath ? `${lang} · ${filePath}` : lang}
        </span>
        <div className="flex items-center gap-1.5">
          {filePath && onPreviewDiff && (
            <button
              type="button"
              onClick={() => onPreviewDiff(filePath, code)}
              className="flex items-center gap-1 rounded border border-[var(--border-subtle)] bg-transparent px-2 py-0.5 text-[11px] text-[var(--text-secondary)] hover:border-[var(--accent)] hover:text-[var(--text-primary)]"
            >
              <FileDiff className="h-3 w-3" />
              Diff
            </button>
          )}
          {filePath && onApplyEdit && (
            <button
              type="button"
              onClick={() => onApplyEdit(filePath, code)}
              className="flex items-center gap-1 rounded bg-[var(--accent)] px-2 py-0.5 text-[11px] font-semibold text-[var(--accent-fg)] hover:bg-[var(--accent-hover)]"
            >
              <Play className="h-3 w-3" />
              Apply
            </button>
          )}
          <button
            type="button"
            onClick={handleCopy}
            className="flex items-center gap-1 rounded border border-[var(--border-subtle)] bg-transparent px-2 py-0.5 text-[11px] text-[var(--text-secondary)] hover:border-[var(--accent)] hover:text-[var(--text-primary)]"
          >
            {copied ? (
              <>
                <Check className="h-3 w-3 text-[var(--accent)]" />
                Copied
              </>
            ) : (
              <>
                <Copy className="h-3 w-3" />
                Copy code
              </>
            )}
          </button>
        </div>
      </div>
      <pre className="overflow-x-auto p-3 font-mono text-xs leading-relaxed text-[var(--text-primary)]">
        <code>{code}</code>
      </pre>
    </div>
  );
}

export function MarkdownMessage({
  content,
  onPreviewDiff,
  onApplyEdit,
}: {
  content: string;
  onPreviewDiff?: (path: string, code: string) => void;
  onApplyEdit?: (path: string, code: string) => void;
}) {
  const segments = splitMarkdownSegments(content);

  return (
    <div className="space-y-2 text-sm leading-relaxed">
      {segments.map((seg, sIdx) => {
        if (seg.type === "code") {
          return (
            <CodeBlock
              key={sIdx}
              lang={seg.lang || "code"}
              filePath={seg.filePath}
              code={seg.content}
              onPreviewDiff={onPreviewDiff}
              onApplyEdit={onApplyEdit}
            />
          );
        }

        const lines = seg.content.split(/\r?\n/);
        return (
          <div key={sIdx} className="space-y-1.5">
            {lines.map((line, lIdx) => {
              const trimmed = line.trim();
              if (!trimmed) return <div key={lIdx} className="h-1" />;
              if (trimmed.startsWith("### ")) {
                return (
                  <h4 key={lIdx} className="pt-1 text-sm font-semibold text-[var(--accent)]">
                    {renderInline(trimmed.slice(4), `${sIdx}-${lIdx}`)}
                  </h4>
                );
              }
              if (trimmed.startsWith("## ")) {
                return (
                  <h3 key={lIdx} className="pt-1 text-base font-semibold text-[var(--text-primary)]">
                    {renderInline(trimmed.slice(3), `${sIdx}-${lIdx}`)}
                  </h3>
                );
              }
              if (trimmed.startsWith("# ")) {
                return (
                  <h2 key={lIdx} className="pt-1 text-lg font-bold text-[var(--text-primary)]">
                    {renderInline(trimmed.slice(2), `${sIdx}-${lIdx}`)}
                  </h2>
                );
              }
              if (trimmed.startsWith("- ") || trimmed.startsWith("* ")) {
                return (
                  <div key={lIdx} className="flex gap-2 pl-2">
                    <span className="text-[var(--accent)]">•</span>
                    <span className="flex-1">{renderInline(trimmed.slice(2), `${sIdx}-${lIdx}`)}</span>
                  </div>
                );
              }
              if (/^\d+\.\s/.test(trimmed)) {
                const dotIdx = trimmed.indexOf(".");
                return (
                  <div key={lIdx} className="flex gap-2 pl-2">
                    <span className="font-semibold text-[var(--accent)]">
                      {trimmed.slice(0, dotIdx + 1)}
                    </span>
                    <span className="flex-1">
                      {renderInline(trimmed.slice(dotIdx + 2), `${sIdx}-${lIdx}`)}
                    </span>
                  </div>
                );
              }
              if (trimmed.startsWith("> ")) {
                return (
                  <blockquote
                    key={lIdx}
                    className="border-l-2 border-[var(--accent)] pl-3 text-[var(--text-secondary)] italic"
                  >
                    {renderInline(trimmed.slice(2), `${sIdx}-${lIdx}`)}
                  </blockquote>
                );
              }
              return <p key={lIdx}>{renderInline(line, `${sIdx}-${lIdx}`)}</p>;
            })}
          </div>
        );
      })}
    </div>
  );
}
