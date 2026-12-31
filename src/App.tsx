import { useCallback, useEffect, useMemo, useRef, useState, type CSSProperties, type DragEvent, type PointerEvent as ReactPointerEvent, type KeyboardEvent as ReactKeyboardEvent, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { invoke as tauriInvoke, convertFileSrc } from "@tauri-apps/api/core";
import { emit, listen } from "@tauri-apps/api/event";
import { open, confirm } from "@tauri-apps/plugin-dialog";
import { openUrl } from "@tauri-apps/plugin-opener";
import type { AiAsset, AiDiscoveryResult, AppConfig, ChatAttachment, ChatMessage, JournalEntry, LocalModelFile, ModelInfo, ModelProfile, Section, SystemHardware, SystemMetrics, VideoSettings } from "./types";
import { DEFAULT_CONFIG, PROFILE_TEMPLATE } from "./types";
import { loadAppState, saveAppConfig, subscribe } from "./bridge";
import { audioBlobToWavBase64 } from "./audio";
import { MODEL_ADAPTERS, getModelAdapter } from "./adapters";
import { APP_LANGUAGE_OPTIONS, formatAppDateTime, formatAppMessage, formatAppNumber, formatAppTime, normalizeAppMessageCount, getAppCopy, getAppDirection, getAppShellCopy, getAppSidebarCopy, getIntlLocale } from "./localization";
import { getThemeUiCopy } from "./theme_localization";
import { getAppUiCopy } from "./ui_localization";
import LiveWorkspaceWindow from "./LiveWorkspaceWindow";
import { getAssistantPromptForLanguage } from "./assistant_prompt_localization";
import { getBackendErrorMessage, getBackendErrorMessageWithDetail, getBackendErrorMessageForCode, getTaskEventErrorMessage, isCancellationError } from "./backend_errors";
import { getModelManagerCopy } from "./model_manager_localization";
import { getJournalCopy, getJournalEventFallback, getJournalStatusLabel, getJournalTaskLabel } from "./journal_localization";
import { getWorkerJournalMessage, getWorkerMessage, getWorkerUiCopy } from "./worker_messages";
import { isWorkerEnvelope, parseWorkerStatusEvent } from "./worker_protocol";
import { getDiscoveredLlmProfileDraft } from "./model_discovery";
import { requestProtectorApproval } from "./asko_protector";
import { getVramBudgetSliderMaxMb, recommendMediaResources } from "./media_resources";
import { APP_DEVELOPMENT_BUILD, APP_VERSION } from "./build_info";
import { IMAGE_BACKEND_OPTIONS, normalizeComputeBackend } from "./compute_backends";


type LiveWorkspaceMode = "full" | "compact" | "collapsed";
type LiveWorkspaceBounds = { left: number; top: number; width: number; height: number };
type LiveWorkspacePointer = {
  action: "drag" | "resize";
  pointerId: number;
  startX: number;
  startY: number;
  startLeft: number;
  startTop: number;
  startWidth: number;
  startHeight: number;
};

function loadLiveWorkspaceMode(): LiveWorkspaceMode {
  if (typeof window === "undefined") return "collapsed";
  try {
    const saved = window.localStorage.getItem("az-live-workspace-mode-v1");
    if (saved === "full" || saved === "compact" || saved === "collapsed") return saved;
    return window.localStorage.getItem("az-live-workspace-open-v1") === "1" ? "compact" : "collapsed";
  } catch { return "collapsed"; }
}

function loadLiveWorkspaceBounds(): LiveWorkspaceBounds | null {
  if (typeof window === "undefined") return null;
  try {
    const parsed = JSON.parse(window.localStorage.getItem("az-live-workspace-bounds-v1") || "null") as Partial<LiveWorkspaceBounds> | null;
    if (!parsed || ![parsed.left, parsed.top, parsed.width, parsed.height].every((value) => typeof value === "number" && Number.isFinite(value))) return null;
    return {
      left: Math.max(8, parsed.left as number),
      top: Math.max(56, parsed.top as number),
      width: Math.max(560, parsed.width as number),
      height: Math.max(210, parsed.height as number),
    };
  } catch { return null; }
}

type IconName = "chat" | "image" | "video" | "training" | "models" | "journal" | "settings" | "plus" | "search" | "paperclip" | "send" | "stop" | "chevron" | "refresh" | "folder" | "check" | "cpu" | "spark" | "trash" | "external" | "shield" | "arrow" | "file" | "terminal" | "brain" | "clock" | "warning" | "database" | "info" | "audio" | "mic" | "music" | "headphones" | "wave" | "monitor" | "hard-drive" | "gpu" | "memory" | "globe" | "menu" | "close" | "copy" | "play" | "book" | "layers" | "user";

function Icon({ name, size = 18 }: { name: IconName; size?: number }) {
  const common = { width: size, height: size, viewBox: "0 0 24 24", fill: "none", stroke: "currentColor", strokeWidth: 1.8, strokeLinecap: "round" as const, strokeLinejoin: "round" as const, "aria-hidden": true as const };
  const paths: Record<IconName, ReactNode> = {
    chat: <><path d="M20 11.5a7.5 7.5 0 0 1-7.5 7.5H6l-3 2v-6.5A7.5 7.5 0 1 1 20 11.5Z"/><path d="M8 10h8M8 14h5"/></>,
    image: <><rect x="3" y="4" width="18" height="16" rx="3"/><circle cx="9" cy="10" r="1.5"/><path d="m21 15-5-5L5 20"/></>,
    video: <><rect x="3" y="5" width="13" height="14" rx="2"/><path d="m16 10 5-3v10l-5-3z"/></>,
    training: <><path d="m3 8 9-5 9 5-9 5-9-5Z"/><path d="M7 10.3v5.2c3.2 2.4 6.8 2.4 10 0v-5.2M21 8v7"/></>,
    models: <><rect x="3" y="4" width="18" height="6" rx="2"/><rect x="3" y="14" width="18" height="6" rx="2"/><path d="M7 7h.01M7 17h.01M11 7h6M11 17h6"/></>,
    journal: <><path d="M7 3h10a2 2 0 0 1 2 2v16H7a3 3 0 0 1-3-3V6a3 3 0 0 1 3-3Z"/><path d="M8 8h7M8 12h8M8 16h5"/></>,
    settings: <><circle cx="12" cy="12" r="3"/><path d="m19.4 15 .1.1 1.4 1.1-1.4 2.4-1.7-.7a8 8 0 0 1-1.7 1l-.3 1.8h-2.8l-.3-1.8a8 8 0 0 1-1.7-1l-1.7.7-1.4-2.4 1.4-1.1a7 7 0 0 1 0-2l-1.4-1.1 1.4-2.4 1.7.7a8 8 0 0 1 1.7-1l.3-1.8h2.8l.3 1.8a8 8 0 0 1 1.7 1l1.7-.7 1.4 2.4-1.4 1.1a7 7 0 0 1 0 2Z" transform="translate(-1 -1) scale(.96)"/></>,
    plus: <><path d="M12 5v14M5 12h14"/></>, search: <><circle cx="10.8" cy="10.8" r="6.8"/><path d="m16 16 4.5 4.5"/></>,
    paperclip: <><path d="m8 12.5 6.8-6.8a3.3 3.3 0 0 1 4.7 4.7l-8.8 8.8a5 5 0 0 1-7.1-7.1l8.4-8.4"/></>,
    send: <><path d="m21 3-7.5 18-3.3-7.2L3 10.5 21 3Z"/><path d="M10.2 13.8 21 3"/></>,
    stop: <><rect x="5" y="5" width="14" height="14" rx="3"/></>,
    chevron: <path d="m8 10 4 4 4-4"/>, refresh: <><path d="M20 7v5h-5"/><path d="M4 17v-5h5"/><path d="M5.5 9A7 7 0 0 1 18 6l2 1M4 17l2 1a7 7 0 0 0 12.5-3"/></>,
    folder: <><path d="M3 7a2 2 0 0 1 2-2h5l2 2h7a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7Z"/></>,
    check: <path d="m5 12 4 4L19 6"/>, cpu: <><rect x="6" y="6" width="12" height="12" rx="2"/><path d="M9 9h6v6H9zM9 2v4m6-4v4M9 18v4m6-4v4M2 9h4m-4 6h4m12-6h4m-4 6h4"/></>,
    spark: <><path d="m12 3 1.6 6.4L20 11l-6.4 1.6L12 19l-1.6-6.4L4 11l6.4-1.6L12 3Z"/><path d="m19 16 .7 2.3L22 19l-2.3.7L19 22l-.7-2.3L16 19l2.3-.7L19 16Z"/></>,
    trash: <><path d="M4 7h16M10 11v6m4-6v6M6 7l1 14h10l1-14M9 7V4h6v3"/></>,
    external: <><path d="M14 4h6v6M20 4l-9 9"/><path d="M18 13v5a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h5"/></>,
    shield: <><path d="M12 3 20 6v5c0 5-3.2 8.5-8 10-4.8-1.5-8-5-8-10V6l8-3Z"/><path d="m9 12 2 2 4-4"/></>,
    arrow: <><path d="M5 12h14M13 6l6 6-6 6"/></>,
    file: <><path d="M7 3h7l5 5v13H7a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2Z"/><path d="M14 3v5h5M8 13h8M8 17h8"/></>,
    terminal: <><path d="m4 6 6 6-6 6M13 18h7"/></>,
    brain: <><path d="M12 4a3 3 0 0 0-5.8 1.1A3.5 3.5 0 0 0 5 12a3.5 3.5 0 0 0 1.2 6.9A3 3 0 0 0 12 20M12 4a3 3 0 0 1 5.8 1.1A3.5 3.5 0 0 1 19 12a3.5 3.5 0 0 1-1.2 6.9A3 3 0 0 1 12 20M12 4v16M7 9h3m4 6h3"/></>,
    clock: <><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></>,
    warning: <><path d="M12 3 2.8 19h18.4L12 3Z"/><path d="M12 9v4m0 3h.01"/></>,
    info: <><circle cx="12" cy="12" r="9"/><path d="M12 11v5"/><path d="M12 8h.01"/></>,
    database: <><ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v14c0 1.7 3.6 3 8 3s8-1.3 8-3V5M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"/></>,
    audio: <><path d="M3 10v4m4-8v12m4-16v20m4-15v10m4-13v16m4-11v6"/></>,
    mic: <><rect x="9" y="2" width="6" height="13" rx="3"/><path d="M5 10v2a7 7 0 0 0 14 0v-2M12 19v3m-4 0h8"/></>,
    music: <><path d="M9 18V5l12-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="18" cy="16" r="3"/></>,
    headphones: <><path d="M3 13v-2a9 9 0 0 1 18 0v2"/><rect x="3" y="12" width="5" height="9" rx="2"/><rect x="16" y="12" width="5" height="9" rx="2"/></>,
    wave: <><path d="M2 12h2l2-7 4 14 4-14 4 14 2-7h2"/></>,
    monitor: <><rect x="3" y="4" width="18" height="13" rx="2"/><path d="M12 17v4M8 21h8M9 10h6"/></>,
    "hard-drive": <><rect x="3" y="5" width="18" height="14" rx="2"/><path d="M7 9h10M7 15h.01M11 15h.01"/></>,
    gpu: <><rect x="5" y="5" width="14" height="14" rx="2"/><rect x="9" y="9" width="6" height="6" rx="1"/><path d="M8 2v3m4-3v3m4-3v3M8 19v3m4-3v3m4-3v3M2 8h3m-3 4h3m-3 4h3m14-8h3m-3 4h3m-3 4h3"/></>,
    memory: <><rect x="3" y="7" width="18" height="10" rx="2"/><path d="M6 4v3m4-3v3m4-3v3m4-3v3M6 17v3m4-3v3m4-3v3m4-3v3M7 10h2m2 0h2m2 0h2"/></>,
    globe: <><circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a15 15 0 0 1 0 18M12 3a15 15 0 0 0 0 18"/></>,
    menu: <path d="M4 6h16M4 12h16M4 18h16"/>,
    close: <path d="m18 6-12 12M6 6l12 12"/>,
    copy: <><rect x="8" y="8" width="12" height="12" rx="2"/><path d="M16 8V5a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h3"/></>,
    play: <path d="m7 4 13 8-13 8V4Z"/>,
    book: <><path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v17H6.5A2.5 2.5 0 0 0 4 22V5.5Z"/><path d="M4 5.5V22M8 7h8M8 11h8"/></>,
    layers: <><path d="m12 3 9 5-9 5-9-5 9-5Z"/><path d="m3 12 9 5 9-5M3 16l9 5 9-5"/></>,
    user: <><circle cx="12" cy="8" r="3.3"/><path d="M5 20c.8-3.4 3.2-5.2 7-5.2s6.2 1.8 7 5.2"/></>,
  };
  return <svg {...common}>{paths[name]}</svg>;
}


type ChatContentSegment = { kind: "text"; value: string } | { kind: "code"; value: string; language: string };

/** Backward-compatible device shape shared by legacy CUDA and generic accelerator reports. */
type TrainingEnvironmentDevice = {
  index: number;
  name: string;
  totalMemoryMb?: number;
  backendId?: string;
  deviceApi?: string;
};

function getGpuTelemetrySourceLabel(source: string | null | undefined): string {
  const normalized = (source ?? "").trim();
  if (!normalized) return "";
  if (normalized === "Windows GPU Performance Counters") return "Windows GPU";
  if (normalized === "nvidia-smi") return "NVIDIA";
  if (normalized === "rocm-smi") return "AMD ROCm";
  return normalized.length > 24 ? `${normalized.slice(0, 21)}…` : normalized;
}

/** Build a VRAM history line using the same SVG geometry as CPU/RAM/GPU cards.
 * When adapter capacity is reported, plot true percentage. When capacity is
 * unavailable, auto-scale the observed used-memory range instead of pinning
 * every sample to zero (which produced a misleading flat baseline).
 */
function getVramSparklinePoints(history: readonly SystemMetrics[]): string {
  const samples = history
    .map((item, index) => ({ index, usedMb: item.vramUsedMb, totalMb: item.vramTotalMb }))
    .filter((sample): sample is { index: number; usedMb: number; totalMb: number | null } =>
      typeof sample.usedMb === "number" && Number.isFinite(sample.usedMb) && sample.usedMb >= 0,
    );
  if (samples.length < 2) return "";

  const hasCapacityForEverySample = samples.every((sample) =>
    typeof sample.totalMb === "number" && Number.isFinite(sample.totalMb) && sample.totalMb > 0,
  );

  if (hasCapacityForEverySample) {
    return samples.map((sample) => {
      const x = (sample.index / Math.max(1, history.length - 1)) * 100;
      const percent = Math.max(0, Math.min(100, (sample.usedMb / (sample.totalMb as number)) * 100));
      return `${x},${27 - percent * 0.25}`;
    }).join(" ");
  }

  const minimum = Math.min(...samples.map((sample) => sample.usedMb));
  const maximum = Math.max(...samples.map((sample) => sample.usedMb));
  const observedRange = maximum - minimum;
  if (observedRange <= 0) {
    return samples.map((sample) => `${(sample.index / Math.max(1, history.length - 1)) * 100},14`).join(" ");
  }

  // Keep a little headroom so the line does not touch the card edges. The
  // scale is relative to this visible history window, not a claimed capacity.
  const padding = Math.max(observedRange * 0.15, Math.max(Math.abs(maximum), 1) * 0.002, 1);
  const scaleMinimum = Math.max(0, minimum - padding);
  const scaleMaximum = maximum + padding;
  const scaleRange = Math.max(1, scaleMaximum - scaleMinimum);
  return samples.map((sample) => {
    const x = (sample.index / Math.max(1, history.length - 1)) * 100;
    const normalized = Math.max(0, Math.min(1, (sample.usedMb - scaleMinimum) / scaleRange));
    const y = 24 - normalized * 20;
    return `${x},${y}`;
  }).join(" ");
}

function getPercentSparklinePoints(
  history: readonly SystemMetrics[],
  selectValue: (sample: SystemMetrics) => number | null | undefined,
): string {
  const points = history.map((sample, index) => ({ index, value: selectValue(sample) }))
    .filter((point): point is { index: number; value: number } => typeof point.value === "number" && Number.isFinite(point.value));
  if (points.length < 2) return "";
  return points.map(({ index, value }) => {
    const x = (index / Math.max(1, history.length - 1)) * 100;
    const y = 27 - Math.max(0, Math.min(100, value)) * 0.25;
    return `${x},${y}`;
  }).join(" ");
}

function appendBoundedLogEntry(previous: string[], entry: string): string[] {
  if (!entry || previous[previous.length - 1] === entry) return previous;
  return [...previous.slice(-299), entry];
}

const CODE_LANGUAGES = new Set([
  "c", "cpp", "c++", "csharp", "cs", "css", "html", "java", "javascript", "js", "jsx", "typescript", "ts", "tsx",
  "python", "py", "rust", "rs", "go", "bash", "shell", "sh", "powershell", "ps1", "sql", "yaml", "yml", "toml", "xml",
  "diff", "dockerfile", "makefile", "php", "ruby", "rb", "swift", "kotlin", "kt", "dart", "lua", "r", "perl", "pl",
  "json", "jsonc", "ini", "nginx", "graphql", "proto", "hcl", "terraform", "tf", "vue", "svelte", "scss", "less",
]);
const PLAIN_TEXT_FENCE_TAGS = new Set(["text", "txt", "plain", "plaintext", "quote", "poem", "verse", "prose", "markdown", "md"]);

function looksLikeSourceCode(value: string): boolean {
  const sample = value.trim();
  if (!sample) return false;
  const strongSyntax = /(?:^|\n)\s*(?:import\s+[\w.*{}]+|from\s+[\w.]+\s+import\s+|export\s+(?:default|const|function|class|type|interface)|(?:async\s+)?function\s+\w+|(?:const|let|var)\s+[$\w]+\s*=|(?:def|class|fn|pub\s+fn)\s+\w+|use\s+[\w:]+;|#include\s*[<"]|SELECT\s+.+\s+FROM\s+|<\?php|#!\/|@echo\s+off|(?:print|println|console\.log|printf|echo)\s*\()/i;
  if (strongSyntax.test(sample)) return true;
  const lines = sample.split(/\r?\n/).filter((line) => line.trim().length > 0);
  if (lines.length < 2) return /[{};]|=>|:=/.test(sample);
  const syntaxLines = lines.filter((line) => /[{};]|=>|:=|\b(?:return|yield|elif|else if|catch|try|throw|await)\b/.test(line));
  return syntaxLines.length >= 2 && syntaxLines.length / lines.length >= 0.35;
}

function looksLikeProse(value: string): boolean {
  const lines = value.split(/\r?\n/).map((line) => line.trim()).filter(Boolean);
  if (!lines.length) return false;
  const sourceMarkers = lines.filter((line) => /(?:\b(?:const|let|var|function|return|class|def|import|from|fn|pub|struct|SELECT|INSERT|UPDATE)\b|[{};]|=>|:=|^\s*#include\b)/i.test(line));
  if (sourceMarkers.length > 0) return false;
  const wordyLines = lines.filter((line) => (line.match(/[\p{L}]{2,}/gu) ?? []).length >= 3);
  return wordyLines.length >= Math.max(1, Math.ceil(lines.length * 0.6));
}

/** Separate recognizable source code; natural-language poems and prose stay inline even if a model supplies a misleading code fence label. */
function splitChatContent(content: string): ChatContentSegment[] {
  const segments: ChatContentSegment[] = [];
  const fence = /```([^\r\n`]*)\r?\n([\s\S]*?)(?:```|$)/g;
  let cursor = 0;
  let match: RegExpExecArray | null;
  while ((match = fence.exec(content)) !== null) {
    if (match.index > cursor) segments.push({ kind: "text", value: content.slice(cursor, match.index) });
    const language = (match[1] || "").trim().split(/\s+/, 1)[0].replace(/[^a-zA-Z0-9_+#.-]/g, "").slice(0, 24).toLowerCase();
    const sourceLike = looksLikeSourceCode(match[2]);
    const plainTagged = PLAIN_TEXT_FENCE_TAGS.has(language);
    const proseLike = looksLikeProse(match[2]);
    const isCode = !plainTagged && (sourceLike || (CODE_LANGUAGES.has(language) && !proseLike));
    segments.push(isCode
      ? { kind: "code", value: match[2], language }
      : { kind: "text", value: match[2] });
    cursor = fence.lastIndex;
    if (!match[0].endsWith("```")) break;
  }
  if (cursor < content.length) segments.push({ kind: "text", value: content.slice(cursor) });
  if (segments.length === 0) segments.push({ kind: "text", value: content });
  return segments;
}

/** Conservative visual estimate only; providers may use different tokenizers and chat templates. */
function estimateTextTokens(value: string): number {
  const pieces = value.match(/[\p{L}\p{N}_]+|[^\s]/gu) ?? [];
  return pieces.reduce((total, piece) => {
    const chars = Array.from(piece).length;
    if (/\p{Script=Han}|\p{Script=Hiragana}|\p{Script=Katakana}/u.test(piece)) return total + Math.ceil(chars / 1.5);
    if (/\p{Script=Cyrillic}/u.test(piece)) return total + Math.ceil(chars / 2.5);
    if (/^[0-9]+$/.test(piece)) return total + Math.ceil(chars / 3);
    if (/^[A-Za-z_]+$/.test(piece)) return total + Math.ceil(chars / 4);
    return total + Math.max(1, Math.ceil(chars / 2));
  }, 0);
}

function estimateConversationTokens(messages: Array<{role:string;content:string}>, systemPrompt: string): number {
  const messageTokens = messages.reduce((total, message) => total + estimateTextTokens(message.content) + 4, 0);
  return messageTokens + estimateTextTokens(systemPrompt) + 12;
}

type NumberFieldProps = {
  value: number;
  onChange: (value: number) => void;
  min?: number;
  max?: number;
  step?: number;
  emptyValue?: number;
  className?: string;
  ariaLabel?: string;
  disabled?: boolean;
};

/**
 * Numeric editor that preserves intermediate drafts (including an empty value)
 * while the user is typing. Values are normalized only when the field loses focus,
 * so deleting a leading zero never snaps the cursor/value back mid-edit.
 */
function NumberField({ value, onChange, min, max, step, emptyValue, className, ariaLabel, disabled }: NumberFieldProps) {
  const [draft, setDraft] = useState(String(value));
  const focused = useRef(false);
  useEffect(() => {
    if (!focused.current) setDraft(String(value));
  }, [value]);

  const normalize = (raw: string): number | null => {
    if (raw.trim() === "") {
      const fallback = emptyValue ?? min ?? 0;
      return Math.max(min ?? Number.NEGATIVE_INFINITY, Math.min(max ?? Number.POSITIVE_INFINITY, fallback));
    }
    const parsed = Number(raw);
    if (!Number.isFinite(parsed)) return null;
    let normalized = parsed;
    if (typeof step === "number" && Number.isFinite(step) && step >= 1) {
      const base = min ?? 0;
      const snapped = base + Math.round((normalized - base) / step) * step;
      const stepText = String(step).toLowerCase();
      const decimalPlaces = stepText.includes("e-")
        ? Number(stepText.split("e-")[1])
        : (stepText.split(".")[1] ?? "").length;
      normalized = Number(snapped.toFixed(Math.min(12, decimalPlaces + 2)));
    }
    return Math.max(min ?? Number.NEGATIVE_INFINITY, Math.min(max ?? Number.POSITIVE_INFINITY, normalized));
  };

  return <input
    type="number"
    disabled={disabled}
    value={draft}
    min={min}
    max={max}
    step={step}
    className={className}
    aria-label={ariaLabel}
    onFocus={() => { focused.current = true; }}
    onChange={(event) => {
      const next = event.target.value;
      setDraft(next);
      if (next.trim() === "") return;
      const parsed = Number(next);
      if (Number.isFinite(parsed)) onChange(parsed);
    }}
    onBlur={() => {
      focused.current = false;
      const normalized = normalize(draft);
      if (normalized === null) {
        setDraft(String(value));
        return;
      }
      onChange(normalized);
      setDraft(String(normalized));
    }}
  />;
}

type StorageInfo = {
  root: string;
  locations: Array<{ id: string; path: string; exists: boolean; isWorkspaceRoot: boolean; bytes: number }>;
  cacheExists: boolean;
  cacheBytes: number;
};

function localModelIdentifierFromPath(value: string): string {
  const fileName = value.trim().split(/[\\/]/).pop() ?? "";
  if (!fileName.toLowerCase().endsWith(".gguf")) return "";
  return fileName.slice(0, -5).trim();
}

function profileProbeFingerprint(profile: ModelProfile): string {
  return [profile.providerId, profile.apiProtocol, profile.baseUrl.trim(), profile.apiKeyEnv.trim(), profile.model.trim(), profile.modelPath.trim(), profile.serverPath.trim(), String(profile.enabled)].join("\u001f");
}

function runtimeVerificationFingerprint(profile: ModelProfile): string {
  return [profile.providerId, profile.apiProtocol, profile.baseUrl.trim(), profile.apiKeyEnv.trim(), profile.model.trim(), profile.modelPath.trim(), String(profile.contextLength), String(profile.threads), String(profile.threadsBatch), String(profile.batchSize), String(profile.ubatchSize), String(profile.gpuLayers), profile.computeDevice, profile.flashAttention, profile.fitMode, profile.loadMode, String(profile.kvOffload), profile.kvCacheTypeK, profile.kvCacheTypeV, String(profile.cpuMoe), String(profile.cpuMoeLayers), String(profile.moeCacheMiB), String(profile.allowInsecureHttp), String(profile.enabled)].join("\u001f");
}

function isLoopbackEndpoint(value: string): boolean {
  try {
    const host = new URL(value).hostname.toLowerCase();
    return host === "localhost" || host.endsWith(".localhost") || host === "127.0.0.1" || host === "::1" || host === "[::1]";
  } catch { return false; }
}

function formatElapsedDuration(milliseconds: number): string {
  const totalSeconds = Math.max(0, Math.floor((Number.isFinite(milliseconds) ? milliseconds : 0) / 1000));
  const hours = Math.floor(totalSeconds / 3600);
  const minutes = Math.floor((totalSeconds % 3600) / 60);
  const seconds = totalSeconds % 60;
  return hours > 0
    ? `${String(hours).padStart(2, "0")}:${String(minutes).padStart(2, "0")}:${String(seconds).padStart(2, "0")}`
    : `${String(minutes).padStart(2, "0")}:${String(seconds).padStart(2, "0")}`;
}

function formatBytes(bytes: number, language = "en"): string {
  const safeBytes = Number.isFinite(bytes) ? Math.max(0, bytes) : 0;
  const units: Intl.NumberFormatOptions["unit"][] = ["byte", "kilobyte", "megabyte", "gigabyte", "terabyte"];
  let value = safeBytes;
  let index = 0;
  while (value >= 1024 && index < units.length - 1) { value /= 1024; index += 1; }
  try {
    return new Intl.NumberFormat(getIntlLocale(language), {
      style: "unit", unit: units[index], unitDisplay: "short",
      maximumFractionDigits: index === 0 ? 0 : 1,
    }).format(value);
  } catch {
    return `${value.toFixed(index === 0 ? 0 : 1)} ${units[index]}`;
  }
}

const NAV: { id: Section; icon: IconName }[] = [
  { id: "chat", icon: "chat" },
  { id: "studio", icon: "image" },
  { id: "voice", icon: "audio" },
  { id: "training", icon: "training" },
  { id: "models", icon: "models" },
  { id: "monitor", icon: "monitor" },
  { id: "journal", icon: "journal" },
  { id: "help", icon: "book" },
  { id: "settings", icon: "settings" },
  { id: "about", icon: "info" },
];


const DISCOVERY_KIND_ORDER: AiAsset["kind"][] = [
  "model", "model_component", "llm_server", "image_engine",
  "video_engine", "python_runtime", "workflow", "media_tool",
];



const newId = () => globalThis.crypto?.randomUUID?.() ?? `${Date.now()}-${Math.random().toString(16).slice(2)}`;
const isTauriRuntime = () => typeof window !== "undefined" && "__TAURI_INTERNALS__" in window;

type ChatThread = { id: string; title: string; updatedAt: string; messages: ChatMessage[]; summary?: string; summarizedCount?: number };
type ManagedServerStatus = { state: "runningManaged" | "runningExternal" | "stopped" | "stoppedByUser" | "stoppedAfterOom" | "notApplicable"; pid: number | null };
type SetupEngine = "none" | import("./adapters").ModelAdapterId;

type RuntimeGenerationResult = { verified: boolean; modelName: string; responseChars: number; durationMs: number };
type RuntimeGenerationUiResult = RuntimeGenerationResult & { fingerprint: string };

type RuntimeAssessment = {
  status: "acceptable" | "slow" | "not_fit";
  statusLabel: string;
  routeCode?: "cpu" | "gpu" | "hybrid" | "unknown" | "not_fit";
  statusCode?: "acceptable" | "slow" | "not_fit";
  explanationCode?: "resource_estimate_v1";
  architectureTypeCode?: "moe" | "dense" | "unknown";
  architectureKnown?: boolean;
  quantizationDetected?: boolean;
  metadataSourceCode?: "gguf" | "config_json" | "file_size";
  warningCodes?: string[];
  modelName?: string | null;
  metadataSource?: string;
  format: string;
  quantization: string;
  explanation: string;
  modelSizeGb: number;
  estimatedRamGb: number | null;
  estimatedRamBaseGb: number;
  estimatedVramGb: number | null;
  estimatedVramBaseGb: number;
  estimatedKvCacheGb: number | null;
  availableRamGb: number | null;
  totalRamGb: number | null;
  diskFreeGb: number;
  mmap: string;
  flashAttention: string;
  speculativeDecoding: string;
  architecture: string;
  expertCount: number | null;
  availableVramGb: number | null;
  vramUsedGb: number | null;
  reportedVramTotalGb: number | null;
  gpuName: string | null;
  gpuMemoryNote: string | null;
  cpuName: string | null;
  cpuArchitecture: string | null;
  cpuLogicalCores: number;
  cpuPhysicalCores: number | null;
  cpuLoadPercent: number | null;
  cpuFrequencyGhz: number | null;
  architectureType: string;
  contextLength: number;
  modelContextLimit: number | null;
  recommendedConfig?: { contextLength: number; threads: number; threadsBatch: number; batchSize: number; ubatchSize: number; flashAttention: string; fitMode: string; loadMode: string; kvCacheTypeK: string; kvCacheTypeV: string; gpuLayers: number; computeDevice: string; kvOffload: boolean; cpuMoe: boolean; cpuMoeLayers: number; moeCacheMiB: number };
  memorySplitEstimate?: { gpuLayers: number; cpuLayers: number; estimatedCpuWeightGb: number; estimatedGpuWeightGb: number; estimatedCpuRamGb: number; estimatedVramGb: number; kvCacheCpuMb?: number; kvCacheGpuMb?: number; ramFits: boolean; vramFits: boolean; canFit: boolean; source: string } | null;
  evaluationEngine?: string;
  recommendedRoute: string;
  warnings: string[];
};
type ModelCatalogItem = { id: string; downloads?: number; likes?: number; pipelineTag?: string; library?: string; gated?: boolean; lastModified?: string; tags?: string[]; parameters?: Record<string, number>; files?: string[]; source: string; url: string };
type QaStatusReport = {
  schemaVersion: number;
  appVersion: string;
  generatedAtUnix: number;
  overall: "healthy" | "degraded" | "critical" | string;
  passed: number;
  failed: number;
  skipped: number;
  events: Array<{ id: string; source: string; category: string; severity: string; status: string; message: string; lastSeen: string }>;
  eventCount: number;
};
type ProfileProbe = {
  endpoint: "reachable" | "unreachable";
  modelCatalog: "available" | "empty" | "unavailable";
  selectedModel: "listed" | "not_listed" | "not_selected";
  modelLoad: "not_verified" | "verified";
  generation: "not_tested" | "verified";
  modelCount: number;
};



function loadChatStore(): { threads: ChatThread[]; activeId: string; messages: ChatMessage[]; summary: string; summarizedCount: number } {
  try {
    const stored = JSON.parse(localStorage.getItem("az-chat-threads-v1") || "[]") as ChatThread[];
    if (Array.isArray(stored) && stored.length) {
      const valid = stored.filter((thread) => thread && typeof thread.id === "string" && Array.isArray(thread.messages));
      if (valid.length) {
        const active = valid.slice().sort((a, b) => Date.parse(b.updatedAt || "") - Date.parse(a.updatedAt || ""))[0];
        return { threads: valid, activeId: active.id, messages: active.messages, summary: active.summary || "", summarizedCount: active.summarizedCount || 0 };
      }
    }
  } catch { /* A damaged optional UI history must not block startup. */ }
  try {
    const legacy = JSON.parse(localStorage.getItem("az-chat-history-v1") || "[]") as ChatMessage[];
    if (Array.isArray(legacy) && legacy.length) {
      const first = legacy.find((message) => message.role === "user")?.content || "__ASKOZERO_IMPORTED_CHAT_TITLE__";
      const id = `migrated-${Date.now()}`;
      const thread = { id, title: first.slice(0, 48), updatedAt: new Date().toISOString(), messages: legacy };
      return { threads: [thread], activeId: id, messages: thread.messages, summary: "", summarizedCount: 0 };
    }
  } catch { /* Ignore malformed legacy history. */ }
  return { threads: [], activeId: `chat-${Date.now()}`, messages: [], summary: "", summarizedCount: 0 };
}

function formatRecordingDuration(totalSeconds: number): string {
  const minutes = Math.floor(totalSeconds / 60).toString().padStart(2, "0");
  const seconds = (totalSeconds % 60).toString().padStart(2, "0");
  return `${minutes}:${seconds}`;
}

function chatTitle(messages: ChatMessage[], emptyTitle: string): string {
  const first = messages.find((message) => message.role === "user")?.content?.trim();
  return first ? first.replace(/\s+/g, " ").slice(0, 48) : emptyTitle;
}

function MainApp() {
  const [section, setSection] = useState<Section>("chat");
  const [liveWorkspaceMode, setLiveWorkspaceMode] = useState<LiveWorkspaceMode>(loadLiveWorkspaceMode);
  const [liveWorkspaceDetached, setLiveWorkspaceDetached] = useState(false);
  const liveWorkspaceOpen = liveWorkspaceMode !== "collapsed";
  const [liveWorkspaceBounds, setLiveWorkspaceBounds] = useState<LiveWorkspaceBounds | null>(loadLiveWorkspaceBounds);
  const mainAreaRef = useRef<HTMLElement | null>(null);
  const liveWorkspaceDockRef = useRef<HTMLElement | null>(null);
  const liveWorkspacePointerRef = useRef<LiveWorkspacePointer | null>(null);
  const sectionHistoryRef = useRef<{ entries: Section[]; index: number }>({ entries: ["chat"], index: 0 });
  const skipSectionHistoryRef = useRef(false);
  const pendingSettingsTargetRef = useRef<string | null>(null);
  const [config, setConfig] = useState<AppConfig>(DEFAULT_CONFIG);
  const configRef = useRef<AppConfig>(DEFAULT_CONFIG);
  const ui = getAppUiCopy(config.language);
  // One bridge boundary localizes native command failures and prevents raw
  // backend strings (which may contain paths or remote response details) from
  // leaking directly into user-facing notifications.
  const invoke = useCallback(async <T,>(command: string, args?: Record<string, unknown>): Promise<T> => {
    try {
      return await tauriInvoke<T>(command, args);
    } catch (error) {
      throw new Error(getBackendErrorMessageWithDetail(error, configRef.current.language));
    }
  }, []);
  const monitorRequested = section === "monitor" || liveWorkspaceOpen || liveWorkspaceDetached;
  const changeLiveWorkspaceMode = (mode: LiveWorkspaceMode) => {
    setLiveWorkspaceMode(mode);
    if (mode !== "collapsed") {
      const targetHeight = mode === "full" ? 390 : 210;
      const targetWidth = mode === "compact" ? 460 : 600;
      setLiveWorkspaceBounds((current) => current ? {
        ...current,
        left: Math.max(8, current.left + current.width - Math.max(current.width, targetWidth)),
        top: Math.max(56, current.top + current.height - targetHeight),
        width: Math.max(current.width, targetWidth),
        height: targetHeight,
      } : current);
    }
  };
  const beginLiveWorkspacePointer = (event: ReactPointerEvent<HTMLElement>, action: "drag" | "resize") => {
    if (event.button !== 0) return;
    if (action === "drag" && (event.target as HTMLElement).closest("button")) return;
    const dock = liveWorkspaceDockRef.current;
    const host = mainAreaRef.current;
    if (!dock || !host) return;
    const hostRect = host.getBoundingClientRect();
    const dockRect = dock.getBoundingClientRect();
    const currentBounds = {
      left: dockRect.left - hostRect.left,
      top: dockRect.top - hostRect.top,
      width: dockRect.width,
      height: dockRect.height,
    };
    setLiveWorkspaceBounds(currentBounds);
    liveWorkspacePointerRef.current = {
      action,
      pointerId: event.pointerId,
      startX: event.clientX,
      startY: event.clientY,
      startLeft: currentBounds.left,
      startTop: currentBounds.top,
      startWidth: currentBounds.width,
      startHeight: currentBounds.height,
    };
    event.currentTarget.setPointerCapture(event.pointerId);
    event.preventDefault();
  };
  const moveLiveWorkspacePointer = (event: ReactPointerEvent<HTMLElement>) => {
    const pointer = liveWorkspacePointerRef.current;
    const host = mainAreaRef.current;
    if (!pointer || pointer.pointerId !== event.pointerId || !host) return;
    const hostRect = host.getBoundingClientRect();
    const dx = event.clientX - pointer.startX;
    const dy = event.clientY - pointer.startY;
    if (pointer.action === "drag") {
      const left = Math.max(8, Math.min(hostRect.width - pointer.startWidth - 8, pointer.startLeft + dx));
      const top = Math.max(56, Math.min(hostRect.height - pointer.startHeight - 37, pointer.startTop + dy));
      setLiveWorkspaceBounds({ left, top, width: pointer.startWidth, height: pointer.startHeight });
    } else {
      const availableWidth = Math.max(280, hostRect.width - 16);
      const availableHeight = Math.max(150, hostRect.height - 94);
      const minWidth = Math.min(liveWorkspaceMode === "compact" ? 560 : 520, availableWidth);
      const minHeight = Math.min(liveWorkspaceMode === "compact" ? 210 : 260, availableHeight);
      const width = Math.max(minWidth, Math.min(availableWidth - pointer.startLeft + 8, pointer.startWidth + dx));
      const height = Math.max(minHeight, Math.min(availableHeight - pointer.startTop + 56, pointer.startHeight + dy));
      setLiveWorkspaceBounds({ left: pointer.startLeft, top: pointer.startTop, width, height });
    }
  };
  const finishLiveWorkspacePointer = (event: ReactPointerEvent<HTMLElement>) => {
    if (liveWorkspacePointerRef.current?.pointerId === event.pointerId) liveWorkspacePointerRef.current = null;
    try { if (event.currentTarget.hasPointerCapture(event.pointerId)) event.currentTarget.releasePointerCapture(event.pointerId); } catch { /* Pointer capture may already be released by the browser. */ }
  };
  const resizeLiveWorkspaceWithKeyboard = (event: ReactKeyboardEvent<HTMLButtonElement>) => {
    const directions: Record<string, { width: number; height: number }> = {
      ArrowLeft: { width: -1, height: 0 }, ArrowRight: { width: 1, height: 0 },
      ArrowUp: { width: 0, height: -1 }, ArrowDown: { width: 0, height: 1 },
    };
    const direction = directions[event.key];
    if (!direction) return;
    const dock = liveWorkspaceDockRef.current;
    const host = mainAreaRef.current;
    if (!dock || !host) return;
    event.preventDefault();
    const hostRect = host.getBoundingClientRect();
    const dockRect = dock.getBoundingClientRect();
    const current = liveWorkspaceBounds ?? {
      left: dockRect.left - hostRect.left, top: dockRect.top - hostRect.top,
      width: dockRect.width, height: dockRect.height,
    };
    const step = event.shiftKey ? 32 : 12;
    const availableWidth = Math.max(280, hostRect.width - 16);
    const availableHeight = Math.max(150, hostRect.height - 94);
    const minWidth = Math.min(liveWorkspaceMode === "compact" ? 560 : 520, availableWidth);
    const minHeight = Math.min(liveWorkspaceMode === "compact" ? 210 : 260, availableHeight);
    setLiveWorkspaceBounds({
      left: Math.min(current.left, Math.max(8, hostRect.width - minWidth - 8)),
      top: Math.min(current.top, Math.max(56, hostRect.height - minHeight - 38)),
      width: Math.max(minWidth, Math.min(availableWidth - current.left, current.width + direction.width * step)),
      height: Math.max(minHeight, Math.min(availableHeight - current.top + 56, current.height + direction.height * step)),
    });
  };
  const liveWorkspaceDockStyle: CSSProperties | undefined = liveWorkspaceBounds ? {
    left: `${liveWorkspaceBounds.left}px`, top: `${liveWorkspaceBounds.top}px`, right: "auto", bottom: "auto",
    width: `${liveWorkspaceBounds.width}px`, height: `${liveWorkspaceBounds.height}px`,
  } : undefined;
  useEffect(() => {
    if (!monitorRequested || !isTauriRuntime()) return;
    let cancelled = false;
    let unlistenMetrics: (() => void) | undefined;
    let unlistenError: (() => void) | undefined;
    setSystemMonitorStarting(true);
    setSystemMonitorError("");
    const setup = async () => {
      try {
        const offMetrics = await listen<SystemMetrics>("az:system-metrics", (event) => {
          if (cancelled) return;
          const metrics = event.payload;
          if (metrics?.type !== "system_metrics" || metrics.protocolNamespace !== "askozero.worker" || metrics.protocolVersion !== 1) return;
          setSystemMetrics(metrics);
          setSystemMetricsHistory((previous) => [...previous.slice(-89), metrics]);
        });
        if (cancelled) { offMetrics(); return; }
        unlistenMetrics = offMetrics;
        const offError = await listen<{errorCode?: string;message?: string}>("az:system-monitor-error", (event) => {
          if (!cancelled) setSystemMonitorError(event.payload?.message || ui.monitorStartFailed);
        });
        if (cancelled) { offError(); return; }
        unlistenError = offError;
        await invoke<boolean>("start_system_monitor");
      } catch (error) {
        if (!cancelled) setSystemMonitorError(getBackendErrorMessageWithDetail(error, configRef.current.language));
      } finally {
        if (!cancelled) setSystemMonitorStarting(false);
      }
    };
    void setup();
    return () => {
      cancelled = true;
      unlistenMetrics?.();
      unlistenError?.();
      void invoke("stop_system_monitor").catch(() => undefined);
    };
  }, [monitorRequested, invoke, ui.monitorStartFailed]);

  useEffect(() => {
    if (!isTauriRuntime()) return;
    const recent = new Map<string, number>();
    const report = (kind: "webview_error" | "unhandled_rejection", message: string) => {
      const safeMessage = message.trim().slice(0, 1800);
      if (!safeMessage) return;
      const fingerprint = `${kind}:${safeMessage}`;
      const now = Date.now();
      const lastSeen = recent.get(fingerprint) ?? 0;
      if (now - lastSeen < 5000) return;
      recent.set(fingerprint, now);
      if (recent.size > 40) {
        const oldest = recent.keys().next().value;
        if (oldest) recent.delete(oldest);
      }
      // Diagnostic persistence is best-effort and must never disrupt the UI.
      void tauriInvoke("record_frontend_error", { kind, message: safeMessage }).catch(() => undefined);
    };
    const onWindowError = (event: Event) => {
      if (!(event instanceof ErrorEvent)) return;
      const location = event.filename ? ` (${event.filename}:${event.lineno}:${event.colno})` : "";
      report("webview_error", `${event.message || "WebView JavaScript error"}${location}`);
    };
    const onUnhandledRejection = (event: PromiseRejectionEvent) => {
      const reason = event.reason;
      const message = reason instanceof Error ? `${reason.name}: ${reason.message}` : String(reason ?? "Unhandled promise rejection");
      report("unhandled_rejection", message);
    };
    window.addEventListener("error", onWindowError);
    window.addEventListener("unhandledrejection", onUnhandledRejection);
    return () => {
      window.removeEventListener("error", onWindowError);
      window.removeEventListener("unhandledrejection", onUnhandledRejection);
    };
  }, []);
  const configSaveQueueRef = useRef<Promise<void>>(Promise.resolve());
  const [journal, setJournal] = useState<JournalEntry[]>([]);
  const [modelsByProfile, setModelsByProfile] = useState<Record<string, ModelInfo[]>>({});
  const [localModelInventory, setLocalModelInventory] = useState<LocalModelFile[]>([]);
  const [modelInventoryRoots, setModelInventoryRoots] = useState<string[]>([]);
  const [modelInventoryBusy, setModelInventoryBusy] = useState(false);
  const [modelInventoryError, setModelInventoryError] = useState("");
  const [connectionStatus, setConnectionStatus] = useState<Record<string, string>>({});
  const [llamaServerStates, setLlamaServerStates] = useState<Record<string, ManagedServerStatus>>({});
  const [llamaServerBusyProfileId, setLlamaServerBusyProfileId] = useState<string>("");
  const [profileProbe, setProfileProbe] = useState<Record<string, ProfileProbe>>({});
  const [qaStatus, setQaStatus] = useState<QaStatusReport | null>(null);
  const [chatStore] = useState(loadChatStore);
  const [historyReady, setHistoryReady] = useState(!isTauriRuntime());
  const historyLoadedRootRef = useRef("");
  const chatSaveTimerRef = useRef<number | null>(null);
  const [chatThreads, setChatThreads] = useState<ChatThread[]>(chatStore.threads);
  const [activeConversationId, setActiveConversationId] = useState(chatStore.activeId);
  const [messages, setMessages] = useState<ChatMessage[]>(chatStore.messages);
  const [activeConversationSummary, setActiveConversationSummary] = useState(chatStore.summary);
  const [summarizedMessageCount, setSummarizedMessageCount] = useState(chatStore.summarizedCount);
  const [chatText, setChatText] = useState("");
  const contextWindowLimit = Math.max(256, config.profiles.find((profile) => profile.id === config.activeProfileId)?.contextLength ?? 4096);
  const contextUi = getAppUiCopy(config.language);
  const contextWindowMessages = useMemo(() => {
    const pending = chatText.trim() ? [...messages, { role: "user", content: chatText } as ChatMessage] : messages;
    const recent = config.contextManagementEnabled
      ? pending.slice(Math.max(summarizedMessageCount, pending.length - Math.max(6, Math.min(100, config.contextWindowMessages || 24))))
      : pending.slice(summarizedMessageCount);
    const rows: Array<{role:string;content:string}> = [];
    if (activeConversationSummary.trim()) {
      const summaryText = config.contextManagementEnabled
        ? `${contextUi.contextSummaryHeading} ${contextUi.contextSummaryInstruction}\n${activeConversationSummary}`
        : `${contextUi.contextContinuationHeading}\n${activeConversationSummary}`;
      rows.push({ role: "system", content: summaryText });
    }
    rows.push(...recent.map((message) => ({ role: message.role, content: message.content })));
    return rows;
  }, [activeConversationSummary, chatText, config.contextManagementEnabled, config.contextWindowMessages, messages, summarizedMessageCount, contextUi.contextContinuationHeading, contextUi.contextSummaryHeading, contextUi.contextSummaryInstruction]);
  const contextScenario = getAssistantPromptForLanguage(config.assistantSystemPrompt, config.language);
  const contextIdentity = `${config.identityMode === "custom" ? config.assistantName : "ASKOZERO"}`;
  const contextSystemPrompt = `${contextIdentity}\n${contextScenario}`;
  const estimatedContextTokens = estimateConversationTokens(contextWindowMessages, contextSystemPrompt);
  const contextUsageRatio = Math.min(1, estimatedContextTokens / contextWindowLimit);
  const contextUsagePercent = Math.round(contextUsageRatio * 100);
  const [attachments, setAttachments] = useState<ChatAttachment[]>([]);
  const [chatBusy, setChatBusy] = useState(false);
  const [chatStatus, setChatStatus] = useState<"idle" | "thinking" | "generating">("idle");
  const [chatElapsedMs, setChatElapsedMs] = useState(0);
  const chatStartedAtRef = useRef(0);
  const chatMetricsRef = useRef<{durationMs?:number;completionTokens?:number;tokensPerSecond?:number}|null>(null);
  const [voiceRecording, setVoiceRecording] = useState(false);
  const [voiceProcessing, setVoiceProcessing] = useState(false);
  const [voiceAssistantMode, setVoiceAssistantMode] = useState(false);
  const [voiceChecking, setVoiceChecking] = useState(false);
  const [ttsText, setTtsText] = useState("");
  const ttsSampleActiveRef = useRef(true);
  const [ttsBusy, setTtsBusy] = useState(false);
  const [ttsAudioUrl, setTtsAudioUrl] = useState("");
  const [musicPrompt, setMusicPrompt] = useState("");
  const [musicBusy, setMusicBusy] = useState(false);
  const [audioTaskType, setAudioTaskType] = useState("text2music");
  const [audioSourcePath, setAudioSourcePath] = useState("");
  const [audioReferencePath, setAudioReferencePath] = useState("");
  const [audioTrackName, setAudioTrackName] = useState("vocals");
  const [audioTrackClasses, setAudioTrackClasses] = useState("drums, bass, guitar");
  const [audioLyrics, setAudioLyrics] = useState("");
  const [audioDuration, setAudioDuration] = useState(60);
  const [audioBpm, setAudioBpm] = useState(0);
  const [audioThinking, setAudioThinking] = useState(false);
  const [audioInferenceSteps, setAudioInferenceSteps] = useState(8);
  const [audioRepaintingStart, setAudioRepaintingStart] = useState(0);
  const [audioRepaintingEnd, setAudioRepaintingEnd] = useState(-1);
  const [audioCoverStrength, setAudioCoverStrength] = useState(1.0);
  const [audioFormat, setAudioFormat] = useState("wav");
  const [generatedAudio, setGeneratedAudio] = useState<{path:string;url:string}[]>([]);
  const [voiceDuration, setVoiceDuration] = useState(0);
  const [voiceAnalyserAvailable, setVoiceAnalyserAvailable] = useState(false);
  const voiceStartLockRef = useRef(false);
  const voiceRecorderRef = useRef<MediaRecorder | null>(null);
  const voicePlaybackRef = useRef<HTMLAudioElement | null>(null);
  const sendChatRef = useRef<(transcript?: string) => Promise<string>>(async () => "");
  const speakTextRef = useRef<(text: string) => Promise<void>>(async () => undefined);
  const voiceStreamRef = useRef<MediaStream | null>(null);
  const voiceChunksRef = useRef<Blob[]>([]);
  const voiceAudioContextRef = useRef<AudioContext | null>(null);
  const voiceAnalyserRef = useRef<AnalyserNode | null>(null);
  const voiceAnimationFrameRef = useRef<number | null>(null);
  const voiceTimerRef = useRef<number | null>(null);
  const voiceStartedAtRef = useRef(0);
  const voiceWaveRef = useRef<HTMLButtonElement | null>(null);
  const chatAtBottomRef = useRef(true);
  // Keep the reading position per conversation while the chat section is unmounted.
  const chatScrollPositionsRef = useRef<Map<string, { top: number; atBottom: boolean }>>(new Map());
  const [showScrollToBottom, setShowScrollToBottom] = useState(false);
  const [profileEdits, setProfileEdits] = useState<Record<string, ModelProfile>>({});
  const [savingProfileId, setSavingProfileId] = useState<string | null>(null);
  const [isFileDragOver, setIsFileDragOver] = useState(false);
  const [chatRequestId, setChatRequestId] = useState("");
  useEffect(() => {
    if (!chatBusy || !chatStartedAtRef.current) return;
    const timer = window.setInterval(() => setChatElapsedMs(Math.max(0, Date.now() - chatStartedAtRef.current)), 250);
    return () => window.clearInterval(timer);
  }, [chatBusy]);

  const taskTypeByIdRef = useRef<Record<string, string>>({});
  const mediaTaskContextRef = useRef<Record<string, {prompt:string;mode:string;workflow?:string;model?:string;sourceName?:string}>>({});
  const [trainingLoss, setTrainingLoss] = useState<number[]>([]);
  const [runtimeAssessment, setRuntimeAssessment] = useState<{profileId:string;data:RuntimeAssessment}|null>(null);
  const [runtimeTestBusyProfileId, setRuntimeTestBusyProfileId] = useState("");
  const [runtimeTestResults, setRuntimeTestResults] = useState<Record<string, RuntimeGenerationUiResult>>({});
  const [assessmentBusyProfileId, setAssessmentBusyProfileId] = useState("");
  const [catalogQuery, setCatalogQuery] = useState("");
  const [modelCatalogExpanded, setModelCatalogExpanded] = useState(true);
  const [catalogBusy, setCatalogBusy] = useState(false);
  const [catalogResults, setCatalogResults] = useState<ModelCatalogItem[]>([]);
  const [catalogError, setCatalogError] = useState("");
  // Shared visibility state pauses low-frequency QA status refreshes while hidden.
  const [documentVisible, setDocumentVisible] = useState(typeof document === "undefined" || document.visibilityState === "visible");
  const [hardwareInfo, setHardwareInfo] = useState<SystemHardware | null>(null);
  const [systemMetrics, setSystemMetrics] = useState<SystemMetrics | null>(null);
  const [systemMetricsHistory, setSystemMetricsHistory] = useState<SystemMetrics[]>([]);
  const liveWorkspaceLogScrollRef = useRef<HTMLDivElement | null>(null);
  const liveWorkspaceLogFollowRef = useRef(true);
  const [systemMonitorStarting, setSystemMonitorStarting] = useState(false);
  const [systemMonitorError, setSystemMonitorError] = useState("");
  const [storageInfo, setStorageInfo] = useState<StorageInfo | null>(null);
  const [storageBusy, setStorageBusy] = useState(false);
  const [storageRefreshBusy, setStorageRefreshBusy] = useState(false);
  const [storageLastSuccessfulAt, setStorageLastSuccessfulAt] = useState<number | null>(null);
  const storageRefreshInFlightRef = useRef(false);
  const [dataRoot, setDataRoot] = useState("");
  const [dataRootResolved, setDataRootResolved] = useState(!isTauriRuntime());
  const [hardwareLoading, setHardwareLoading] = useState(false);
  const [deepMode, setDeepMode] = useState(false);
  const [toast, setToast] = useState<{ message: string; kind: "info" | "success" | "error" } | null>(null);
  const [toastVisible, setToastVisible] = useState(false);
  const toastTimerRef = useRef<number | null>(null);
  const toastEnterTimerRef = useRef<number | null>(null);
  const toastDismissTimerRef = useRef<number | null>(null);
  const [discoveryOpen, setDiscoveryOpen] = useState(false);
  const [discoveryRoot, setDiscoveryRoot] = useState("");
  const [scanRoots, setScanRoots] = useState<string[]>([]);
  const [refreshingAll, setRefreshingAll] = useState(false);
  const refreshAllLockRef = useRef(false);
  // Monotonic per-profile request IDs prevent stale probes from overwriting newer results.
  const profileProbeRequestRef = useRef<Record<string, number>>({});
  const [videoServerChecking, setVideoServerChecking] = useState(false);
  const [discoveryBusy, setDiscoveryBusy] = useState(false);
  const [discoveryApplying, setDiscoveryApplying] = useState(false);
  const [pipelineChecking, setPipelineChecking] = useState(false);
  const [trainingPickerBusy, setTrainingPickerBusy] = useState<"model_folder" | "training_script" | "dataset" | "">("");
  const [trainingDiscoveryBusy, setTrainingDiscoveryBusy] = useState(false);
  const [trainingDiscoveryItems, setTrainingDiscoveryItems] = useState<{path:string;name:string;kind:"model"|"dataset";details:string}[]>([]);
  const [trainingDiscoveryStats, setTrainingDiscoveryStats] = useState<{root:string;scannedDirectories:number;reachedLimit:boolean}|null>(null);
  const trainingPickerLockRef = useRef(false);
  const trainingInspectionRequestRef = useRef(0);
  const [journalRefreshing, setJournalRefreshing] = useState(false);
  const [journalClearing, setJournalClearing] = useState(false);
  const [migrationBusy, setMigrationBusy] = useState(false);
  const [profileAdding, setProfileAdding] = useState(false);
  const [trainingStarting, setTrainingStarting] = useState(false);
  const [trainingDemoDatasetCount, setTrainingDemoDatasetCount] = useState(12);
  const [trainingDemoDatasetCreating, setTrainingDemoDatasetCreating] = useState(false);
  const [trainingDemoDatasetInfo, setTrainingDemoDatasetInfo] = useState<{examples:number;format:string}|null>(null);
  const [loraAdapterPath, setLoraAdapterPath] = useState("");
  const [loraOutputParent, setLoraOutputParent] = useState("");
  const [loraOperation, setLoraOperation] = useState<"export" | "merge" | "">("");
  const [loraOperationResult, setLoraOperationResult] = useState("");
  const [mediaStarting, setMediaStarting] = useState<"image" | "video" | null>(null);
  const [discoveryAssets, setDiscoveryAssets] = useState<AiAsset[]>([]);
  const [discoveryWarnings, setDiscoveryWarnings] = useState<string[]>([]);
  const [discoveryStats, setDiscoveryStats] = useState<{ scannedDirectories: number; reachedLimit: boolean } | null>(null);
  const [discoverySource, setDiscoverySource] = useState<"auto" | "manual">("auto");
  const [isLoading, setIsLoading] = useState(true);
  const [setupOpen, setSetupOpen] = useState(false);
  const [setupSaving, setSetupSaving] = useState(false);
  const setupStartLockRef = useRef(false);
  const [setupLanguage, setSetupLanguage] = useState("ru");
  const [setupWorkspace, setSetupWorkspace] = useState("");
  const defaultWorkspacePath = dataRoot ? `${dataRoot.replace(/[\\/]+$/, "")}\\workspace` : "";
  const workspacePathDisplay = config.workspaceDir.trim() || defaultWorkspacePath;
  const setupWorkspacePathDisplay = setupWorkspace.trim() || defaultWorkspacePath;
  const [setupEngine, setSetupEngine] = useState<SetupEngine>("none");
  const [setupEndpoint, setSetupEndpoint] = useState("");
  const [setupProfileName, setSetupProfileName] = useState("");
  const [isSidebarOpen, setSidebarOpen] = useState(() => typeof window === "undefined" || window.innerWidth > 900);
  const sidebarRef = useRef<HTMLElementTagNameMap["aside"] | null>(null);
  const mobileMenuRef = useRef<HTMLButtonElement | null>(null);
  const sidebarWasOpenRef = useRef(isSidebarOpen);
  useEffect(() => {
    const wasOpen = sidebarWasOpenRef.current;
    sidebarWasOpenRef.current = isSidebarOpen;
    if (typeof window === "undefined" || window.innerWidth > 900 || wasOpen === isSidebarOpen) return;
    const frame = window.requestAnimationFrame(() => {
      if (isSidebarOpen) sidebarRef.current?.querySelector<HTMLElement>(".nav-item")?.focus();
      else mobileMenuRef.current?.focus();
    });
    return () => window.cancelAnimationFrame(frame);
  }, [isSidebarOpen]);
  const [taskProgress, setTaskProgress] = useState<Record<string, number>>({});
  const [activeTaskId, setActiveTaskId] = useState("");
  const [prompt, setPrompt] = useState("");
  const [imageMode, setImageMode] = useState<"generate" | "edit" | "reference">("generate");
  const [sourceImage, setSourceImage] = useState("");
  const [imageWidth, setImageWidth] = useState(1024);
  const [imageHeight, setImageHeight] = useState(1024);
  const [resolutionPreset, setResolutionPreset] = useState("1024x1024");
  const [imageCount, setImageCount] = useState(1);
  const [imageStrength, setImageStrength] = useState(0.78);
  const [studioMode, setStudioMode] = useState<"image" | "video">("image");
  const [studioConfigOpen, setStudioConfigOpen] = useState(false);
  const mediaHardwareAutoProbeStartedRef = useRef(false);
  const [videoMode, setVideoMode] = useState<"generate" | "edit" | "reference">("generate");
  const [videoPrompt, setVideoPrompt] = useState("");
  const [videoSourceImage, setVideoSourceImage] = useState("");
  const [videoSourceVideo, setVideoSourceVideo] = useState("");
  const [generatedVideos, setGeneratedVideos] = useState<{path:string; mode:string; url?:string}[]>([]);
  const [videoServerCheck, setVideoServerCheck] = useState<{status:"ready" | "partial" | "unavailable";details:string;reachable:boolean;workflowsReady:number;workflowsTotal:number} | null>(null);
  const [generatedImages, setGeneratedImages] = useState<{ path: string; frame: number; preview?: string }[]>([]);
  const [imageGenerationTotal, setImageGenerationTotal] = useState(1);
  const [imageGenerationCreated, setImageGenerationCreated] = useState(0);
  const [mediaViewer, setMediaViewer] = useState<{ kind: "image" | "video"; path: string; url: string; alt?: string } | null>(null);
  useEffect(() => {
    if (!mediaViewer) return;
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") setMediaViewer(null);
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => {
      document.body.style.overflow = previousOverflow;
      window.removeEventListener("keydown", handleKeyDown);
    };
  }, [mediaViewer]);
  const [trainingStatus, setTrainingStatus] = useState<"ready" | "running" | "failed" | "completed" | "stopped">("ready");
  const [trainingCapabilities, setTrainingCapabilities] = useState<{
    qlora?: boolean; resume?: boolean; flags?: string[]; methodChoices?: string[]; optimizerChoices?: string[];
    engine?: { id?: string; name?: string; kind?: string; ready?: boolean; device?: string; details?: string;
      environment?: { path?: string; version?: string; available?: boolean; cuda?: boolean; torchBackend?: string; acceleratorAvailable?: boolean; computeBackends?: Array<{ id: string; available: boolean; selectable?: boolean; label?: string; deviceApi?: string }>; cpuThreads?: number; cudaDevices?: TrainingEnvironmentDevice[]; acceleratorDevices?: TrainingEnvironmentDevice[]; defaultDevice?: string; error?: string };
      model?: { exists?: boolean; valid?: boolean; modelType?: string; architectures?: string[]; format?: string; tokenizerAvailable?: boolean; error?: string };
      dataset?: { valid?: boolean; examples?: number; invalid?: number; format?: string; error?: string };
    };
  } | null>(null);
  const [trainingProgress, setTrainingProgress] = useState(0);
  const [trainingLogs, setTrainingLogs] = useState<string[]>([]);
  const [trainingLogExpanded, setTrainingLogExpanded] = useState(false);
  const trainingLogScrollRef = useRef<HTMLDivElement | null>(null);
  const trainingLogFollowRef = useRef(true);
  useEffect(() => {
    const node = trainingLogScrollRef.current;
    if (!trainingLogExpanded || !node || !trainingLogFollowRef.current) return;
    node.scrollTop = node.scrollHeight;
  }, [trainingLogs, trainingLogExpanded]);
  useEffect(() => {
    try { window.localStorage.setItem("az-live-workspace-language-v1", config.language); }
    catch { /* Shared detached-window locale is an optional UI preference. */ }
  }, [config.language]);
  useEffect(() => {
    const theme = config.theme === "light-blue" ? "light-blue" : "dark-emerald";
    const colorScheme = theme === "light-blue" ? "light" : "dark";
    // Native WebView2 select popups use the document color scheme, not only
    // the nearest React wrapper. Keep the HTML/body scheme in sync with the
    // app setting so OS-rendered option menus cannot remain dark in Light Blue.
    document.documentElement.dataset.theme = theme;
    document.documentElement.style.colorScheme = colorScheme;
    document.body.style.colorScheme = colorScheme;
    try { window.localStorage.setItem("az-live-workspace-theme-v1", theme); }
    catch { /* Shared detached-window appearance is an optional UI preference. */ }
    // Tauri windows may use isolated webview storage contexts on some setups.
    // Broadcast the selected appearance explicitly so the detached monitor never
    // remains on its previous (often dark) palette after the main app changes.
    if (isTauriRuntime()) void emit("az:live-workspace-theme", { theme }).catch(() => undefined);
  }, [config.theme]);
  useEffect(() => {
    let cancelled = false;
    let offRequest: (() => void) | undefined;
    void listen("az:live-workspace-theme-request", () => {
      const theme = configRef.current.theme === "light-blue" ? "light-blue" : "dark-emerald";
      void emit("az:live-workspace-theme", { theme }).catch(() => undefined);
    }).then((unlisten) => {
      if (cancelled) unlisten();
      else offRequest = unlisten;
    }).catch(() => undefined);
    return () => { cancelled = true; offRequest?.(); };
  }, []);
  useEffect(() => {
    const snapshot = {
      lines: trainingLogs.slice(-160),
      status: trainingStatus,
      progress: trainingProgress,
      language: config.language,
      updatedAt: Date.now(),
    };
    try { window.localStorage.setItem("az-live-workspace-training-state-v1", JSON.stringify(snapshot)); }
    catch { /* The external monitor still receives future events even if the snapshot cannot be cached. */ }
    if (isTauriRuntime()) void emit("az:live-workspace-training-state", snapshot).catch(() => undefined);
  }, [trainingLogs, trainingStatus, trainingProgress, config.language]);
  useEffect(() => {
    const snapshot = {
      entries: journal.slice(-240),
      language: config.language,
      updatedAt: Date.now(),
    };
    try { window.localStorage.setItem("az-live-workspace-activity-state-v1", JSON.stringify(snapshot)); }
    catch { /* The detached monitor can still receive future journal events directly. */ }
    if (isTauriRuntime()) void emit("az:live-workspace-activity-state", snapshot).catch(() => undefined);
  }, [journal, config.language]);
  useEffect(() => {
    let cancelled = false;
    let offClosed: (() => void) | undefined;
    let offReattach: (() => void) | undefined;
    const register = async () => {
      const closed = await listen("az:live-workspace-window-closed", () => {
        if (!cancelled) setLiveWorkspaceDetached(false);
      });
      if (cancelled) { closed(); return; }
      offClosed = closed;
      const reattach = await listen("az:live-workspace-reattach-request", () => {
        if (!cancelled) {
          setLiveWorkspaceDetached(false);
          let restoredMode: LiveWorkspaceMode = "compact";
          try {
            const savedMode = window.localStorage.getItem("az-live-workspace-detached-mode-v1");
            if (savedMode === "full" || savedMode === "compact") restoredMode = savedMode;
          } catch { /* Reattach with the readable compact default if preferences are unavailable. */ }
          setLiveWorkspaceMode(restoredMode);
        }
      });
      if (cancelled) { reattach(); return; }
      offReattach = reattach;
    };
    void register();
    return () => { cancelled = true; offClosed?.(); offReattach?.(); };
  }, []);
  useEffect(() => {
    try {
      window.localStorage.setItem("az-live-workspace-mode-v1", liveWorkspaceMode);
      window.localStorage.setItem("az-live-workspace-open-v1", liveWorkspaceOpen ? "1" : "0");
    } catch { /* Optional UI preference only. */ }
  }, [liveWorkspaceMode, liveWorkspaceOpen]);
  useEffect(() => {
    if (!liveWorkspaceBounds) return;
    const timer = window.setTimeout(() => {
      try { window.localStorage.setItem("az-live-workspace-bounds-v1", JSON.stringify(liveWorkspaceBounds)); }
      catch { /* Position and size are optional UI preferences. */ }
    }, 180);
    return () => window.clearTimeout(timer);
  }, [liveWorkspaceBounds]);
  useEffect(() => {
    const host = mainAreaRef.current;
    if (!host) return;
    const clampSavedBounds = () => {
      const rect = host.getBoundingClientRect();
      setLiveWorkspaceBounds((current) => {
        if (!current) return current;
        const maxWidth = Math.max(280, rect.width - 16);
        const maxHeight = Math.max(160, rect.height - 93);
        const width = Math.min(current.width, maxWidth);
        const height = Math.min(current.height, maxHeight);
        const left = Math.max(8, Math.min(current.left, rect.width - width - 8));
        const top = Math.max(56, Math.min(current.top, rect.height - height - 37));
        if (left === current.left && top === current.top && width === current.width && height === current.height) return current;
        return { left, top, width, height };
      });
    };
    const observer = typeof ResizeObserver !== "undefined" ? new ResizeObserver(clampSavedBounds) : null;
    observer?.observe(host);
    window.addEventListener("resize", clampSavedBounds);
    clampSavedBounds();
    return () => {
      observer?.disconnect();
      window.removeEventListener("resize", clampSavedBounds);
    };
  }, []);
  useEffect(() => {
    const node = liveWorkspaceLogScrollRef.current;
    if (!liveWorkspaceOpen || !node || !liveWorkspaceLogFollowRef.current) return;
    node.scrollTop = node.scrollHeight;
  }, [journal, liveWorkspaceOpen]);
  const [mediaLogs, setMediaLogs] = useState<string[]>([]);
  const [journalFilter, setJournalFilter] = useState("all");
  const [journalQuery, setJournalQuery] = useState("");
  const [profileDraft, setProfileDraft] = useState<ModelProfile>({ ...PROFILE_TEMPLATE, id: "custom-" + newId() });
  const initialModelProbeStartedRef = useRef(false);

  const discoveryGroups = useMemo(() => {
    const grouped = new Map<AiAsset["kind"], AiAsset[]>();
    for (const asset of discoveryAssets) {
      const current = grouped.get(asset.kind) ?? [];
      current.push(asset);
      grouped.set(asset.kind, current);
    }
    return DISCOVERY_KIND_ORDER
      .filter((kind) => grouped.has(kind))
      .map((kind) => ({ kind, label: getAppCopy(config.language).kinds[kind] ?? kind.replaceAll("_", " "), assets: grouped.get(kind) ?? [] }));
  }, [discoveryAssets, config.language]);

  const activeProfile = useMemo(() => config.profiles.find((p) => p.id === config.activeProfileId), [config]);
  const chatTargetProfileIds = deepMode ? [...new Set([...(config.synthesisProfileIds.length ? config.synthesisProfileIds : activeProfile ? [activeProfile.id] : []), config.synthesisFinalProfileId || activeProfile?.id || ""])] : (activeProfile ? [activeProfile.id] : []);
  const chatRemoteProfiles = config.profiles.filter((profile) => chatTargetProfileIds.includes(profile.id) && !isLoopbackEndpoint(profile.baseUrl));
  const activeModels = activeProfile ? modelsByProfile[activeProfile.id] ?? [] : [];
  const locale = getAppShellCopy(config.language);
  const setupLocale = getAppShellCopy(setupLanguage || config.language);
  const activeModelLabel = activeProfile?.model || activeModels[0]?.name || locale.statusBar.noModel;
  const copy = getAppCopy(config.language);
  const sidebarCopy = getAppSidebarCopy(config.language);
  const trainingEnvironment = trainingCapabilities?.engine?.environment;
  const trainingAcceleratorDevices = trainingEnvironment?.acceleratorDevices ?? trainingEnvironment?.cudaDevices ?? [];
  const trainingTorchBackend = trainingEnvironment?.torchBackend ?? "cpu";
  const rawTrainingDevice = config.training.device || (config.training.cpu ? "cpu" : "auto");
  // Older saved CUDA device strings remain valid on ROCm PyTorch builds, whose
  // device API is intentionally named torch.cuda. Show the real backend in UI.
  const selectedTrainingDevice = trainingTorchBackend === "rocm_hip" && /^cuda:\d+$/.test(rawTrainingDevice)
    ? rawTrainingDevice.replace(/^cuda:/, "rocm_hip:")
    : rawTrainingDevice;
  const trainingUsesAccelerator = /^(?:cuda|rocm_hip|xpu):\d+$/.test(selectedTrainingDevice) || (selectedTrainingDevice === "auto" && trainingAcceleratorDevices.length > 0);
  useEffect(() => { if (ttsSampleActiveRef.current) setTtsText(ui.voiceTtsSampleText); }, [ui.voiceTtsSampleText]);
  const storageLocationLabels: Record<string, string> = {
    workspace_root: ui.storageWorkingFolder,
    images: ui.storageImages,
    videos: ui.storageVideos,
    audio: ui.storageAudio,
    models: ui.storageModels,
    voice_data: ui.storageVoiceData,
    datasets: ui.storageDatasets,
    training_checkpoints: ui.storageTrainingCheckpoints,
    exports: ui.storageExports,
    cache: ui.storageCache,
    configurations: ui.storageConfigurations,
    chat_history: ui.storageChatHistory,
    process_logs: ui.storageProcessLogs,
  };
  const journalCopy = getJournalCopy(config.language);
  const workerUi = getWorkerUiCopy(config.language);
    const chatScrollRef = useRef<HTMLDivElement>(null);

  const notify = useCallback((message: string, requestedKind?: "info" | "success" | "error") => {
    const lower = message.toLocaleLowerCase();
    const inferredError = /не удалось|ошибка|недоступ|не выполн|не пройден|поврежд|failed|cannot|could not|unavailable|not found|invalid|error|denied/.test(lower);
    const inferredSuccess = /успеш|добавлен|сохранен|обнаружено|готово|перенесено|completed|success|saved|added|ready/.test(lower);
    const kind = requestedKind ?? (inferredError ? "error" : inferredSuccess ? "success" : "info");
    if (toastTimerRef.current !== null) window.clearTimeout(toastTimerRef.current);
    if (toastEnterTimerRef.current !== null) window.clearTimeout(toastEnterTimerRef.current);
    if (toastDismissTimerRef.current !== null) window.clearTimeout(toastDismissTimerRef.current);
    setToastVisible(false);
    setToast({ message, kind });
    toastEnterTimerRef.current = window.setTimeout(() => setToastVisible(true), 24);
    toastTimerRef.current = window.setTimeout(() => {
      setToastVisible(false);
      toastDismissTimerRef.current = window.setTimeout(() => setToast(null), 260);
    }, 4800);
  }, []);

  const detachLiveWorkspace = useCallback(async () => {
    if (!isTauriRuntime()) {
      notify(ui.liveWorkspaceDetachUnavailable, "error");
      return;
    }
    try {
      try { window.localStorage.setItem("az-live-workspace-detached-mode-v1", liveWorkspaceMode === "full" ? "full" : "compact"); } catch { /* Optional preference. */ }
      await invoke("detach_live_workspace");
      setLiveWorkspaceDetached(true);
      setLiveWorkspaceMode("collapsed");
    } catch (error) {
      notify(getBackendErrorMessage(error, configRef.current.language), "error");
    }
  }, [invoke, liveWorkspaceMode, notify, ui.liveWorkspaceDetachUnavailable]);

  const copyChatCode = useCallback(async (value: string) => {
    try {
      if (navigator.clipboard?.writeText) await navigator.clipboard.writeText(value);
      else throw new Error("Clipboard API unavailable");
    } catch {
      const area = document.createElement("textarea");
      area.value = value;
      area.setAttribute("readonly", "");
      area.style.position = "fixed";
      area.style.opacity = "0";
      area.style.pointerEvents = "none";
      document.body.appendChild(area);
      area.select();
      const copied = document.execCommand("copy");
      area.remove();
      if (!copied) { notify(locale.actions.failed, "error"); return; }
    }
    notify(locale.actions.done, "success");
  }, [locale.actions.done, locale.actions.failed, notify]);

  const openDiscoverySource = useCallback(async (asset: AiAsset) => {
    const sourceUrl = asset.sourceUrl?.trim();
    if (!sourceUrl) {
      notify(copy.sourceOpenError, "error");
      return;
    }
    try {
      if (isTauriRuntime()) {
        await openUrl(sourceUrl);
      } else {
        const opened = window.open(sourceUrl, "_blank", "noopener,noreferrer");
        if (!opened) throw new Error(ui.browserPopupBlockedMessage);
      }
    } catch (error) {
      notify(`${copy.sourceOpenError}: ${getBackendErrorMessage(error, configRef.current.language)}`, "error");
    }
  }, [copy.sourceOpenError, notify, ui.browserPopupBlockedMessage]);

  const refreshStorageInfo = useCallback(async (options: { force?: boolean; quiet?: boolean } = {}) => {
    if (!isTauriRuntime() || storageRefreshInFlightRef.current || (storageBusy && !options.force)) return false;
    storageRefreshInFlightRef.current = true;
    setStorageRefreshBusy(true);
    try {
      const info = await invoke<StorageInfo>("get_storage_info");
      setStorageInfo(info);
      setStorageLastSuccessfulAt(Date.now());
      return true;
    } catch (error) {
      // A failed refresh never clears the last valid snapshot or its timestamp.
      if (!options.quiet) {
        notify(formatAppMessage(ui.storageInfoFailed, { error: getBackendErrorMessage(error, configRef.current.language) }), "error");
      } else {
        console.warn("[ASKO PROTECTOR] Storage refresh failed; retaining the last successful snapshot:", error);
      }
      return false;
    } finally {
      storageRefreshInFlightRef.current = false;
      setStorageRefreshBusy(false);
    }
  }, [notify, storageBusy, ui.storageInfoFailed]);

  useEffect(() => {
    if (!isTauriRuntime()) { setDataRootResolved(true); return; }
    let cancelled = false;
    void invoke<string>("get_data_root").then((path) => {
      if (cancelled) return;
      const selectedRoot = typeof path === "string" ? path.trim() : "";
      setDataRoot(selectedRoot);
      setDataRootResolved(true);
      if (!selectedRoot) setSetupOpen(true);
    }).catch((error) => {
      if (cancelled) return;
      console.warn("[ASKOZERO] Could not read the explicitly selected data root:", error);
      setDataRoot("");
      setDataRootResolved(true);
      setSetupOpen(true);
    });
    return () => { cancelled = true; };
  }, [invoke]);

  const prepareStorageFolders = useCallback(async () => {
    if (!isTauriRuntime() || storageBusy) return;
    setStorageBusy(true);
    try {
      const info = await invoke<StorageInfo>("prepare_workspace_folders");
      setStorageInfo(info);
      setStorageLastSuccessfulAt(Date.now());
      notify(ui.storageFoldersCreated, "success");
    } catch (error) {
      notify(formatAppMessage(ui.storageFoldersPrepareFailed, { error: getBackendErrorMessage(error, configRef.current.language) }), "error");
    } finally {
      setStorageBusy(false);
    }
  }, [notify, storageBusy, ui.storageFoldersCreated, ui.storageFoldersPrepareFailed]);

  const clearStorageCache = useCallback(async () => {
    if (!isTauriRuntime() || storageBusy) return;
    const approved = await requestProtectorApproval("clear_cache", () => confirm(ui.cacheClearConfirmBody, { title: ui.cacheClearConfirmTitle, kind: "warning" }), "workspace-cache");
    if (!approved) return;
    setStorageBusy(true);
    try {
      const removedBytes = await invoke<number>("clear_workspace_cache");
      await refreshStorageInfo({ force: true, quiet: true });
      notify(formatAppMessage(ui.storageCacheCleared, { size: formatBytes(removedBytes, configRef.current.language) }), "success");
    } catch (error) {
      notify(formatAppMessage(ui.storageCacheClearFailed, { error: getBackendErrorMessage(error, configRef.current.language) }), "error");
    } finally {
      setStorageBusy(false);
    }
  }, [confirm, notify, refreshStorageInfo, storageBusy, ui.cacheClearConfirmBody, ui.cacheClearConfirmTitle, ui.storageCacheCleared, ui.storageCacheClearFailed]);

  useEffect(() => () => {
    if (toastTimerRef.current !== null) window.clearTimeout(toastTimerRef.current);
    if (toastEnterTimerRef.current !== null) window.clearTimeout(toastEnterTimerRef.current);
    if (toastDismissTimerRef.current !== null) window.clearTimeout(toastDismissTimerRef.current);
  }, []);

  useEffect(() => {
    const storagePageVisible = !isLoading && (section === "settings" || section === "about");
    if (!storagePageVisible || !isTauriRuntime() || !documentVisible) return;
    let cancelled = false;
    const refresh = () => {
      if (!cancelled && document.visibilityState === "visible" && !storageBusy) {
        void refreshStorageInfo({ quiet: true });
      }
    };
    // Refresh on entry, then every 30 seconds only while a storage page is visible.
    refresh();
    const timer = window.setInterval(refresh, 30000);
    const onFocus = () => refresh();
    const onVisibility = () => { if (document.visibilityState === "visible") refresh(); };
    window.addEventListener("focus", onFocus);
    document.addEventListener("visibilitychange", onVisibility);
    return () => {
      cancelled = true;
      window.clearInterval(timer);
      window.removeEventListener("focus", onFocus);
      document.removeEventListener("visibilitychange", onVisibility);
    };
  }, [isLoading, section, config.workspaceDir, documentVisible, storageBusy, refreshStorageInfo]);

  useEffect(() => {
    const updateVisibility = () => setDocumentVisible(document.visibilityState === "visible");
    document.addEventListener("visibilitychange", updateVisibility);
    updateVisibility();
    return () => document.removeEventListener("visibilitychange", updateVisibility);
  }, []);

  useEffect(() => {
    if (isLoading || !isTauriRuntime() || !dataRootResolved || !dataRoot.trim() || !documentVisible) return;
    let cancelled = false;
    let inFlight = false;
    const refresh = async () => {
      if (cancelled || inFlight || document.visibilityState !== "visible") return;
      inFlight = true;
      try {
        const report = await invoke<QaStatusReport>("qa_get_status");
        if (!cancelled) setQaStatus(report);
      } catch (error) {
        // QA is observational: a failed diagnostics read must not interrupt a workflow.
        console.warn("[ASKOZERO QA] Status polling failed:", error);
      } finally { inFlight = false; }
    };
    void refresh();
    const timer = window.setInterval(() => void refresh(), 30000);
    return () => { cancelled = true; window.clearInterval(timer); };
  }, [isLoading, dataRootResolved, dataRoot, documentVisible]);

  useEffect(() => {
    const handleMouseButtons = (event: MouseEvent) => {
      if (![1, 3, 4].includes(event.button)) return;
      // Always suppress browser/webview back/forward defaults. The app decides
      // whether navigation is allowed after checking focus and its own history.
      if (event.button === 3 || event.button === 4) event.preventDefault();
      const target = event.target;
      if (target instanceof Element && target.closest("input, textarea, select, button, a, [contenteditable=\"true\"], audio, video, [role=\"dialog\"]")) return;
      if (event.button === 1) {
        event.preventDefault();
        setSidebarOpen((value) => !value);
        return;
      }
      const history = sectionHistoryRef.current;
      const nextIndex = history.index + (event.button === 3 ? -1 : 1);
      if (nextIndex < 0 || nextIndex >= history.entries.length) return;
      history.index = nextIndex;
      skipSectionHistoryRef.current = true;
      setSection(history.entries[nextIndex]);
    };
    window.addEventListener("mousedown", handleMouseButtons, true);
    return () => window.removeEventListener("mousedown", handleMouseButtons, true);
  }, []);

  useEffect(() => {
    if (skipSectionHistoryRef.current) {
      skipSectionHistoryRef.current = false;
      return;
    }
    const history = sectionHistoryRef.current;
    if (history.entries[history.index] === section) return;
    history.entries = history.entries.slice(0, history.index + 1);
    history.entries.push(section);
    if (history.entries.length > 40) history.entries.shift();
    history.index = history.entries.length - 1;
  }, [section]);

  const openSettingsTarget = useCallback((targetId: string) => {
    pendingSettingsTargetRef.current = targetId;
    if (section === "settings") {
      requestAnimationFrame(() => {
        document.getElementById(targetId)?.scrollIntoView({ behavior: "smooth", block: "start" });
        pendingSettingsTargetRef.current = null;
      });
    } else {
      setSection("settings");
    }
  }, [section]);

  useEffect(() => {
    const targetId = pendingSettingsTargetRef.current;
    if (section !== "settings" || !targetId) return;
    const frame = requestAnimationFrame(() => {
      document.getElementById(targetId)?.scrollIntoView({ behavior: "smooth", block: "start" });
      pendingSettingsTargetRef.current = null;
    });
    return () => cancelAnimationFrame(frame);
  }, [section]);

  const persistConfig = useCallback(async (next: AppConfig) => {
    // Queue config writes in order and update the reference immediately so rapid
    // edits to different fields cannot overwrite one another with stale snapshots.
    configRef.current = next;
    const operation = configSaveQueueRef.current.catch(() => undefined).then(async () => {
      await saveAppConfig(next, next.language);
      setConfig(next);
    });
    configSaveQueueRef.current = operation;
    try {
      await operation;
      return true;
    } catch (error) {
      notify(formatAppMessage(ui.configSaveFailed, { error: getBackendErrorMessage(error, configRef.current.language) }), "error");
      throw error;
    }
  }, [notify, ui.configSaveFailed]);

  const updateConfig = useCallback((patch: Partial<AppConfig>) => {
    const next = { ...configRef.current, ...patch };
    void persistConfig(next).catch(() => undefined);
  }, [persistConfig]);

  const updateImageSettings = useCallback((patch: Partial<AppConfig["image"]>) => {
    const current = configRef.current;
    // Any new backend selection supersedes the deprecated legacy Vulkan flag.
    const normalizedPatch = patch.computeBackend !== undefined ? { ...patch, useVulkan: false } : patch;
    void persistConfig({ ...current, image: { ...current.image, ...normalizedPatch } }).catch(() => undefined);
  }, [persistConfig]);

  const updateVideoSettings = useCallback((patch: Partial<VideoSettings>) => {
    const current = configRef.current;
    void persistConfig({ ...current, video: { ...current.video, ...patch } }).catch(() => undefined);
  }, [persistConfig]);

  const updateTrainingSettings = useCallback((patch: Partial<AppConfig["training"]>) => {
    const current = configRef.current;
    if (["baseModel", "method", "optimizer", "pipelinePath", "trainingPython", "datasetPath"].some((key) => key in patch)) {
      setTrainingCapabilities(null);
    }
    void persistConfig({ ...current, training: { ...current.training, ...patch } }).catch(() => undefined);
  }, [persistConfig]);

  const updateMediaCollectionConsent = useCallback(async (kind: "image" | "video" | "audio", enabled: boolean) => {
    const current = configRef.current;
    if (!current.trainingDataDirectory.trim()) { notify(ui.trainingFolderRequired, "info"); return; }
    if (enabled) {
      const labels = { image: ui.mediaKindImages, video: ui.mediaKindVideos, audio: ui.mediaKindAudio };
      const ok = await requestProtectorApproval("enable_training_data_collection", () => confirm(formatAppMessage(ui.mediaCollectionConfirmBody, { mediaType: labels[kind] }), { title: ui.mediaCollectionConfirmTitle, kind: "warning" }), `media:${kind}`);
      if (!ok) return;
    }
    const legacy = current.trainingDataCollectMedia;
    const next = {
      ...current,
      trainingDataCollectMedia: false,
      trainingDataCollectImages: current.trainingDataCollectImages || legacy,
      trainingDataCollectVideo: current.trainingDataCollectVideo || legacy,
      trainingDataCollectAudio: current.trainingDataCollectAudio || legacy,
    };
    if (kind === "image") next.trainingDataCollectImages = enabled;
    if (kind === "video") next.trainingDataCollectVideo = enabled;
    if (kind === "audio") next.trainingDataCollectAudio = enabled;
    await persistConfig(next);
  }, [confirm, notify, persistConfig, ui.trainingFolderRequired, ui.mediaKindImages, ui.mediaKindVideos, ui.mediaKindAudio, ui.mediaCollectionConfirmBody, ui.mediaCollectionConfirmTitle]);

  // Discovery opens a guided workflow; it never creates an endpoint by itself.
  const autoDiscoverLocalServers = useCallback(() => {
    setDiscoverySource("auto");
    setDiscoveryAssets([]);
    setDiscoveryWarnings([]);
    setDiscoveryStats(null);
    setDiscoveryRoot("");
    setDiscoveryOpen(true);
    if (!isTauriRuntime()) {
      notify(copy.notDesktop, "error");
      return;
    }
    void invoke<string[]>("list_scan_roots").then((roots) => {
      setScanRoots(roots);
      if (!roots.length) notify(copy.driveListEmpty, "error");
    }).catch((error) => notify(`${copy.driveListError}: ${getBackendErrorMessage(error, configRef.current.language)}`, "error"));
  }, [copy.driveListEmpty, copy.driveListError, copy.notDesktop, notify]);

  const refreshProfileModels = useCallback(async (profile: ModelProfile) => {
    const fingerprint = profileProbeFingerprint(profile);
    const requestId = (profileProbeRequestRef.current[profile.id] ?? 0) + 1;
    profileProbeRequestRef.current[profile.id] = requestId;
    const isLatestRequest = () => profileProbeRequestRef.current[profile.id] === requestId;
    const stillCurrent = () => {
      if (!isLatestRequest()) return false;
      const current = configRef.current.profiles.find((item) => item.id === profile.id);
      return Boolean(current && profileProbeFingerprint(current) === fingerprint);
    };
    const releaseStaleCheckingState = () => {
      if (!isLatestRequest()) return;
      setConnectionStatus((old) => {
        if (old[profile.id] !== "checking") return old;
        const next = { ...old };
        if (configRef.current.profiles.some((item) => item.id === profile.id)) next[profile.id] = "not_checked";
        else delete next[profile.id];
        return next;
      });
    };
    setConnectionStatus((old) => ({ ...old, [profile.id]: "checking" }));
    try {
      // Refresh is strictly observational: it must never start or restart a server.
      // Explicit start remains available only through the dedicated server controls.
      const found = await invoke<ModelInfo[]>("discover_models", { profileId: profile.id });
      if (profile.providerId === "llama_cpp") {
        try {
          const serverStatus = await invoke<ManagedServerStatus>("get_managed_llama_server_status", { profileId: profile.id });
          setLlamaServerStates((current) => ({ ...current, [profile.id]: serverStatus }));
        } catch { /* Endpoint discovery result remains authoritative for connection status. */ }
      }
      // A slow response from an old endpoint must never overwrite the state of a
      // profile the user has edited while the request was in flight. Its spinner
      // must also be released unless a newer request owns the same profile ID.
      if (!stillCurrent()) {
        releaseStaleCheckingState();
        return { models: found, applied: false };
      }
      setModelsByProfile((old) => ({ ...old, [profile.id]: found }));
      const selectedModel = profile.model.trim();
      const derivedLocalModel = profile.providerId === "llama_cpp" ? localModelIdentifierFromPath(profile.modelPath) : "";
      const canAdoptSingleDiscoveredModel = found.length === 1 && (!selectedModel || (derivedLocalModel && selectedModel === derivedLocalModel)) && found[0].id.trim().length > 0;
      if (canAdoptSingleDiscoveredModel && found[0].id !== selectedModel) {
        // A single real server-reported model is authoritative. Stage the ID as an
        // unsaved profile edit so the user can see and confirm the exact API ID.
        setProfileEdits((old) => ({ ...old, [profile.id]: { ...(old[profile.id] ?? profile), model: found[0].id } }));
      }
      const effectiveSelectedModel = canAdoptSingleDiscoveredModel ? found[0].id : selectedModel;
      const effectiveSelectedListed = effectiveSelectedModel ? found.some((model) => model.id === effectiveSelectedModel || model.name === effectiveSelectedModel) : false;
      setProfileProbe((old) => ({
        ...old,
        [profile.id]: {
          endpoint: "reachable",
          modelCatalog: found.length > 0 ? "available" : "empty",
          selectedModel: !effectiveSelectedModel ? "not_selected" : effectiveSelectedListed ? "listed" : "not_listed",
          modelLoad: "not_verified",
          generation: "not_tested",
          modelCount: found.length,
        },
      }));
      setConnectionStatus((old) => ({ ...old, [profile.id]: "available" }));
      // A model listed by the endpoint is not proof that it is loaded.
      // The first complete successful chat response is the only generation verification.
      return { models: found, applied: true };
    } catch (error) {
      if (profile.providerId === "llama_cpp") {
        try {
          const serverStatus = await invoke<ManagedServerStatus>("get_managed_llama_server_status", { profileId: profile.id });
          setLlamaServerStates((current) => ({ ...current, [profile.id]: serverStatus }));
        } catch { /* Retain the last known managed-server state if status probing also fails. */ }
      }
      if (stillCurrent()) {
        setProfileProbe((old) => ({
          ...old,
          [profile.id]: { endpoint: "unreachable", modelCatalog: "unavailable", selectedModel: profile.model.trim() ? "not_listed" : "not_selected", modelLoad: "not_verified", generation: "not_tested", modelCount: 0 },
        }));
        setConnectionStatus((old) => ({ ...old, [profile.id]: "unavailable" }));
        throw error;
      }
      // Suppress failures from an endpoint the user has already changed/deleted.
      releaseStaleCheckingState();
      return { models: [], applied: false };
    }
  }, []);

  const refreshAllModels = useCallback(async () => {
    if (refreshAllLockRef.current) return;
    const enabled = configRef.current.profiles.filter((profile) => profile.enabled);
    if (!enabled.length) { notify(locale.probe.refreshNoConnections, "info"); return; }
    refreshAllLockRef.current = true;
    setRefreshingAll(true);
    try {
      // Refresh only probes configured endpoints. Local server startup belongs to
      // the explicit Start button and must never be coupled to catalogue refresh.
      const results = await Promise.allSettled(enabled.map((profile) => refreshProfileModels(profile)));
      const ok = results.filter((result) => result.status === "fulfilled" && result.value.applied).length;
      const skipped = results.filter((result) => result.status === "fulfilled" && !result.value.applied).length;
      const failedResults = results.flatMap((result, index) => result.status === "rejected"
        ? [{ profile: enabled[index], error: result.reason as unknown }] : []);
      const failed = failedResults.length;
      const summary = formatAppMessage(locale.probe.refreshSummary, { success: ok, failed, skipped });
      const details = failedResults.slice(0, 3).map(({ profile, error }) =>
        `${profile.name}: ${getBackendErrorMessageWithDetail(error, configRef.current.language)}`);
      notify(details.length ? `${summary}\n${details.join("\n")}` : summary, failed ? "error" : skipped ? "info" : "success");
    } finally {
      refreshAllLockRef.current = false;
      setRefreshingAll(false);
    }
  }, [locale.probe.refreshNoConnections, locale.probe.refreshSummary, notify, refreshProfileModels]);

  const refreshLlamaServerStatus = useCallback(async (profileId: string) => {
    try {
      const status = await invoke<ManagedServerStatus>("get_managed_llama_server_status", { profileId });
      setLlamaServerStates((current) => ({ ...current, [profileId]: status }));
      return status;
    } catch (error) {
      throw error;
    }
  }, [invoke]);

  const controlLlamaServer = useCallback(async (profile: ModelProfile, action: "start" | "stop") => {
    if (llamaServerBusyProfileId) return;
    setLlamaServerBusyProfileId(profile.id);
    try {
      // Persist the user's autostart choice so a stopped server stays stopped
      // across application restarts. This is part of the existing profile, not
      // a second settings store or process registry.
      const current = configRef.current;
      const nextAutoStart = action === "start";
      const currentProfile = current.profiles.find((item) => item.id === profile.id);
      if (currentProfile && currentProfile.serverAutoStart !== nextAutoStart) {
        const profiles = current.profiles.map((item) => item.id === profile.id
          ? { ...item, serverAutoStart: nextAutoStart }
          : item);
        await persistConfig({ ...current, profiles });
      }
      const command = action === "start" ? "start_managed_llama_profile" : "stop_managed_llama_profile";
      const status = await invoke<ManagedServerStatus>(command, { profileId: profile.id });
      setLlamaServerStates((current) => ({ ...current, [profile.id]: status }));
      if (action === "start" && status.state === "runningExternal") {
        notify(ui.serverRunningExternal, "info");
      } else if (action === "start" && status.state === "runningManaged") {
        notify(formatAppMessage(ui.serverRunningManaged, { pid: status.pid ?? "—" }), "success");
      } else if (action === "stop") {
        notify(ui.serverStopped, "success");
      }
    } catch (error) {
      try { await refreshLlamaServerStatus(profile.id); } catch { /* Keep the last known state if the status probe also fails. */ }
      notify(getBackendErrorMessageWithDetail(error, configRef.current.language), "error");
    } finally {
      setLlamaServerBusyProfileId("");
    }
  }, [invoke, llamaServerBusyProfileId, notify, persistConfig, refreshLlamaServerStatus, ui.serverRunningExternal, ui.serverRunningManaged, ui.serverStopped]);

  useEffect(() => {
    if (section !== "models" || !isTauriRuntime()) return;
    let current = true;
    let inFlight = false;
    const localProfiles = config.profiles.filter((profile) => profile.providerId === "llama_cpp" && isLoopbackEndpoint(profile.baseUrl));
    if (!localProfiles.length) return;
    const pollStatuses = async () => {
      if (!current || inFlight) return;
      inFlight = true;
      try {
        const rows = await Promise.all(localProfiles.map(async (profile) => {
          try {
            const status = await invoke<ManagedServerStatus>("get_managed_llama_server_status", { profileId: profile.id });
            return [profile.id, status] as const;
          } catch {
            return [profile.id, { state: "stopped", pid: null } as ManagedServerStatus] as const;
          }
        }));
        if (current) setLlamaServerStates((previous) => ({ ...previous, ...Object.fromEntries(rows) }));
      } finally {
        inFlight = false;
      }
    };
    void pollStatuses();
    // Observe externally stopped local endpoints while the Models page is open.
    // This is a read-only status probe: it never invokes a server start command.
    const timer = window.setInterval(() => { void pollStatuses(); }, 3000);
    return () => { current = false; window.clearInterval(timer); };
  }, [config.profiles, invoke, section]);

  useEffect(() => {
    let mounted = true;
    loadAppState(configRef.current.language).then((snapshot) => {
      if (!mounted) return;
      // Loading settings must never rewrite user-selected engine/model paths.
      // A clean install is neutral through DEFAULT_CONFIG; legacy choices remain
      // intact until the user explicitly changes or clears them.
      const loadedConfig = snapshot.config;
      configRef.current = loadedConfig;
      setConfig(loadedConfig);
      setSetupOpen(!loadedConfig.setupCompleted);
      setSetupLanguage(loadedConfig.language || "ru");
      setSetupWorkspace(loadedConfig.workspaceDir || "");
      setJournal(snapshot.journal);
      setIsLoading(false);
    }).catch((error) => {
      if (!mounted) return;
      setIsLoading(false);
      notify(formatAppMessage(ui.configLoadFailed, { error: getBackendErrorMessage(error, configRef.current.language) }));
    });
    return () => { mounted = false; };
  }, [notify, ui.configLoadFailed]);

  useEffect(() => {
    if (!isTauriRuntime()) { setHistoryReady(true); return; }
    if (!dataRootResolved) return;
    if (!dataRoot.trim()) {
      // Do not load or persist chat history until the user explicitly selects a data folder.
      historyLoadedRootRef.current = "";
      setHistoryReady(false);
      return;
    }
    let mounted = true;
    historyLoadedRootRef.current = "";
    setHistoryReady(false);
    invoke<{threads:ChatThread[];activeId:string}>("load_chat_history")
      .then((history) => {
        if (!mounted || !Array.isArray(history.threads)) return;
        if (history.threads.length > 0) {
          const valid = history.threads.filter((thread) => thread && typeof thread.id === "string" && Array.isArray(thread.messages));
          if (valid.length) {
            const requested = valid.find((thread) => thread.id === history.activeId) ?? valid[0];
            setChatThreads(valid);
            setActiveConversationId(requested.id);
            setMessages(requested.messages);
            setActiveConversationSummary(requested.summary || "");
            setSummarizedMessageCount(requested.summarizedCount || 0);
          }
        } else if (chatStore.threads.length > 0) {
          // One-time migration from alpha's WebView localStorage only after a user-selected root exists.
          void invoke("save_chat_history", { history: { threads: chatStore.threads, activeId: chatStore.activeId } });
        }
        historyLoadedRootRef.current = dataRoot;
      })
      .catch((error) => { if (mounted) notify(formatAppMessage(ui.chatHistoryLoadFailed, { error: getBackendErrorMessage(error, configRef.current.language) })); })
      .finally(() => { if (mounted && historyLoadedRootRef.current === dataRoot) setHistoryReady(true); });
    return () => { mounted = false; };
  }, [chatStore, dataRoot, dataRootResolved, invoke, notify, ui.chatHistoryLoadFailed]);

  useEffect(() => {
    if (!historyReady) return;
    if (isTauriRuntime() && (!dataRoot.trim() || historyLoadedRootRef.current !== dataRoot)) return;
    const snapshot = { threads: chatThreads, activeId: activeConversationId };
    const persist = () => {
      if (isTauriRuntime()) {
        void invoke("save_chat_history", { history: snapshot }).catch((error) => notify(formatAppMessage(ui.chatHistorySaveFailed, { error: getBackendErrorMessage(error, configRef.current.language) })));
      } else {
        try { localStorage.setItem("az-chat-threads-v1", JSON.stringify(chatThreads)); }
        catch { notify(ui.browserStorageFullMessage); }
      }
    };
    if (chatSaveTimerRef.current !== null) window.clearTimeout(chatSaveTimerRef.current);
    chatSaveTimerRef.current = window.setTimeout(persist, 500);
    return () => { if (chatSaveTimerRef.current !== null) window.clearTimeout(chatSaveTimerRef.current); };
  }, [chatThreads, activeConversationId, dataRoot, historyReady, notify, ui.browserStorageFullMessage, ui.chatHistorySaveFailed]);

  useEffect(() => {
    if (section !== "chat") return;
    const container = chatScrollRef.current;
    if (!container) return;
    const saved = chatScrollPositionsRef.current.get(activeConversationId);
    const frame = window.requestAnimationFrame(() => {
      if (!container.isConnected || chatScrollRef.current !== container) return;
      // Restore the last reading position rather than letting a newly mounted
      // chat viewport start at the top. Conversations last viewed at the bottom
      // continue to follow the newest messages.
      const atBottom = saved?.atBottom ?? true;
      container.scrollTop = atBottom
        ? container.scrollHeight
        : Math.min(saved?.top ?? 0, Math.max(0, container.scrollHeight - container.clientHeight));
      chatAtBottomRef.current = atBottom;
      setShowScrollToBottom(!atBottom);
    });
    return () => window.cancelAnimationFrame(frame);
  }, [section, activeConversationId]);

  useEffect(() => {
    if (chatAtBottomRef.current) {
      const container = chatScrollRef.current;
      if (container) window.requestAnimationFrame(() => {
        // Re-check inside the frame: the user may have started scrolling up
        // after this effect ran but before the browser applied the scroll.
        if (chatAtBottomRef.current) container.scrollTop = container.scrollHeight;
      });
      setShowScrollToBottom(false);
    }
    if (!activeConversationId || messages.length === 0) return;
    const now = new Date().toISOString();
    const thread: ChatThread = { id: activeConversationId, title: chatTitle(messages, ui.chatEmptyTitle), updatedAt: now, messages, summary: activeConversationSummary, summarizedCount: summarizedMessageCount };
    setChatThreads((old) => {
      const next = [thread, ...old.filter((item) => item.id !== activeConversationId)]
        .sort((a, b) => Date.parse(b.updatedAt) - Date.parse(a.updatedAt));
      return next;
    });
  }, [messages, activeConversationId, activeConversationSummary, summarizedMessageCount, ui.chatEmptyTitle]);

  useEffect(() => {
    const unlisteners: (() => void)[] = [];
    let cancelled = false;
    const register = async () => {
      const journalOff = await subscribe<JournalEntry>("az:journal-entry", (entry) => {
        setJournal((old) => [...old.filter((item) => item.id !== entry.id), entry].slice(-800));
      });
      if (cancelled) { journalOff(); return; }
      unlisteners.push(journalOff);
      const taskOff = await subscribe<{ taskId: string; taskType: string; event: Record<string, unknown> }>("az:task-event", ({ taskId, taskType, event }) => {
        const type = String(event.type ?? "log");
        if (taskType === "image_generation" && type === "progress" && typeof event.created === "number" && Number.isFinite(event.created)) {
          setImageGenerationCreated(Math.max(0, Math.trunc(event.created)));
        }
        if (typeof event.protocolNamespace === "string" && !isWorkerEnvelope(event, taskId)) {
          const detail = "Worker IPC protocol mismatch or request correlation failure.";
          if (taskType === "training") {
            setTrainingStatus("failed");
            setTrainingLogs((old) => appendBoundedLogEntry(old, detail));
          }
          return;
        }
        const localizedWorkerError = getTaskEventErrorMessage(event, configRef.current.language);
        const localizedWorkerMessage = getWorkerMessage(event, configRef.current.language);
        if (typeof event.progress === "number") {
          const rawProgress = Number(event.progress);
          const progress = Number.isFinite(rawProgress) ? Math.max(0, Math.min(100, rawProgress)) : 0;
          setTaskProgress((old) => ({ ...old, [taskId]: progress }));
          if (taskType === "training") setTrainingProgress(progress);
        }
        if (type === "metric" && taskType === "training" && event.name === "loss" && typeof event.value === "number") {
          setTrainingLoss((old) => [...old.slice(-119), Number(event.value)]);
        }
        if (type === "video" && typeof event.path === "string") {
          const videoPath = String(event.path);
          const mediaContext = mediaTaskContextRef.current[taskId] ?? {};
          void invoke<string>("allow_media_file", { path: videoPath, workspaceDir: configRef.current.workspaceDir }).then((allowedPath) => {
            setGeneratedVideos((old) => [...old, { path: allowedPath, mode: String(event.mode ?? "generate"), url: convertFileSrc(allowedPath) }]);
            if ((configRef.current.trainingDataCollectVideo || configRef.current.trainingDataCollectMedia) && configRef.current.trainingDataDirectory) void invoke("save_training_sample", {kind:"video", sourcePath:allowedPath, content:JSON.stringify(mediaContext)}).catch((error) => notify(formatAppMessage(ui.trainingSampleSaveFailed, { error: getBackendErrorMessage(error, configRef.current.language) }), "error"));
          }).catch((error) => notify(formatAppMessage(ui.videoPreviewFailed, { error: getBackendErrorMessage(error, configRef.current.language) })));
        }
        if (type === "audio" && typeof event.path === "string") {
          const audioPath = String(event.path);
          const mediaContext = mediaTaskContextRef.current[taskId] ?? {};
          void invoke<string>("allow_media_file", { path: audioPath, workspaceDir: configRef.current.workspaceDir }).then((allowedPath) => {
            setGeneratedAudio((old) => [...old, { path: allowedPath, url: convertFileSrc(allowedPath) }]);
            if ((configRef.current.trainingDataCollectAudio || configRef.current.trainingDataCollectMedia) && configRef.current.trainingDataDirectory) void invoke("save_training_sample", {kind:"audio", sourcePath:allowedPath, content:JSON.stringify(mediaContext)}).catch((error) => notify(formatAppMessage(ui.trainingSampleSaveFailed, { error: getBackendErrorMessage(error, configRef.current.language) }), "error"));
          }).catch((error) => notify(formatAppMessage(ui.audioPreviewFailed, { error: getBackendErrorMessage(error, configRef.current.language) })));
        }
        if (type === "image" && typeof event.path === "string") {
          if (taskType === "image_generation") setImageGenerationCreated((old) => old + 1);
          const imagePath = event.path as string;
          const frame = Number(event.frame ?? 1);
          setGeneratedImages((old) => [...old, { path: imagePath, frame }]);
          if ((configRef.current.trainingDataCollectImages || configRef.current.trainingDataCollectMedia) && configRef.current.trainingDataDirectory) void invoke("save_training_sample", {kind:"image", sourcePath:imagePath, content:JSON.stringify(mediaTaskContextRef.current[taskId] ?? {})}).catch((error) => notify(formatAppMessage(ui.trainingSampleSaveFailed, { error: getBackendErrorMessage(error, configRef.current.language) }), "error"));
          void invoke<string>("read_image_preview", { path: imagePath }).then((preview) => {
            setGeneratedImages((old) => old.map((item) => item.path === imagePath ? { ...item, preview } : item));
          }).catch((error) => {
            notify(formatAppMessage(ui.imageThumbnailLoadFailed, { path: imagePath, error: getBackendErrorMessage(error, configRef.current.language) }), "error");
          });
        }
        if (taskType === "training" && (type === "log" || type === "error" || type === "frame_error" || type === "stage")) {
          const raw = typeof event.message === "string" ? event.message : "";
          const line = localizedWorkerError ?? localizedWorkerMessage ?? (type === "error" || type === "frame_error"
            ? ui.workerErrorFallback
            : event.level === "warning" ? ui.workerWarningFallback
            : type === "stage" ? ui.workerStageFallback
            : raw ? `${ui.externalProcessOutputPrefix} ${raw}` : ui.workerStageFallback);
          setTrainingLogs((old) => appendBoundedLogEntry(old, line));
        }
        if (["image_generation", "video_generation", "audio_generation"].includes(taskType) && ["log", "error", "frame_error", "stage", "result"].includes(type)) {
          const raw = typeof event.message === "string" ? event.message : "";
          const line = localizedWorkerError ?? localizedWorkerMessage ?? (type === "error" || type === "frame_error"
            ? (type === "frame_error" ? ui.mediaFrameGenerationError : ui.workerErrorFallback)
            : event.level === "warning" ? ui.workerWarningFallback
            : type === "stage" ? ui.workerStageFallback
            : type === "result" ? formatAppMessage(ui.comfyWorkflowFrameSummary, { count: normalizeAppMessageCount(event.created) })
            : raw ? `${ui.externalProcessOutputPrefix} ${raw}` : ui.workerStageFallback);
          setMediaLogs((old) => [...old.slice(-99), line]);
        }
      });
      if (cancelled) { taskOff(); return; }
      unlisteners.push(taskOff);
      const workerStatusOff = await subscribe<unknown>("az:worker-status", (payload) => {
        const status = parseWorkerStatusEvent(payload);
        if (!status || status.taskType !== "training") return;
        if (status.status === "starting" || status.status === "ready" || status.status === "busy") {
          setTrainingStatus("running");
        } else if (status.status === "error") {
          setTrainingStatus("failed");
          if (status.diagnostic) setTrainingLogs((old) => appendBoundedLogEntry(old, status.diagnostic!));
        }
      });
      if (cancelled) { workerStatusOff(); return; }
      unlisteners.push(workerStatusOff);
      const finishedOff = await subscribe<{ taskId: string; status: string }>("az:task-finished", ({ taskId, status }) => {
        const taskCopy = getWorkerUiCopy(configRef.current.language);
        setTaskProgress((old) => ({ ...old, [taskId]: status === "completed" ? 100 : old[taskId] ?? 0 }));
        const type = taskTypeByIdRef.current[taskId];
        delete mediaTaskContextRef.current[taskId];
        if (type === "training") setTrainingStatus(status === "completed" ? "completed" : status === "cancelled" ? "stopped" : "failed");
        if (type === "audio_generation" && status === "completed") notify(taskCopy.audioGenerationCompleted, "success");
        setActiveTaskId((current) => current === taskId ? "" : current);
        delete taskTypeByIdRef.current[taskId];
      });
      if (!cancelled) unlisteners.push(finishedOff);
      else finishedOff();
    };
    void register().catch((error) => {
      unlisteners.forEach((off) => off());
      unlisteners.length = 0;
      if (!cancelled) console.warn("[ASKOZERO] Could not register runtime event listeners:", error);
    });
    return () => { cancelled = true; unlisteners.forEach((off) => off()); unlisteners.length = 0; };
  }, [ui.comfyWorkflowFrameSummary, ui.trainingSampleSaveFailed, ui.videoPreviewFailed, ui.audioPreviewFailed, ui.imageThumbnailLoadFailed, ui.mediaFrameGenerationError, ui.externalProcessOutputPrefix, ui.workerStageFallback, ui.workerWarningFallback, ui.workerErrorFallback]);

  useEffect(() => {
    if (isLoading || setupOpen || initialModelProbeStartedRef.current || !isTauriRuntime()) return;
    // Probe existing saved connections once after initial configuration load.
    // Adding or editing an endpoint must never trigger an implicit network request;
    // the user can explicitly choose “Refresh models” on the profile card.
    initialModelProbeStartedRef.current = true;
    // Startup may inspect already-running endpoints, but must never load a local
    // GGUF model into RAM/VRAM just because the user opened the desktop app.
    if (configRef.current.profiles.some((profile) => profile.enabled)) void refreshAllModels();
  }, [isLoading, setupOpen, refreshAllModels]);

  const loadHardwareInfo = useCallback(async (quiet = false) => {
    if (hardwareLoading) return;
    if (!isTauriRuntime()) { if (!quiet) notify(ui.hardwareDetectionDesktopOnly, "error"); return; }
    setHardwareLoading(true);
    try {
      const result = await invoke<SystemHardware>("get_hardware_inventory");
      setHardwareInfo(result);
      if (!quiet) {
        if (result.warnings.length) notify(formatAppMessage(ui.hardwareDetectedWithWarnings, { details: result.warnings.length }), "info");
        else notify(ui.hardwareDetectedSuccess, "success");
      }
    } catch (error) {
      if (!quiet) notify(formatAppMessage(ui.hardwareDetectionFailed, { error: getBackendErrorMessageWithDetail(error, configRef.current.language) }), "error");
    } finally { setHardwareLoading(false); }
  }, [hardwareLoading, notify, ui.hardwareDetectedSuccess, ui.hardwareDetectionDesktopOnly, ui.hardwareDetectedWithWarnings, ui.hardwareDetectionFailed]);

  // Media Studio uses the existing local hardware inventory for suggestions; it
  // does not start the continuous monitoring worker or probe any model endpoint.
  useEffect(() => {
    if (section === "studio" && !hardwareInfo && !hardwareLoading && !mediaHardwareAutoProbeStartedRef.current && isTauriRuntime()) {
      mediaHardwareAutoProbeStartedRef.current = true;
      void loadHardwareInfo(true);
    }
  }, [section, hardwareInfo, hardwareLoading, loadHardwareInfo]);

  const mediaResourceRecommendation = useMemo(
    () => recommendMediaResources(hardwareInfo, systemMetrics),
    [hardwareInfo, systemMetrics],
  );
  const mediaVramBudgetSliderMaxMb = getVramBudgetSliderMaxMb(mediaResourceRecommendation.vramTotalGb);
  const mediaVramBudgetValueMb = Math.max(0, Math.min(mediaVramBudgetSliderMaxMb, Math.round(config.image.vramBudgetGb * 1024)));
  const mediaHardwareSummary = mediaResourceRecommendation.vramTotalGb !== null || mediaResourceRecommendation.ramTotalGb !== null
    ? formatAppMessage(ui.mediaHardwareSummary, {
        gpu: mediaResourceRecommendation.gpuName || ui.monitorNoGpu,
        vram: mediaResourceRecommendation.vramTotalGb === null ? "—" : formatAppNumber(Math.round(mediaResourceRecommendation.vramTotalGb * 1024), config.language),
        ram: mediaResourceRecommendation.ramTotalGb === null ? "—" : formatAppNumber(mediaResourceRecommendation.ramTotalGb, config.language, { maximumFractionDigits: 1 }),
        ramAvailable: mediaResourceRecommendation.ramAvailableGb === null ? "—" : formatAppNumber(mediaResourceRecommendation.ramAvailableGb, config.language, { maximumFractionDigits: 1 }),
      })
    : ui.mediaHardwareUnknown;
  const mediaRecommendationSummary = formatAppMessage(ui.mediaRecommendationValues, {
    vram: mediaResourceRecommendation.vramBudgetGb > 0
      ? `${formatAppNumber(Math.round(mediaResourceRecommendation.vramBudgetGb * 1024), config.language)} MB`
      : ui.mediaRamAutomatic,
    ram: mediaResourceRecommendation.ramLimitGb > 0
      ? `${formatAppNumber(mediaResourceRecommendation.ramLimitGb, config.language, { maximumFractionDigits: 1 })} GB`
      : ui.mediaRamAutomatic,
  });

  const choosePaths = useCallback(async (extensions?: string[], multiple = true): Promise<string[]> => {
    try {
      const chosen = await open({ multiple, directory: false, filters: extensions?.length ? [{ name: ui.fileListLabel, extensions }] : undefined });
      if (!chosen) return [];
      return (Array.isArray(chosen) ? chosen : [chosen]).filter((item): item is string => typeof item === "string");
    } catch (error) {
      notify(formatAppMessage(ui.fileDialogFailed, { error: getBackendErrorMessage(error, configRef.current.language) }), "error");
      return [];
    }
  }, [notify, ui.fileListLabel, ui.fileDialogFailed]);

  const chooseDirectory = useCallback(async () => {
    try {
      const chosen = await open({ directory: true, multiple: false });
      return typeof chosen === "string" ? chosen : "";
    } catch (error) {
      notify(formatAppMessage(ui.folderSelectFailed, { error: getBackendErrorMessage(error, configRef.current.language) }), "error");
      return "";
    }
  }, [notify, ui.folderSelectFailed]);

  const runLoraAdapterOperation = useCallback(async (operation: "export" | "merge") => {
    if (loraOperation) return;
    const adapterPath = loraAdapterPath.trim();
    const outputParent = loraOutputParent.trim();
    if (!adapterPath) { notify(ui.loraSelectAdapter, "error"); return; }
    if (!outputParent) { notify(ui.loraSelectOutput, "error"); return; }
    const baseModel = configRef.current.training.baseModel.trim();
    if (operation === "merge" && !baseModel) { notify(ui.loraMergeBaseModelRequired, "error"); return; }
    setLoraOperation(operation);
    setLoraOperationResult("");
    try {
      const command = operation === "export" ? "export_lora_adapter" : "merge_lora_adapter";
      const result = await invoke<{ outputPath?: string }>(command, operation === "export"
        ? { adapterPath, outputParent }
        : { adapterPath, baseModel, outputParent });
      const outputPath = String(result?.outputPath || "");
      setLoraOperationResult(outputPath);
      notify(formatAppMessage(operation === "export" ? ui.loraExportSuccess : ui.loraMergeSuccess, { path: outputPath }), "success");
    } catch (error) {
      notify(getBackendErrorMessage(error, configRef.current.language), "error");
    } finally {
      setLoraOperation("");
    }
  }, [invoke, loraAdapterPath, loraOperation, loraOutputParent, notify, ui.loraExportSuccess, ui.loraMergeSuccess, ui.loraMergeBaseModelRequired, ui.loraSelectAdapter, ui.loraSelectOutput]);

  const changeDataRoot = useCallback(async () => {
    if (!isTauriRuntime() || storageBusy) return;
    const selected = await chooseDirectory();
    if (!selected) return;
    setStorageBusy(true);
    try {
      // This only stages the explicitly selected folder. The next process starts
      // without a WebView, migrates the old profile/data, commits the path and
      // starts the final process with every Tauri directory redirected.
      await invoke<string>("set_data_root", { selectedPath: selected });
      await invoke<void>("restart_application");
    } catch (error) {
      notify(getBackendErrorMessageWithDetail(error, configRef.current.language), "error");
    } finally {
      setStorageBusy(false);
    }
  }, [chooseDirectory, invoke, notify, refreshStorageInfo, storageBusy, ui.dataRootChanged]);

  const scanLocalModelInventory = useCallback(async () => {
    if (modelInventoryBusy) return;
    if (!isTauriRuntime()) {
      setModelInventoryError(getModelManagerCopy(configRef.current.language).scanFailed);
      return;
    }
    setModelInventoryBusy(true);
    setModelInventoryError("");
    try {
      let roots = configRef.current.modelScanPaths.filter((item) => typeof item === "string" && item.trim().length > 0);
      if (!roots.length) {
        const selected = await chooseDirectory();
        if (!selected) return;
        roots = [selected];
      }
      const rows = await invoke<LocalModelFile[]>("scan_local_models", { paths: roots });
      setLocalModelInventory(rows);
      setModelInventoryRoots(roots);
      if (!rows.length) setModelInventoryError(getModelManagerCopy(configRef.current.language).empty);
    } catch (error) {
      setModelInventoryError(`${getModelManagerCopy(configRef.current.language).scanFailed} ${getBackendErrorMessage(error, configRef.current.language)}`);
    } finally {
      setModelInventoryBusy(false);
    }
  }, [chooseDirectory, invoke, modelInventoryBusy]);

  const searchModelCatalog = useCallback(async () => {
    if (!catalogQuery.trim()) return;
    if (!isTauriRuntime()) { setCatalogError(ui.modelCatalogDesktopOnly); return; }
    setCatalogBusy(true); setCatalogError("");
    try {
      const rows = await invoke<ModelCatalogItem[]>("search_model_catalog", { query: catalogQuery, limit: 24 });
      setCatalogResults(rows);
      if (!rows.length) setCatalogError(ui.noSearchResults);
    } catch (error) { setCatalogError(getBackendErrorMessage(error, configRef.current.language)); }
    finally { setCatalogBusy(false); }
  }, [catalogQuery, ui.modelCatalogDesktopOnly, ui.noSearchResults]);

  const verifyProfileGeneration = useCallback(async (profile: ModelProfile) => {
    if (runtimeTestBusyProfileId) return;
    if (!isTauriRuntime()) { notify(getModelManagerCopy(configRef.current.language).runtimeTestFailed, "error"); return; }
    if (profileEdits[profile.id]) {
      notify(getModelManagerCopy(configRef.current.language).saveBeforeRuntimeTest, "info");
      return;
    }
    const availableModels = modelsByProfile[profile.id] ?? [];
    if (!profile.model.trim() && availableModels.length !== 1) {
      notify(getModelManagerCopy(configRef.current.language).runtimeTestSelectModel, "info");
      return;
    }
    const fingerprint = runtimeVerificationFingerprint(profile);
    setRuntimeTestBusyProfileId(profile.id);
    setRuntimeTestResults((current) => { const next = { ...current }; delete next[profile.id]; return next; });
    try {
      const result = await invoke<RuntimeGenerationResult>("verify_model_generation", { profileId: profile.id });
      const verifiedResult = result && typeof result === "object"
        && result.verified === true
        && typeof result.modelName === "string" && result.modelName.trim().length > 0
        && Number.isSafeInteger(result.responseChars) && result.responseChars > 0
        && Number.isFinite(result.durationMs) && result.durationMs >= 0;
      const copy = getModelManagerCopy(configRef.current.language);
      if (!verifiedResult) {
        notify(copy.runtimeTestFailed, "error");
        return;
      }
      setRuntimeTestResults((current) => ({ ...current, [profile.id]: { ...result, fingerprint } }));
      notify(`${copy.runtimeVerified} · ${result.durationMs} ms · ${result.responseChars} chars`, "success");
    } catch (error) {
      notify(`${getModelManagerCopy(configRef.current.language).runtimeTestFailed}: ${getBackendErrorMessageWithDetail(error, configRef.current.language)}`, "error");
    } finally { setRuntimeTestBusyProfileId(""); }
  }, [invoke, modelsByProfile, notify, profileEdits, runtimeTestBusyProfileId]);

  const assessLocalModel = useCallback(async (profile: ModelProfile) => {
    const selected = profileEdits[profile.id] ?? profile;
    if (!selected.modelPath.trim()) { notify(ui.modelPathRequired); return; }
    if (!isTauriRuntime()) { notify(ui.modelAssessmentDesktopOnly, "error"); return; }
    setAssessmentBusyProfileId(profile.id);
    try {
      const data = await invoke<RuntimeAssessment>("assess_local_model", {
        modelPath: selected.modelPath, contextLength: selected.contextLength, threads: selected.threads, threadsBatch: selected.threadsBatch, batchSize: selected.batchSize, ubatchSize: selected.ubatchSize, engine: selected.providerId,
        flashAttention: selected.flashAttention, fitMode: selected.fitMode, loadMode: selected.loadMode,
        kvCacheTypeK: selected.kvCacheTypeK, kvCacheTypeV: selected.kvCacheTypeV,
        gpuLayers: selected.gpuLayers, computeDevice: selected.computeDevice,
        kvOffload: selected.kvOffload, cpuMoe: selected.cpuMoe,
        cpuMoeLayers: Math.max(0, Math.trunc(Number(selected.cpuMoeLayers) || 0)), moeCacheMib: Math.max(0, Math.trunc(Number(selected.moeCacheMiB) || 0)),
      });
      setRuntimeAssessment({profileId:profile.id,data});
      notify(ui.modelAssessmentCompleted, "success");
    } catch (error) { notify(formatAppMessage(ui.modelAssessmentFailed, { error: getBackendErrorMessageWithDetail(error, configRef.current.language) }), "error"); }
    finally { setAssessmentBusyProfileId(""); }
  }, [notify, profileEdits, ui.modelAssessmentCompleted, ui.modelAssessmentDesktopOnly, ui.modelPathRequired, ui.modelAssessmentFailed]);

  const completeFirstRun = useCallback(async (skipEngine = false) => {
    if (setupSaving || setupStartLockRef.current) return;
    if (isTauriRuntime() && !dataRoot.trim()) {
      notify(ui.dataRootRequired, "error");
      return;
    }
    setupStartLockRef.current = true;
    const selectedEngine = skipEngine ? "none" : setupEngine;
    setSetupSaving(true);
    try {
      const current = configRef.current;
      let profiles = [...current.profiles];
      let activeProfileId = current.activeProfileId;
      if (selectedEngine !== "none") {
        const endpoint = setupEndpoint.trim();
        if (!endpoint) {
          notify(ui.modelEndpointAddressRequired, "error");
          setSetupSaving(false);
          return;
        }
        let parsedEndpoint: URL;
        try { parsedEndpoint = new URL(endpoint); }
        catch { throw new Error(ui.urlInvalidMessage); }
        if (parsedEndpoint.protocol !== "http:" && parsedEndpoint.protocol !== "https:") {
          throw new Error(ui.urlProtocolUnsupported);
        }
        const providers: Record<Exclude<SetupEngine, "none">, { providerId: string; apiProtocol: "openai_compatible" | "ollama_native"; fallbackName: string }> = {
          llama_cpp: { providerId: "llama_cpp", apiProtocol: "openai_compatible", fallbackName: "llama.cpp" },
          ollama: { providerId: "ollama", apiProtocol: "ollama_native", fallbackName: "Ollama" },
          lm_studio: { providerId: "lm_studio", apiProtocol: "openai_compatible", fallbackName: "LM Studio" },
          openai_compatible: { providerId: "openai_compatible", apiProtocol: "openai_compatible", fallbackName: "OpenAI-compatible API" },
          vllm: { providerId: "vllm", apiProtocol: "openai_compatible", fallbackName: "vLLM" },
        };
        const provider = providers[selectedEngine as Exclude<SetupEngine, "none">];
        const profile: ModelProfile = {
          ...PROFILE_TEMPLATE,
          id: `setup-${newId()}`,
          name: setupProfileName.trim() || provider.fallbackName,
          providerId: provider.providerId,
          apiProtocol: provider.apiProtocol,
          baseUrl: endpoint.replace(/\/+$/, ""),
          enabled: true,
        };
        profiles.push(profile);
        activeProfileId = profile.id;
      }
      const next: AppConfig = {
        ...current,
        setupCompleted: true,
        language: setupLanguage,
        workspaceDir: setupWorkspace.trim(),
        profiles,
        activeProfileId,
      };
      await persistConfig(next);
      setSetupOpen(false);
      notify(ui.firstRunSetupSaved, "success");
    } catch (error) {
      notify(formatAppMessage(ui.setupFailed, { error: getBackendErrorMessage(error, configRef.current.language) }), "error");
    } finally {
      setupStartLockRef.current = false;
      setSetupSaving(false);
    }
  }, [dataRoot, notify, persistConfig, setupEngine, setupEndpoint, setupLanguage, setupProfileName, setupSaving, setupWorkspace, ui.dataRootRequired, ui.firstRunSetupSaved, ui.modelEndpointAddressRequired, ui.setupFailed]);

  const addChatFiles = useCallback(async (paths: string[]) => {
    const current = new Map(attachments.map((item) => [item.path, item]));
    for (const path of paths) current.set(path, { path, name: path.split(/[\\/]/).pop() || path });
    setAttachments([...current.values()]);
  }, [attachments, notify]);

  useEffect(() => {
    if (!isTauriRuntime()) return;
    let unlisten: (() => void) | undefined;
    let cancelled = false;
    import("@tauri-apps/api/webview").then(({ getCurrentWebview }) => getCurrentWebview().onDragDropEvent((event) => {
      if (section !== "chat") return;
      if (event.payload.type === "enter" || event.payload.type === "over") setIsFileDragOver(true);
      else if (event.payload.type === "leave") setIsFileDragOver(false);
      else if (event.payload.type === "drop") {
        setIsFileDragOver(false);
        void addChatFiles(event.payload.paths);
      }
    })).then((off) => { if (cancelled) off(); else unlisten = off; }).catch(() => undefined);
    return () => { cancelled = true; setIsFileDragOver(false); unlisten?.(); };
  }, [addChatFiles, section]);

  const checkVoiceEngine = useCallback(async () => {
    if (voiceChecking) return;
    if (!isTauriRuntime()) { notify(ui.voiceDesktopOnlyCheck, "error"); return; }
    if (!config.voice.whisperExecutable.trim() || !config.voice.whisperModelPath.trim()) {
      notify(ui.voiceWhisperRequired, "error");
      return;
    }
    setVoiceChecking(true);
    try {
      await invoke<string>("check_speech_recognition_setup", {
        recognitionExecutable: config.voice.whisperExecutable,
        recognitionModelPath: config.voice.whisperModelPath,
        recognitionArgumentsJson: config.voice.recognitionArgumentsJson,
      });
      notify(ui.voiceWhisperCheckPassed, "success");
    } catch (error) {
      notify(formatAppMessage(ui.voiceWhisperCheckFailed, { error: getBackendErrorMessage(error, configRef.current.language) }), "error");
    } finally { setVoiceChecking(false); }
  }, [config.voice.whisperExecutable, config.voice.whisperModelPath, config.voice.recognitionArgumentsJson, config.language, notify, voiceChecking]);

  const stopVoiceVisuals = useCallback(() => {
    if (voiceAnimationFrameRef.current !== null) {
      window.cancelAnimationFrame(voiceAnimationFrameRef.current);
      voiceAnimationFrameRef.current = null;
    }
    if (voiceTimerRef.current !== null) {
      window.clearInterval(voiceTimerRef.current);
      voiceTimerRef.current = null;
    }
    voiceAnalyserRef.current = null;
    setVoiceAnalyserAvailable(false);
    const audioContext = voiceAudioContextRef.current;
    voiceAudioContextRef.current = null;
    if (audioContext && audioContext.state !== "closed") {
      void audioContext.close().catch(() => undefined);
    }
    setVoiceDuration(0);
  }, []);

  const startVoiceRecording = useCallback(async (assistantMode = false) => {
    if (voiceStartLockRef.current || voiceRecording || voiceProcessing) return;
    if (assistantMode) setVoiceAssistantMode(true);
    voiceStartLockRef.current = true;
    if (!config.voice.whisperExecutable.trim() || !config.voice.whisperModelPath.trim()) {
      notify(ui.voiceWhisperSetupRequired, "error");
      setSection("settings");
      voiceStartLockRef.current = false;
      if (assistantMode) setVoiceAssistantMode(false);
      return;
    }
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === "undefined") {
      notify(ui.voiceRecordingUnsupported, "error");
      voiceStartLockRef.current = false;
      if (assistantMode) setVoiceAssistantMode(false);
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true } });
      voiceStreamRef.current = stream;
      voiceChunksRef.current = [];

      // A real analyser drives the waveform. If AudioContext is unavailable,
      // the CSS animation remains as a visible recording indicator.
      try {
        const AudioContextConstructor = window.AudioContext;
        if (AudioContextConstructor) {
          const audioContext = new AudioContextConstructor();
          await audioContext.resume();
          const source = audioContext.createMediaStreamSource(stream);
          const analyser = audioContext.createAnalyser();
          analyser.fftSize = 256;
          analyser.smoothingTimeConstant = 0.78;
          source.connect(analyser);
          voiceAudioContextRef.current = audioContext;
          voiceAnalyserRef.current = analyser;
          setVoiceAnalyserAvailable(true);
          const samples = new Uint8Array(analyser.frequencyBinCount);
          let lastDraw = 0;
          const animate = (time: number) => {
            if (time - lastDraw >= 65) {
              lastDraw = time;
              analyser.getByteFrequencyData(samples);
              const bars = voiceWaveRef.current?.querySelectorAll<HTMLElement>(".voice-wave-bar");
              if (bars?.length) {
                bars.forEach((bar, index) => {
                  const bin = Math.min(samples.length - 1, Math.floor((index / Math.max(1, bars.length - 1)) * (samples.length * 0.72)));
                  const energy = samples[bin] / 255;
                  const target = 5 + energy * 29;
                  const current = Number.parseFloat(bar.style.height) || 5;
                  bar.style.height = `${current * 0.58 + target * 0.42}px`;
                });
              }
            }
            if (voiceRecorderRef.current?.state === "recording") {
              voiceAnimationFrameRef.current = window.requestAnimationFrame(animate);
            }
          };
          voiceAnimationFrameRef.current = window.requestAnimationFrame(animate);
        }
      } catch {
        // Recording remains available without the live analyser.
      }

      const mimeType = MediaRecorder.isTypeSupported("audio/webm;codecs=opus") ? "audio/webm;codecs=opus" : "";
      const recorder = new MediaRecorder(stream, mimeType ? { mimeType } : undefined);
      voiceRecorderRef.current = recorder;
      recorder.ondataavailable = (event) => { if (event.data.size > 0) voiceChunksRef.current.push(event.data); };
      recorder.onerror = () => {
        voiceChunksRef.current = [];
        if (recorder.state !== "inactive") {
          try { recorder.stop(); } catch { /* The browser may already have stopped the recorder. */ }
        }
        stream.getTracks().forEach((track) => track.stop());
        voiceStreamRef.current = null;
        voiceRecorderRef.current = null;
        setVoiceRecording(false);
        if (assistantMode) setVoiceAssistantMode(false);
        voiceStartLockRef.current = false;
        stopVoiceVisuals();
        notify(ui.voiceRecordingError, "error");
      };
      recorder.onstop = async () => {
        stream.getTracks().forEach((track) => track.stop());
        voiceStreamRef.current = null;
        voiceRecorderRef.current = null;
        setVoiceRecording(false);
        stopVoiceVisuals();
        const blob = new Blob(voiceChunksRef.current, { type: recorder.mimeType || "audio/webm" });
        voiceChunksRef.current = [];
        if (!blob.size) {
          notify(ui.voiceRecordingEmpty, "error");
          if (assistantMode) setVoiceAssistantMode(false);
          return;
        }
        setVoiceProcessing(true);
        try {
          const wavBase64 = await audioBlobToWavBase64(blob);
          const text = await invoke<string>("transcribe_audio", {
            wavBase64,
            recognitionExecutable: config.voice.whisperExecutable,
            recognitionModelPath: config.voice.whisperModelPath,
            recognitionArgumentsJson: config.voice.recognitionArgumentsJson,
            language: config.voice.language || "auto",
            threads: config.voice.threads,
          });
          if (assistantMode) {
            const transcript = text.trim();
            if (!transcript) {
              notify(ui.voiceSpeechNotRecognized, "error");
              return;
            }
            setSection("chat");
            notify(ui.voiceSpeechRecognizedSending, "info");
            const answer = await sendChatRef.current(transcript);
            if (answer.trim()) {
              if (answer.trim().length > 12000) {
                notify(formatAppMessage(ui.voicePiperTextLimit, { limit: 12000 }), "info");
              } else {
                await speakTextRef.current(answer);
              }
            }
          } else {
            setChatText((current) => `${current}${current.trim() ? " " : ""}${text.trim()}`);
            notify(ui.voiceSpeechRecognizedAdded, "success");
          }
        } catch (error) {
          notify(formatAppMessage(assistantMode ? ui.voiceRequestFailed : ui.voiceTranscriptionFailed, { error: getBackendErrorMessage(error, configRef.current.language) }), "error");
        } finally {
          setVoiceProcessing(false);
          if (assistantMode) setVoiceAssistantMode(false);
        }
      };
      recorder.start(250);
      voiceStartedAtRef.current = Date.now();
      setVoiceDuration(0);
      voiceTimerRef.current = window.setInterval(() => {
        setVoiceDuration(Math.floor((Date.now() - voiceStartedAtRef.current) / 1000));
      }, 250);
      setVoiceRecording(true);
      voiceStartLockRef.current = false;
      notify(assistantMode ? ui.voiceAssistantRecordingPrompt : ui.voiceRecordingActivePrompt);
    } catch (error) {
      voiceStartLockRef.current = false;
      if (assistantMode) setVoiceAssistantMode(false);
      voiceStreamRef.current?.getTracks().forEach((track) => track.stop());
      voiceStreamRef.current = null;
      stopVoiceVisuals();
      notify(formatAppMessage(ui.voiceMicrophoneAccessFailed, { error: getBackendErrorMessage(error, configRef.current.language) }), "error");
    }
  }, [config.voice, config.language, notify, stopVoiceVisuals, voiceProcessing, voiceRecording]);

  const startVoiceAssistant = useCallback(async () => {
    if (voiceRecording && voiceAssistantMode) {
      const recorder = voiceRecorderRef.current;
      if (recorder && recorder.state !== "inactive") recorder.stop();
      return;
    }
    if (voiceProcessing || chatBusy) return;
    if (!activeProfile) { notify(ui.voiceSelectActiveChat, "error"); setSection("models"); return; }
    if (!config.voice.whisperExecutable.trim() || !config.voice.whisperModelPath.trim()) {
      notify(ui.voiceAssistantWhisperSetupRequired, "error");
      openSettingsTarget("voice-engine-settings");
      return;
    }
    if (!config.voice.piperExecutable.trim() || !config.voice.piperModelPath.trim()) {
      notify(ui.voiceAssistantPiperSetupRequired, "error");
      openSettingsTarget("voice-engine-settings");
      return;
    }
    await startVoiceRecording(true);
  }, [activeProfile, chatBusy, config.voice, config.language, notify, openSettingsTarget, startVoiceRecording, voiceAssistantMode, voiceProcessing, voiceRecording]);

  const speakText = useCallback(async (text: string) => {
    if (!config.voice.piperExecutable.trim() || !config.voice.piperModelPath.trim()) { notify(ui.voicePiperSetupRequired, "error"); setSection("settings"); return; }
    try {
      const audioData = await invoke<string>("synthesize_speech", { text, synthesisExecutable: config.voice.piperExecutable, synthesisModelPath: config.voice.piperModelPath, synthesisArgumentsJson: config.voice.synthesisArgumentsJson, speaker: config.voice.piperSpeaker, lengthScale: config.voice.piperLengthScale });
      setTtsAudioUrl(audioData);
      if (voicePlaybackRef.current) {
        voicePlaybackRef.current.pause();
        voicePlaybackRef.current.currentTime = 0;
      }
      const player = new Audio(audioData);
      voicePlaybackRef.current = player;
      player.onended = () => { if (voicePlaybackRef.current === player) voicePlaybackRef.current = null; };
      await player.play();
    } catch (error) { notify(formatAppMessage(ui.voiceTtsSynthesisFailure, { error: getBackendErrorMessage(error, configRef.current.language) }), "error"); }
  }, [config.voice, config.language, notify]);

  speakTextRef.current = speakText;

  const synthesizeText = useCallback(async () => {
    if (ttsBusy) return;
    if (!ttsText.trim()) return;
    setTtsBusy(true);
    try { await speakText(ttsText); }
    finally { setTtsBusy(false); }
  }, [speakText, ttsBusy, ttsText]);

  const stopVoiceRecording = useCallback(() => {
    const recorder = voiceRecorderRef.current;
    if (recorder && recorder.state !== "inactive") recorder.stop();
  }, []);

  useEffect(() => () => {
    const recorder = voiceRecorderRef.current;
    if (recorder && recorder.state !== "inactive") recorder.stop();
    voiceStreamRef.current?.getTracks().forEach((track) => track.stop());
    stopVoiceVisuals();
  }, [stopVoiceVisuals]);

  useEffect(() => {
    if (!voiceRecording) return;
    if (voiceAssistantMode ? section !== "voice" : section !== "chat") stopVoiceRecording();
  }, [section, voiceRecording, voiceAssistantMode, stopVoiceRecording]);

  useEffect(() => {
    const handleVisibility = () => {
      if (document.visibilityState === "hidden" && voiceRecording) {
        stopVoiceRecording();
        notify(ui.voiceRecordingWindowInactive, "info");
      }
    };
    document.addEventListener("visibilitychange", handleVisibility);
    return () => document.removeEventListener("visibilitychange", handleVisibility);
  }, [config.language, voiceRecording, stopVoiceRecording, notify]);

  const manageGeneratedFiles = useCallback(async (paths: string[], mediaKind: "image" | "video" | "audio", action: "copy" | "delete") => {
    if (!paths.length) return;
    if (action === "copy") {
      const destinationDir = await chooseDirectory();
      if (!destinationDir) return;
      try {
        const copied = await invoke<string[]>("copy_generated_files", { paths, destinationDir, workspaceDir: config.workspaceDir, mediaKind });
        notify(formatAppMessage(ui.mediaCopySuccess, { count: copied.length }), "success");
      } catch (error) { notify(formatAppMessage(ui.mediaCopyFailure, { error: getBackendErrorMessage(error, configRef.current.language) }), "error"); }
      return;
    }
    const mediaLabels = { image: ui.mediaKindImages, video: ui.mediaKindVideos, audio: ui.mediaKindAudio };
    const approved = await requestProtectorApproval("delete_generated_media", () => confirm(formatAppMessage(ui.mediaDeleteConfirmBody, { count: paths.length, mediaType: mediaLabels[mediaKind] }), { title: ui.mediaDeleteConfirmTitle, kind: "warning" }), `${mediaKind}:${paths.length}`);
    if (!approved) return;
    try {
      const deleted = await invoke<number>("delete_generated_files", { paths, workspaceDir: config.workspaceDir, mediaKind });
      if (mediaKind === "image") setGeneratedImages((old) => old.filter((item) => !paths.includes(item.path)));
      if (mediaKind === "video") setGeneratedVideos((old) => old.filter((item) => !paths.includes(item.path)));
      if (mediaKind === "audio") setGeneratedAudio((old) => old.filter((item) => !paths.includes(item.path)));
      notify(formatAppMessage(ui.mediaDeleteSuccess, { count: deleted }), "success");
    } catch (error) { notify(formatAppMessage(ui.mediaDeleteFailure, { error: getBackendErrorMessage(error, configRef.current.language) }), "error"); }
  }, [chooseDirectory, config.workspaceDir, notify, confirm, ui.mediaKindImages, ui.mediaKindVideos, ui.mediaKindAudio, ui.mediaDeleteConfirmBody, ui.mediaDeleteConfirmTitle, ui.mediaDeleteSuccess, ui.mediaDeleteFailure, ui.mediaCopySuccess, ui.mediaCopyFailure]);

  const addToDataset = useCallback(async (sourcePath: string, mediaKind: "image" | "video" | "audio") => {
    if (!isTauriRuntime()) { notify(ui.datasetAddDesktopOnly, "error"); return; }
    const datasetDir = await chooseDirectory();
    if (!datasetDir) return;
    try {
      const target = await invoke<string>("copy_to_dataset", { sourcePath, datasetDir, workspaceDir: config.workspaceDir, mediaKind });
      notify(`${formatAppMessage(ui.datasetAddedSuccess, { path: target })} ${ui.datasetAddedNote}`, "success");
    } catch (error) { notify(formatAppMessage(ui.datasetAddFailed, { error: getBackendErrorMessage(error, configRef.current.language) }), "error"); }
  }, [config.workspaceDir, notify, chooseDirectory, ui.datasetAddDesktopOnly, ui.datasetAddedSuccess, ui.datasetAddedNote, ui.datasetAddFailed]);

  const sendChat = useCallback(async (transcript?: string): Promise<string> => {
    const fromVoice = transcript !== undefined;
    const text = (transcript ?? chatText).trim();
    if (chatBusy) { notify(ui.waitForCurrentRequest, "info"); return ""; }
    if ((!text && (!attachments.length || fromVoice)) || !activeProfile) return "";
    if (!isTauriRuntime()) { notify(ui.nativeRuntimeRequired); return ""; }
    const files = fromVoice ? [] : [...attachments];
    if (files.length > 0 && chatRemoteProfiles.length > 0) {
      const approved = await requestProtectorApproval("send_files_to_remote_endpoint", () => confirm(formatAppMessage(ui.chatExternalFileConfirmBody, { count: files.length, endpoints: chatRemoteProfiles.map((profile) => `${profile.name} (${profile.baseUrl})`).join(", ") }), { title: ui.chatExternalFileConfirmTitle, kind: "warning" }), `${chatRemoteProfiles.map((profile) => profile.id).sort().join(",")}:${files.length}`);
      if (!approved) return "";
    }
    chatAtBottomRef.current = true;
    setShowScrollToBottom(false);
    const requestId = newId();
    setChatRequestId(requestId);
    chatStartedAtRef.current = Date.now();
    chatMetricsRef.current = null;
    setChatElapsedMs(0);
    setChatStatus("thinking");
    setChatBusy(true);
    if (!fromVoice) setChatText("");
    const userMessage: ChatMessage = { id: newId(), role: "user", content: text || ui.attachmentsAnalysisPrompt, createdAt: new Date().toISOString(), attachments: fromVoice ? [] : attachments.map((a) => a.name) };
    const assistantMessage: ChatMessage = { id: requestId, role: "assistant", content: "", createdAt: new Date().toISOString() };
    const currentMessages = [...messages, userMessage];
    setMessages([...currentMessages, assistantMessage]);
    if (!fromVoice) setAttachments([]);
    let assistantOutput = "";
    let chatSucceeded = false;
    try {
      let requestMessages = currentMessages;
      let summaryForRequest = config.contextManagementEnabled ? activeConversationSummary : "";
      if (config.contextManagementEnabled) {
        const windowSize = Math.max(6, Math.min(100, config.contextWindowMessages || 24));
        const unsummarizedCount = Math.max(0, currentMessages.length - summarizedMessageCount);
        const summarizeEnd = unsummarizedCount > windowSize ? currentMessages.length - windowSize : summarizedMessageCount;
        const unsummarized = currentMessages.slice(summarizedMessageCount, summarizeEnd);
        let nextSummarizedCount = summarizedMessageCount;
        if (unsummarized.length > 0) {
          summaryForRequest = await invoke<string>("summarize_chat", {
            profileId: activeProfile.id,
            previousSummary: activeConversationSummary,
            messages: unsummarized.map(({role,content}) => ({role,content})),
          });
          nextSummarizedCount = summarizeEnd;
          setActiveConversationSummary(summaryForRequest);
          setSummarizedMessageCount(nextSummarizedCount);
        }
        requestMessages = [
          ...(summaryForRequest.trim() ? [{role:"system",content:`${ui.contextSummaryHeading} ${ui.contextSummaryInstruction}\n${summaryForRequest}`} as ChatMessage] : []),
          ...currentMessages.slice(nextSummarizedCount),
        ];
      } else if (activeConversationSummary.trim()) {
        requestMessages = [{role:"system",content:`${ui.contextContinuationHeading}\n${activeConversationSummary}`} as ChatMessage, ...currentMessages.slice(summarizedMessageCount)];
      }
      if (deepMode) {
        setChatStatus("generating");
        const synthesis = await invoke<{ finalAnswer: string; opinions: { modelName: string; answer: string }[]; finalModel: string; independentModels: number }>("deep_synthesis", {
          request: {
            requestId,
            question: `${summaryForRequest ? `${ui.contextContinuationHeading}\n${summaryForRequest}\n\n` : ""}${text || ui.attachmentsAnalysisPrompt}` ,
            attachments: files,
            profileIds: config.synthesisProfileIds.length ? config.synthesisProfileIds : [activeProfile.id],
            finalProfileId: config.synthesisFinalProfileId || activeProfile.id,
          },
        });
        const opinionText = synthesis.opinions.map((o, index) => `### ${index + 1}. ${o.modelName}\n${o.answer}`).join("\n\n");
        const formatted = `${opinionText}\n\n### ${ui.finalSynthesisHeading}${synthesis.finalModel}\n${synthesis.finalAnswer}\n\n_${formatAppMessage(ui.connectionsCount, { count: synthesis.independentModels })}_`;
        assistantOutput = formatted;
        chatMetricsRef.current = { durationMs: Math.max(0, Date.now() - chatStartedAtRef.current) };
        setMessages((old) => old.map((message) => message.id === requestId ? { ...message, content: formatted, durationMs: chatMetricsRef.current?.durationMs } : message));
        chatSucceeded = true;
      } else {
        const unlisten = await listen<{ requestId: string; token: string }>("az:chat-delta", (event) => {
          if (event.payload.requestId !== requestId) return;
          assistantOutput += event.payload.token;
          setMessages((old) => old.map((message) => message.id === requestId ? { ...message, content: message.content + event.payload.token } : message));
        });
        const unlistenStatus = await listen<{ requestId: string; stage: string }>("az:chat-status", (event) => {
          if (event.payload.requestId !== requestId) return;
          if (event.payload.stage === "thinking" || event.payload.stage === "generating") {
            setChatStatus(event.payload.stage);
          }
        });
        const unlistenMetrics = await listen<{ requestId: string; elapsedMs?: number; generationDurationMs?: number | null; completionTokens?: number | null; tokensPerSecond?: number | null }>("az:chat-metrics", (event) => {
          if (event.payload.requestId !== requestId) return;
          const metrics = {
            durationMs: Math.max(0, Date.now() - chatStartedAtRef.current),
            completionTokens: Number.isSafeInteger(event.payload.completionTokens) && Number(event.payload.completionTokens) >= 0 ? Number(event.payload.completionTokens) : undefined,
            tokensPerSecond: Number.isFinite(event.payload.tokensPerSecond) && Number(event.payload.tokensPerSecond) > 0 ? Number(event.payload.tokensPerSecond) : undefined,
          };
          chatMetricsRef.current = metrics;
          setMessages((old) => old.map((message) => message.id === requestId ? {
            ...message,
            ...(metrics.durationMs !== undefined ? { durationMs: metrics.durationMs } : {}),
            ...(metrics.completionTokens !== undefined ? { completionTokens: metrics.completionTokens } : {}),
            ...(metrics.tokensPerSecond !== undefined ? { tokensPerSecond: metrics.tokensPerSecond } : {}),
          } : message));
        });
        try {
          const generationVerified = await invoke<boolean>("chat_stream", {
            request: {
              requestId,
              profileId: activeProfile.id,
              messages: requestMessages.map(({ role, content }) => ({ role, content })),
              attachments: files,
              temperature: 0.7,
            },
          });
          chatSucceeded = generationVerified;
          if (generationVerified) {
            setProfileProbe((old) => {
              const previous = old[activeProfile.id];
              return {
                ...old,
                [activeProfile.id]: {
                  endpoint: "reachable",
                  modelCatalog: previous?.modelCatalog ?? "available",
                  selectedModel: previous?.selectedModel ?? (activeProfile.model.trim() ? "listed" : "not_selected"),
                  modelLoad: "verified",
                  generation: "verified",
                  modelCount: previous?.modelCount ?? 0,
                },
              };
            });
          }
        } finally { unlisten(); unlistenStatus(); unlistenMetrics(); }
      }
      if (chatSucceeded) {
        const fallbackDuration = Math.max(0, Date.now() - chatStartedAtRef.current);
        const finalMetrics = chatMetricsRef.current ?? { durationMs: fallbackDuration };
        setMessages((old) => old.map((message) => message.id === requestId ? {
          ...message,
          durationMs: finalMetrics.durationMs ?? fallbackDuration,
          ...(finalMetrics.completionTokens !== undefined ? { completionTokens: finalMetrics.completionTokens } : {}),
          ...(finalMetrics.tokensPerSecond !== undefined ? { tokensPerSecond: finalMetrics.tokensPerSecond } : {}),
        } : message));
      }
      if (chatSucceeded && text && assistantOutput.trim() && config.trainingDataCollectChat && config.trainingDataDirectory) {
        await invoke("save_training_sample", {kind:"chat", content:JSON.stringify({user:text,assistant:assistantOutput,profile:activeProfile?.name ?? "",model:activeProfile?.model ?? ""})}).catch((error) => { notify(formatAppMessage(ui.trainingSampleSaveFailed, { error: getBackendErrorMessage(error, configRef.current.language) }), "error"); });
      }
    } catch (error) {
      const message = getBackendErrorMessage(error, configRef.current.language);
      setMessages((old) => old.map((item) => item.id === requestId ? { ...item, content: isCancellationError(error) ? ui.chatRequestStoppedMessage : `${item.content}\n\n⚠️ ${ui.chatErrorPrefix}: ${message}` } : item));
    } finally {
      setChatBusy(false);
      setChatRequestId("");
      setChatStatus("idle");
    }
    return chatSucceeded ? assistantOutput : "";
  }, [activeConversationSummary, activeProfile, attachments, chatBusy, chatRemoteProfiles, chatText, config.contextManagementEnabled, config.contextWindowMessages, config.synthesisFinalProfileId, config.synthesisProfileIds, config.trainingDataCollectChat, config.trainingDataDirectory, deepMode, messages, notify, summarizedMessageCount, ui.waitForCurrentRequest, ui.attachmentsAnalysisPrompt, ui.chatErrorPrefix, ui.chatRequestStoppedMessage, ui.contextContinuationHeading, ui.contextSummaryHeading, ui.contextSummaryInstruction, ui.finalSynthesisHeading, ui.chatExternalFileConfirmBody, ui.chatExternalFileConfirmTitle, ui.nativeRuntimeRequired]);

  sendChatRef.current = sendChat;

  const stopChat = useCallback(async () => {
    if (!chatRequestId) return;
    try {
      const stopped = await invoke<boolean>("stop_chat", { requestId: chatRequestId });
      if (stopped) notify(ui.chatRequestStoppedMessage);
      else notify(ui.chatRequestNotCancelable);
    } catch (error) { notify(formatAppMessage(ui.chatStopFailed, { error: getBackendErrorMessage(error, configRef.current.language) }), "error"); }
  }, [chatRequestId, notify, ui.chatRequestStoppedMessage, ui.chatStopFailed]);

  const startImageGeneration = useCallback(async () => {
    if (mediaStarting) return;
    if (!prompt.trim()) { notify(ui.imagePromptRequired); return; }
    if (imageMode !== "generate" && !sourceImage) { notify(ui.imageSourceRequired); return; }
    setMediaStarting("image");
    setMediaLogs([]);
    setImageGenerationTotal(imageCount);
    setImageGenerationCreated(0);
    setGeneratedImages([]);
    try {
      const taskId = await invoke<string>("start_image_generation", {
        request: {
          workspaceDir: config.workspaceDir,
          pythonExecutable: config.pythonExecutable,
          prompt,
          mode: imageMode,
          sourceImage,
          width: imageWidth,
          height: imageHeight,
          count: imageCount,
          strength: imageStrength,
          seed: 0,
          style: ui.conceptArtLabel,
          settings: config.image,
        },
      });
      setActiveTaskId(taskId);
      taskTypeByIdRef.current[taskId] = "image_generation";
      mediaTaskContextRef.current[taskId] = {prompt,mode:imageMode,model:config.image.modelPath.split(/[\\/]/).pop() || "",sourceName:sourceImage ? sourceImage.split(/[\\/]/).pop() : undefined};
      setTaskProgress((old) => ({ ...old, [taskId]: old[taskId] ?? 0 }));
      notify(formatAppMessage(ui.imageGenerationStarted, { count: imageCount }));
    } catch (error) { notify(formatAppMessage(ui.imageGenerationStartFailed, { error: getBackendErrorMessage(error, configRef.current.language) }), "error"); }
    finally { setMediaStarting(null); }
  }, [config, imageCount, imageHeight, imageMode, imageStrength, imageWidth, mediaStarting, notify, prompt, sourceImage, ui.conceptArtLabel, ui.imageGenerationStarted, ui.imagePromptRequired, ui.imageSourceRequired, ui.imageGenerationStartFailed]);

  const startMusicGeneration = useCallback(async () => {
    if (musicBusy || activeTaskId) return;
    if (!musicPrompt.trim()) { notify(ui.musicPromptRequired, "error"); return; }
    const useAceStep = config.audio.providerId === "ace_step_api";
    const endpoint = config.audio.baseUrl.trim() || (useAceStep ? "http://127.0.0.1:8001" : "");
    if (!endpoint) { notify(useAceStep ? ui.audioAceStepMissing : ui.audioWorkflowMissing, "error"); return; }
    if (!useAceStep && !config.audio.workflowPath.trim()) { notify(ui.audioWorkflowMissing, "error"); return; }
    if (useAceStep && audioTaskType !== "text2music" && !audioSourcePath.trim()) { notify(ui.audioSourceRequired, "error"); return; }
    const audioRemote = !isLoopbackEndpoint(endpoint);
    const disclosure = [
      audioRemote ? ui.workflowRemotePromptDisclosure : ui.workflowLocalProcessingDisclosure,
      audioRemote && audioSourcePath.trim() ? ui.audioRemoteSourceDisclosure : "",
      ui.workflowTrustWarning,
    ].filter(Boolean).join(" ");
    const approved = await requestProtectorApproval("run_media_workflow", () => confirm(`${ui.workflowSecurityConfirmText} ${disclosure}`, { title: ui.workflowAudioConfirmTitle, kind: "warning" }), "audio-workflow");
    if (!approved) return;
    setMusicBusy(true);
    setMediaLogs([]);
    try {
      const taskId = await invoke<string>("start_audio_generation", { request: {
        workspaceDir: config.workspaceDir,
        pythonExecutable: config.pythonExecutable,
        prompt: musicPrompt,
        duration: audioDuration,
        taskType: useAceStep ? audioTaskType : "text2music",
        lyrics: useAceStep ? audioLyrics : "",
        sourceAudioPath: useAceStep ? audioSourcePath : "",
        referenceAudioPath: useAceStep ? audioReferencePath : "",
        trackName: useAceStep ? audioTrackName.trim() : "",
        trackClasses: useAceStep ? audioTrackClasses.split(",").map((value) => value.trim()).filter(Boolean) : [],
        thinking: useAceStep && audioThinking,
        bpm: useAceStep ? audioBpm : 0,
        inferenceSteps: audioInferenceSteps,
        repaintingStart: audioRepaintingStart,
        repaintingEnd: audioRepaintingEnd,
        coverStrength: audioCoverStrength,
        audioFormat,
        settings: { ...config.audio, baseUrl: endpoint },
      }});
      setActiveTaskId(taskId);
      taskTypeByIdRef.current[taskId] = "audio_generation";
      mediaTaskContextRef.current[taskId] = {prompt:musicPrompt,mode:useAceStep ? audioTaskType : "workflow",workflow:useAceStep ? "ACE-Step 1.5" : config.audio.workflowPath.split(/[\\/]/).pop() || ""};
      setTaskProgress((old) => ({...old,[taskId]:0}));
      notify(ui.audioTaskSubmitted, "success");
    } catch (error) { notify(formatAppMessage(ui.musicGenerationStartFailed, { error: getBackendErrorMessage(error, configRef.current.language) }), "error"); }
    finally { setMusicBusy(false); }
  }, [activeTaskId, audioBpm, audioCoverStrength, audioDuration, audioFormat, audioInferenceSteps, audioLyrics, audioRepaintingEnd, audioRepaintingStart, audioSourcePath, audioReferencePath, audioTrackName, audioTrackClasses, audioTaskType, audioThinking, config, musicBusy, musicPrompt, notify, ui.audioAceStepMissing, ui.audioRemoteSourceDisclosure, ui.audioSourceRequired, ui.audioTaskSubmitted, ui.audioWorkflowMissing, ui.musicGenerationStartFailed, ui.musicPromptRequired, ui.workflowAudioConfirmTitle, ui.workflowLocalProcessingDisclosure, ui.workflowRemotePromptDisclosure, ui.workflowSecurityConfirmText, ui.workflowTrustWarning]);

  const startVideoGeneration = useCallback(async () => {
    if (mediaStarting) return;
    if (!videoPrompt.trim()) { notify(ui.videoPromptRequired); return; }
    if (videoMode !== "generate" && !videoSourceImage && !videoSourceVideo) { notify(ui.videoSourceRequired); return; }
    if (videoSourceImage && videoSourceVideo) { notify(ui.videoSingleSourceOnly); return; }
    const workflowPath = videoMode === "generate" ? config.video.workflowGeneratePath : videoMode === "edit" ? config.video.workflowEditPath : config.video.workflowReferencePath;
    if (!workflowPath.trim()) { notify(ui.videoWorkflowMissing); setStudioMode("video"); setStudioConfigOpen(true); return; }
    const videoRemote = !isLoopbackEndpoint(config.video.baseUrl);
    const disclosure = [videoRemote && videoSourceImage ? ui.workflowRemoteImageDisclosure : "", videoRemote && videoSourceVideo ? ui.workflowRemoteVideoDisclosure : "", videoRemote ? ui.workflowRemotePromptDisclosure : ui.workflowLocalProcessingDisclosure, ui.workflowTrustWarning].filter(Boolean).join(" ");
    const approved = await requestProtectorApproval("run_media_workflow", () => confirm(`${ui.workflowSecurityConfirmText} ${disclosure}`, { title: ui.workflowVideoConfirmTitle, kind: "warning" }), "video-workflow");
    if (!approved) return;
    setMediaStarting("video");
    setMediaLogs([]);
    try {
      const taskId = await invoke<string>("start_video_generation", { request: {
        workspaceDir: config.workspaceDir,
        pythonExecutable: config.pythonExecutable,
        prompt: videoPrompt,
        mode: videoMode,
        sourceImage: videoSourceImage,
        sourceVideo: videoSourceVideo,
        settings: config.video
      }});
      setActiveTaskId(taskId);
      taskTypeByIdRef.current[taskId] = "video_generation";
      mediaTaskContextRef.current[taskId] = {prompt:videoPrompt,mode:videoMode,workflow:workflowPath.split(/[\\/]/).pop() || "",sourceName:(videoSourceImage || videoSourceVideo) ? (videoSourceImage || videoSourceVideo).split(/[\\/]/).pop() : undefined};
      setTaskProgress((old) => ({...old,[taskId]:0}));
      notify(ui.videoTaskSubmitted);
    } catch (error) { notify(formatAppMessage(ui.videoGenerationStartFailed, { error: getBackendErrorMessage(error, configRef.current.language) }), "error"); }
    finally { setMediaStarting(null); }
  }, [config, mediaStarting, notify, videoMode, videoPrompt, videoSourceImage, videoSourceVideo, ui.videoGenerationStartFailed]);

  const checkVideoServer = useCallback(async () => {
    if (videoServerChecking) return;
    setVideoServerChecking(true);
    try {
      const result = await invoke<{status:"ready" | "partial" | "unavailable";details:string;reachable:boolean;workflowsReady:number;workflowsTotal:number}>("check_video_server");
      setVideoServerCheck(result);
      const statusLabel = result.status === "ready" ? ui.videoStatusReady : result.status === "partial" ? ui.videoStatusPartial : ui.videoStatusUnavailable;
      const summary = formatAppMessage(ui.videoCheckWorkflowSummary, {ready:result.workflowsReady,total:result.workflowsTotal});
      notify(`${statusLabel} · ${summary}`, result.status === "unavailable" ? "error" : result.status === "ready" ? "success" : "info");
    } catch (error) {
      setVideoServerCheck({ status: "unavailable", details: getBackendErrorMessage(error, configRef.current.language), reachable: false, workflowsReady: 0, workflowsTotal: 3 });
      notify(`${ui.videoStatusUnavailable} · ${formatAppMessage(ui.videoCheckWorkflowSummary, {ready:0,total:3})}`, "error");
    } finally {
      setVideoServerChecking(false);
    }
  }, [config.language, notify, videoServerChecking]);

  const stopTask = useCallback(async (taskId: string) => {
    try { await invoke("stop_task", { taskId }); }
    catch (error) { notify(formatAppMessage(ui.taskStopFailed, { error: getBackendErrorMessage(error, configRef.current.language) }), "error"); }
  }, [notify, ui.taskStopFailed]);

  const inspectPipeline = useCallback(async (overrides: Partial<Pick<AppConfig["training"], "pipelinePath" | "trainingPython" | "baseModel" | "datasetPath">> = {}) => {
    const requestId = ++trainingInspectionRequestRef.current;
    const selected = { ...configRef.current.training, ...overrides };
    setPipelineChecking(true);
    try {
      const result = await invoke<{
        qlora?: boolean; resume?: boolean; flags?: string[]; methodChoices?: string[]; optimizerChoices?: string[];
        engine?: { id?: string; name?: string; kind?: string; ready?: boolean; device?: string; details?: string;
          environment?: { path?: string; version?: string; available?: boolean; cuda?: boolean; torchBackend?: string; acceleratorAvailable?: boolean; computeBackends?: Array<{ id: string; available: boolean; selectable?: boolean; label?: string; deviceApi?: string }>; cpuThreads?: number; cudaDevices?: TrainingEnvironmentDevice[]; acceleratorDevices?: TrainingEnvironmentDevice[]; defaultDevice?: string; error?: string };
          model?: { exists?: boolean; valid?: boolean; modelType?: string; architectures?: string[]; format?: string; tokenizerAvailable?: boolean; error?: string };
          dataset?: { valid?: boolean; examples?: number; invalid?: number; format?: string; error?: string };
        };
      }>("inspect_training_pipeline", {
        pipelinePath: selected.pipelinePath, trainingPython: selected.trainingPython,
        baseModel: selected.baseModel, datasetPath: selected.datasetPath,
      });
      if (requestId !== trainingInspectionRequestRef.current) return;
      setTrainingCapabilities(result);
      const engineName = result.engine?.name ?? "Training engine";
      notify(formatAppMessage(ui.trainingEngineChecked, { engine: engineName }), result.engine?.ready ? "success" : "info");
    } catch (error) {
      if (requestId !== trainingInspectionRequestRef.current) return;
      setTrainingCapabilities(null);
      const inspectionLabel = ui.trainingPipelineCheckFailed.replace(/[.!?。！？:：]\s*$/, "");
      notify(`${inspectionLabel}: ${getBackendErrorMessageWithDetail(error, configRef.current.language)}`, "error");
    } finally {
      if (requestId === trainingInspectionRequestRef.current) setPipelineChecking(false);
    }
  }, [invoke, notify, ui.trainingEngineChecked, ui.trainingPipelineCheckFailed]);

  const pickTrainingPath = useCallback(async (
    kind: "model_folder" | "training_script" | "dataset",
    currentPath: string,
    title: string,
  ): Promise<string> => {
    if (trainingPickerLockRef.current || trainingPickerBusy) return "";
    if (!isTauriRuntime()) {
      notify(ui.hardwareDetectionDesktopOnly, "error");
      return "";
    }
    trainingPickerLockRef.current = true;
    setTrainingPickerBusy(kind);
    try {
      const selected = await invoke<string | null>("pick_training_path", {
        kind, currentPath, title,
      });
      return typeof selected === "string" ? selected : "";
    } catch (error) {
      notify(getBackendErrorMessage(error, configRef.current.language), "error");
      return "";
    } finally {
      trainingPickerLockRef.current = false;
      setTrainingPickerBusy("");
    }
  }, [invoke, notify, trainingPickerBusy, ui.hardwareDetectionDesktopOnly]);

  const chooseTrainingModelFolder = useCallback(async () => {
    const path = await pickTrainingPath("model_folder", configRef.current.training.baseModel, ui.trainingChooseModelFolder);
    if (!path) return;
    updateTrainingSettings({ baseModel: path });
    await inspectPipeline({ baseModel: path });
  }, [pickTrainingPath, inspectPipeline, updateTrainingSettings, ui.trainingChooseModelFolder]);

  const chooseTrainingScript = useCallback(async () => {
    const path = await pickTrainingPath("training_script", configRef.current.training.pipelinePath, ui.trainingChooseScript);
    if (!path) return;
    updateTrainingSettings({ pipelinePath: path });
    await inspectPipeline({ pipelinePath: path });
  }, [pickTrainingPath, inspectPipeline, updateTrainingSettings, ui.trainingChooseScript]);

  const chooseTrainingDataset = useCallback(async () => {
    const path = await pickTrainingPath("dataset", configRef.current.training.datasetPath, ui.trainingChooseDataset);
    if (!path) return;
    setTrainingDemoDatasetInfo(null);
    updateTrainingSettings({ datasetPath: path });
    await inspectPipeline({ datasetPath: path });
  }, [pickTrainingPath, inspectPipeline, updateTrainingSettings, ui.trainingChooseDataset]);

  const discoverTrainingResources = useCallback(async () => {
    const root = await pickTrainingPath("model_folder", configRef.current.training.baseModel, ui.trainingChooseModelFolder);
    if (!root) return;
    setTrainingDiscoveryBusy(true);
    setTrainingDiscoveryItems([]);
    setTrainingDiscoveryStats(null);
    try {
      const result = await invoke<{root:string;items:{path:string;name:string;kind:"model"|"dataset";details:string}[];scannedDirectories:number;reachedLimit:boolean}>("discover_training_resources", {rootPath:root});
      setTrainingDiscoveryItems(result.items);
      setTrainingDiscoveryStats({root:result.root,scannedDirectories:result.scannedDirectories,reachedLimit:result.reachedLimit});
      notify(`${result.items.length} · ${result.scannedDirectories}`, result.items.length ? "success" : "info");
    } catch (error) {
      notify(getBackendErrorMessage(error, configRef.current.language), "error");
    } finally { setTrainingDiscoveryBusy(false); }
  }, [invoke, notify, pickTrainingPath, ui.trainingChooseModelFolder]);

  const applyTrainingDiscoveryItem = useCallback(async (item: {path:string;kind:"model"|"dataset"}) => {
    if (item.kind === "model") { updateTrainingSettings({baseModel:item.path}); await inspectPipeline({baseModel:item.path}); }
    else { setTrainingDemoDatasetInfo(null); updateTrainingSettings({datasetPath:item.path}); await inspectPipeline({datasetPath:item.path}); }
  }, [inspectPipeline, updateTrainingSettings]);

  const createTrainingDemoDataset = useCallback(async () => {
    if (trainingDemoDatasetCreating) return;
    setTrainingDemoDatasetCreating(true);
    try {
      const exampleCount = Math.max(1, Math.min(128, Math.trunc(trainingDemoDatasetCount || 12)));
      const result = await invoke<{ path: string; examples: number; invalid: number; format: string }>(
        "create_training_demo_dataset",
        { exampleCount },
      );
      updateTrainingSettings({
        datasetPath: result.path, minSamples: result.examples, epochs: 1, maxSeqLen: 256,
        batchSize: 1, gradAccum: 1, learningRate: 0.0002, valRatio: 0.1, cpu: false, device: "auto", gradientCheckpointing: true,
      });
      setTrainingDemoDatasetCount(result.examples);
      setTrainingDemoDatasetInfo({ examples: result.examples, format: result.format || "chatml" });
      setTrainingCapabilities(null);
      notify(formatAppMessage(ui.trainingDemoDatasetReady, { count: result.examples, format: (result.format || "chatml").toLowerCase() }), "success");
    } catch (error) {
      notify(formatAppMessage(ui.trainingStartFailure, { error: getBackendErrorMessage(error, configRef.current.language) }), "error");
    } finally {
      setTrainingDemoDatasetCreating(false);
    }
  }, [trainingDemoDatasetCount, trainingDemoDatasetCreating, notify, updateTrainingSettings, ui.trainingDemoDatasetReady, ui.trainingStartFailure]);

  const startTraining = useCallback(async () => {
    if (trainingStarting) return;
    const engine = trainingCapabilities?.engine;
    if (!engine) { notify(ui.trainingCompatibilityFirst); return; }
    if (!engine.ready) { notify(ui.trainingSupportNotDetected); return; }
    const requestedTrainingDevice = config.training.device || (config.training.cpu ? "cpu" : "auto");
    if (/^(?:cuda|rocm_hip|xpu):\d+$/.test(requestedTrainingDevice)) {
      const [requestedPrefix, requestedIndexRaw] = requestedTrainingDevice.split(":");
      const selectedIndex = Number(requestedIndexRaw);
      const availableDevices = engine.environment?.acceleratorDevices ?? engine.environment?.cudaDevices ?? [];
      const selected = availableDevices.find((device) => device.index === selectedIndex && (
        requestedPrefix === "rocm_hip" ? (device.backendId ?? engine.environment?.torchBackend) === "rocm_hip"
          : requestedPrefix === "xpu" ? (device.backendId ?? engine.environment?.torchBackend) === "xpu"
          : ["cuda", "rocm_hip", "unknown_accelerator"].includes(device.backendId ?? engine.environment?.torchBackend ?? "cuda")
      ));
      if (!Number.isInteger(selectedIndex) || !selected) {
        notify(ui.trainingSelectedGpuUnavailable, "error");
        return;
      }
    }
    if (engine.kind === "native") {
      if (config.training.method !== "LoRA") { notify(formatAppMessage(ui.trainingMethodUnsupported, { method: config.training.method })); return; }
      const dataset = engine.dataset;
      if (!config.training.datasetPath.trim() || !dataset?.valid || (dataset.examples ?? 0) < config.training.minSamples) {
        notify(ui.trainingDatasetInvalid); return;
      }
    } else {
      if (config.training.method === "QLoRA" && trainingCapabilities?.qlora !== true) { notify(ui.trainingQloraUnsupported); return; }
      if (!["LoRA", "QLoRA"].includes(config.training.method) && !trainingCapabilities?.methodChoices?.some((choice) => choice.toLowerCase() === config.training.method.toLowerCase())) { notify(formatAppMessage(ui.trainingMethodUnsupported, { method: config.training.method })); return; }
      if (config.training.optimizer !== "auto" && !trainingCapabilities?.optimizerChoices?.some((choice) => choice.toLowerCase() === config.training.optimizer.toLowerCase())) { notify(formatAppMessage(ui.trainingOptimizerUnsupported, { optimizer: config.training.optimizer })); return; }
      if (config.training.resumeCheckpoint && trainingCapabilities?.resume !== true) { notify(ui.trainingResumeUnsupported); return; }
    }
    const approved = await requestProtectorApproval("start_training", () => confirm(ui.trainingLaunchConfirmBody, { title: ui.trainingLaunchConfirmTitle, kind: "warning" }), "training-run");
    if (!approved) return;
    setTrainingStarting(true);
    try {
      const id = await invoke<string>("start_training", { request: { workspaceDir: config.workspaceDir, pythonExecutable: config.pythonExecutable, settings: config.training } });
      setActiveTaskId(id);
      taskTypeByIdRef.current[id] = "training";
      setTrainingStatus("running");
      setTrainingProgress(0);
      setTrainingLoss([]);
      setTrainingLogs([]);
      notify(ui.trainingLaunchSuccess, "success");
    } catch (error) { setTrainingStatus("failed"); notify(formatAppMessage(ui.trainingStartFailure, { error: getBackendErrorMessage(error, configRef.current.language) }), "error"); }
    finally { setTrainingStarting(false); }
  }, [config, notify, trainingCapabilities, trainingStarting, ui.trainingSupportNotDetected, ui.trainingDatasetInvalid, ui.trainingCompatibilityFirst, ui.trainingQloraUnsupported, ui.trainingResumeUnsupported, ui.trainingMethodUnsupported, ui.trainingOptimizerUnsupported, ui.trainingLaunchConfirmBody, ui.trainingLaunchConfirmTitle, ui.trainingLaunchSuccess, ui.trainingStartFailure]);

  const runAiDiscovery = useCallback(async () => {
    if (!isTauriRuntime()) { notify(copy.notDesktop, "error"); return; }
    if (!discoveryRoot.trim()) { notify(copy.driveRequired, "error"); return; }
    setDiscoveryBusy(true);
    setDiscoveryAssets([]);
    setDiscoveryWarnings([]);
    setDiscoveryStats(null);
    try {
      const result = await invoke<AiDiscoveryResult>("scan_ai_assets", { rootPath: discoveryRoot });
      setDiscoveryAssets(result.assets);
      setDiscoveryWarnings(result.warningDetails?.map((warning) => warning.code === "directory_unavailable"
        ? formatAppMessage(ui.discoveryFolderSkipped, { path: warning.path, error: getBackendErrorMessage(warning.error, configRef.current.language) })
        : copy.unknownWarning) ?? result.warnings.map(() => copy.unknownWarning));
      setDiscoveryStats({ scannedDirectories: result.scannedDirectories, reachedLimit: result.reachedLimit });
      if (!result.assets.length) notify(copy.searchEmpty.replace("{count}", String(result.scannedDirectories)), "info");
      else notify(copy.searchFound.replace("{found}", String(result.assets.length)).replace("{folders}", String(result.scannedDirectories)), "success");
      if (result.reachedLimit) notify(copy.limitReached, "error");
    } catch (error) { notify(`${copy.discoveryFailed}: ${getBackendErrorMessage(error, configRef.current.language)}`, "error"); }
    finally { setDiscoveryBusy(false); }
  }, [copy.driveRequired, copy.discoveryFailed, copy.limitReached, copy.notDesktop, copy.searchEmpty, copy.searchFound, copy.unknownWarning, discoveryRoot, notify, ui.discoveryFolderSkipped]);

  const runManualAiInspection = useCallback(async () => {
    if (!isTauriRuntime()) { notify(copy.manualUnavailable, "error"); return; }
    const paths = await choosePaths(undefined, true);
    if (!paths.length) return;
    setDiscoveryBusy(true);
    setDiscoverySource("manual");
    setDiscoveryAssets([]);
    try {
      const assets = await invoke<AiAsset[]>("inspect_ai_paths", { paths });
      setDiscoveryAssets(assets);
      setDiscoveryWarnings([]);
      setDiscoveryStats(null);
      notify(copy.manualSummary.replace("{files}", String(paths.length)).replace("{recognized}", String(assets.length)), assets.length ? "success" : "info");
      if (!assets.length) setDiscoveryWarnings([copy.manualNoMatches]);
      setDiscoveryOpen(true);
    } catch (error) { notify(`${copy.manualCheckFailed}: ${getBackendErrorMessage(error, configRef.current.language)}`, "error"); }
    finally { setDiscoveryBusy(false); }
  }, [choosePaths, copy.manualCheckFailed, copy.manualNoMatches, copy.manualSummary, copy.manualUnavailable, notify]);

  const applyDiscoveryToModelHub = useCallback(async () => {
    if (discoveryApplying) return;
    if (!discoveryAssets.length) { notify(copy.noDiscoveryResults, "error"); return; }
    setDiscoveryApplying(true);
    try {
      const draft = getDiscoveredLlmProfileDraft(discoveryAssets, ui.discoveredLlmBuild);
      if (!draft) {
        // Image/video/training discoveries are intentionally not mapped into LLM profiles.
        notify(copy.discoveryNoLlmDraft, "info");
        return;
      }
      setProfileDraft({
        ...PROFILE_TEMPLATE,
        id: `detected-${newId()}`,
        ...draft,
        enabled: true,
      });
      setDiscoveryOpen(false);
      setSection("models");
      notify(copy.appliedToHub, "success");
    } finally {
      setDiscoveryApplying(false);
    }
  }, [copy.appliedToHub, copy.discoveryNoLlmDraft, copy.noDiscoveryResults, discoveryApplying, discoveryAssets, notify, ui.discoveredLlmBuild]);

  const removeModelScanPath = useCallback(async (path: string) => {
    const current = configRef.current;
    const paths = current.modelScanPaths.filter((item) => item !== path);
    try {
      await persistConfig({ ...current, modelScanPaths: paths });
      notify(ui.modelScanPathRemoved, "success");
    } catch { /* persistConfig already displays the specific saving error. */ }
  }, [notify, persistConfig, ui.modelScanPathRemoved]);

  const addProfile = useCallback(async () => {
    if (profileAdding) return;
    const resolvedProfileName = profileDraft.name.trim();
    if (!resolvedProfileName || !profileDraft.providerId.trim() || !profileDraft.baseUrl.trim()) { notify(ui.modelNameAndUrlRequired, "error"); return; }
    let endpointUrl: URL;
    try { endpointUrl = new URL(profileDraft.baseUrl.trim()); }
    catch { notify(ui.urlInvalidMessage, "error"); return; }
    if (endpointUrl.protocol !== "http:" && endpointUrl.protocol !== "https:") { notify(ui.urlProtocolUnsupported, "error"); return; }
    if (!endpointUrl.hostname || endpointUrl.username || endpointUrl.password || endpointUrl.search || endpointUrl.hash) { notify(ui.urlInvalidMessage, "error"); return; }
    const localEndpoint = isLoopbackEndpoint(endpointUrl.toString());
    if (endpointUrl.protocol === "http:" && !localEndpoint && !profileDraft.allowInsecureHttp) { notify(ui.remoteHttpsHelp, "error"); return; }
    const current = configRef.current;
    const inferredLocalModel = profileDraft.providerId === "llama_cpp"
      ? localModelIdentifierFromPath(profileDraft.modelPath)
      : "";
    const profile = {
      ...profileDraft,
      name: resolvedProfileName,
      id: profileDraft.id || newId(),
      model: profileDraft.model.trim() || inferredLocalModel,
      enabled: true,
    };
    const nextProfiles = [...current.profiles, profile];
    setProfileAdding(true);
    try {
      await persistConfig({ ...current, profiles: nextProfiles, activeProfileId: current.activeProfileId || profile.id });
      setProfileDraft({ ...PROFILE_TEMPLATE, id: "custom-" + newId() });
      setSection("models");
      notify(ui.newEndpointSaved, "success");
    } catch { /* persistConfig already displays the specific saving error. */ }
    finally { setProfileAdding(false); }
  }, [notify, persistConfig, profileAdding, profileDraft, ui.modelNameAndUrlRequired, ui.newEndpointSaved, ui.urlInvalidMessage, ui.urlProtocolUnsupported, ui.remoteHttpsHelp]);

  const deleteProfile = useCallback(async (id: string) => {
    const current = configRef.current;
    const profiles = current.profiles.filter((profile) => profile.id !== id);
    const nextActive = current.activeProfileId === id ? (profiles[0]?.id ?? "") : current.activeProfileId;
    const next = { ...current, profiles, activeProfileId: nextActive, synthesisProfileIds: current.synthesisProfileIds.filter((x) => x !== id) };
    try { await persistConfig(next); }
    catch { return; }
    setModelsByProfile((old) => { const copy = { ...old }; delete copy[id]; return copy; });
  }, [notify, persistConfig]);

  const migrateV04 = useCallback(async () => {
    if (migrationBusy) return;
    setMigrationBusy(true);
    try {
      const chosen = await open({ directory: true, multiple: false });
      if (typeof chosen !== "string") return;
      const report = await invoke<{ copiedFiles: string[]; warnings: string[]; warningDetails?: Array<{ code: string; fileName?: string | null }>; destinationDir: string }>("migrate_v04_data", { legacyWorkspace: chosen });
      notify(formatAppMessage(ui.migrationComplete, { count: report.copiedFiles.length, destination: report.destinationDir }), "success");
      const migrationWarnings = report.warningDetails?.map((warning) => warning.code === "file_already_exists" && warning.fileName
        ? formatAppMessage(ui.migrationFileAlreadyExists, { file: warning.fileName })
        : warning.code === "no_known_files_found" ? ui.migrationNoKnownFiles : ui.migrationWarningFallback)
        ?? (report.warnings.length ? [ui.migrationWarningFallback] : []);
      if (migrationWarnings.length) setTrainingLogs((old) => migrationWarnings.reduce((entries, line) => appendBoundedLogEntry(entries, line), old));
      const snapshot = await loadAppState(configRef.current.language);
      configRef.current = snapshot.config;
      setConfig(snapshot.config);
      setJournal(snapshot.journal);
    } catch (error) { notify(formatAppMessage(ui.migrationFailed, { error: getBackendErrorMessage(error, configRef.current.language) }), "error"); }
    finally { setMigrationBusy(false); }
  }, [migrationBusy, notify, ui.migrationComplete, ui.migrationFailed, ui.migrationFileAlreadyExists, ui.migrationNoKnownFiles, ui.migrationWarningFallback]);

  const addDroppedFiles = useCallback((event: DragEvent<HTMLElement>) => {
    event.preventDefault();
    const names = Array.from(event.dataTransfer.files as FileList).map((file: File) => file.name);
    if (names.length && !isTauriRuntime()) notify(ui.browserPreviewUploadUnsupported);
  }, [notify, ui.browserPreviewUploadUnsupported]);

  const filteredJournal = useMemo(() => journal.filter((entry) => {
    const queryMatch = !journalQuery.trim() || `${entry.taskType} ${entry.message} ${entry.status}`.toLowerCase().includes(journalQuery.toLowerCase());
    const filterMatch = journalFilter === "all"
      || (journalFilter === "errors" ? ["error", "failed", "warning"].includes(entry.level) || ["failed", "cancelled"].includes(entry.status)
      : journalFilter === "network" ? ["network", "server"].includes(entry.taskType)
      : journalFilter === "voice" ? ["voice", "audio_generation"].includes(entry.taskType)
      : entry.taskType === journalFilter);
    return queryMatch && filterMatch;
  }).slice().reverse(), [journal, journalFilter, journalQuery]);

  const createNewChat = useCallback(() => {
    if (messages.length) {
      const previous: ChatThread = { id: activeConversationId, title: chatTitle(messages, ui.chatEmptyTitle), updatedAt: new Date().toISOString(), messages, summary: activeConversationSummary, summarizedCount: summarizedMessageCount };
      setChatThreads((old) => [previous, ...old.filter((item) => item.id !== previous.id)]);
    }
    chatAtBottomRef.current = true;
    setShowScrollToBottom(false);
    setActiveConversationId(newId());
    setMessages([]);
    setActiveConversationSummary("");
    setSummarizedMessageCount(0);
    setAttachments([]);
    setChatText("");
    setSection("chat");
  }, [activeConversationId, activeConversationSummary, messages, summarizedMessageCount, ui.chatEmptyTitle]);

  const openConversation = useCallback((thread: ChatThread) => {
    if (chatBusy) { notify(ui.waitForCurrentRequest, "info"); return; }
    const savedPosition = chatScrollPositionsRef.current.get(thread.id);
    chatAtBottomRef.current = savedPosition?.atBottom ?? true;
    setShowScrollToBottom(Boolean(savedPosition && !savedPosition.atBottom));
    setActiveConversationId(thread.id);
    setMessages(thread.messages);
    setActiveConversationSummary(thread.summary || "");
    setSummarizedMessageCount(thread.summarizedCount || 0);
    setAttachments([]);
    setSection("chat");
  }, [chatBusy, notify, ui.waitForCurrentRequest]);

  const removeConversation = useCallback((id: string) => {
    const next = chatThreads.filter((thread) => thread.id !== id);
    chatScrollPositionsRef.current.delete(id);
    setChatThreads(next);
    if (activeConversationId === id) {
      const fallback = next[0];
      const savedPosition = fallback ? chatScrollPositionsRef.current.get(fallback.id) : undefined;
      chatAtBottomRef.current = savedPosition?.atBottom ?? true;
      setShowScrollToBottom(Boolean(savedPosition && !savedPosition.atBottom));
      if (fallback) { setActiveConversationId(fallback.id); setMessages(fallback.messages); setActiveConversationSummary(fallback.summary || ""); setSummarizedMessageCount(fallback.summarizedCount || 0); }
      else { setActiveConversationId(newId()); setMessages([]); setActiveConversationSummary(""); setSummarizedMessageCount(0); }
    }
  }, [activeConversationId, chatThreads]);

  const setActiveProfile = useCallback((id: string) => updateConfig({ activeProfileId: id }), [updateConfig]);
  const updateProfile = useCallback((id: string, patch: Partial<ModelProfile>) => {
    const profiles = configRef.current.profiles.map((p) => p.id === id ? { ...p, ...patch } : p);
    const probeFields: (keyof ModelProfile)[] = ["providerId", "apiProtocol", "baseUrl", "apiKeyEnv", "model", "enabled"];
    if (probeFields.some((field) => field in patch)) {
      setProfileProbe((old) => { const next = { ...old }; delete next[id]; return next; });
      setConnectionStatus((old) => { const next = { ...old }; delete next[id]; return next; });
      if (["providerId", "apiProtocol", "baseUrl", "apiKeyEnv", "enabled"].some((field) => field in patch)) {
        setModelsByProfile((old) => { const next = { ...old }; delete next[id]; return next; });
      }
    }
    updateConfig({ profiles });
  }, [updateConfig]);
  const updateProfileDraft = useCallback((profile: ModelProfile, patch: Partial<ModelProfile>) => {
    setProfileEdits((old) => ({ ...old, [profile.id]: { ...(old[profile.id] ?? profile), ...patch } }));
    const probeFields: (keyof ModelProfile)[] = ["providerId", "apiProtocol", "baseUrl", "apiKeyEnv", "model", "enabled"];
    if (probeFields.some((field) => field in patch)) {
      setProfileProbe((old) => { const next = { ...old }; delete next[profile.id]; return next; });
      setConnectionStatus((old) => { const next = { ...old }; delete next[profile.id]; return next; });
      if (["providerId", "apiProtocol", "baseUrl", "apiKeyEnv", "enabled"].some((field) => field in patch)) {
        setModelsByProfile((old) => { const next = { ...old }; delete next[profile.id]; return next; });
      }
    }
    const runtimeFields: (keyof ModelProfile)[] = [
      "model", "modelPath", "contextLength", "threads", "threadsBatch", "batchSize", "ubatchSize", "gpuLayers", "computeDevice", "kvOffload",
      "kvCacheTypeK", "kvCacheTypeV", "cpuMoe", "cpuMoeLayers", "moeCacheMiB",
      "providerId", "apiProtocol", "baseUrl", "apiKeyEnv", "flashAttention", "fitMode", "loadMode",
    ];
    if (runtimeFields.some((field) => field in patch)) {
      // Do not leave an old resource estimate visible after the inputs change.
      setRuntimeAssessment((current) => current?.profileId === profile.id ? null : current);
    }
  }, []);
  const saveProfileSettings = useCallback(async (profile: ModelProfile) => {
    const draft = profileEdits[profile.id];
    if (!draft) { notify(ui.noChangesToSave); return; }
    if (savingProfileId) return;
    const current = configRef.current;
    // Server autostart is changed only by the explicit Start/Stop controls.
    // Preserve its latest persisted value if this profile has an older unsaved draft.
    const latestServerAutoStart = current.profiles.find((item) => item.id === profile.id)?.serverAutoStart ?? draft.serverAutoStart;
    const edited = { ...draft, serverAutoStart: latestServerAutoStart };
    const profiles = current.profiles.map((item) => item.id === profile.id ? edited : item);
    setSavingProfileId(profile.id);
    try {
      await persistConfig({ ...current, profiles });
      setProfileEdits((old) => { const next = { ...old }; delete next[profile.id]; return next; });
      if (edited.providerId === "llama_cpp" && isTauriRuntime()) {
        try {
          const restarted = await invoke<boolean>("restart_managed_llama_profile", { profileId: profile.id });
          let serverStatus: ManagedServerStatus | null = null;
          try { serverStatus = await refreshLlamaServerStatus(profile.id); } catch { /* Status is best-effort after a successful save. */ }
          if (restarted) {
            notify(ui.profileServerRestarted, "success");
          } else if (serverStatus?.state === "stoppedByUser") {
            notify(ui.profileServerStoppedByUser, "info");
          } else if (serverStatus?.state === "stoppedAfterOom") {
            notify(ui.serverStoppedAfterOom, "info");
          } else if (serverStatus?.state === "runningExternal") {
            notify(ui.profileServerNotManaged, "info");
          } else {
            notify(ui.endpointSettingsSaved, "success");
          }
        } catch (error) {
          try { await refreshLlamaServerStatus(profile.id); } catch { /* Preserve last known lifecycle state. */ }
          notify(formatAppMessage(ui.profileServerRestartFailed, { error: getBackendErrorMessageWithDetail(error, configRef.current.language) }), "error");
        }
      } else {
        notify(ui.endpointSettingsSaved, "success");
      }
    } catch { /* persistConfig already displays the save error. */ }
    finally { setSavingProfileId(null); }
  }, [notify, persistConfig, profileEdits, refreshLlamaServerStatus, savingProfileId, ui.endpointSettingsSaved, ui.noChangesToSave, ui.profileServerRestarted, ui.profileServerNotManaged, ui.profileServerStoppedByUser, ui.serverStoppedAfterOom, ui.profileServerRestartFailed]);

  const trainingTaskActive = Boolean(activeTaskId && taskTypeByIdRef.current[activeTaskId] === "training");
  const trainingStateFailed = trainingStatus === "failed";
  const trainingStateSucceeded = trainingStatus === "completed";
  const trainingWasStopped = trainingStatus === "stopped";
  const trainingProgressKnown = trainingTaskActive || trainingStateFailed || trainingStateSucceeded || trainingWasStopped;
  const trainingStateLabel = trainingTaskActive ? ui.trainingStatusRunning : trainingStateFailed ? ui.trainingStatusFailed : trainingStateSucceeded ? ui.trainingStatusCompleted : trainingWasStopped ? ui.trainingStatusStopped : ui.trainingStatusIdle;
  const trainingStatusLabel = trainingStatus === "ready" ? ui.trainingStatusReady : trainingStatus === "running" ? ui.trainingStatusRunning : trainingStatus === "failed" ? ui.trainingStatusFailed : trainingStatus === "completed" ? ui.trainingStatusCompleted : ui.trainingStatusStopped;

  return (
    <div className={`app-shell ${isSidebarOpen ? "sidebar-open" : "sidebar-collapsed"}`} data-theme={config.theme === "light-blue" ? "light-blue" : "dark-emerald"} lang={getIntlLocale(config.language)} dir={getAppDirection(config.language)} onKeyDown={(event) => {
      if (window.innerWidth > 900) return;
      if (event.key === "Escape" && isSidebarOpen) {
        setSidebarOpen(false);
        return;
      }
      if (event.key !== "Tab" || !isSidebarOpen) return;
      const focusable = sidebarRef.current?.querySelectorAll<HTMLElement>(
        'button:not([disabled]), a[href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])',
      );
      if (!focusable?.length) return;
      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    }} onDrop={addDroppedFiles} onDragOver={(event) => event.preventDefault()}>
      <aside ref={sidebarRef} id="app-sidebar" className="sidebar" role={isSidebarOpen && window.innerWidth <= 900 ? "dialog" : undefined} aria-modal={isSidebarOpen && window.innerWidth <= 900 ? true : undefined} aria-label={sidebarCopy.workspace} aria-hidden={!isSidebarOpen && window.innerWidth <= 900}>
        <div className="brand-row">
          <div className="brand-mark"><span>AZ</span><i /></div>
          {isSidebarOpen && <div className="brand-copy"><strong>ASKOZERO</strong><small>AI HUB <span>{APP_VERSION}</span></small></div>}
          <button className="icon-button sidebar-toggle" type="button" title={isSidebarOpen ? sidebarCopy.collapse : sidebarCopy.expand} aria-label={isSidebarOpen ? sidebarCopy.collapse : sidebarCopy.expand} aria-expanded={isSidebarOpen} aria-controls="app-sidebar" onClick={() => setSidebarOpen((value) => !value)}>‹</button>
        </div>
        <button className="new-chat-button" type="button" aria-label={sidebarCopy.newChat} title={sidebarCopy.newChat} onClick={createNewChat}><Icon name="plus"/> {isSidebarOpen && sidebarCopy.newChat}</button>
        <div className="sidebar-section-label">{sidebarCopy.workspace}</div>
        <nav className="main-nav" aria-label={sidebarCopy.workspace}>
          {NAV.map((item) => <button type="button" key={item.id} className={`nav-item ${section === item.id ? "active" : ""}`} onClick={() => { setSection(item.id); if (window.innerWidth <= 900) setSidebarOpen(false); }} title={locale.nav[item.id]} aria-current={section === item.id ? "page" : undefined}>
            <Icon name={item.icon}/>{isSidebarOpen && <span>{locale.nav[item.id]}</span>}{isSidebarOpen && item.id === "journal" && journal.some((e) => e.status === "running") && <i className="nav-dot"/>}
          </button>)}
        </nav>
        {isSidebarOpen && <>
          <div className="sidebar-divider"/>
          <div className="sidebar-section-label">{sidebarCopy.history}</div>
          <div className="history-list">
            {chatThreads.length ? chatThreads.map((thread) => <div className={`history-thread ${thread.id === activeConversationId ? "active" : ""}`} key={thread.id}><button type="button" className="history-item" onClick={() => openConversation(thread)} title={thread.title === "__ASKOZERO_IMPORTED_CHAT_TITLE__" ? ui.importedConversationTitle : thread.title}><span className="history-chat-icon" aria-hidden="true"><Icon name="chat" size={12}/></span><span className="history-item-title">{thread.title === "__ASKOZERO_IMPORTED_CHAT_TITLE__" ? ui.importedConversationTitle : thread.title}</span></button><button type="button" className="history-delete" title={sidebarCopy.deleteConversation} aria-label={sidebarCopy.deleteConversation} onClick={() => removeConversation(thread.id)}>×</button></div>) : <div className="history-empty">{sidebarCopy.historyEmpty}</div>}
          </div>
        </>}
        <div className="sidebar-spacer"/>
        <div className="sidebar-footer">
          <div className="avatar">AZ</div>
          {isSidebarOpen && <div className="footer-copy"><strong>{ui.workspaceBrand}</strong><small>{formatAppMessage(ui.connectionsCount, { count: config.profiles.length })}</small></div>}
          <button type="button" className="icon-button" title={ui.parameters} aria-label={ui.parameters} onClick={() => { setSection("settings"); if (window.innerWidth <= 900) setSidebarOpen(false); }}><Icon name="settings" size={17}/></button>
        </div>
      </aside>
      {isSidebarOpen && <button className="sidebar-backdrop" type="button" aria-label={sidebarCopy.collapse} onClick={() => setSidebarOpen(false)} />}

      <main ref={mainAreaRef} className="main-area" inert={isSidebarOpen && window.innerWidth <= 900}>
        <header className="topbar">
          <div className="topbar-left">
            <button ref={mobileMenuRef} className="mobile-menu icon-button" type="button" aria-label={isSidebarOpen ? sidebarCopy.collapse : sidebarCopy.expand} aria-expanded={isSidebarOpen} aria-controls="app-sidebar" title={isSidebarOpen ? sidebarCopy.collapse : sidebarCopy.expand} onClick={() => setSidebarOpen((value) => !value)}><Icon name={isSidebarOpen ? "close" : "menu"}/></button>
            <div className="breadcrumb"><span>ASKOZERO</span><b>/</b><strong>{locale.nav[section as Section]}</strong></div>
          </div>
          <div className="topbar-actions">
            {section !== "models" && <>
            <div className="model-chip"><span className={`status-light ${connectionStatus[activeProfile?.id ?? ""] === "available" ? "online" : ""}`}/>
              <select aria-label={ui.connectionProfile} value={activeProfile?.id ?? ""} onChange={(event) => setActiveProfile(event.target.value)}>
                {config.profiles.map((profile) => <option key={profile.id} value={profile.id}>{profile.name}</option>)}
              </select>
              {activeProfile && <select aria-label={ui.activeLanguageModel} value={activeProfile.model} onChange={(event) => updateProfile(activeProfile.id, { model: event.target.value })}>
                <option value="">{ui.chooseModel}</option>
                {(modelsByProfile[activeProfile.id] ?? []).map((model) => <option key={model.id} value={model.id}>{model.name}</option>)}
              </select>}
            </div>
            <button className="topbar-icon" title={ui.refreshModels} disabled={refreshingAll} onClick={() => void refreshAllModels()}>{refreshingAll ? <span className="button-spinner"/> : <Icon name="refresh"/>}</button>
            </>}
            <button type="button" className={`topbar-icon live-workspace-trigger ${liveWorkspaceOpen || liveWorkspaceDetached ? "active" : ""}`} title={ui.liveWorkspaceToggle} aria-label={ui.liveWorkspaceToggle} aria-expanded={liveWorkspaceOpen || liveWorkspaceDetached} aria-controls="live-workspace-dock" onClick={() => liveWorkspaceDetached ? void invoke("detach_live_workspace").catch((error) => notify(getBackendErrorMessage(error, configRef.current.language), "error")) : changeLiveWorkspaceMode(liveWorkspaceOpen ? "collapsed" : "compact")}>
              <Icon name="monitor"/>{(trainingTaskActive || liveWorkspaceDetached) && <i className="live-workspace-trigger-dot"/>}
            </button>
            {liveWorkspaceDetached && <button type="button" className="topbar-icon live-workspace-return" title={ui.liveWorkspaceReturn} aria-label={ui.liveWorkspaceReturn} onClick={() => void invoke("reattach_live_workspace").catch((error) => notify(getBackendErrorMessage(error, configRef.current.language), "error"))}>
              <Icon name="arrow"/>
            </button>}
          </div>
        </header>

        <div className={`content-area ${section === "chat" ? "chat-content-area" : ""}`} key={section}>
          {isLoading ? <div className="loading-screen"><div className="loader-orbit"/><strong>{ui.startupApp}</strong><span>{ui.loadingConfiguration}</span></div> : null}
          {mediaLogs.length > 0 && (section === "studio" || section === "voice") && <div className="panel media-diagnostics-panel"><div className="panel-title"><div><strong>{ui.lastGenerationDiagnostics}</strong><small>{ui.realWorkerMessages}</small></div><button className="text-button" onClick={() => setMediaLogs([])}>{ui.clear}</button></div><div className="media-diagnostics-log">{mediaLogs.slice(-12).map((line,index) => <div key={`${index}-${line}`}>{line}</div>)}</div></div>}


          {section === "chat" && <section className={`chat-workspace ${isFileDragOver ? "file-drop-active" : ""}`}>
            {isFileDragOver && <div className="file-drop-overlay" aria-live="polite"><div><Icon name="paperclip" size={28}/><strong>{ui.dropFilesIntoChat}</strong><span>{ui.supportedAttachmentTypes}</span></div></div>}
            <div className="chat-heading"><div><div className="eyebrow">{ui.chatEyebrow}</div><h1>{ui.chatTitle}</h1><p>{ui.chatSubtitle}</p></div><div className="chat-heading-meta"><span className="live-dot"/>{activeProfile?.name ?? ui.modelNotSelected}<small>{activeModelLabel}</small></div></div>
            {chatRemoteProfiles.length > 0 && <div className="remote-data-notice"><Icon name="shield" size={14}/><span>{ui.externalConnectionNotice}</span></div>}
            <div className="chat-scroll" ref={chatScrollRef} onScroll={(event) => { const node = event.currentTarget; const atBottom = node.scrollHeight - node.scrollTop - node.clientHeight < 72; chatAtBottomRef.current = atBottom; chatScrollPositionsRef.current.set(activeConversationId, { top: node.scrollTop, atBottom }); setShowScrollToBottom(!atBottom); }}>
              {messages.length === 0 ? <div className="welcome-panel">
                <div className="welcome-glow"/><div className="welcome-mark">AZ</div>
                <div className="eyebrow">{ui.welcomeEyebrow}</div><h2>{ui.chatEmptyTitle}</h2>
                <p>{ui.chatEmptyText}</p>
              </div> : <div className="message-list">
                {messages.map((message) => <article className={`message-row ${message.role}`} key={message.id}>
                  <div className={`message-avatar ${message.role}`} role="img" aria-label={message.role === "assistant" ? (config.assistantName || ui.assistantDefaultName) : ui.chatYouLabel}><Icon name={message.role === "assistant" ? "brain" : "user"} size={16}/></div>
                  <div className="message-content"><div className="message-meta"><strong>{message.role === "assistant" ? (config.identityMode === "base_model" ? (activeModelLabel || ui.activeModelLabel) : config.identityMode === "custom" ? (config.assistantName || ui.assistantDefaultName) : (config.assistantName || "ASKOZERO")) : ui.userRoleLabel}</strong>{message.role === "assistant" && message.id === chatRequestId && <span className="chat-generation-live"><span className="status-indicator"/>{chatStatus === "generating" ? ui.chatStatusGenerating : ui.chatStatusThinking} · {formatElapsedDuration(chatElapsedMs)}</span>}{message.role === "assistant" && message.id !== chatRequestId && Number.isFinite(message.durationMs) && <span className="chat-generation-result">{formatAppMessage(ui.chatStatusCompleted, { duration: formatElapsedDuration(message.durationMs ?? 0) })}{Number.isFinite(message.tokensPerSecond) && message.tokensPerSecond! > 0 ? ` · ${formatAppMessage(ui.chatTokensPerSecond, { rate: formatAppNumber(message.tokensPerSecond!, config.language, { maximumFractionDigits: 1 }) })}` : ""}</span>}<time>{formatAppTime(new Date(message.createdAt), config.language)}</time>{message.role === "assistant" && message.content.trim() && message.id !== chatRequestId && <button className="message-speak-button" title={ui.speakAnswer} onClick={() => void speakText(message.content)}><Icon name="audio" size={14}/><span>{ui.speakAnswer}</span></button>}</div>
                    {message.attachments?.length ? <div className="message-attachments">{message.attachments.map((name) => <span key={name}><Icon name="file" size={13}/>{name}</span>)}</div> : null}
                    {message.content ? <div className="chat-message-parts">{splitChatContent(message.content).map((part, partIndex) => part.kind === "code" ? (
                      <section className="chat-code-window" key={`${message.id}-code-${partIndex}`} aria-label={part.language ? `${ui.codeBlockLabel}: ${part.language}` : ui.codeBlockLabel}>
                        <div className="chat-code-toolbar"><span className="chat-code-language"><Icon name="terminal" size={13}/>{part.language || ui.codeBlockLabel}</span><button type="button" className="chat-code-copy" onClick={() => void copyChatCode(part.value)}><Icon name="copy" size={13}/><span>{locale.actions.copy}</span></button></div>
                        <pre dir="ltr"><code>{part.value}</code></pre>
                      </section>
                    ) : part.value.trim() ? <div className="markdown-lite" dir="auto" key={`${message.id}-text-${partIndex}`}>{part.value}</div> : null)}</div> : message.id === chatRequestId ? <div className="markdown-lite" dir="auto"><span className="typing-indicator"><i/><i/><i/></span></div> : null}
                  </div>
                </article>)}
              </div>}
            </div>
            {showScrollToBottom && <button className="scroll-to-bottom" onClick={() => { const node = chatScrollRef.current; if (node) node.scrollTo({ top: node.scrollHeight, behavior: "smooth" }); chatAtBottomRef.current = true; setShowScrollToBottom(false); }}>{ui.newMessages} <Icon name="arrow" size={14}/></button>}
            <div className="composer-wrap">
              <div className={`context-usage-meter ${contextUsagePercent >= 95 ? "critical" : contextUsagePercent >= 90 ? "high" : contextUsagePercent >= 80 ? "warning" : ""}`} role="status" aria-live="polite">
                <div className="context-usage-meta"><span>{formatAppMessage(ui.contextUsage, { used: formatAppNumber(estimatedContextTokens, config.language), total: formatAppNumber(contextWindowLimit, config.language) })}</span><strong>{contextUsagePercent}%</strong></div>
                <div className="context-usage-track"><span style={{ width: `${contextUsagePercent}%` }}/></div>
                <small className="context-estimate-note">{ui.contextEstimateNote}</small>
                {contextUsagePercent >= 95 ? <small>{ui.contextWarning95}</small> : contextUsagePercent >= 90 ? <small>{ui.contextWarning90}</small> : contextUsagePercent >= 80 ? <small>{ui.contextWarning80}</small> : null}
              </div>
              <div className="chat-tone-toolbar chat-composer-aux">
                <button className="chat-random-topic" type="button" onClick={() => setChatText(ui.randomTopicPrompt)} title={ui.randomTopicTitle}><Icon name="spark" size={14}/><span>{ui.randomTopic}</span></button>
              </div>
              {attachments.length > 0 && <div className="attachment-strip">{attachments.map((item) => <div className="attachment-chip" key={item.path}><Icon name="file" size={14}/><span>{item.name}</span><button onClick={() => setAttachments((old) => old.filter((x) => x.path !== item.path))}>×</button></div>)}</div>}
              <div className="composer-box">
                <textarea dir="auto" aria-label={ui.chatPlaceholder} value={chatText} onChange={(event) => setChatText(event.target.value)} aria-description={ui.chatPlaceholder} onKeyDown={(event) => { if (event.key === "Enter" && !event.shiftKey) { event.preventDefault(); void sendChat(); } }} rows={2}/>
                <div className="composer-toolbar"><div className="composer-tools">
                  <button className="tool-button paperclip-only" aria-label={ui.attachFiles} title={ui.attachFiles} onClick={async () => { const paths = await choosePaths(undefined, true); await addChatFiles(paths); }}><Icon name="paperclip" size={19}/></button>
                  {voiceRecording ? <button ref={voiceWaveRef} type="button" className={`voice-wave-button recording ${voiceAnalyserAvailable ? "live-meter" : "fallback-meter"}`} aria-label={ui.stopRecording} title={ui.stopRecordingHint} onClick={stopVoiceRecording}>
                    <span className="voice-rec-indicator"/><span className="voice-wave-bars" aria-hidden="true">{Array.from({ length: 28 }, (_, index) => <i className="voice-wave-bar" key={index} style={{ height: `${5 + (index % 5) * 2}px` }}/>)}</span>
                    <strong>{formatRecordingDuration(voiceDuration)}</strong><span className="voice-wave-hint">{ui.finishRecording}</span>
                  </button> : voiceProcessing ? <button className="voice-processing-button" type="button" disabled><span className="button-spinner"/>{ui.voiceProcessing}</button> : <button className="tool-button mic-button" type="button" aria-label={ui.voiceInput} title={ui.voiceInput} onClick={() => void startVoiceRecording()}><Icon name="mic" size={17}/><span>{ui.voiceLabel}</span></button>}
                  <label className={`deep-toggle ${deepMode ? "selected" : ""}`}><input type="checkbox" checked={deepMode} onChange={(event) => setDeepMode(event.target.checked)}/><Icon name="brain" size={15}/> {ui.deepSynthesis}</label>
                </div>
                <div className="composer-submit"><span>{activeModelLabel}</span>{chatBusy ? <button className="send-button stop-button" title={ui.stop} onClick={() => void stopChat()}><Icon name="stop"/></button> : <button className="send-button" title={ui.send} onClick={() => void sendChat()} disabled={!chatText.trim() && attachments.length === 0}><Icon name="send"/></button>}</div></div>
              </div>
              <div className="composer-disclaimer">{ui.messageDisclaimer}</div>
            </div>
          </section>}

          {section === "studio" && <section className="page-section studio-page">
            <div className="page-heading"><div><div className="eyebrow">{ui.imageWorkspaceEyebrow}</div><h1>{ui.mediaStudioTitle}</h1><p>{ui.mediaStudioDescription}</p></div><span className="engine-pill"><i/> {ui.localEngineLabel}</span></div>
            <div className="studio-mode-tabs" role="tablist" aria-label={ui.mediaGenerationType}>
              <button role="tab" aria-selected={studioMode === "image"} className={studioMode === "image" ? "selected" : ""} onClick={() => setStudioMode("image")}><Icon name="image"/> {ui.imageTab}</button>
              <button role="tab" aria-selected={studioMode === "video"} className={studioMode === "video" ? "selected" : ""} onClick={() => setStudioMode("video")}><Icon name="video"/> {ui.videoTab}</button>
            </div>
            <div className="studio-stage-strip">
              <div className={`studio-preview-frame ${studioMode}`} aria-hidden="true"><span style={{ aspectRatio: `${studioMode === "image" ? imageWidth : config.video.width} / ${studioMode === "image" ? imageHeight : config.video.height}` }}/></div>
              <div className="studio-stage-copy"><span className="eyebrow">{ui.mediaTaskSetup}</span><strong>{studioMode === "image" ? ui.imageTab : ui.videoTab}</strong><small>{studioMode === "image" ? `${imageWidth} × ${imageHeight} px` : `${config.video.width} × ${config.video.height} px · ${config.video.fps} FPS · ${config.video.frames} frames`}</small></div>
              <div className="studio-stage-engine"><i/><span>{(studioMode === "image" ? config.image.enginePath : config.video.enginePath) ? (studioMode === "image" ? config.image.enginePath : config.video.enginePath).split(/[\\/]/).pop() : ui.mediaNotSpecified}</span></div>
            </div>
            <details className="studio-engine-settings" open={studioConfigOpen} onToggle={(event) => setStudioConfigOpen(event.currentTarget.open)}>
              <summary>
                <span className="studio-engine-settings-icon"><Icon name="settings" size={15}/></span>
                <span className="studio-engine-settings-copy"><strong>{ui.mediaEngineAndResources}</strong><small>{studioMode === "image" ? `${config.image.enginePath ? config.image.enginePath.split(/[\\/]/).pop() : ui.mediaNotSpecified} · ${config.image.modelPath ? config.image.modelPath.split(/[\\/]/).pop() : ui.mediaNotSpecified}` : `${config.video.enginePath ? config.video.enginePath.split(/[\\/]/).pop() : ui.mediaNotSpecified} · ${config.video.baseUrl || ui.settingsVideoApiServer}`}</small></span>
                <span className="studio-engine-settings-summary-action">{ui.mediaConfigure}</span>
                <Icon name="chevron" size={15}/>
              </summary>
              {studioMode === "image" ? <div className="studio-engine-settings-body">
                <div className="studio-engine-path-grid">
                  <label className="field-block studio-compute-backend"><span>{ui.mediaComputeBackendLabel} <i className="help-dot" title={ui.mediaComputeBackendTooltip}>?</i></span><select className="select-control" value={normalizeComputeBackend(config.image.computeBackend) ?? "auto"} onChange={(event) => updateImageSettings({computeBackend:normalizeComputeBackend(event.target.value) ?? "auto"})}>{IMAGE_BACKEND_OPTIONS.map((backend) => <option value={backend.id} key={backend.id}>{backend.id === "auto" ? ui.trainingComputeAuto : backend.label}</option>)}</select><small>{(normalizeComputeBackend(config.image.computeBackend) ?? "auto") === "auto" ? ui.mediaComputeBackendAutoStatus : formatAppMessage(ui.mediaComputeBackendExplicitStatus, { backend: IMAGE_BACKEND_OPTIONS.find((option) => option.id === normalizeComputeBackend(config.image.computeBackend))?.label ?? String(config.image.computeBackend) })}</small></label>
                  <div className="path-field"><label><span>{ui.settingsImageExecutableLabel} <i className="help-dot" title={ui.settingsImageExecutablePlaceholder}>?</i></span><input value={config.image.enginePath} onChange={(event) => updateImageSettings({enginePath:event.target.value})} aria-description={ui.settingsImageExecutablePlaceholder}/></label><button className="secondary-button compact" onClick={async () => { const paths = await choosePaths(["exe"], false); if (paths[0]) updateImageSettings({enginePath:paths[0]}); }}>{locale.actions.browse}</button></div>
                  <div className="path-field"><label><span>{ui.settingsImageBaseModelLabel} <i className="help-dot" title={ui.settingsImageBaseModelPlaceholder}>?</i></span><input value={config.image.modelPath} onChange={(event) => updateImageSettings({modelPath:event.target.value})} aria-description={ui.settingsImageBaseModelPlaceholder}/></label><button className="secondary-button compact" onClick={async () => { const paths = await choosePaths(["gguf","safetensors","ckpt","bin"], false); if (paths[0]) updateImageSettings({modelPath:paths[0]}); }}>{locale.actions.browse}</button></div>
                  <div className="path-field studio-output-path"><label><span>{ui.settingsImageOutputFolder}</span><input value={config.image.outputDir} onChange={(event) => updateImageSettings({outputDir:event.target.value})} aria-description={ui.settingsImageOutputPlaceholder}/></label><button className="secondary-button compact" onClick={async () => { const path = await chooseDirectory(); if (path) updateImageSettings({outputDir:path}); }}>{locale.actions.browse}</button></div>
                </div>
                <details className="component-paths-details studio-extra-components"><summary>{ui.settingsImageExtraComponents}</summary>
                  <div className="path-field"><label><span>{ui.settingsImageClipLabel}</span><input value={config.image.clipPath} onChange={(event) => updateImageSettings({clipPath:event.target.value})} aria-description="clip_l.safetensors"/></label><button className="secondary-button compact" onClick={async () => { const paths = await choosePaths(["safetensors","gguf","pt","bin"], false); if (paths[0]) updateImageSettings({clipPath:paths[0]}); }}>{locale.actions.browse}</button></div>
                  <div className="path-field"><label><span>{ui.settingsImageTextEncoderLabel}</span><input value={config.image.textEncoderPath} onChange={(event) => updateImageSettings({textEncoderPath:event.target.value})} /></label><button className="secondary-button compact" onClick={async () => { const paths = await choosePaths(["safetensors","gguf","pt","bin"], false); if (paths[0]) updateImageSettings({textEncoderPath:paths[0]}); }}>{locale.actions.browse}</button></div>
                  <div className="path-field"><label><span>{ui.settingsImageVaeLabel}</span><input value={config.image.vaePath} onChange={(event) => updateImageSettings({vaePath:event.target.value})} aria-description="ae.safetensors / vae"/></label><button className="secondary-button compact" onClick={async () => { const paths = await choosePaths(["safetensors","gguf","pt","bin"], false); if (paths[0]) updateImageSettings({vaePath:paths[0]}); }}>{locale.actions.browse}</button></div>
                  <small className="helper-note">{ui.settingsImageExtraFilesHelp}</small>
                </details>
                <div className="studio-resource-panel">
                  <div className="studio-resource-heading"><div><strong>{ui.mediaResourceTuning} <i className="help-dot" title={ui.mediaRecommendationNote}>?</i></strong><small>{mediaHardwareSummary}</small>{mediaResourceRecommendation.vramSource === "hardware_inventory" && <small className="studio-resource-estimate">{ui.mediaHardwareEstimateNote}</small>}</div><button type="button" className="secondary-button compact" disabled={hardwareLoading || !isTauriRuntime()} title={ui.hardwareDetectDescription} onClick={() => void loadHardwareInfo()}>{hardwareLoading ? <span className="button-spinner"/> : <Icon name="refresh" size={13}/>} {ui.detect}</button></div>
                  <div className="studio-resource-controls">
                    <label className="studio-resource-control"><span>{ui.mediaGpuBudgetLabel} <i className="help-dot" title={ui.mediaGpuBudgetTooltip}>?</i><b>{config.image.vramBudgetGb > 0 ? `${formatAppNumber(mediaVramBudgetValueMb, config.language)} MB` : ui.mediaRamAutomatic}</b></span><input type="range" min="0" max={mediaVramBudgetSliderMaxMb} step="64" value={mediaVramBudgetValueMb} onChange={(event) => updateImageSettings({vramBudgetGb:Number(event.target.value) / 1024})} aria-label={ui.mediaGpuBudgetLabel}/><small>{ui.mediaGpuBudgetTooltip}</small>{mediaResourceRecommendation.vramTotalGb === null && <small className="studio-resource-estimate">{ui.mediaVramBudgetManualRange}</small>}</label>
                    <label className="studio-resource-control"><span>{ui.mediaRamLimitLabel} <i className="help-dot" title={ui.mediaRamLimitTooltip}>?</i></span><NumberField className="studio-ram-budget-input" ariaLabel={ui.mediaRamLimitLabel} min={0} max={256} step={1} value={config.image.ramLimitGb} onChange={(value) => updateImageSettings({ramLimitGb:Math.max(0, Math.min(256, Math.trunc(value)))})}/><small>{ui.mediaRamLimitTooltip}</small></label>
                  </div>
                  <div className="studio-resource-recommendation"><div><span><Icon name="spark" size={14}/><strong>{ui.mediaRecommendationTitle}</strong></span><small>{mediaRecommendationSummary}</small></div><button type="button" className="text-button" title={ui.mediaRecommendationNote} onClick={() => updateImageSettings({vramBudgetGb:mediaResourceRecommendation.vramBudgetGb,ramLimitGb:mediaResourceRecommendation.ramLimitGb,vaeTiling:mediaResourceRecommendation.vaeTiling,clipOnCpu:mediaResourceRecommendation.clipOnCpu,vaeOnCpu:mediaResourceRecommendation.vaeOnCpu})}>{ui.mediaApplyRecommendation}</button></div>
                  <small className="studio-resource-note">{ui.mediaRecommendationNote}</small>
                </div>
                <details className="component-paths-details studio-image-advanced"><summary>{ui.mediaAdvancedSettings}</summary>
                <div className="studio-image-advanced-grid">
                  <label><span>{ui.settingsImageStepsLabel} <i className="help-dot" title={ui.settingsImageStepsTooltip}>?</i></span><NumberField min={1} max={200} step={1} value={config.image.steps} onChange={(value) => updateImageSettings({steps:Math.max(1, Math.min(200, Math.trunc(value)))})}/></label>
                  <label><span>{ui.settingsImageCpuThreadsLabel} <i className="help-dot" title={ui.settingsImageCpuThreadsTooltip}>?</i></span><NumberField min={0} max={256} step={1} value={config.image.cpuThreads} onChange={(value) => updateImageSettings({cpuThreads:Math.max(0,Math.trunc(value))})}/></label>
                </div>
                <div className="studio-image-toggles"><label className="toggle-row"><input type="checkbox" checked={config.image.vaeTiling} onChange={(event) => updateImageSettings({vaeTiling:event.target.checked})}/><span><strong title={ui.settingsImageVaeTilingTooltip}>{ui.settingsImageVaeTilingLabel} <i className="help-dot">?</i></strong></span></label><label className="toggle-row"><input type="checkbox" checked={config.image.clipOnCpu} onChange={(event) => updateImageSettings({clipOnCpu:event.target.checked})}/><span><strong title={ui.settingsImageClipCpuTooltip}>{ui.settingsImageClipCpuLabel} <i className="help-dot">?</i></strong></span></label><label className="toggle-row"><input type="checkbox" checked={config.image.vaeOnCpu} onChange={(event) => updateImageSettings({vaeOnCpu:event.target.checked})}/><span><strong title={ui.settingsImageVaeCpuTooltip}>{ui.settingsImageVaeCpuLabel} <i className="help-dot">?</i></strong></span></label></div>
                </details>
              </div> : <div className="studio-engine-settings-body">
                <div className="studio-engine-path-grid">
                  <div className="path-field"><label><span>{ui.settingsVideoComfyPath} <i className="help-dot" title={ui.settingsVideoComfyPathPlaceholder}>?</i></span><input value={config.video.enginePath} onChange={(event) => updateVideoSettings({enginePath:event.target.value})} aria-description={ui.settingsVideoComfyPathPlaceholder}/></label><button className="secondary-button compact" onClick={async () => { const paths = await choosePaths(["py"], false); if (paths[0]) updateVideoSettings({enginePath:paths[0]}); }}>{locale.actions.browse}</button></div>
                  <label className="field-block studio-video-endpoint"><span>{ui.settingsVideoApiServer} <i className="help-dot" title={ui.settingsVideoRemoteHttpsNote}>?</i></span><input value={config.video.baseUrl} onChange={(event) => updateVideoSettings({baseUrl:event.target.value})}/><small>{ui.settingsVideoRemoteHttpsNote}</small></label>
                </div>
                <div className="video-server-check-row"><button className="secondary-button compact" disabled={videoServerChecking} onClick={() => void checkVideoServer()}>{videoServerChecking ? <><span className="button-spinner"/> {locale.actions.checking}</> : <><Icon name="refresh" size={13}/> {ui.settingsVideoCheckServer}</>}</button>{videoServerCheck && <span className={`connection-badge ${videoServerCheck.status === "ready" ? "online" : videoServerCheck.status === "unavailable" ? "offline" : "neutral"}`} title={formatAppMessage(ui.videoCheckWorkflowSummary, {ready:videoServerCheck.workflowsReady,total:videoServerCheck.workflowsTotal})}><i/>{videoServerCheck.status === "ready" ? ui.videoStatusReady : videoServerCheck.status === "partial" ? ui.videoStatusPartial : ui.videoStatusUnavailable}</span>}</div>
                <div className="studio-video-resource-note" title={ui.mediaVideoResourceManagedByEngine}><Icon name="info" size={13}/><span>{ui.mediaVideoResourceManagedByEngine}</span></div>
                <details className="component-paths-details studio-video-advanced"><summary>{ui.mediaAdvancedSettings}</summary>
                  <label className="toggle-row"><input type="checkbox" checked={config.video.allowInsecureHttp} onChange={(event) => updateVideoSettings({allowInsecureHttp:event.target.checked})}/><span><strong title={ui.settingsVideoAllowHttpHelp}>{ui.settingsVideoAllowHttpTitle} <i className="help-dot">?</i></strong><small>{ui.settingsVideoAllowHttpHelp}</small></span></label>
                  <label className="field-block"><span>{ui.voiceApiKeyEnvironmentLabel}</span><input value={config.video.apiKeyEnv} onChange={(event) => updateVideoSettings({apiKeyEnv:event.target.value})}/></label>
                  <div className="path-field"><label><span>{ui.settingsVideoCreateWorkflow}</span><input value={config.video.workflowGeneratePath} onChange={(event) => updateVideoSettings({workflowGeneratePath:event.target.value})} aria-description={ui.workflowJsonPathPlaceholder}/></label><button className="secondary-button compact" onClick={async () => { const paths = await choosePaths(["json"], false); if (paths[0]) updateVideoSettings({workflowGeneratePath:paths[0]}); }}>{locale.actions.browse}</button></div>
                  <div className="path-field"><label><span>{ui.settingsVideoEditWorkflow}</span><input value={config.video.workflowEditPath} onChange={(event) => updateVideoSettings({workflowEditPath:event.target.value})} aria-description={ui.workflowImageInputPlaceholder}/></label><button className="secondary-button compact" onClick={async () => { const paths = await choosePaths(["json"], false); if (paths[0]) updateVideoSettings({workflowEditPath:paths[0]}); }}>{locale.actions.browse}</button></div>
                  <div className="path-field"><label><span>{ui.settingsVideoReferenceWorkflow}</span><input value={config.video.workflowReferencePath} onChange={(event) => updateVideoSettings({workflowReferencePath:event.target.value})} aria-description={ui.workflowReferenceInputPlaceholder}/></label><button className="secondary-button compact" onClick={async () => { const paths = await choosePaths(["json"], false); if (paths[0]) updateVideoSettings({workflowReferencePath:paths[0]}); }}>{locale.actions.browse}</button></div>
                  <div className="info-row"><Icon name="info" size={15}/><span>{ui.settingsVideoWorkflowTokensHelp} {"{{ASKOZERO_PROMPT}}"}, {"{{ASKOZERO_NEGATIVE_PROMPT}}"}, {"{{ASKOZERO_WIDTH}}"}, {"{{ASKOZERO_HEIGHT}}"}, {"{{ASKOZERO_FRAMES}}"}, {"{{ASKOZERO_FPS}}"}, {"{{ASKOZERO_STEPS}}"}, {"{{ASKOZERO_SEED}}"}, {"{{ASKOZERO_IMAGE_FILENAME}}"}.</span></div>
                </details>
                <div className="path-field studio-video-output"><label><span>{ui.settingsVideoOutputFolder}</span><input value={config.video.outputDir} onChange={(event) => updateVideoSettings({outputDir:event.target.value})} aria-description={ui.settingsVideoOutputPlaceholder}/></label><button className="secondary-button compact" onClick={async () => { const path = await chooseDirectory(); if (path) updateVideoSettings({outputDir:path}); }}>{locale.actions.browse}</button></div>
              </div>}
            </details>
            {studioMode === "image" ? <div className="studio-grid">
              <div className="panel studio-controls">
                <div className="panel-title"><div><strong>{ui.generationParameters}</strong><small>{ui.mediaTaskSetup}</small></div><Icon name="spark"/></div>
                <div className="field-label">{ui.mediaModeLabel}</div>
                <div className="mode-switcher">
                  {[{id:"generate",title:ui.mediaModeCreate,desc:ui.mediaModeCreateHelp,icon:"spark" as IconName},{id:"edit",title:ui.mediaModeEdit,desc:ui.mediaModeEditHelp,icon:"image" as IconName},{id:"reference",title:ui.mediaModeReference,desc:ui.mediaModeReferenceHelp,icon:"brain" as IconName}].map((mode) => <button key={mode.id} className={`mode-option ${imageMode === mode.id ? "selected" : ""}`} onClick={() => setImageMode(mode.id as typeof imageMode)}><span className="mode-icon"><Icon name={mode.icon}/></span><span><strong>{mode.title}</strong><small>{mode.desc}</small></span><i className="radio-dot"/></button>)}
                </div>
                {imageMode !== "generate" && <div className="source-image-box"><div className="source-head"><div><strong>{ui.mediaSourceImage}</strong><small>{sourceImage ? sourceImage.split(/[\\/]/).pop() : ui.mediaNotSelected}</small></div>{sourceImage && <button className="text-button danger-text" onClick={() => setSourceImage("")}>{ui.mediaRemove}</button>}</div><button className="drop-source" onClick={async () => { const paths = await choosePaths(["png","jpg","jpeg","webp","bmp"], false); if (paths[0]) setSourceImage(paths[0]); }}><Icon name="image"/><span>{sourceImage ? ui.mediaReplaceImage : ui.mediaChooseImage}</span></button></div>}
                <div className="field-label">{ui.promptLabel}</div><textarea className="large-textarea" aria-label={ui.promptLabel} value={prompt} onChange={(event) => setPrompt(event.target.value)} aria-description={ui.imagePrompt} rows={5}/>
                <div className="field-label">{ui.mediaResolution}</div>
                <select className="select-control" value={resolutionPreset} onChange={(event) => { setResolutionPreset(event.target.value); const value = event.target.value; if (value !== "custom") { const [w,h] = value.split("x").map(Number); setImageWidth(w); setImageHeight(h); } }}>
                  <option value="1024x1024">{ui.mediaResolutionSquare}</option><option value="1280x720">HD · 1280 × 720</option><option value="1920x1080">Full HD · 1920 × 1080</option><option value="2560x1440">2K · 2560 × 1440</option><option value="3840x2160">4K · 3840 × 2160</option><option value="720x1280">{ui.mediaResolutionPortrait}</option><option value="custom">{ui.mediaCustomSize}</option>
                </select>
                {resolutionPreset === "custom" && <div className="custom-size-grid"><label>{ui.mediaWidthPx}<NumberField min={1} step={1} value={imageWidth} onChange={(value) => setImageWidth(Math.max(1, Math.trunc(value)))}/></label><span>×</span><label>{ui.mediaHeightPx}<NumberField min={1} step={1} value={imageHeight} onChange={(value) => setImageHeight(Math.max(1, Math.trunc(value)))}/></label></div>}
                <label className="guidance-slider"><span>{ui.mediaPromptAdherence} <i className="help-dot" title={ui.mediaPromptAdherenceTooltip}>?</i><b>{config.image.cfgScale.toFixed(1)}</b></span><input type="range" min="0" max="20" step="0.5" value={config.image.cfgScale} onChange={(event) => updateImageSettings({cfgScale:Number(event.target.value)})}/><small>{ui.mediaPromptAdherenceHelp}</small></label>
                <div className="form-two-col"><label><span>{ui.mediaImageCount}</span><NumberField min={1} max={20} step={1} value={imageCount} onChange={(value) => setImageCount(Math.max(1, Math.min(20, Math.trunc(value))))}/></label>{imageMode !== "generate" && <label><span>{ui.mediaImageStrength} <i className="help-dot" title={ui.mediaImageStrengthTooltip}>?</i></span><input type="range" min="0.05" max="0.99" step="0.01" value={imageStrength} onChange={(event) => setImageStrength(Number(event.target.value))}/><b>{imageStrength.toFixed(2)}</b></label>}</div>
                {imageMode === "reference" && <div className="inline-note"><Icon name="shield"/> {ui.mediaReferenceNotice}</div>}
                <button className="primary-button full-button" onClick={() => void startImageGeneration()} disabled={Boolean(activeTaskId) || mediaStarting !== null}>{mediaStarting === "image" ? <><span className="button-spinner"/> {ui.mediaPreparing}</> : <><Icon name="spark"/> {ui.mediaStartGeneration}</>}</button>
              </div>
              <div className="panel studio-results"><div className="panel-title"><div><strong>{ui.imageResults}</strong><small>{formatAppMessage(ui.mediaCurrentImageCount, { count: generatedImages.length })}</small></div><button className="icon-button" title={ui.openFolder} onClick={() => void invoke<string>("open_generated_media_folder", { mediaKind: "image" }).then((path) => notify(formatAppMessage(ui.mediaOutputFolderNotice, { path }))).catch((error) => notify(formatAppMessage(ui.mediaOutputFolderOpenFailed, { error: getBackendErrorMessage(error, configRef.current.language) }), "error"))}><Icon name="folder"/></button></div>
                {activeTaskId && taskTypeByIdRef.current[activeTaskId] === "image_generation" && <div className="task-progress-card"><div className="progress-meta"><span><i className="live-dot"/> {formatAppMessage(ui.mediaImageBatchProgress, {created:Math.max(0, Math.min(imageGenerationTotal, imageGenerationCreated)),total:imageGenerationTotal})}</span><strong>{Math.round(Math.max(0, Math.min(100, taskProgress[activeTaskId] ?? 0)))}%</strong></div><div className="progress-track"><i style={{width:`${Math.max(0, Math.min(100, taskProgress[activeTaskId] ?? 0))}%`}}/></div><button className="text-button danger-text" onClick={() => void stopTask(activeTaskId)}>{workerUi.stopTask}</button></div>}
                {generatedImages.length > 0 && <div className="media-bulk-actions"><button className="secondary-button compact" onClick={() => void manageGeneratedFiles(generatedImages.map((item) => item.path),"image","copy")}><Icon name="external" size={13}/> {ui.saveAll}</button><button className="secondary-button compact danger-text" onClick={() => void manageGeneratedFiles(generatedImages.map((item) => item.path),"image","delete")}><Icon name="trash" size={13}/> {ui.deleteAll}</button></div>}
                {generatedImages.length === 0 ? <div className="empty-results"><div className="empty-image-icon"><Icon name="image" size={30}/></div><strong>{ui.emptyImagesTitle}</strong><span>{ui.emptyImagesDescription}</span></div> : <div className="generated-grid">{generatedImages.map((item) => <div className="generated-item" key={item.path}><div className="image-placeholder"><button type="button" className="generated-media-open" title={ui.mediaOpenPreview} aria-label={`${ui.mediaOpenPreview}: ${item.path.split(/[\\/]/).pop()}`} onClick={async () => {
                  try {
                    // Always read the original generated file for the viewer. The grid preview
                    // is only a thumbnail cache and must never define the full-size view source.
                    const originalImage = await invoke<string>("read_image_preview", { path: item.path });
                    setGeneratedImages((old) => old.map((entry) => entry.path === item.path ? { ...entry, preview: originalImage } : entry));
                    setMediaViewer({ kind: "image", path: item.path, url: originalImage, alt: formatAppMessage(ui.mediaFrameAlt, { frame: item.frame }) });
                  } catch (error) { notify(formatAppMessage(ui.imageThumbnailLoadFailed, { path: item.path, error: getBackendErrorMessage(error, configRef.current.language) }), "error"); }
                }}>{item.preview ? <img src={item.preview} alt={formatAppMessage(ui.mediaFrameAlt, { frame: item.frame })}/> : <span className="generated-media-placeholder"><Icon name="image" size={26}/><span>{formatAppMessage(ui.mediaFrameLabel, { frame: item.frame })}</span></span>}</button></div><div className="generated-meta"><span>{item.path.split(/[\\/]/).pop()}</span><button title={ui.openFile} onClick={() => void invoke("open_in_file_manager", { path: item.path })}><Icon name="external" size={14}/></button><button title={ui.saveCopy} onClick={() => void manageGeneratedFiles([item.path],"image","copy")}><Icon name="external" size={14}/></button><button title={ui.deleteResult} onClick={() => void manageGeneratedFiles([item.path],"image","delete")}><Icon name="trash" size={14}/></button><button title={ui.addToDataset} onClick={() => void addToDataset(item.path,"image")}><Icon name="database" size={14}/></button></div></div>)}</div>}
                <div className="engine-config-mini"><div><span>{ui.mediaEngineLabel}</span><strong>{config.image.enginePath ? config.image.enginePath.split(/[\\/]/).pop() : ui.mediaNotSpecified}</strong></div><div><span>{ui.mediaModelLabel}</span><strong>{config.image.modelPath ? config.image.modelPath.split(/[\\/]/).pop() : ui.mediaNotSpecified}</strong></div><button className="text-button" onClick={() => setStudioConfigOpen(true)}>{ui.mediaConfigure} <Icon name="settings" size={13}/></button></div>
              </div>
            </div> : <div className="studio-grid video-studio-grid">
              <div className="panel studio-controls">
                <div className="panel-title"><div><strong>{ui.videoStudioTitle}</strong><small>{ui.videoStudioDescription}</small></div><Icon name="video"/></div>
                <div className="field-label">{ui.mediaModeLabel}</div>
                <div className="mode-switcher">
                  {[{id:"generate",title:ui.mediaModeCreate,desc:ui.videoModeCreateHelp,icon:"spark" as IconName},{id:"edit",title:ui.mediaModeEdit,desc:ui.videoModeEditHelp,icon:"image" as IconName},{id:"reference",title:ui.mediaModeReference,desc:ui.videoModeReferenceHelp,icon:"brain" as IconName}].map((mode) => <button key={mode.id} className={`mode-option ${videoMode === mode.id ? "selected" : ""}`} onClick={() => setVideoMode(mode.id as typeof videoMode)}><span className="mode-icon"><Icon name={mode.icon}/></span><span><strong>{mode.title}</strong><small>{mode.desc}</small></span><i className="radio-dot"/></button>)}
                </div>
                {videoMode !== "generate" && <div className="video-source-grid">
                  <div className="source-image-box"><div className="source-head"><div><strong>{ui.mediaSourceImage}</strong><small>{videoSourceImage ? videoSourceImage.split(/[\\/]/).pop() : ui.mediaNotSelected}</small></div>{videoSourceImage && <button className="text-button danger-text" onClick={() => setVideoSourceImage("")}>{ui.mediaRemove}</button>}</div><button className="drop-source" onClick={async () => { const paths = await choosePaths(["png","jpg","jpeg","webp","bmp"], false); if (paths[0]) { setVideoSourceImage(paths[0]); setVideoSourceVideo(""); } }}><Icon name="image"/><span>{videoSourceImage ? ui.mediaReplaceImage : ui.mediaChooseImage}</span></button></div>
                  <div className="source-image-box"><div className="source-head"><div><strong>{ui.videoSourceVideo}</strong><small>{videoSourceVideo ? videoSourceVideo.split(/[\\/]/).pop() : ui.mediaNotSelected}</small></div>{videoSourceVideo && <button className="text-button danger-text" onClick={() => setVideoSourceVideo("")}>{ui.mediaRemove}</button>}</div><button className="drop-source" onClick={async () => { const paths = await choosePaths(["mp4","webm","mov","mkv","avi","gif"], false); if (paths[0]) { setVideoSourceVideo(paths[0]); setVideoSourceImage(""); } }}><Icon name="video"/><span>{videoSourceVideo ? ui.videoReplaceFile : ui.videoChooseFile}</span></button></div>
                </div>}
                {videoMode !== "generate" && <div className="inline-note"><Icon name="info"/> {ui.videoSelectSingleSourceHelp} {"{{ASKOZERO_VIDEO_FILENAME}}"}. {ui.videoInputCompatibilityHelp}</div>}
                <div className="field-label">{ui.promptLabel}</div><textarea className="large-textarea" aria-label={ui.promptLabel} value={videoPrompt} onChange={(event) => setVideoPrompt(event.target.value)} aria-description={ui.videoPrompt} rows={5}/>
                <div className="video-params-grid">
                  <label><span>{ui.mediaWidthPx} <i className="help-dot" title={ui.videoWidthTooltip}>?</i></span><NumberField min={1} step={1} value={config.video.width} onChange={(value) => updateVideoSettings({width:Math.max(1, Math.trunc(value))})}/></label>
                  <label><span>{ui.mediaHeightPx} <i className="help-dot" title={ui.videoHeightTooltip}>?</i></span><NumberField min={1} step={1} value={config.video.height} onChange={(value) => updateVideoSettings({height:Math.max(1, Math.trunc(value))})}/></label>
                  <label><span>{ui.videoFramesLabel} <i className="help-dot" title={ui.videoFramesTooltip}>?</i></span><NumberField min={1} step={1} value={config.video.frames} onChange={(value) => updateVideoSettings({frames:Math.max(1, Math.trunc(value))})}/></label>
                  <label><span>{ui.videoFpsLabel} <i className="help-dot" title={ui.videoFpsTooltip}>?</i></span><NumberField min={1} step={1} value={config.video.fps} onChange={(value) => updateVideoSettings({fps:Math.max(1, Math.trunc(value))})}/></label>
                  <label><span>{ui.videoStepsLabel} <i className="help-dot" title={ui.videoStepsTooltip}>?</i></span><NumberField min={1} step={1} value={config.video.steps} onChange={(value) => updateVideoSettings({steps:Math.max(1, Math.trunc(value))})}/></label>
                  <label><span>{ui.trainingSeedLabel} <i className="help-dot" title={ui.videoSeedTooltip}>?</i></span><NumberField step={1} value={config.video.seed} onChange={(value) => updateVideoSettings({seed:value})}/></label>
                </div>
                <div className="inline-note"><Icon name="shield"/> {ui.comfySourceFileHelp}</div>
                <button className="primary-button full-button" onClick={() => void startVideoGeneration()} disabled={Boolean(activeTaskId) || mediaStarting !== null}>{mediaStarting === "video" ? <><span className="button-spinner"/> {ui.videoPreparing}</> : <><Icon name="video"/> {ui.videoStartGeneration}</>}</button>
                <button className="text-button" onClick={() => setSection("settings")}>{ui.videoConfigure} <Icon name="arrow" size={13}/></button>
              </div>
              <div className="panel studio-results"><div className="panel-title"><div><strong>{ui.videoTab}</strong><small>{generatedVideos.length} {ui.videoFilesInSession}</small></div><button className="icon-button" title={ui.openFolder} onClick={() => void invoke<string>("open_generated_media_folder", { mediaKind: "video" }).then((path) => notify(formatAppMessage(ui.mediaOutputFolderNotice, { path }))).catch((error) => notify(formatAppMessage(ui.mediaOutputFolderOpenFailed, { error: getBackendErrorMessage(error, configRef.current.language) }), "error"))}><Icon name="folder"/></button></div>
                {activeTaskId && taskTypeByIdRef.current[activeTaskId] === "video_generation" && <div className="task-progress-card"><div className="progress-meta"><span><i className="live-dot"/> {workerUi.videoBeingCreated}</span><strong>{Math.round(taskProgress[activeTaskId] ?? 0)}%</strong></div><div className="progress-track"><i style={{width:`${taskProgress[activeTaskId] ?? 0}%`}}/></div><button className="text-button danger-text" onClick={() => void stopTask(activeTaskId)}>{workerUi.stopTask}</button></div>}
                {generatedVideos.length > 0 && <div className="media-bulk-actions"><button className="secondary-button compact" onClick={() => void manageGeneratedFiles(generatedVideos.map((item) => item.path),"video","copy")}><Icon name="external" size={13}/> {ui.saveAll}</button><button className="secondary-button compact danger-text" onClick={() => void manageGeneratedFiles(generatedVideos.map((item) => item.path),"video","delete")}><Icon name="trash" size={13}/> {ui.deleteAll}</button></div>}
                {generatedVideos.length === 0 ? <div className="empty-results"><div className="empty-image-icon"><Icon name="video" size={30}/></div><strong>{ui.videoEmptyResults}</strong><span>{ui.videoWorkflowRequirement}</span></div> : <div className="generated-grid">{generatedVideos.map((item) => <div className="generated-item video-result-item" key={item.path}>{item.url ? <div className="generated-video-preview-wrap"><video className="generated-video-player" src={item.url} controls playsInline preload="metadata"/><button type="button" className="generated-video-open" title={ui.mediaOpenPreview} aria-label={`${ui.mediaOpenPreview}: ${item.path.split(/[\\/]/).pop()}`} onClick={() => setMediaViewer({ kind: "video", path: item.path, url: item.url! })}><Icon name="external" size={14}/></button></div> : <div className="image-placeholder"><Icon name="video" size={30}/><span>{ui.videoPreviewPreparing}</span></div>}<div className="generated-meta"><span>{item.path.split(/[\\/]/).pop()}</span><button title={ui.openFile} onClick={() => void invoke("open_in_file_manager", {path:item.path})}><Icon name="external" size={14}/></button><button title={ui.saveCopy} onClick={() => void manageGeneratedFiles([item.path],"video","copy")}><Icon name="external" size={14}/></button><button title={ui.deleteResult} onClick={() => void manageGeneratedFiles([item.path],"video","delete")}><Icon name="trash" size={14}/></button><button title={ui.addToDataset} onClick={() => void addToDataset(item.path,"video")}><Icon name="database" size={14}/></button></div></div>)}</div>}
                <div className="engine-config-mini"><div><span>{ui.videoServerLabel}</span><strong>{config.video.baseUrl || ui.mediaNotSpecified}</strong></div><div><span>{ui.workflowLabel}</span><strong>{videoMode === "generate" ? config.video.workflowGeneratePath : videoMode === "edit" ? config.video.workflowEditPath : config.video.workflowReferencePath ? config.video.workflowReferencePath : ui.mediaNotSpecified}</strong></div></div>
              </div>
            </div>}
          </section>}

          {section === "voice" && <section className="page-section voice-page">
            <div className="page-heading"><div><div className="eyebrow">{ui.voiceWorkspaceLabel}</div><h1>{ui.voiceStudioTitle}</h1><p>{ui.voiceStudioDescription}</p></div><span className="engine-pill"><i/> {ui.localTools}</span></div>
            <div className="voice-overview panel"><div className="voice-overview-mark"><Icon name="wave" size={26}/></div><div><strong>{ui.voiceToolsOverview}</strong><p>{ui.voiceOverviewDescription}</p><div className="voice-overview-actions"><button className="secondary-button compact" onClick={() => setSection("models")}><Icon name="search" size={14}/> {ui.voiceSearchInModelHub}</button><button className="secondary-button compact" onClick={() => openSettingsTarget("voice-engine-settings")}><Icon name="settings" size={14}/> {ui.configureEngine}</button><button className="secondary-button compact" onClick={() => void invoke<string>("open_voice_models_folder", { engine: "all" }).then((path) => notify(formatAppMessage(ui.voiceFolderPathNotice, { path }))).catch((error) => notify(`${ui.voiceModelsFolderOpenFailed} ${getBackendErrorMessage(error, configRef.current.language)}`, "error"))}><Icon name="folder" size={14}/> {ui.voiceModelsFolder}</button></div><small className="voice-discovery-note">{ui.voiceInputSettingsDescription}</small></div></div>
            <div className="voice-section-label"><div><strong>{ui.speechSynthesis}</strong><small>{ui.speechToAudio}</small></div><span>{ui.voiceCurrentTtsEngine}</span></div>
            <div className="panel voice-tool-card voice-tts-panel"><div className="voice-tool-icon"><Icon name="audio" size={23}/></div><div className="voice-tool-copy"><strong>{ui.voiceTextTitle}</strong><p>{ui.voiceTtsEngineDescription}</p><textarea aria-label={ui.voiceTextTitle} value={ttsText} onChange={(event) => { ttsSampleActiveRef.current = false; setTtsText(event.target.value); }} rows={4} aria-description={ui.audioPrompt}/><div className="voice-tts-actions"><button className="primary-button" disabled={ttsBusy || !ttsText.trim()} onClick={() => void synthesizeText()}>{ttsBusy ? <><span className="button-spinner"/> {ui.voiceTtsGenerating}</> : <><Icon name="headphones"/> {ui.voiceTtsSpeak}</>}</button><button className="secondary-button" onClick={() => openSettingsTarget("voice-engine-settings")}>{ui.configureEngine}</button></div>{ttsAudioUrl && <><audio className="tts-audio-player" controls src={ttsAudioUrl}/><small className="voice-tool-state">{ui.voiceTtsPlaybackNotice}</small></>}</div></div>
            <div className="voice-section-label"><div><strong>{ui.otherTools}</strong><small>{ui.availableAndPlanned}</small></div></div>
            <div className="voice-tools-grid">
              <article className="panel voice-tool-card voice-assistant-card"><div className="voice-tool-icon"><Icon name="headphones" size={23}/></div><div className="voice-tool-copy"><strong>{ui.voiceAssistantPtt}</strong><p>{ui.voiceAssistantInstructions}</p><div className="voice-assistant-actions"><button className={voiceRecording && voiceAssistantMode ? "secondary-button danger-text" : "primary-button"} disabled={voiceProcessing || chatBusy || (voiceRecording && !voiceAssistantMode)} onClick={() => void startVoiceAssistant()}>{voiceProcessing && voiceAssistantMode ? <><span className="button-spinner"/> {ui.processingRequest}</> : voiceRecording && voiceAssistantMode ? <><Icon name="send"/> {ui.finishAndSend}</> : <><Icon name="mic"/> {ui.startVoiceRequest}</>}</button><span className="voice-tool-state">{voiceRecording && voiceAssistantMode ? formatAppMessage(ui.voiceRecordingDuration, { seconds: voiceDuration }) : voiceProcessing && voiceAssistantMode ? ui.voiceAssistantProcessing : activeProfile ? formatAppMessage(ui.voiceChatModelActive, { model: activeProfile.name }) : ui.selectChatConnection}</span></div><small className="helper-note">{ui.voiceAssistantPrivacy}</small></div></article>
              <article className="panel voice-tool-card"><div className="voice-tool-icon"><Icon name="music" size={23}/></div><div className="voice-tool-copy"><strong>{ui.audioProviderAceStep}</strong><p>{ui.audioEngineHelp}</p><span className="voice-tool-state">{ui.audioProviderWorkflow}</span></div></article>
              <article className="panel voice-tool-card"><div className="voice-tool-icon"><Icon name="brain" size={23}/></div><div className="voice-tool-copy"><strong>{ui.voiceTraining}</strong><p>{ui.audioTrainingDescription}</p><span className="voice-tool-state">{ui.notImplemented}</span></div><span className="planned-badge">{ui.notImplemented}</span></article>
            </div>
            <div className="voice-section-label"><div><strong>{ui.musicGeneration}</strong><small>{ui.audioEngineHelp}</small></div><span>{ui.audioProviderLabel}</span></div>
            <div className="panel music-generator-panel audio-generation-panel">
              <div className="panel-title"><div><strong>{ui.generationParameters}</strong><small>{ui.musicModelsNotIncluded}</small></div><button className="icon-button" title={ui.openFolder} onClick={() => void invoke<string>("open_generated_media_folder", { mediaKind: "audio" }).then((path) => notify(formatAppMessage(ui.voiceFolderPathNotice, { path }))).catch((error) => notify(`${ui.voiceAudioFolderOpenFailed} ${getBackendErrorMessage(error, configRef.current.language)}`, "error"))}><Icon name="folder"/></button></div>
              <div className="audio-generation-fields">
                <label className="field-block"><span>{ui.audioProviderLabel}</span><select className="select-control" value={config.audio.providerId} onChange={(event) => updateConfig({audio:{...config.audio,providerId:event.target.value,baseUrl:!config.audio.baseUrl.trim() && event.target.value === "ace_step_api" ? "http://127.0.0.1:8001" : config.audio.baseUrl}})}><option value="ace_step_api">{ui.audioProviderAceStep}</option><option value="workflow_api">{ui.audioProviderWorkflow}</option></select></label>
                <div className="settings-grid"><label><span>{ui.audioEndpointLabel}</span><input value={config.audio.baseUrl || (config.audio.providerId === "ace_step_api" ? "http://127.0.0.1:8001" : "")} onChange={(event) => updateConfig({audio:{...config.audio,baseUrl:event.target.value}})}/></label><label><span>{ui.voiceApiKeyEnvironmentLabel}</span><input value={config.audio.apiKeyEnv} onChange={(event) => updateConfig({audio:{...config.audio,apiKeyEnv:event.target.value}})} placeholder="ACESTEP_API_KEY"/></label></div>
                {config.audio.providerId === "ace_step_api" ? <>
                  <div className="inline-note"><Icon name="info"/> {ui.audioEngineHelp}</div>
                  <div className="settings-grid"><div className="path-field"><label>{ui.audioModelLabel}<input value={config.audio.model} onChange={(event) => updateConfig({audio:{...config.audio,model:event.target.value}})}/></label><button className="secondary-button" type="button" title={locale.actions.browse} onClick={async () => { const path = await chooseDirectory(); if (path) updateConfig({audio:{...config.audio,model:path}}); }}>{locale.actions.browse}</button></div><label><span>{ui.audioTaskTypeLabel}</span><select className="select-control" value={audioTaskType} onChange={(event) => setAudioTaskType(event.target.value)}><option value="text2music">{ui.audioTaskText2Music}</option><option value="cover">{ui.audioTaskCover}</option><option value="repaint">{ui.audioTaskRepaint}</option><option value="lego">{ui.audioTaskLego}</option><option value="extract">{ui.audioTaskExtract}</option><option value="complete">{ui.audioTaskComplete}</option></select></label></div>
                  <div className="path-field"><label>{ui.audioEngineRootLabel}<input value={config.audio.engineRoot} onChange={(event) => updateConfig({audio:{...config.audio,engineRoot:event.target.value}})}/></label><button className="secondary-button" type="button" onClick={async () => { const path = await chooseDirectory(); if (path) updateConfig({audio:{...config.audio,engineRoot:path}}); }}>{locale.actions.browse}</button></div>
                  <div className="path-field"><label>{ui.audioPythonLabel}<input value={config.audio.pythonExecutable} onChange={(event) => updateConfig({audio:{...config.audio,pythonExecutable:event.target.value}})}/></label><button className="secondary-button" type="button" onClick={async () => { const paths = await choosePaths(undefined, false); if (paths[0]) updateConfig({audio:{...config.audio,pythonExecutable:paths[0]}}); }}>{locale.actions.browse}</button></div>
                  <div className="settings-grid"><div className="path-field"><label>{ui.audioLmModelLabel}<input value={config.audio.lmModel} onChange={(event) => updateConfig({audio:{...config.audio,lmModel:event.target.value}})}/></label><button className="secondary-button" type="button" title={locale.actions.browse} onClick={async () => { const path = await chooseDirectory(); if (path) updateConfig({audio:{...config.audio,lmModel:path}}); }}>{locale.actions.browse}</button></div><label className="toggle-row"><input type="checkbox" checked={config.audio.autoStart} onChange={(event) => updateConfig({audio:{...config.audio,autoStart:event.target.checked}})}/><span><strong>{ui.audioAutoStartLabel}</strong><small>{ui.audioAutoStartHelp}</small></span></label></div>
                  {audioTaskType !== "text2music" && <div className="path-field"><label>{ui.audioSourceAudioLabel}<input value={audioSourcePath} readOnly placeholder={ui.audioSourceRequired}/></label><button className="secondary-button" type="button" onClick={async () => { const paths = await choosePaths(["wav","mp3","flac","ogg","opus","m4a","aac"], false); if (paths[0]) setAudioSourcePath(paths[0]); }}>{locale.actions.browse}</button></div>}
                  {audioTaskType === "cover" && <div className="path-field"><label>{ui.audioReferenceAudioLabel}<input value={audioReferencePath} readOnly placeholder={ui.audioReferenceAudioLabel}/></label><button className="secondary-button" type="button" onClick={async () => { const paths = await choosePaths(["wav","mp3","flac","ogg","opus","m4a","aac"], false); if (paths[0]) setAudioReferencePath(paths[0]); }}>{locale.actions.browse}</button></div>}
                  {(audioTaskType === "extract" || audioTaskType === "lego") && <label className="field-block"><span>{ui.audioTrackNameLabel}</span><input value={audioTrackName} onChange={(event) => setAudioTrackName(event.target.value)} placeholder={ui.audioTrackNamePlaceholder}/></label>}
                  {audioTaskType === "complete" && <label className="field-block"><span>{ui.audioTrackClassesLabel}</span><input value={audioTrackClasses} onChange={(event) => setAudioTrackClasses(event.target.value)} placeholder={ui.audioTrackClassesPlaceholder}/></label>}
                  {["extract", "lego", "complete"].includes(audioTaskType) && <div className="inline-note"><Icon name="info"/> {ui.audioBaseModelTaskNote}</div>}
                  <label className="field-block"><span>{ui.audioLyricsLabel}</span><textarea rows={3} value={audioLyrics} onChange={(event) => setAudioLyrics(event.target.value)} placeholder={ui.audioLyricsLabel}/></label>
                  <div className="settings-grid audio-numeric-grid"><label><span>{ui.audioDurationLabel}</span><NumberField min={10} max={600} step={1} value={audioDuration} onChange={(value) => setAudioDuration(Math.max(10,Math.min(600,Math.trunc(value))))}/></label><label><span>{ui.audioBpmLabel}</span><NumberField min={0} max={300} step={1} value={audioBpm} onChange={(value) => setAudioBpm(Math.max(0,Math.min(300,Math.trunc(value))))}/></label><label><span>{ui.audioInferenceStepsLabel}</span><NumberField min={1} max={200} step={1} value={audioInferenceSteps} onChange={(value) => setAudioInferenceSteps(Math.max(1,Math.min(200,Math.trunc(value))))}/></label><label><span>{ui.audioFormatLabel}</span><select className="select-control" value={audioFormat} onChange={(event) => setAudioFormat(event.target.value)}><option value="wav">WAV</option><option value="flac">FLAC</option><option value="mp3">MP3</option><option value="opus">Opus</option><option value="aac">AAC</option><option value="wav32">WAV 32-bit</option></select></label></div>
                  {(audioTaskType === "text2music" || audioTaskType === "lego" || audioTaskType === "complete") && <label className="toggle-row"><input type="checkbox" checked={audioThinking} onChange={(event) => setAudioThinking(event.target.checked)}/><span><strong>{ui.audioThinkingLabel}</strong></span></label>}
                  {audioTaskType === "repaint" && <div className="settings-grid audio-numeric-grid"><label><span>{ui.audioRepaintStartLabel}</span><NumberField min={0} max={600} step={0.5} value={audioRepaintingStart} onChange={(value) => setAudioRepaintingStart(Math.max(0,Math.min(600,value)))}/></label><label><span>{ui.audioRepaintEndLabel}</span><NumberField min={-1} max={600} step={0.5} value={audioRepaintingEnd} onChange={(value) => setAudioRepaintingEnd(Math.max(-1,Math.min(600,value)))}/></label></div>}
                  {audioTaskType === "cover" && <label className="field-block"><span>{ui.audioCoverStrengthLabel} <b>{audioCoverStrength.toFixed(2)}</b></span><input type="range" min="0" max="1" step="0.05" value={audioCoverStrength} onChange={(event) => setAudioCoverStrength(Number(event.target.value))}/></label>}
                </> : <>
                  <div className="inline-note"><Icon name="info"/> {ui.voiceComfyAdapterNote}</div>
                  <div className="path-field"><label>{ui.voiceAudioWorkflowLabel}<input value={config.audio.workflowPath} onChange={(event) => updateConfig({audio:{...config.audio,workflowPath:event.target.value}})} aria-description={ui.voiceAudioWorkflowPlaceholder}/></label><button className="secondary-button" onClick={async () => { const paths = await choosePaths(["json"], false); if (paths[0]) updateConfig({audio:{...config.audio,workflowPath:paths[0]}}); }}>{locale.actions.browse}</button></div>
                  <label className="field-block"><span>{ui.audioDurationLabel}</span><NumberField min={1} max={600} step={1} value={audioDuration} onChange={(value) => setAudioDuration(Math.max(1,Math.min(600,Math.trunc(value))))}/></label>
                </>}
                <label className="field-block"><span>{ui.musicDescription}</span><textarea rows={3} value={musicPrompt} onChange={(event) => setMusicPrompt(event.target.value)} aria-description={ui.musicPrompt}/></label>
                <div className="path-field"><label>{ui.voiceOutputFolderLabel}<input value={config.audio.outputDir} onChange={(event) => updateConfig({audio:{...config.audio,outputDir:event.target.value}})} aria-description={ui.voiceOutputFolderPlaceholder}/></label><button className="secondary-button" onClick={async () => { const path = await chooseDirectory(); if (path) updateConfig({audio:{...config.audio,outputDir:path}}); }}>{locale.actions.browse}</button></div>
                <label className="toggle-row"><input type="checkbox" checked={config.audio.allowInsecureHttp} onChange={(event) => updateConfig({audio:{...config.audio,allowInsecureHttp:event.target.checked}})}/><span><strong>{ui.allowRemoteHttp}</strong><small>{ui.httpSecurityWarning}</small></span></label>
              </div>
              <button className="primary-button music-generate-button" disabled={musicBusy || Boolean(activeTaskId) || !musicPrompt.trim() || (config.audio.providerId === "ace_step_api" && audioTaskType !== "text2music" && !audioSourcePath.trim())} onClick={() => void startMusicGeneration()}>{musicBusy ? <><span className="button-spinner"/> {ui.voiceSending}</> : <><Icon name="music"/> {audioTaskType === "text2music" || config.audio.providerId !== "ace_step_api" ? ui.createMusic : ui.audioTaskTypeLabel}</>}</button>
              {generatedAudio.length > 0 && <><div className="media-bulk-actions"><button className="secondary-button compact" onClick={() => void manageGeneratedFiles(generatedAudio.map((item) => item.path),"audio","copy")}><Icon name="external" size={13}/> {ui.saveAll}</button><button className="secondary-button compact danger-text" onClick={() => void manageGeneratedFiles(generatedAudio.map((item) => item.path),"audio","delete")}><Icon name="trash" size={13}/> {ui.deleteAll}</button></div><div className="generated-audio-list"><strong>{ui.generatedAudioFiles}</strong>{generatedAudio.map((item) => <div className="generated-audio-item" key={item.path}><span>{item.path.split(/[\\/]/).pop()}</span><audio controls preload="metadata" src={item.url}/><button className="icon-button" title={ui.openFile} onClick={() => void invoke("open_in_file_manager",{path:item.path})}><Icon name="external" size={14}/></button><button className="icon-button" title={ui.saveCopy} onClick={() => void manageGeneratedFiles([item.path],"audio","copy")}><Icon name="external" size={14}/></button><button className="icon-button" title={ui.deleteResult} onClick={() => void manageGeneratedFiles([item.path],"audio","delete")}><Icon name="trash" size={14}/></button><button className="icon-button" title={ui.addToDataset} onClick={() => void addToDataset(item.path,"audio")}><Icon name="database" size={14}/></button></div>)}</div></>}
              <div className="workflow-guidance"><p>{ui.voiceWorkflowInputHelp}</p><p>{ui.voiceWorkflowOutputHelp}</p></div>
            </div>
          </section>}

          {section === "training" && <section className="page-section training-page">
            <div className="page-heading"><div><div className="eyebrow">{ui.modelDevelopmentEyebrow}</div><h1>{ui.trainingTitle}</h1><p>{ui.trainingDescription}</p></div><span className={`status-badge ${trainingTaskActive ? "running" : ""}`}><i/>{trainingStatusLabel}</span></div>
            <div className="training-layout">
              <div className="training-main">
                <div className="panel training-step-panel">
                  <div className="panel-title"><div><strong>{ui.trainingBaseModelHeading}</strong></div><Icon name="brain"/></div>
                  <div className="path-field training-model-path-field"><label><span>{ui.trainingModelIdLabel} <i className="help-dot" title={ui.tipBaseModel}>?</i></span><input value={config.training.baseModel} onChange={(event) => updateTrainingSettings({baseModel:event.target.value})} title={ui.trainingModelIdPlaceholder} aria-description={ui.trainingBaseModelHelp}/></label><button type="button" className="secondary-button" disabled={Boolean(trainingPickerBusy)} onClick={() => void chooseTrainingModelFolder()}>{trainingPickerBusy === "model_folder" ? <><span className="button-spinner"/> {locale.actions.checking}</> : ui.trainingChooseModelFolder}</button></div>
                  <small className="training-field-help">{ui.trainingBaseModelHelp}</small>
                  {trainingCapabilities?.engine?.model && <div className={`training-model-detection ${trainingCapabilities.engine.model.valid ? "is-valid" : "is-invalid"}`}><Icon name={trainingCapabilities.engine.model.valid ? "check" : "warning"} size={15}/><div><strong>{trainingCapabilities.engine.model.valid ? ui.trainingModelDetected : ui.trainingModelNotDetected}</strong><small>{trainingCapabilities.engine.model.valid ? [trainingCapabilities.engine.model.modelType, ...(trainingCapabilities.engine.model.architectures ?? []), trainingCapabilities.engine.model.format].filter(Boolean).join(" · ") : trainingCapabilities.engine.model.error || ui.trainingModelNotDetected}</small></div></div>}
                  <label className="field-block"><span>{ui.trainingDisplayNameLabel}</span><input value={config.training.displayName} onChange={(event) => updateTrainingSettings({displayName:event.target.value})} aria-description={ui.trainingDisplayNamePlaceholder}/><small>{ui.trainingDisplayNameNote}</small></label>
                  <div className="info-row"><Icon name="shield" size={16}/><span>{ui.trainingLoraCompatibility}</span></div>
                </div>
                <div className="panel training-step-panel">
                  <div className="panel-title"><div><strong>{ui.trainingMethodHeading} <i className="help-dot" title={ui.tipLearningMethod}>?</i></strong><small>{ui.trainingMethodHelp}</small></div><Icon name="training"/></div>
                  <div className="method-cards">
                    <button className={`method-card ${config.training.method === "LoRA" ? "selected" : ""}`} onClick={() => updateTrainingSettings({method:"LoRA"})}><span className="method-check"><Icon name="check" size={13}/></span><strong>{ui.trainingAdapterMethodLabel}</strong><p>{ui.trainingLoraDescription}</p><small className="method-state ready">{ui.trainingBaseMethod}</small></button>
                    <button className={`method-card ${config.training.method === "QLoRA" ? "selected" : ""}`} disabled={trainingCapabilities?.engine?.kind === "native" || Boolean(trainingCapabilities?.engine && trainingCapabilities.qlora !== true)} onClick={() => updateTrainingSettings({method:"QLoRA"})}><span className="method-check"><Icon name="check" size={13}/></span><strong>{ui.trainingQuantizedAdapterMethodLabel}</strong><p>{ui.trainingQloraDescription}</p><small className={`method-state ${trainingCapabilities?.qlora ? "ready" : "unknown"}`}>{trainingCapabilities ? trainingCapabilities.qlora ? ui.trainingSupportedByScript : ui.trainingSupportNotDetected : ui.trainingSupportCheckRequired}</small></button>
                    {(trainingCapabilities?.methodChoices ?? []).filter((choice) => !["lora","qlora"].includes(choice.toLowerCase())).map((method) => <button key={method} className={`method-card ${config.training.method.toLowerCase() === method.toLowerCase() ? "selected" : ""}`} onClick={() => updateTrainingSettings({method})}><span className="method-check"><Icon name="check" size={13}/></span><strong>{method}</strong><p>{ui.trainingMethodDeclaredHelp}</p><small className="method-state ready">{ui.trainingDetectedInScript} · {ui.trainingRuntimeNotVerified}</small></button>)}
                  </div>
                  <div className="optimizer-settings-row"><label className="field-block"><span>{ui.trainingOptimizerLabel}</span><select value={config.training.optimizer} onChange={(event) => updateTrainingSettings({optimizer:event.target.value})}><option value="auto">{ui.trainingOptimizerDefault}</option>{(trainingCapabilities?.optimizerChoices ?? []).map((choice) => <option value={choice} key={choice}>{choice}</option>)}</select></label><small>{trainingCapabilities?.optimizerChoices?.length ? ui.trainingOptimizerScriptOptions : ui.trainingOptimizerDiscoveryHint}</small></div>
                  <details className="planned-methods-panel"><summary>{ui.trainingOtherMethodsTitle}</summary><p>{ui.trainingMethodsNotAvailable}</p><div className="planned-methods-grid">
                    <div><strong>{ui.adapterBasedLabel}</strong><small>{ui.trainingAdapterDescription}</small><em>{ui.trainingPlanned}</em></div>
                    <div><strong>BitFit</strong><small>{ui.trainingBitfitDescription}</small><em>{ui.trainingPlanned}</em></div>
                    <div><strong>Prompt / Prefix Tuning</strong><small>{ui.trainingPromptTuningDescription}</small><em>{ui.trainingPlanned}</em></div>
                    <div><strong>DoRA</strong><small>{ui.trainingDoraDescription}</small><em>{ui.trainingPlanned}</em></div>
                    <div><strong>GaLore</strong><small>{ui.trainingGaloreDescription}</small><em>{ui.trainingGaloreRuntimeNote}</em></div>
                    <div><strong>Full Fine-Tuning</strong><small>{ui.trainingFullFineTuneDescription}</small><em>{ui.trainingPlanned}</em></div>
                  </div></details>
                </div>
                <div className="panel training-step-panel">
                  <div className="panel-title"><div><strong>{ui.dataset} / {ui.trainingScript} <i className="help-dot" title={ui.tipDatasetRole}>?</i></strong><small>{ui.datasetDescription}</small></div><Icon name="database"/></div>
                  <div className="training-source-fields">
                    <div className="training-source-field"><label htmlFor="training-external-script">{ui.trainingScript}</label><div className="path-field"><input id="training-external-script" title={ui.trainingPipelinePathTooltip} value={config.training.pipelinePath} onChange={(event) => updateTrainingSettings({pipelinePath:event.target.value})} aria-description={ui.trainingNativeEngineNote}/><button type="button" className="secondary-button" disabled={Boolean(trainingPickerBusy)} onClick={() => void chooseTrainingScript()}>{trainingPickerBusy === "training_script" ? <><span className="button-spinner"/> {locale.actions.checking}</> : ui.trainingChooseScript}</button></div><small>{ui.trainingScriptOptionalHelp}</small></div>
                    <div className="training-source-field"><label htmlFor="training-dataset-file">{ui.trainingDatasetFileLabel}</label><div className="path-field"><input id="training-dataset-file" value={config.training.datasetPath} onChange={(event) => { setTrainingDemoDatasetInfo(null); updateTrainingSettings({datasetPath:event.target.value}); }} aria-description={ui.trainingDatasetPathNote}/><button type="button" className="secondary-button" disabled={Boolean(trainingPickerBusy)} title={ui.trainingDatasetPathNote} onClick={() => void chooseTrainingDataset()}>{trainingPickerBusy === "dataset" ? <><span className="button-spinner"/> {locale.actions.checking}</> : ui.trainingChooseDataset}</button></div><small>{ui.trainingDatasetPathNote}</small></div>
                  </div>
                  <div className="training-discovery-tools">
                    <button className="secondary-button" type="button" disabled={trainingDiscoveryBusy || Boolean(trainingPickerBusy)} onClick={() => void discoverTrainingResources()}>{trainingDiscoveryBusy ? <><span className="button-spinner"/> {locale.actions.searching}</> : <><Icon name="search" size={15}/> {locale.actions.search}</>}</button>
                    <small>{ui.trainingBaseModelHelp}</small>
                    {trainingDiscoveryStats && <small>{trainingDiscoveryStats.root} · {trainingDiscoveryStats.scannedDirectories}{trainingDiscoveryStats.reachedLimit ? " · …" : ""}</small>}
                    {trainingDiscoveryItems.length > 0 && <div className="training-discovery-results">{trainingDiscoveryItems.map((item) => <div className="training-discovery-item" key={`${item.kind}:${item.path}`}><div><strong>{item.kind === "model" ? ui.trainingModelIdLabel : ui.trainingDatasetFileLabel}: {item.name}</strong><code dir="ltr">{item.path}</code></div><button className="secondary-button compact" type="button" onClick={() => void applyTrainingDiscoveryItem(item)}>{locale.actions.apply}</button></div>)}</div>}
                  </div>
                  <div className="training-validation-panel">
                    <div className="training-validation-actions">
                      <button className="secondary-button" disabled={pipelineChecking} onClick={() => void inspectPipeline()}>{pipelineChecking ? <><span className="button-spinner"/> {locale.actions.checking}</> : <><Icon name="refresh" size={15}/> {ui.checkCompatibility}</>}</button>
                      <div className="training-demo-dataset-tools">
                        <label className="training-demo-dataset-count"><span>{ui.trainingDemoDatasetCount}</span><NumberField className="training-demo-dataset-count-input" min={1} max={128} step={1} value={trainingDemoDatasetCount} onChange={(value) => setTrainingDemoDatasetCount(Math.max(1, Math.min(128, Math.trunc(value))))} ariaLabel={ui.trainingDemoDatasetCount}/></label>
                        <button className="secondary-button" disabled={trainingTaskActive || trainingDemoDatasetCreating} onClick={() => void createTrainingDemoDataset()}>{trainingDemoDatasetCreating ? <><span className="button-spinner"/> {locale.actions.checking}</> : <><Icon name="plus" size={14}/> {ui.trainingCreateDemoDataset}</>}</button>
                      </div>
                    </div>
                    <div className="training-validation-status" role="status" aria-live="polite"><span className={trainingCapabilities?.engine?.ready ? "positive-text" : "muted-text"}>{trainingCapabilities?.engine ? `${trainingCapabilities.engine.name ?? "Engine"} · ${trainingCapabilities.engine.ready ? ui.trainingStatusReady : trainingCapabilities.engine.kind === "native" && trainingCapabilities.engine.model?.valid && trainingCapabilities.engine.environment?.available && !config.training.datasetPath.trim() ? ui.trainingNeedsDataset : trainingCapabilities.engine.kind === "native" && config.training.datasetPath.trim() && trainingCapabilities.engine.dataset?.valid === false ? ui.trainingDatasetInvalid : trainingCapabilities.engine.model?.valid && !trainingCapabilities.engine.environment?.available ? ui.trainingPythonEnvironmentMissing : ui.trainingSupportNotDetected}${trainingCapabilities.engine.device ? ` · ${trainingCapabilities.engine.device === "cpu" ? ui.runtimeCpu : ui.runtimeGpu}` : ""}` : ui.trainingEngineNotChecked}</span></div>
                  </div>
                  {trainingCapabilities?.engine?.environment && <div className={`info-row ${trainingCapabilities.engine.environment.available ? "positive-text" : "muted-text"}`}><Icon name="terminal" size={15}/><span>{trainingCapabilities.engine.environment.path || ui.runtimeUnavailable}{trainingCapabilities.engine.environment.version ? ` · Python ${trainingCapabilities.engine.environment.version}` : ""} · {trainingCapabilities.engine.environment.available ? ui.trainingStatusReady : ui.trainingPythonEnvironmentMissing}{trainingCapabilities.engine.environment.error ? ` · ${trainingCapabilities.engine.environment.error}` : ""}</span></div>}
                  {trainingCapabilities?.engine?.dataset && config.training.datasetPath && <div className="info-row"><Icon name="database" size={15}/><span>{trainingCapabilities.engine.dataset.valid ? `${trainingCapabilities.engine.dataset.examples ?? 0} · ${trainingCapabilities.engine.dataset.format ?? "JSONL"}` : ui.trainingDatasetInvalid}</span></div>}
                  {trainingDemoDatasetInfo && <div className="info-row positive-text" role="status" aria-live="polite"><Icon name="database" size={15}/><span>{formatAppMessage(ui.trainingDemoDatasetReady, { count: trainingDemoDatasetInfo.examples, format: trainingDemoDatasetInfo.format.toLowerCase() })}</span></div>}
                  <div className="info-row"><Icon name="info" size={16}/><span>{ui.trainingNativeEngineNote}</span></div>
                </div>
                <div className="panel training-step-panel">
                  <div className="panel-title"><div><strong>{ui.trainingSettings}</strong><small>{ui.trainingSettingsNote}</small></div><Icon name="settings"/></div>
                  <div className="settings-grid">
                    <label><span>{ui.trainingEpochsLabel} <i className="help-dot" title={ui.tipEpochs}>?</i></span><NumberField min={1} max={50} step={1} value={config.training.epochs} onChange={(value) => updateTrainingSettings({epochs:Math.max(1, Math.min(50, Math.trunc(value)))})}/><small>{ui.trainingEpochsHelp}</small></label>
                    <label><span>{ui.trainingBatchSizeLabel} <i className="help-dot" title={ui.tipBatchSize}>?</i></span><NumberField min={1} max={8} step={1} value={config.training.batchSize} onChange={(value) => updateTrainingSettings({batchSize:Math.max(1, Math.min(8, Math.trunc(value)))})}/><small>{ui.trainingBatchSizeHelp}</small></label>
                    <label><span>{ui.trainingGradAccumLabel} <i className="help-dot" title={ui.tipGradientAccumulation}>?</i></span><NumberField min={1} max={128} step={1} value={config.training.gradAccum} onChange={(value) => updateTrainingSettings({gradAccum:Math.max(1, Math.min(128, Math.trunc(value)))})}/><small>{ui.trainingGradAccumHelp}</small></label>
                    <label><span>{ui.trainingMaxSequenceLabel} <i className="help-dot" title={ui.tipMaxSequence}>?</i></span><NumberField min={32} max={8192} step={1} value={config.training.maxSeqLen} onChange={(value) => updateTrainingSettings({maxSeqLen:Math.max(32, Math.min(8192, Math.trunc(value)))})}/><small>{ui.trainingMaxSequenceHelp}</small></label>
                    <label><span>{ui.trainingLearningRateLabel} <i className="help-dot" title={ui.tipLearningRate}>?</i></span><NumberField min={0.000001} max={0.01} step={0.00001} value={config.training.learningRate} onChange={(value) => updateTrainingSettings({learningRate:Math.max(0.000001, Math.min(0.01, value))})}/><small>{ui.trainingLearningRateHelp}</small></label>
                    <label><span>{ui.trainingMinimumExamplesLabel} <i className="help-dot" title={ui.trainingMinimumExamplesTooltip}>?</i></span><NumberField min={1} max={50000} step={1} value={config.training.minSamples} onChange={(value) => updateTrainingSettings({minSamples:Math.max(1, Math.min(50000, Math.trunc(value)))})}/><small>{ui.trainingStartThreshold}</small></label>
                    <label><span>{ui.trainingValidationRatioLabel} <i className="help-dot" title={ui.tipValidationSplit}>?</i></span><NumberField min={0} max={0.5} step={0.05} value={config.training.valRatio} onChange={(value) => updateTrainingSettings({valRatio:Math.max(0,Math.min(0.5,value))})}/><small>{ui.trainingValidationRatioHelp}</small></label>
                    <label><span>{ui.trainingSeedLabel} <i className="help-dot" title={ui.trainingSeedTooltip}>?</i></span><NumberField min={0} step={1} value={config.training.seed} onChange={(value) => updateTrainingSettings({seed:Math.max(0,Math.trunc(value))})}/><small>{ui.trainingSeedHelp}</small></label>
                  </div>
                  <label className="toggle-row"><input type="checkbox" checked={config.training.gradientCheckpointing} onChange={(e) => updateTrainingSettings({gradientCheckpointing:e.target.checked})}/><span><strong>{ui.trainingGradientCheckpointingLabel} <i className="help-dot" title={ui.trainingGradientCheckpointingTooltip}>?</i></strong><small>{ui.trainingGradientCheckpointingHelp}</small></span></label>
                  <section className="training-compute-panel" aria-labelledby="training-compute-title">
                    <div className="training-compute-heading"><div><strong id="training-compute-title">{ui.trainingComputeHeading}</strong><small>{ui.trainingComputeDescription}</small></div><i className="help-dot" title={ui.trainingComputeHybridNote}>?</i></div>
                    <label className="field-block"><span>{ui.trainingComputeDeviceLabel}</span><select value={selectedTrainingDevice} onChange={(event) => updateTrainingSettings({device:event.target.value,cpu:event.target.value === "cpu"})}>
                      <option value="auto">{ui.trainingComputeAuto}</option>
                      <option value="cpu">{ui.trainingComputeCpu}</option>
                      {trainingAcceleratorDevices.map((device) => {
                        const deviceBackend = device.backendId ?? trainingTorchBackend;
                        const devicePrefix = deviceBackend === "rocm_hip" ? "rocm_hip" : deviceBackend === "xpu" ? "xpu" : "cuda";
                        const deviceLabel = deviceBackend === "rocm_hip" ? "ROCm / HIP" : deviceBackend === "xpu" ? "Intel XPU" : deviceBackend === "cuda" ? "CUDA" : "PyTorch";
                        const deviceDescription = device.totalMemoryMb
                          ? formatAppMessage(ui.trainingComputeCudaDevice,{index:device.index,name:device.name,memory:device.totalMemoryMb})
                          : `${deviceLabel} ${device.index}: ${device.name}`;
                        return <option value={`${devicePrefix}:${device.index}`} key={`${devicePrefix}:${device.index}`}>{deviceDescription}</option>;
                      })}
                    </select></label>
                    <div className="training-compute-resource-grid">
                      <label><span>{ui.trainingCpuThreadsLabel} <i className="help-dot" title={ui.trainingCpuThreadsTooltip}>?</i></span><NumberField min={0} max={256} step={1} value={config.training.cpuThreads} onChange={(value) => updateTrainingSettings({cpuThreads:Math.max(0,Math.min(256,Math.trunc(value)))})}/></label>
                      <label><span>{ui.trainingGpuMemoryLabel} <i className="help-dot" title={ui.trainingGpuMemoryTooltip}>?</i></span><NumberField min={10} max={100} step={5} value={Math.round(config.training.gpuMemoryFraction * 100)} disabled={!trainingUsesAccelerator} onChange={(value) => updateTrainingSettings({gpuMemoryFraction:Math.max(0.1,Math.min(1,Math.trunc(value)/100))})}/></label>
                    </div>
                    {!trainingAcceleratorDevices.length && <small className="training-compute-no-gpu">{ui.trainingComputeNoAccelerator}</small>}
                    <small className="training-compute-hybrid-note">{ui.trainingComputeHybridNote}</small>
                  </section>
                  <label className="field-block"><span>{ui.trainingResumeCheckpointLabel} <i className="help-dot" title={ui.tipCheckpointResume}>?</i></span><input value={config.training.resumeCheckpoint} onChange={(e) => updateTrainingSettings({resumeCheckpoint:e.target.value})} aria-description={ui.trainingResumeCheckpointPlaceholder}/></label>
                </div>
                <div className="training-actions"><button className="primary-button" onClick={() => void startTraining()} disabled={Boolean(activeTaskId) || trainingStarting}>{trainingStarting ? <><span className="button-spinner"/>{ui.trainingLaunching}</> : <><Icon name="training"/> {ui.trainingLaunchButton}</>}</button><button className="secondary-button" onClick={() => setSection("journal")}><Icon name="journal"/>{ui.trainingProcessJournal}</button></div>
                <section className="panel training-step-panel training-data-collection-panel training-consent-panel" aria-labelledby="training-data-title">
                  <div className="training-data-heading">
                    <div className="training-data-heading-icon"><Icon name="database" size={19}/></div>
                    <div className="training-data-heading-copy">
                      <div className="training-data-title-line">
                        <strong id="training-data-title">{copy.trainingTitle}</strong>
                        <span className={`training-data-state ${(config.trainingDataCollectChat || config.trainingDataCollectImages || config.trainingDataCollectVideo || config.trainingDataCollectAudio || config.trainingDataCollectMedia) ? "enabled" : ""}`}><i/> {(config.trainingDataCollectChat || config.trainingDataCollectImages || config.trainingDataCollectVideo || config.trainingDataCollectAudio || config.trainingDataCollectMedia) ? copy.collectionOn : copy.collectionOff}</span>
                      </div>
                      <p>{copy.trainingDescription}</p>
                    </div>
                  </div>
                  <div className="training-data-folder">
                    <div className="training-data-folder-copy"><span>{copy.folderLabel}</span><strong title={config.trainingDataDirectory || undefined}>{config.trainingDataDirectory || copy.folderUnset}</strong></div>
                    <button className="secondary-button" onClick={async () => { const path = await chooseDirectory(); if (path) { updateConfig({trainingDataDirectory:path,trainingDataCollectChat:false,trainingDataCollectImages:false,trainingDataCollectVideo:false,trainingDataCollectAudio:false,trainingDataCollectMedia:false}); notify(copy.folderChanged, "info"); } }}><Icon name="folder" size={14}/> {copy.chooseFolder}</button>
                  </div>
                  <div className="training-data-category-grid">
                    <label className="training-data-category"><input type="checkbox" checked={config.trainingDataCollectChat} disabled={!config.trainingDataDirectory} onChange={async (event) => { if (event.target.checked) { const ok = await requestProtectorApproval("enable_training_data_collection", () => confirm(copy.confirmChat, {title:copy.confirmChatTitle,kind:"warning"}), "chat-text-collection"); if (!ok) return; } updateConfig({trainingDataCollectChat:event.target.checked}); }}/><i className="training-data-category-icon"><Icon name="chat" size={17}/></i><span><strong>{copy.textCategory}</strong><small>{copy.textDescription}</small></span></label>
                    <label className="training-data-category"><input type="checkbox" checked={config.trainingDataCollectImages || config.trainingDataCollectMedia} disabled={!config.trainingDataDirectory} onChange={(event) => void updateMediaCollectionConsent("image", event.target.checked)}/><i className="training-data-category-icon"><Icon name="image" size={17}/></i><span><strong>{copy.imageCategory}</strong><small>{copy.imageDescription}</small></span></label>
                    <label className="training-data-category"><input type="checkbox" checked={config.trainingDataCollectVideo || config.trainingDataCollectMedia} disabled={!config.trainingDataDirectory} onChange={(event) => void updateMediaCollectionConsent("video", event.target.checked)}/><i className="training-data-category-icon"><Icon name="video" size={17}/></i><span><strong>{copy.videoCategory}</strong><small>{copy.videoDescription}</small></span></label>
                    <label className="training-data-category"><input type="checkbox" checked={config.trainingDataCollectAudio || config.trainingDataCollectMedia} disabled={!config.trainingDataDirectory} onChange={(event) => void updateMediaCollectionConsent("audio", event.target.checked)}/><i className="training-data-category-icon"><Icon name="audio" size={17}/></i><span><strong>{copy.audioCategory}</strong><small>{copy.audioDescription}</small></span></label>
                  </div>
                  <div className="training-data-footnote"><Icon name="shield" size={15}/><span>{copy.privacyNote}</span></div>
                  {(config.trainingDataCollectChat || config.trainingDataCollectImages || config.trainingDataCollectVideo || config.trainingDataCollectAudio || config.trainingDataCollectMedia) && <button className="text-button danger-text training-data-disable" onClick={() => updateConfig({trainingDataCollectChat:false,trainingDataCollectImages:false,trainingDataCollectVideo:false,trainingDataCollectAudio:false,trainingDataCollectMedia:false})}>{copy.disableCollection}</button>}
                </section>

              </div>
              <aside className="training-side">
                <div className="panel progress-panel">
                  <div className="panel-title training-state-header"><div><strong>{ui.trainingStatePanelTitle}</strong><small>{ui.trainingStatePanelSubtitle}</small></div></div>
                  <div className={`training-state-overview ${trainingTaskActive ? "active" : ""}`}>
                    <div className="training-state-icon"><Icon name={trainingTaskActive ? "cpu" : trainingStateFailed ? "warning" : "training"} size={22}/></div>
                    <div className="training-state-copy">
                      <div className="training-state-headline"><strong className="training-state-title">{trainingStatusLabel}</strong><span className={`training-state-pill ${trainingTaskActive ? "running" : trainingStateFailed ? "failed" : "idle"}`}><i/>{trainingStateLabel}</span></div>
                      <p>{trainingTaskActive ? ui.trainingStateRunningDescription : trainingStateFailed ? ui.trainingStateFailedDescription : trainingStateSucceeded ? ui.trainingStateCompletedDescription : trainingWasStopped ? ui.trainingStateStoppedDescription : ui.trainingStateIdleDescription}</p>
                    </div>
                  </div>
                  <small className="training-state-help">{ui.trainingStateProgressNote}</small>
                  <div className="training-progress-block">
                    <div className="progress-meta"><span>{trainingTaskActive ? workerUi.trainingCurrentProgress : trainingProgressKnown ? workerUi.trainingLastKnownProgress : workerUi.trainingProgressAfterStart}</span><b>{trainingProgressKnown ? `${trainingProgress.toFixed(0)}%` : "—"}</b></div>
                    <div className="progress-track"><i style={{width:`${trainingProgressKnown ? trainingProgress : 0}%`}}/></div>
                  </div>
                  <div className="loss-panel"><div className="loss-heading"><strong>{ui.trainingLossTitle}</strong><span>{trainingLoss.length ? formatAppMessage(ui.trainingLossLastValue, { value: trainingLoss[trainingLoss.length - 1].toFixed(5) }) : ui.trainingLossWaiting}</span></div>{trainingLoss.length > 1 ? <svg className="loss-chart" viewBox="0 0 300 58" preserveAspectRatio="none" role="img" aria-label={ui.trainingLossTitle}>{(() => { const min = Math.min(...trainingLoss); const max = Math.max(...trainingLoss); const span = max - min || 1; const points = trainingLoss.map((value, index) => `${(index / (trainingLoss.length - 1)) * 300},${54 - ((value - min) / span) * 48}`).join(" "); return <polyline points={points} fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"/>; })()}</svg> : <div className="loss-empty">{ui.trainingLossChartEmpty}</div>}</div>
                  {activeTaskId && taskTypeByIdRef.current[activeTaskId] === "training" && <button className="text-button danger-text" onClick={() => void stopTask(activeTaskId)}>{workerUi.stopTraining}</button>}
                </div>
                <div className="info-card"><Icon name="shield"/><div><strong>{ui.trainingCompatibilityFirst}</strong><p>{ui.trainingCompatibilityNote}</p></div></div>
                <div className={`panel log-panel training-log-panel ${trainingLogExpanded ? "expanded" : ""}`}>
                <div className="panel-title training-log-heading">
                  <div><strong>{ui.trainingLogTitle}</strong><small>{formatAppMessage(ui.trainingMessageCount, { count: trainingLogs.length })}</small></div>
                  <button
                    className="secondary-button compact training-log-toggle"
                    type="button"
                    aria-expanded={trainingLogExpanded}
                    aria-controls="training-live-log"
                    onClick={() => { trainingLogFollowRef.current = true; setTrainingLogExpanded((value) => !value); }}
                  >
                    <Icon name="chevron" size={14}/>{trainingLogExpanded ? ui.trainingLogCollapse : ui.trainingLogExpand}
                  </button>
                </div>
                <div
                  id="training-live-log"
                  ref={trainingLogScrollRef}
                  className={`log-preview training-live-log ${trainingLogExpanded ? "expanded" : ""}`}
                  role="log"
                  aria-live="polite"
                  aria-relevant="additions text"
                  onScroll={(event) => {
                    const node = event.currentTarget;
                    trainingLogFollowRef.current = node.scrollHeight - node.scrollTop - node.clientHeight < 48;
                  }}
                >
                  {(trainingLogExpanded ? trainingLogs : trainingLogs.slice(-8)).map((line, index) => <div key={`${index}-${line}`}><span>›</span><pre>{line}</pre></div>)}
                  {trainingLogs.length === 0 && <span className="muted-text">{ui.trainingWaitingLaunch}</span>}
                </div>
                </div>
              </aside>
            </div>
            <div className="panel lora-tools-panel">
              <div className="panel-title"><div><strong>{ui.loraToolsTitle}</strong><small>{ui.loraToolsDescription}</small></div><Icon name="layers"/></div>
              <label className="field-block"><span>{ui.loraAdapterFolderLabel}</span><div className="path-field"><input value={loraAdapterPath} onChange={(event) => setLoraAdapterPath(event.target.value)} aria-description={ui.loraAdapterFolderLabel}/><button type="button" className="secondary-button compact" disabled={Boolean(loraOperation)} onClick={async () => { const path = await chooseDirectory(); if (path) setLoraAdapterPath(path); }}>{ui.loraAdapterChoose}</button></div></label>
              <label className="field-block"><span>{ui.loraOutputFolderLabel}</span><div className="path-field"><input value={loraOutputParent} onChange={(event) => setLoraOutputParent(event.target.value)} aria-description={ui.loraOutputFolderLabel}/><button type="button" className="secondary-button compact" disabled={Boolean(loraOperation)} onClick={async () => { const path = await chooseDirectory(); if (path) setLoraOutputParent(path); }}>{ui.loraOutputChoose}</button></div></label>
              <div className="lora-tools-actions">
                <button type="button" className="secondary-button compact" disabled={Boolean(loraOperation) || trainingTaskActive || !loraAdapterPath.trim() || !loraOutputParent.trim()} onClick={() => void runLoraAdapterOperation("export")}>{loraOperation === "export" ? <><span className="button-spinner"/>{ui.loraOperationBusy}</> : ui.loraExportButton}</button>
                <button type="button" className="secondary-button compact" disabled={Boolean(loraOperation) || trainingTaskActive || !loraAdapterPath.trim() || !loraOutputParent.trim() || !config.training.baseModel.trim()} onClick={() => void runLoraAdapterOperation("merge")}>{loraOperation === "merge" ? <><span className="button-spinner"/>{ui.loraOperationBusy}</> : ui.loraMergeButton}</button>
              </div>
              <small className="lora-tools-note">{ui.loraMergeResourceNote}</small>
              <small className="lora-tools-note">{ui.loraMergeFormatNote}</small>
              {loraOperationResult && <div className="inline-note lora-operation-result"><Icon name="check" size={14}/><span>{loraOperationResult}</span><button type="button" className="icon-button" title={ui.openFolder} onClick={() => void invoke("open_in_file_manager", { path: loraOperationResult })}><Icon name="folder" size={13}/></button></div>}
            </div>
          </section>}

          {section === "models" && <section className="page-section models-page">
            <div className="page-heading"><div><div className="eyebrow">{ui.connectionsEyebrow}</div><h1>{ui.modelHubTitle}</h1><p>{ui.modelHubSubtitle}</p><small className="models-action-hint">{ui.updateModelsNote}</small></div><div className="heading-actions"><button className="secondary-button" onClick={autoDiscoverLocalServers}><Icon name="search"/> {copy.discoveryAction}</button><button className="secondary-button" disabled={refreshingAll} onClick={() => void refreshAllModels()}>{refreshingAll ? <><span className="button-spinner"/> {locale.actions.refreshing}</> : <><Icon name="refresh"/> {locale.probe.refreshModels}</>}</button></div></div>
            <details
              className="panel model-catalog-panel model-intelligence-details"
              open={modelCatalogExpanded}
              onToggle={(event) => setModelCatalogExpanded(event.currentTarget.open)}
            >
              <summary className="model-intelligence-summary" aria-controls="model-intelligence-content" aria-expanded={modelCatalogExpanded}>
                <span className="model-intelligence-title"><strong>ASKOZERO Model Intelligence</strong><small>{ui.modelCatalogSubtitle}</small></span>
                <span className="model-intelligence-state"><Icon name="globe"/><span className="model-intelligence-chevron" aria-hidden="true"/></span>
              </summary>
              <div className="model-intelligence-content" id="model-intelligence-content">
              <div className="model-catalog-search"><input aria-label={ui.modelCatalogSearchPlaceholder} value={catalogQuery} onChange={(event) => setCatalogQuery(event.target.value)} onKeyDown={(event) => { if (event.key === "Enter") void searchModelCatalog(); }} aria-description={ui.modelCatalogSearchPlaceholder}/><button className="primary-button" disabled={catalogBusy || catalogQuery.trim().length < 2} onClick={() => void searchModelCatalog()}>{catalogBusy ? <><span className="button-spinner"/> {ui.voiceSearching}</> : <><Icon name="search"/> {locale.actions.search}</>}</button></div>
              <div className="catalog-guidance"><Icon name="info" size={15}/><span>{ui.modelCatalogDescription}</span></div>
              {catalogError && <div className="inline-note"><Icon name="info"/>{catalogError}</div>}
              {catalogResults.length > 0 && <div className="model-catalog-results">{catalogResults.map((item) => <article className="model-catalog-item" key={item.id}><div className="model-catalog-item-head"><strong>{item.id}</strong><a href={item.url} target="_blank" rel="noreferrer">{ui.openSourceLink}</a></div><div className="model-catalog-meta"><span>{ui.downloadsPrefix} {item.downloads === null || item.downloads === undefined ? "—" : formatAppNumber(item.downloads, config.language)}</span><span>{ui.likesPrefix} {item.likes === null || item.likes === undefined ? "—" : formatAppNumber(item.likes, config.language)}</span><span>{item.pipelineTag || ui.modelTaskNotSpecified}</span><span>{item.library || ui.modelLibraryNotSpecified}</span><span>{item.gated ? ui.modelAccessRestricted : ui.modelPublicRepository}</span><span>{ui.sourcePrefix} {item.source || "Hugging Face Hub"}</span></div><small>{(item.tags ?? []).filter((tag) => !tag.startsWith("license:")).slice(0,8).join(" · ")}</small><small className="model-catalog-files">{ui.filesPrefix} {(item.files ?? []).filter((name) => /\.(gguf|safetensors|bin|onnx)$/i.test(name)).slice(0,8).join(", ") || ui.modelFormatUndetermined}</small></article>)}</div>}
              </div>
            </details>
            <section className="panel local-model-manager" aria-labelledby="local-model-manager-title">
              {(() => {
                const managerCopy = getModelManagerCopy(config.language);
                return <>
                  <div className="panel-title local-model-manager-heading">
                    <div><strong id="local-model-manager-title">{managerCopy.title}</strong><small>{managerCopy.description}</small></div>
                    <button className="secondary-button" type="button" onClick={() => void scanLocalModelInventory()} disabled={modelInventoryBusy}>
                      {modelInventoryBusy ? <><span className="button-spinner"/> {managerCopy.scanning}</> : <><Icon name="folder"/> {managerCopy.scan}</>}
                    </button>
                  </div>
                  {modelInventoryRoots.length > 0 && <div className="local-model-roots"><strong>{managerCopy.selectedRoots}</strong>{modelInventoryRoots.map((root) => <code key={root}>{root}</code>)}</div>}
                  {modelInventoryError && <div className="inline-note"><Icon name="info"/>{modelInventoryError}</div>}
                  {localModelInventory.length > 0 && <>
                    <div className="local-model-inventory-count"><strong>{localModelInventory.length}</strong> {managerCopy.count}</div>
                    <div className="local-model-inventory-list">{localModelInventory.map((item) => <article className="local-model-inventory-item" key={item.path}>
                      <div className="local-model-inventory-main"><strong dir="auto" title={item.path}>{item.name}</strong><span>{item.format.toUpperCase()} · {formatBytes(item.sizeBytes, config.language)}</span><code dir="ltr" title={item.path}>{item.path}</code>{item.modifiedAtUnix !== null && <small>{managerCopy.modified}: {formatAppDateTime(item.modifiedAtUnix * 1000, config.language)}</small>}</div>
                      <button className="secondary-button compact" type="button" disabled={!activeProfile} title={!activeProfile ? managerCopy.noProfile : managerCopy.useForProfile} onClick={() => activeProfile && updateProfileDraft(activeProfile, { modelPath: item.path })}>{managerCopy.useForProfile}</button>
                    </article>)}</div>
                  </>}
                  {!activeProfile && localModelInventory.length > 0 && <small className="helper-note">{managerCopy.noProfile}</small>}
                  <div className="inline-note"><Icon name="shield"/>{managerCopy.notVerified}</div>
                </>;
              })()}
            </section>
            {discoveryOpen && <div className="discovery-overlay" role="dialog" aria-modal="true" aria-labelledby="discovery-title">
              <div className="discovery-dialog">
                <div className="discovery-dialog-header"><div><div className="eyebrow">{copy.discoveryTitle}</div><h2 id="discovery-title">{copy.discoveryTitle}</h2><p>{copy.discoveryIntro}</p></div><button className="icon-button" title={copy.close} onClick={() => setDiscoveryOpen(false)}>×</button></div>
                <div className="discovery-mode-row"><button className={`secondary-button ${discoverySource === "auto" ? "active-outline" : ""}`} onClick={() => setDiscoverySource("auto")}>{copy.autoMode}</button><button className={`secondary-button ${discoverySource === "manual" ? "active-outline" : ""}`} onClick={() => void runManualAiInspection()}>{copy.manualMode}</button></div>
                {discoverySource === "auto" && <div className="discovery-root-picker"><label className="field-block"><span>{copy.drivePrompt}</span><select value={discoveryRoot} onChange={(event) => setDiscoveryRoot(event.target.value)}><option value="">{scanRoots.length ? copy.drivePlaceholder : copy.drivesUnavailable}</option>{scanRoots.map((root) => <option value={root} key={root}>{root}</option>)}</select></label><small>{copy.driveScope}</small>{scanRoots.length === 0 && <button className="text-button" onClick={() => void invoke<string[]>("list_scan_roots").then(setScanRoots).catch((error) => notify(`${copy.driveListError}: ${getBackendErrorMessage(error, configRef.current.language)}`, "error"))}>{copy.refreshDrives}</button>}<button className="primary-button full-button" disabled={discoveryBusy || !discoveryRoot.trim()} onClick={() => void runAiDiscovery()}>{discoveryBusy ? <><span className="button-spinner"/> {copy.searchingDrive} {discoveryRoot}…</> : <><Icon name="search"/> {copy.startDiscovery}</>}</button></div>}
                {discoverySource === "manual" && <div className="info-row"><Icon name="info"/><span>{copy.manualHelp}</span></div>}
                {discoveryStats && <div className="discovery-stats">{copy.checkedFolders}: <strong>{discoveryStats.scannedDirectories}</strong>{discoveryStats.reachedLimit && <span className="discovery-warning"> {copy.partialResults}</span>}</div>}
                {discoveryAssets.length > 0 && <div className="discovery-results">
                  <div className="discovery-results-heading"><div><strong>{copy.resultsHeading}</strong><small>{copy.resultsDescription}</small></div><span className="count-pill">{discoveryAssets.length} {copy.objectsWord}</span></div>
                  <div className="discovery-groups">{discoveryGroups.map((group) => <section className="discovery-group" key={group.kind}>
                    <div className="discovery-group-heading"><strong>{group.label}</strong><span>{group.assets.length}</span></div>
                    <div className="discovery-asset-list">{group.assets.map((asset) => <article className="discovery-asset-card" key={`${asset.kind}:${asset.path}`}>
                      <div className="discovery-asset-card-head"><div className="discovery-asset-main"><strong>{asset.name}</strong><div className="discovery-asset-tags"><span>{asset.format.toUpperCase()}</span><span>{copy.kinds[asset.kind] ?? asset.kind.replaceAll("_", " ")}</span></div></div><span className={`compatibility-pill ${asset.status === "good" ? "good" : asset.status === "poor" ? "poor" : "normal"}`} title={copy.statusHint}>{asset.status === "good" ? copy.statusGood : asset.status === "poor" ? copy.statusPoor : asset.status === "normal" ? copy.statusNormal : copy.statusUnknown}</span></div>
                      <div className="discovery-asset-field"><span>{copy.locationLabel}</span><code title={asset.path}>{asset.path}</code></div>
                      <div className="discovery-asset-field"><span>{copy.detailsLabel}</span><p>{copy.discoveryDetails[asset.detailsKey ?? ""] ?? copy.unknownDetails}</p></div>
                      {asset.sourceUrl && <div className="discovery-asset-source"><button className="text-button" type="button" title={asset.sourceUrl} onClick={() => void openDiscoverySource(asset)}>{copy.sourceButton} ↗</button></div>}
                    </article>)}</div>
                  </section>)}</div>
                </div>}
                {discoveryWarnings.length > 0 && <div className="discovery-warning-list">{discoveryWarnings.map((warning) => <p key={warning}>{warning}</p>)}</div>}
                {discoveryAssets.length > 0 && !getDiscoveredLlmProfileDraft(discoveryAssets, ui.discoveredLlmBuild) && <div className="info-row discovery-no-llm-note" role="status"><Icon name="info"/><span>{copy.discoveryNoLlmDraft}</span></div>}
                <div className="discovery-dialog-footer"><button className="secondary-button" onClick={() => setDiscoveryOpen(false)}>{copy.close}</button><button className="primary-button" disabled={!getDiscoveredLlmProfileDraft(discoveryAssets, ui.discoveredLlmBuild) || discoveryBusy || discoveryApplying} onClick={() => void applyDiscoveryToModelHub()}>{discoveryApplying ? <><span className="button-spinner"/> {copy.preparingDraft}</> : <><Icon name="arrow"/> {copy.moveToHub}</>}</button></div>
              </div>
            </div>}
            <div className="model-cards-grid">{config.profiles.map((profile) => <article className={`panel model-card ${config.activeProfileId === profile.id ? "current" : ""}`} key={profile.id}>
              <div className="model-card-top"><div className="provider-logo"><Icon name="models" size={20}/></div><span className={`connection-badge ${connectionStatus[profile.id] === "unavailable" ? "offline" : connectionStatus[profile.id] === "available" ? "online" : "neutral"}`} title={connectionStatus[profile.id] === "available" ? locale.probe.connectionSuccessNote : connectionStatus[profile.id] === "unavailable" ? locale.probe.connectionFailureNote : connectionStatus[profile.id] === "checking" ? locale.probe.connectionChecking : locale.probe.connectionNotChecked}><i/>{connectionStatus[profile.id] === "checking" ? locale.probe.connectionChecking : connectionStatus[profile.id] === "unavailable" ? locale.probe.connectionUnavailable : connectionStatus[profile.id] === "available" ? locale.probe.endpointAvailable : locale.probe.connectionNotChecked}</span></div>
              {profileProbe[profile.id] && <div className="profile-probe-detail" role="status">
                <span>{profileProbe[profile.id].endpoint === "reachable" ? locale.probe.endpointAvailable : locale.probe.endpointUnavailable} · {profileProbe[profile.id].modelCatalog === "available" ? locale.probe.catalogAvailable : profileProbe[profile.id].modelCatalog === "empty" ? locale.probe.catalogEmpty : locale.probe.catalogUnavailable} · {formatAppMessage(locale.probe.modelCount, { count: profileProbe[profile.id].modelCount })}</span>
                <span>{profileProbe[profile.id].selectedModel === "listed" ? locale.probe.selectedListed : profileProbe[profile.id].selectedModel === "not_listed" ? locale.probe.selectedMissing : locale.probe.selectedNone} · {locale.probe.load}: {profileProbe[profile.id].modelLoad === "verified" ? locale.probe.loadVerified : locale.probe.notVerified} · {locale.probe.generation}: {profileProbe[profile.id].generation === "verified" ? locale.probe.generationVerified : locale.probe.notTested}</span>
              </div>}
              <h3>{profile.name}</h3><div className="provider-meta">{getModelAdapter(profile.providerId)?.label ?? profile.providerId} <span>·</span> {profile.apiProtocol === "auto" ? ui.autoProtocolFromServer : profile.apiProtocol} <span>·</span> {profile.baseUrl}</div>
              {profile.providerId === "llama_cpp" && isLoopbackEndpoint(profile.baseUrl) && <div className="llama-server-control" role="group" aria-label={`${profile.name} · llama-server`}>
                <span className={`llama-server-state ${llamaServerStates[profile.id]?.state === "runningManaged" ? "running" : llamaServerStates[profile.id]?.state === "runningExternal" ? "external" : "stopped"}`}>
                  <i/>{llamaServerStates[profile.id]?.state === "runningManaged"
                    ? formatAppMessage(ui.serverRunningManaged, { pid: llamaServerStates[profile.id]?.pid ?? "—" })
                    : llamaServerStates[profile.id]?.state === "runningExternal" ? ui.serverRunningExternal
                    : llamaServerStates[profile.id]?.state === "stoppedAfterOom" ? ui.serverStoppedAfterOom
                    : llamaServerStates[profile.id]?.state === "stoppedByUser" ? ui.serverStoppedByUser : ui.serverStopped}
                </span>
                {llamaServerStates[profile.id]?.state === "runningManaged"
                  ? <button className="secondary-button compact danger-text" type="button" disabled={llamaServerBusyProfileId === profile.id} onClick={() => void controlLlamaServer(profile, "stop")}>{llamaServerBusyProfileId === profile.id ? <span className="button-spinner"/> : <Icon name="stop" size={13}/>} {ui.serverStop}</button>
                  : llamaServerStates[profile.id]?.state === "runningExternal"
                    ? null
                    : profile.serverPath.trim() && profile.modelPath.trim()
                      ? <button className="secondary-button compact" type="button" disabled={llamaServerBusyProfileId === profile.id} onClick={() => void controlLlamaServer(profile, "start")}>{llamaServerBusyProfileId === profile.id ? <span className="button-spinner"/> : <Icon name="play" size={13}/>} {ui.serverStart}</button>
                      : <small className="llama-server-configure-note">{ui.serverConfigurePaths}</small>}
              </div>}
              <div className="profile-model-select"><label>{ui.activeModelLabel}</label><select value={profileEdits[profile.id]?.model ?? profile.model} onChange={(e) => updateProfileDraft(profile,{model:e.target.value})}><option value="">{ui.mediaNotSelected}</option>{(() => { const selectedId = profileEdits[profile.id]?.model ?? profile.model; const rows = modelsByProfile[profile.id] ?? []; const selectedIsListed = rows.some((model) => model.id === selectedId || model.name === selectedId); return selectedId.trim() && !selectedIsListed ? <option value={selectedId}>{selectedId}</option> : null; })()}{(modelsByProfile[profile.id] ?? []).map((model) => <option key={model.id} value={model.id}>{model.name}</option>)}</select>{!((profileEdits[profile.id]?.model ?? profile.model).trim()) && (modelsByProfile[profile.id]?.length ?? 0) !== 1 && <small className="helper-note">{getModelManagerCopy(config.language).runtimeTestSelectModel}</small>}</div>
              {profile.providerId === "llama_cpp" && <details className="model-advanced-details"><summary>{ui.llamaLocalSettingsHeading}</summary><div className="local-llama-config">
                <label className="field-block"><span>{ui.llamaServerPathLabel} <i className="help-dot" title={ui.llamaServerPathTooltip}>?</i></span><div className="path-field"><input value={profileEdits[profile.id]?.serverPath ?? profile.serverPath} onChange={(e) => updateProfileDraft(profile,{serverPath:e.target.value})} aria-description={ui.llamaServerPathPlaceholder}/><button className="secondary-button compact" onClick={async () => { const p = await choosePaths(["exe"], false); if (p[0]) updateProfileDraft(profile,{serverPath:p[0]}); }}>{locale.actions.browse}</button></div></label>
                <label className="field-block"><span>{ui.llamaModelFileLabel} <i className="help-dot" title={ui.llamaModelFileTooltip}>?</i></span><div className="path-field"><input value={profileEdits[profile.id]?.modelPath ?? profile.modelPath} onChange={(e) => updateProfileDraft(profile,{modelPath:e.target.value})} aria-description={ui.llamaModelFilePlaceholder}/><button className="secondary-button compact" onClick={async () => { const p = await choosePaths(["gguf","safetensors","bin","pt","pth","onnx"], false); if (p[0]) updateProfileDraft(profile,{modelPath:p[0]}); }}>{ui.llamaChooseFile}</button><button className="secondary-button compact" onClick={async () => { const path = await chooseDirectory(); if (path) updateProfileDraft(profile,{modelPath:path}); }}>{ui.llamaChooseFolder}</button></div></label>
                <div className="settings-grid compact-grid"><label><span>{ui.llamaContextLabel} <i className="help-dot" title={ui.llamaContextTooltip}>?</i></span><NumberField min={256} max={262144} step={1} emptyValue={4096} value={Math.max(256, Math.min(262144, profileEdits[profile.id]?.contextLength ?? profile.contextLength))} onChange={(value) => updateProfileDraft(profile,{contextLength:Math.max(256, Math.min(262144, Math.trunc(value)))})}/></label><label><span>{ui.gpuLayersLabel} <i className="help-dot" title={ui.llamaGpuLayersTooltip}>?</i></span><NumberField min={-1} max={512} step={1} value={Math.max(-1,Math.min(512,Math.trunc(profileEdits[profile.id]?.gpuLayers ?? profile.gpuLayers)))} onChange={(value) => updateProfileDraft(profile,{gpuLayers:Math.max(-1,Math.min(512,Math.trunc(value)))})}/></label></div>
                <div className="settings-grid compact-grid llama-expert-numeric-grid"><label><span>{ui.llamaThreadsLabel} <i className="help-dot" title={ui.llamaThreadsTooltip}>?</i></span><NumberField min={0} max={512} step={1} value={profileEdits[profile.id]?.threads ?? profile.threads} onChange={(value) => updateProfileDraft(profile,{threads:Math.max(0,Math.min(512,Math.trunc(value)))})}/></label><label><span>{ui.llamaBatchThreadsLabel} <i className="help-dot" title={ui.llamaBatchThreadsTooltip}>?</i></span><NumberField min={0} max={512} step={1} value={profileEdits[profile.id]?.threadsBatch ?? profile.threadsBatch} onChange={(value) => updateProfileDraft(profile,{threadsBatch:Math.max(0,Math.min(512,Math.trunc(value)))})}/></label><label><span>{ui.llamaBatchSizeLabel} <i className="help-dot" title={ui.llamaBatchSizeTooltip}>?</i></span><NumberField min={0} max={8192} step={1} value={profileEdits[profile.id]?.batchSize ?? profile.batchSize} onChange={(value) => updateProfileDraft(profile,{batchSize:Math.max(0,Math.min(8192,Math.trunc(value)))})}/></label><label><span>{ui.llamaMicrobatchSizeLabel} <i className="help-dot" title={ui.llamaMicrobatchSizeTooltip}>?</i></span><NumberField min={0} max={8192} step={1} value={profileEdits[profile.id]?.ubatchSize ?? profile.ubatchSize} onChange={(value) => updateProfileDraft(profile,{ubatchSize:Math.max(0,Math.min(8192,Math.trunc(value)))})}/></label></div>
                <small className="helper-note llama-auto-value-help">{ui.llamaCpuBatchAutoHelp}</small>
                <label className="field-block device-field"><span>{ui.llamaDeviceLabel} <i className="help-dot" title={ui.llamaDeviceTooltip}>?</i></span><input value={profileEdits[profile.id]?.computeDevice ?? profile.computeDevice} onChange={(e) => updateProfileDraft(profile,{computeDevice:e.target.value})} aria-description={ui.llamaDevicePlaceholder}/></label>
                <div className="settings-grid compact-grid"><label><span>Flash Attention <i className="help-dot" title={ui.llamaFlashAttentionTooltip}>?</i></span><select value={profileEdits[profile.id]?.flashAttention ?? profile.flashAttention} onChange={(e) => updateProfileDraft(profile,{flashAttention:e.target.value as ModelProfile["flashAttention"]})}><option value="auto">{ui.commonAuto}</option><option value="on">{ui.commonEnable}</option><option value="off">{ui.commonDisable}</option></select></label><label><span>{ui.llamaFitLabel} <i className="help-dot" title={ui.llamaFitTooltip}>?</i></span><select value={profileEdits[profile.id]?.fitMode ?? profile.fitMode} onChange={(e) => updateProfileDraft(profile,{fitMode:e.target.value as ModelProfile["fitMode"]})}><option value="auto">{ui.commonAuto}</option><option value="on">{ui.commonEnable}</option><option value="off">{ui.commonDisable}</option></select></label><label><span>{ui.llamaLoadModeLabel} <i className="help-dot" title={ui.llamaLoadModeTooltip}>?</i></span><select value={profileEdits[profile.id]?.loadMode ?? profile.loadMode} onChange={(e) => updateProfileDraft(profile,{loadMode:e.target.value as ModelProfile["loadMode"]})}><option value="auto">{ui.commonAuto}</option><option value="mmap">mmap</option><option value="none">{ui.llamaNoSpecialMode}</option><option value="mlock">mlock</option><option value="mmap+mlock">mmap + mlock</option><option value="dio">{ui.llamaDirectIoAvailable}</option></select></label><label><span>KV-cache K <i className="help-dot" title={ui.llamaKvCacheKTooltip}>?</i></span><select value={profileEdits[profile.id]?.kvCacheTypeK ?? profile.kvCacheTypeK} onChange={(e) => updateProfileDraft(profile,{kvCacheTypeK:e.target.value})}><option value="f16">{ui.llamaKvCacheDefault}</option><option value="bf16">BF16</option><option value="q8_0">Q8_0</option><option value="q5_0">Q5_0</option><option value="q4_0">Q4_0</option><option value="q4_1">Q4_1</option></select></label><label><span>KV-cache V <i className="help-dot" title={ui.llamaKvCacheVTooltip}>?</i></span><select value={profileEdits[profile.id]?.kvCacheTypeV ?? profile.kvCacheTypeV} onChange={(e) => updateProfileDraft(profile,{kvCacheTypeV:e.target.value})}><option value="f16">{ui.llamaKvCacheDefault}</option><option value="bf16">BF16</option><option value="q8_0">Q8_0</option><option value="q5_0">Q5_0</option><option value="q4_0">Q4_0</option><option value="q4_1">Q4_1</option></select></label></div>
                <label className="toggle-row runtime-option-toggle"><input type="checkbox" checked={profileEdits[profile.id]?.kvOffload ?? profile.kvOffload} onChange={(e) => updateProfileDraft(profile,{kvOffload:e.target.checked})}/><span><strong>{ui.llamaKvOffloadLabel} <i className="help-dot" title={ui.llamaKvOffloadTooltip}>?</i></strong><small>{ui.llamaKvOffloadHelp}</small></span></label>
                <div className="settings-grid compact-grid"><label><span>{ui.llamaMoeCpuLayersLabel} <i className="help-dot" title={ui.llamaMoeCpuLayersTooltip}>?</i></span><NumberField min={0} max={512} step={1} value={profileEdits[profile.id]?.cpuMoeLayers ?? profile.cpuMoeLayers} onChange={(value) => updateProfileDraft(profile,{cpuMoeLayers:Math.max(0,Math.min(512,Math.trunc(value))),cpuMoe:false})}/></label><label><span>{ui.llamaMoeGpuCacheLabel} <i className="help-dot" title={ui.llamaMoeGpuCacheTooltip}>?</i></span><NumberField min={0} max={131072} step={1} value={profileEdits[profile.id]?.moeCacheMiB ?? profile.moeCacheMiB} onChange={(value) => updateProfileDraft(profile,{moeCacheMiB:Math.max(0,Math.min(131072,Math.trunc(value)))})}/></label></div>
                <div className="settings-grid compact-grid lora-adapter-settings"><label><span>{ui.loraAdapterLabel} <i className="help-dot" title={ui.loraAdapterPathTooltip}>?</i></span><div className="path-field"><input name={`asko-lora-adapter-${profile.id}`} autoComplete="off" autoCapitalize="off" spellCheck={false} value={profileEdits[profile.id]?.loraAdapterPath ?? profile.loraAdapterPath ?? ""} aria-description={ui.loraAdapterPathPlaceholder} onChange={(event) => updateProfileDraft(profile,{loraAdapterPath:event.target.value})}/><button type="button" className="secondary-button compact" onClick={async () => { const paths = await choosePaths(["gguf"], false); if (paths[0]) updateProfileDraft(profile,{loraAdapterPath:paths[0]}); }}>{locale.actions.browse}</button>{(profileEdits[profile.id]?.loraAdapterPath ?? profile.loraAdapterPath) && <button type="button" className="icon-button" title={ui.loraAdapterDisable} aria-label={ui.loraAdapterDisable} onClick={() => updateProfileDraft(profile,{loraAdapterPath:""})}><Icon name="close" size={14}/></button>}</div><small>{ui.loraAdapterPathHelp}</small></label><label><span>{ui.loraAdapterScaleLabel} <i className="help-dot" title={ui.loraAdapterScaleTooltip}>?</i></span><NumberField min={0} max={4} step={0.05} value={profileEdits[profile.id]?.loraAdapterScale ?? profile.loraAdapterScale ?? 1} onChange={(value) => updateProfileDraft(profile,{loraAdapterScale:Math.max(0,Math.min(4,Number(value.toFixed(2))))})}/></label></div>
                <label className="toggle-row runtime-option-toggle"><input type="checkbox" checked={profileEdits[profile.id]?.cpuMoe ?? profile.cpuMoe} onChange={(e) => updateProfileDraft(profile,{cpuMoe:e.target.checked,cpuMoeLayers:0})}/><span><strong>{ui.llamaMoeAllExpertsLabel} <i className="help-dot" title={ui.llamaMoeAllExpertsTooltip}>?</i></strong><small>{ui.llamaMoeCpuOnlyHelp}</small></span></label>
                <small className="helper-note">{ui.llamaQuantizationHelp}</small>
                <small className="helper-note">{ui.llamaGpuLayersHelp}</small>
                <button className="secondary-button compact" disabled={assessmentBusyProfileId === profile.id} onClick={() => void assessLocalModel(profile)}>{assessmentBusyProfileId === profile.id ? <><span className="button-spinner"/> {ui.llamaAssessLoading}</> : <><Icon name="cpu" size={14}/> {ui.llamaAssessButton}</>}</button>
                {runtimeAssessment?.profileId === profile.id && <div className={`runtime-assessment-result ${runtimeAssessment.data.status}`}>
                  <div className="runtime-assessment-heading"><strong>{runtimeAssessment.data.status === "acceptable" ? ui.runtimeStatusAcceptable : runtimeAssessment.data.status === "not_fit" ? ui.runtimeStatusInsufficient : ui.runtimeStatusLimited}</strong><span>{runtimeAssessment.data.format} · {runtimeAssessment.data.quantizationDetected === false ? ui.runtimeUnavailable : runtimeAssessment.data.quantization}</span></div>
                  {(runtimeAssessment.data.modelName || runtimeAssessment.data.metadataSourceCode) && <small className="helper-note">{runtimeAssessment.data.modelName ? `${runtimeAssessment.data.modelName} · ` : ""}{ui.llamaMetadataSource} {runtimeAssessment.data.metadataSourceCode === "gguf" ? "GGUF metadata" : runtimeAssessment.data.metadataSourceCode === "config_json" ? "config.json" : ui.runtimeMetadataFileSize}</small>}
                  <p>{ui.runtimeEstimateExplanation}</p>
                  <div className="runtime-assessment-grid">
                    <span>{ui.runtimeModelSize} <b>{runtimeAssessment.data.modelSizeGb} GB</b></span>
                    <span>{runtimeAssessment.data.estimatedRamGb === null ? ui.runtimeRamBase : ui.runtimeRamEstimate} <b>{runtimeAssessment.data.estimatedRamGb === null ? `${runtimeAssessment.data.estimatedRamBaseGb} GB + KV-cache` : `${runtimeAssessment.data.estimatedRamGb} GB`}</b></span>
                    <span>{ui.runtimeRamAvailable} <b>{runtimeAssessment.data.availableRamGb === null ? ui.runtimeUnavailable : `${runtimeAssessment.data.availableRamGb} GB${runtimeAssessment.data.totalRamGb === null ? "" : ` / ${runtimeAssessment.data.totalRamGb} GB`}`}</b></span>
                    <span>{ui.runtimeCpu} <b>{[runtimeAssessment.data.cpuName, runtimeAssessment.data.cpuPhysicalCores ? formatAppMessage(ui.physicalCoresLabel, { physical: runtimeAssessment.data.cpuPhysicalCores, logical: runtimeAssessment.data.cpuLogicalCores }) : formatAppMessage(ui.runtimeLogicalThreads, { count: runtimeAssessment.data.cpuLogicalCores }), runtimeAssessment.data.cpuArchitecture].filter(Boolean).join(" · ") || ui.runtimeUnavailable}</b></span>
                    <span>{ui.runtimeCpuLoad} <b>{runtimeAssessment.data.cpuLoadPercent === null ? ui.runtimeUnavailable : `${runtimeAssessment.data.cpuLoadPercent}%`}</b></span>
                    <span>{ui.runtimeCpuFrequency} <b>{runtimeAssessment.data.cpuFrequencyGhz === null ? ui.runtimeUnavailable : `${runtimeAssessment.data.cpuFrequencyGhz} GHz`}</b></span>
                    <span>{ui.runtimeGpu} <b>{runtimeAssessment.data.gpuName || ui.runtimeUnavailable}</b></span>
                    <span>{ui.runtimeVramReported} <b>{runtimeAssessment.data.reportedVramTotalGb === null ? ui.runtimeUnavailable : `${formatAppNumber(Math.round(runtimeAssessment.data.reportedVramTotalGb * 1024), config.language)} MB`}</b></span>
                    <span>{ui.runtimeVramUsed} <b>{runtimeAssessment.data.vramUsedGb === null ? ui.runtimeUnavailable : `${formatAppNumber(Math.round(runtimeAssessment.data.vramUsedGb * 1024), config.language)} MB`}</b></span>
                    <span>{ui.runtimeVramAvailable} <b>{runtimeAssessment.data.availableVramGb === null ? ui.runtimeUnavailable : `${formatAppNumber(Math.round(runtimeAssessment.data.availableVramGb * 1024), config.language)} MB`}</b></span>
                    <span>{runtimeAssessment.data.estimatedVramGb === null ? ui.runtimeVramBase : ui.runtimeVramEstimate} <b>{runtimeAssessment.data.estimatedVramGb === null ? `${formatAppNumber(Math.round(runtimeAssessment.data.estimatedVramBaseGb * 1024), config.language)} MB + KV-cache` : `${formatAppNumber(Math.round(runtimeAssessment.data.estimatedVramGb * 1024), config.language)} MB`}</b></span>
                    <span>{ui.runtimeDiskFree} <b>{runtimeAssessment.data.diskFreeGb} GB</b></span>
                    <span>{ui.runtimeContext} <b>{formatAppNumber(runtimeAssessment.data.contextLength, config.language)} {ui.runtimeTokensUnit}{runtimeAssessment.data.modelContextLimit === null ? "" : ` · ${formatAppMessage(ui.runtimeModelContextLimit, { count: formatAppNumber(runtimeAssessment.data.modelContextLimit, config.language) })}`}</b></span>
                    <span>{ui.runtimeKvCache} <b>{runtimeAssessment.data.estimatedKvCacheGb === null ? ui.runtimeUnavailable : `${runtimeAssessment.data.estimatedKvCacheGb} GB`}</b></span>
                    <span>{ui.runtimeArchitecture} <b>{runtimeAssessment.data.architectureTypeCode === "moe" ? ui.runtimeArchitectureMoe : runtimeAssessment.data.architectureTypeCode === "dense" ? ui.runtimeArchitectureDense : ui.runtimeArchitectureUnknown}{runtimeAssessment.data.architectureKnown && runtimeAssessment.data.architecture ? ` · ${runtimeAssessment.data.architecture}` : ""}</b></span>
                    <span>{ui.runtimeRecommendedThreads} <b>{runtimeAssessment.data.recommendedConfig ? `${runtimeAssessment.data.recommendedConfig.threads} / ${runtimeAssessment.data.recommendedConfig.threadsBatch}` : ui.runtimeUnavailable}</b></span>
                    <span>{ui.runtimeRecommendedBatch} <b>{runtimeAssessment.data.recommendedConfig ? `${runtimeAssessment.data.recommendedConfig.batchSize} / ${runtimeAssessment.data.recommendedConfig.ubatchSize}` : ui.runtimeUnavailable}</b></span>
                    <span>{ui.runtimeGpuLayers} <b>{runtimeAssessment.data.recommendedConfig?.gpuLayers === -1 ? ui.commonAuto : runtimeAssessment.data.recommendedConfig?.gpuLayers === 0 ? ui.runtimeCpuOnly : runtimeAssessment.data.recommendedConfig?.gpuLayers ?? ui.runtimeUnavailable}</b></span>
                    {runtimeAssessment.data.memorySplitEstimate && <span className="runtime-memory-split"><small>{formatAppMessage(ui.runtimeMemorySplit, { gpu: runtimeAssessment.data.memorySplitEstimate.gpuLayers, cpu: runtimeAssessment.data.memorySplitEstimate.cpuLayers, vram: formatAppNumber(Math.round(runtimeAssessment.data.memorySplitEstimate.estimatedVramGb * 1024), config.language), ram: runtimeAssessment.data.memorySplitEstimate.estimatedCpuRamGb })}</small></span>}
                    <span>{ui.runtimeDevice} <b>{runtimeAssessment.data.recommendedConfig?.computeDevice || ui.runtimeDefaultDevice}</b></span>
                    <span>{ui.runtimeKvLocation} <b>{runtimeAssessment.data.recommendedConfig?.kvOffload ? ui.runtimeVramLocation : ui.runtimeRamLocation}</b></span>
                    <span>{ui.runtimeRecommendedMode} <b>{runtimeAssessment.data.routeCode === "cpu" ? ui.runtimeRouteCpu : runtimeAssessment.data.routeCode === "gpu" ? ui.runtimeRouteGpu : runtimeAssessment.data.routeCode === "hybrid" ? ui.runtimeRouteHybrid : runtimeAssessment.data.routeCode === "not_fit" ? ui.runtimeRouteNotFit : ui.runtimeRouteUnknown}</b></span>
                  </div>
                  {runtimeAssessment.data.gpuMemoryNote && <small className="runtime-warning">{ui.runtimeGpuMemoryDiagnostics}</small>}
                  {runtimeAssessment.data.warningCodes && runtimeAssessment.data.warningCodes.length > 0 && <div className="runtime-warning-list"><small className="runtime-warning">{formatAppMessage(ui.runtimeWarningsCount, { count: runtimeAssessment.data.warnings.length })}. {ui.runtimeWarningsGeneric}</small>{Array.from(new Set(runtimeAssessment.data.warningCodes)).map((code,index) => <small className="runtime-warning" key={`${index}-${code}`}>{code === "settings" ? ui.runtimeWarningSettings : code === "memory" ? ui.runtimeWarningMemory : code === "backend" ? ui.runtimeWarningBackend : code === "moe" ? ui.runtimeWarningMoe : code === "context" ? ui.runtimeWarningContext : code === "format" ? ui.runtimeWarningFormat : ui.runtimeWarningMetadata}</small>)}</div>}
                  {runtimeAssessment.data.recommendedConfig && <div className="runtime-recommendation-actions"><span className="helper-note">{ui.runtimeCapacityNotice}</span><button type="button" className="primary-button compact" disabled={!!runtimeAssessment.data.memorySplitEstimate && !runtimeAssessment.data.memorySplitEstimate.canFit} title={runtimeAssessment.data.memorySplitEstimate && !runtimeAssessment.data.memorySplitEstimate.canFit ? ui.runtimeRouteNotFit : undefined} onClick={() => { const r = runtimeAssessment.data.recommendedConfig!; updateProfileDraft(profile,{contextLength:r.contextLength,threads:r.threads,threadsBatch:r.threadsBatch,batchSize:r.batchSize,ubatchSize:r.ubatchSize,gpuLayers:r.gpuLayers,computeDevice:r.computeDevice,flashAttention:r.flashAttention as ModelProfile["flashAttention"],fitMode:r.fitMode as ModelProfile["fitMode"],loadMode:r.loadMode as ModelProfile["loadMode"],kvCacheTypeK:r.kvCacheTypeK,kvCacheTypeV:r.kvCacheTypeV,kvOffload:r.kvOffload,cpuMoe:r.cpuMoe,cpuMoeLayers:r.cpuMoeLayers,moeCacheMiB:r.moeCacheMiB}); }}>{locale.actions.apply}</button></div>}
                  <small className="helper-note">{ui.runtimeMmapLocalizedNote} {formatAppMessage(ui.runtimeFlashAttentionNote, { mode: runtimeAssessment.data.recommendedConfig?.flashAttention ?? ui.commonAuto })} {ui.runtimeSpeculativeNote}</small>
                  <small className="helper-note">{ui.runtimeModuleLabel}: {runtimeAssessment.data.evaluationEngine || "ASKOZERO Launch Config Evaluator"}. {ui.runtimeCapacityNotice}</small>
                </div>}
              </div></details>}
              <div className="model-card-footer" title={!profileEdits[profile.id] ? ui.noChangesToSaveShort : undefined}><button className="secondary-button compact" title={getModelManagerCopy(config.language).runtimeTestHint} disabled={runtimeTestBusyProfileId !== "" || connectionStatus[profile.id] === "checking" || (!((profileEdits[profile.id]?.model ?? profile.model).trim()) && (modelsByProfile[profile.id]?.length ?? 0) !== 1)} onClick={() => void verifyProfileGeneration(profile)}>{runtimeTestBusyProfileId === profile.id ? <><span className="button-spinner"/> {getModelManagerCopy(config.language).runtimeTesting}</> : <><Icon name="check" size={14}/> {getModelManagerCopy(config.language).runtimeTest}</>}</button>{!profileEdits[profile.id] && runtimeTestResults[profile.id]?.fingerprint === runtimeVerificationFingerprint(profile) && <small className="runtime-smoke-verified" title={getModelManagerCopy(config.language).runtimeTestHint}>{getModelManagerCopy(config.language).runtimeVerified} · {runtimeTestResults[profile.id].modelName} · {runtimeTestResults[profile.id].durationMs} ms</small>}<button className="secondary-button compact" disabled={connectionStatus[profile.id] === "checking"} onClick={() => void refreshProfileModels(profile).catch((error) => notify(getBackendErrorMessageWithDetail(error, configRef.current.language), "error"))}>{connectionStatus[profile.id] === "checking" ? <><span className="button-spinner"/> {locale.probe.connectionChecking}</> : <><Icon name="refresh" size={14}/> {locale.probe.refreshModels}</>}</button><button title={locale.probe.connectionSuccessNote} className={`secondary-button compact ${config.activeProfileId === profile.id ? "active-outline" : ""}`} disabled={config.activeProfileId === profile.id} onClick={() => setActiveProfile(profile.id)}>{config.activeProfileId === profile.id ? locale.probe.currentForChat : locale.probe.makeActive}</button>{profileEdits[profile.id] && <button className="primary-button compact save-profile-button" disabled={savingProfileId !== null} onClick={() => void saveProfileSettings(profile)}>{savingProfileId === profile.id ? <><span className="button-spinner"/> {locale.actions.saving}</> : <><Icon name="check" size={14}/> {locale.actions.save}</>}</button>}<button className="icon-button" title={locale.probe.deleteConnection} aria-label={locale.probe.deleteConnection} onClick={() => void deleteProfile(profile.id)}><Icon name="trash" size={15}/></button></div>
              <label className="toggle-row synthesis-profile-toggle"><input type="checkbox" checked={config.synthesisProfileIds.includes(profile.id)} onChange={(e) => updateConfig({synthesisProfileIds:e.target.checked ? [...config.synthesisProfileIds,profile.id] : config.synthesisProfileIds.filter((id) => id !== profile.id)})}/><span><strong>{ui.synthesisParticipatesLabel}</strong><small>{ui.profileEndpointDescription}</small></span></label>
            </article>)}</div>
            <div className="panel synthesis-config-panel"><div className="panel-title"><div><strong>{ui.synthesisFinalModelTitle}</strong><small>{ui.synthesisActiveChatFallback}</small></div><Icon name="brain"/></div><label className="field-block"><span>{ui.synthesisFinalAnswerOwner}</span><select value={config.synthesisFinalProfileId || config.activeProfileId} onChange={(event) => updateConfig({synthesisFinalProfileId:event.target.value})}><option value={config.activeProfileId}>{ui.activeChatModelLabel}</option>{config.profiles.filter((profile) => profile.id !== config.activeProfileId && profile.enabled).map((profile) => <option value={profile.id} key={profile.id}>{profile.name}</option>)}</select></label><p className="helper-note synthesis-help">{ui.synthesisMultipleModelsHelp}</p></div>
            <div className="info-card synthesis-info-card"><Icon name="brain"/><div><strong>{ui.synthesisSingleModelNotice}</strong><p>{ui.synthesisSingleModelDetails}</p></div></div>
            <form className="panel add-profile-panel" autoComplete="off" noValidate onSubmit={(event) => { event.preventDefault(); void addProfile(); }}>
              <div className="panel-title add-profile-heading">
                <div><strong>{ui.connectionPanelTitle}</strong><small>{ui.supportedAdaptersDescription}</small></div>
                <span className="add-profile-heading-icon"><Icon name="plus" size={18}/></span>
              </div>
              <div className="add-profile-grid">
                <label className="profile-name-field"><span>{ui.nameFieldLabel}</span><input name="asko-profile-display-name" autoComplete="off" autoCapitalize="off" spellCheck={false} value={profileDraft.name} aria-description={ui.newEndpointTitle} onChange={(e) => setProfileDraft((current) => ({...current,name:e.target.value}))}/></label>
                <label className="profile-provider-field"><span>{ui.serverProviderLabel}</span><select name="asko-profile-provider" autoComplete="off" value={profileDraft.providerId} onChange={(e) => { const selected = MODEL_ADAPTERS.find((adapter) => adapter.id === e.target.value); setProfileDraft((current) => ({...current,providerId:e.target.value,apiProtocol:selected?.protocol ?? "auto"})); }}><option value="">{ui.selectAdapterPlaceholder}</option>{MODEL_ADAPTERS.map((adapter) => <option value={adapter.id} key={adapter.id}>{adapter.label}</option>)}</select><small>{ui.selectAdapterHelp}</small></label>
                <label className="profile-protocol-field"><span>{ui.apiProtocolLabel}</span><select name="asko-profile-api-protocol" autoComplete="off" value={profileDraft.apiProtocol} onChange={(e) => setProfileDraft((current) => ({...current,apiProtocol:e.target.value as ModelProfile["apiProtocol"]}))}><option value="auto">{ui.autoProtocolFromServer}</option><option value="openai_compatible">OpenAI-compatible /v1</option><option value="ollama_native">Ollama native /api</option></select></label>
                <label className="endpoint-url-field"><span>{ui.serverUrlLabel}</span><input name="asko-model-server-endpoint" className="endpoint-url-input" type="url" inputMode="url" autoComplete="off" autoCapitalize="off" spellCheck={false} aria-autocomplete="none" aria-description={ui.localEndpointPlaceholder} value={profileDraft.baseUrl} aria-describedby="model-endpoint-url-help" onChange={(event) => { const value = event.currentTarget.value; setProfileDraft((current) => ({...current,baseUrl:value})); }}/><small id="model-endpoint-url-help">{ui.remoteHttpsHelp} {ui.endpointProbeOnlyHelp}</small></label>
              <label className="toggle-row endpoint-http-toggle"><input type="checkbox" checked={profileDraft.allowInsecureHttp} onChange={(e) => setProfileDraft((current) => ({...current,allowInsecureHttp:e.target.checked}))}/><span><strong>{ui.allowHttpRemote}</strong><small>{ui.allowHttpWarning}</small></span></label>
              {profileDraft.providerId === "llama_cpp" && <label className="draft-path-field profile-server-path-field"><span>{ui.llamaServerPathLabel} <i className="help-dot" title={ui.llamaServerPathTooltip}>?</i></span><div className="path-field"><input name="asko-llama-server-executable" autoComplete="off" autoCapitalize="off" spellCheck={false} value={profileDraft.serverPath} onChange={(e) => setProfileDraft((current) => ({...current,serverPath:e.target.value}))} aria-description={ui.llamaServerPathPlaceholder}/><button type="button" className="secondary-button compact" onClick={async () => { const paths = await choosePaths(["exe"], false); if (paths[0]) setProfileDraft((current) => ({...current,serverPath:paths[0]})); }}>{locale.actions.browse}</button></div></label>}
              <label className="draft-path-field profile-model-path-field"><span>{ui.llamaModelFileLabel} <i className="help-dot" title={ui.llamaModelFileTooltip}>?</i></span><div className="path-field"><input name="asko-local-model-file" autoComplete="off" autoCapitalize="off" spellCheck={false} value={profileDraft.modelPath} onChange={(e) => setProfileDraft((current) => ({...current,modelPath:e.target.value}))} aria-description={ui.modelFileTypesPlaceholder}/><button type="button" className="secondary-button compact" onClick={async () => { const paths = await choosePaths(["gguf","safetensors","ckpt","bin","pt","pth"], false); if (paths[0]) setProfileDraft((current) => ({...current,modelPath:paths[0]})); }}>{locale.actions.browse}</button></div></label>
              <label className="profile-model-name-field"><span>{ui.modelNameOptionalLabel}</span><input name="asko-model-identifier" autoComplete="off" autoCapitalize="off" spellCheck={false} value={profileDraft.model} onChange={(e) => setProfileDraft((current) => ({...current,model:e.target.value}))} aria-description={ui.modelFetchFromApiPlaceholder}/></label>
              <label className="profile-api-key-field"><span>{ui.apiKeyEnvironmentLabel} <i className="help-dot" title={ui.apiKeyEnvironmentTooltip}>?</i></span><input name="asko-api-key-environment-variable" autoComplete="off" autoCapitalize="off" spellCheck={false} value={profileDraft.apiKeyEnv} onChange={(e) => setProfileDraft((current) => ({...current,apiKeyEnv:e.target.value}))}/></label>
              <label className="profile-policy-field"><span>{ui.policyNoteLabel} <i className="help-dot" title={ui.policyNoteTooltip}>?</i></span><input name="asko-connection-policy" autoComplete="off" autoCapitalize="off" spellCheck={false} value={profileDraft.policyNote} onChange={(e) => setProfileDraft((current) => ({...current,policyNote:e.target.value}))} aria-description={ui.modelPolicyInfoPlaceholder}/></label>
              <div className="profile-submit-field"><button className="primary-button add-profile-submit" type="submit" aria-label={ui.connectionPanelTitle} disabled={profileAdding}>{profileAdding ? <><span className="button-spinner"/> {locale.actions.add}…</> : <><Icon name="plus"/> <span>{ui.connectionPanelTitle}</span></>}</button></div>
            </div><div className="add-profile-note"><p>{ui.connectionSaveNotice}</p><p>{ui.apiKeyEnvSecurityHelp}</p></div></form>
          </section>}

          {section === "monitor" && <section className="page-section monitor-page">
            <div className="page-heading"><div><div className="eyebrow">ASKOZERO · {ui.monitorTitle}</div><h1>{ui.monitorTitle}</h1><p>{ui.monitorSubtitle}</p></div><Icon name="monitor" size={24}/></div>
            <div className="monitor-toolbar"><span className={`monitor-live-state ${systemMetrics ? "is-live" : ""}`}><i/>{systemMetrics ? ui.monitorLive : systemMonitorStarting ? locale.actions.loading : ui.monitorWaiting}</span><span>{systemMetrics ? formatAppTime(new Date(systemMetrics.timestampMs), config.language) : "—"}</span><button type="button" className="secondary-button compact" disabled={systemMonitorStarting} onClick={() => { setSystemMonitorStarting(true); void invoke("stop_system_monitor").then(() => invoke("start_system_monitor")).catch((error) => setSystemMonitorError(getBackendErrorMessageWithDetail(error, configRef.current.language))).finally(() => setSystemMonitorStarting(false)); }}><Icon name="refresh" size={14}/>{ui.monitorRefresh}</button></div>
            {systemMonitorError && <div className="inline-note monitor-error"><Icon name="warning" size={14}/><span>{systemMonitorError}</span></div>}
                <div className="panel settings-panel hardware-detection-panel monitor-hardware-panel">
                  <div className="panel-title"><div><strong>{ui.hardware}</strong><small>{ui.hardwareDetectDescription}</small></div><button className="secondary-button compact" disabled={hardwareLoading} onClick={() => void loadHardwareInfo()}>{hardwareLoading ? <><span className="button-spinner"/> {locale.actions.checking}</> : <><Icon name="refresh" size={14}/> {ui.detect}</>}</button></div>
                  {hardwareInfo ? <>
                    <div className="hardware-summary-grid">
                      <div className="hardware-summary-item"><small>{ui.processor}</small><strong>{hardwareInfo.cpuName || ui.unknownCpu}</strong><span>{hardwareInfo.cpuManufacturer || ui.unknownManufacturer} · {hardwareInfo.cpuArchitecture || ui.unknownArchitecture} · {formatAppMessage(ui.physicalCoresLabel, { physical: hardwareInfo.physicalCores ?? "—", logical: hardwareInfo.logicalCores ?? "—" })}</span></div>
                      <div className="hardware-summary-item"><small>{ui.memory}</small><strong>{(hardwareInfo.ramTotalMb / 1024).toFixed(1)} GB</strong><span>{ui.ramAvailable} {(hardwareInfo.ramAvailableMb / 1024).toFixed(1)} GB</span></div>
                      <div className="hardware-summary-item"><small>{ui.operatingSystem}</small><strong>{hardwareInfo.osName || ui.unknownCpu}</strong><span>{hardwareInfo.osVersion} · {hardwareInfo.osArchitecture || ui.unknownArchitecture}</span></div>
                    </div>
                    <div className="hardware-gpu-list"><strong>{ui.videoDevices}</strong>{hardwareInfo.gpus.length ? hardwareInfo.gpus.map((gpu, index) => <div className="hardware-gpu-row" key={`${gpu.name}-${index}`}><Icon name="monitor" size={16}/><div><strong>{gpu.name}</strong><small>{gpu.driverVersion ? `${ui.hardwareDriverLabel} ${gpu.driverVersion}` : ui.hardwareDriverNotReported}{gpu.dedicatedVideoMemoryMb ? ` · ${ui.hardwareDxgiLabel}: ${formatAppNumber(gpu.dedicatedVideoMemoryMb, config.language)} MB` : gpu.reportedAdapterRamMb && gpu.reportedAdapterRamMb < 4090 ? ` · ${ui.hardwareWmiLabel}: ${formatAppNumber(gpu.reportedAdapterRamMb, config.language)} MB` : ` · ${ui.hardwareMemoryUnconfirmed}`}</small>{gpu.dxgiDiagnostic && <small className="hardware-gpu-diagnostic" title={gpu.dxgiDiagnostic}>{ui.hardwareDxgiDiagnostic}: {gpu.dxgiDiagnostic}</small>}</div></div>) : <small>{ui.noVideoDevices}</small>}</div>
                    <div className="hardware-gpu-list"><strong>{ui.localDrives}</strong>{hardwareInfo.disks.length ? hardwareInfo.disks.map((disk,index) => <div className="hardware-gpu-row" key={`${disk.name}-${index}`}><Icon name="hard-drive" size={16}/><div><strong>{disk.name} · {formatAppMessage(ui.diskFreeOf, { free: (disk.freeMb / 1024).toFixed(1), total: (disk.totalMb / 1024).toFixed(1) })}</strong><small>{disk.filesystem || ui.noFilesystem}</small></div></div>) : <small>{ui.localDrivesUnavailable}</small>}</div>
                    <div className="hardware-inventory-meta">
                      <div className="hardware-tools-row"><span>{ui.toolsInPath}: {hardwareInfo.detectedTools.length ? hardwareInfo.detectedTools.join(", ") : ui.noExtraCli}</span><small>{ui.source}: {hardwareInfo.source}. {ui.hardwareInventoryNote}</small></div>
                      {(hardwareInfo.warningCodes?.length ?? hardwareInfo.warnings.length) > 0 && <div className="inline-note hardware-inventory-warning"><Icon name="info" size={14}/><span>{(hardwareInfo.warningCodes ?? []).map((code) => code === "vram_reported_by_cim_is_approximate" ? ui.hardwareWarningVramApprox : code === "vram_capacity_unconfirmed" || code === "dxgi_vram_unavailable" ? ui.hardwareWarningVramUnconfirmed : code === "no_video_adapters_returned" ? ui.hardwareWarningGpuMissing : copy.unknownWarning).join("; ") || formatAppMessage(ui.hardwareDetectedWithWarnings, { details: hardwareInfo.warnings.length })}</span></div>}
                    </div>
                  </> : <div className="hardware-empty-state"><Icon name="cpu" size={22}/><span>{ui.hardwareDiscoveryEmpty}</span></div>}
                </div>
            <div className="monitor-metric-grid">
              <article className="panel monitor-metric-card"><div className="monitor-metric-head"><span><Icon name="cpu" size={16}/>{ui.monitorCpu}</span><strong>{systemMetrics ? `${systemMetrics.cpuPercent.toFixed(0)}%` : "—"}</strong></div><div className="monitor-meter"><i style={{width: `${systemMetrics ? Math.max(0, Math.min(100, systemMetrics.cpuPercent)) : 0}%`}}/></div><small>{systemMetrics ? `${systemMetrics.cpuPhysicalCores || "—"} ${ui.monitorPhysicalCores} · ${systemMetrics.cpuLogicalCores || "—"} ${ui.monitorLogicalCores}` : ui.monitorNoData}</small><div className="monitor-sparkline">{systemMetricsHistory.length > 1 && <svg viewBox="0 0 100 28" preserveAspectRatio="none" aria-hidden="true"><polyline points={systemMetricsHistory.map((item,index) => `${(index / Math.max(1, systemMetricsHistory.length - 1))*100},${27 - Math.max(0,Math.min(100,item.cpuPercent))*0.25}`).join(" ")} fill="none" stroke="currentColor" strokeWidth="1.7" vectorEffect="non-scaling-stroke"/></svg>}</div></article>
              <article className="panel monitor-metric-card"><div className="monitor-metric-head"><span><Icon name="memory" size={16}/>{ui.monitorRam}</span><strong>{systemMetrics ? `${systemMetrics.ramPercent.toFixed(0)}%` : "—"}</strong></div><div className="monitor-meter"><i style={{width: `${systemMetrics ? Math.max(0, Math.min(100, systemMetrics.ramPercent)) : 0}%`}}/></div><small>{systemMetrics ? `${formatBytes(systemMetrics.ramUsedBytes, config.language)} / ${formatBytes(systemMetrics.ramTotalBytes, config.language)} · ${ui.monitorFree}: ${formatBytes(systemMetrics.ramAvailableBytes, config.language)}` : ui.monitorNoData}</small><div className="monitor-sparkline">{systemMetricsHistory.length > 1 && <svg viewBox="0 0 100 28" preserveAspectRatio="none" aria-hidden="true"><polyline points={systemMetricsHistory.map((item,index) => `${(index / Math.max(1, systemMetricsHistory.length - 1))*100},${27 - Math.max(0,Math.min(100,item.ramPercent))*0.25}`).join(" ")} fill="none" stroke="currentColor" strokeWidth="1.7" vectorEffect="non-scaling-stroke"/></svg>}</div></article>
              <article className="panel monitor-metric-card"><div className="monitor-metric-head"><span><Icon name="gpu" size={16}/>{ui.monitorGpu}</span><strong>{systemMetrics?.gpuPercent !== null && systemMetrics?.gpuPercent !== undefined ? `${systemMetrics.gpuPercent.toFixed(0)}%` : ui.monitorUnavailable}</strong></div><div className="monitor-meter"><i style={{width: `${systemMetrics?.gpuPercent != null ? Math.max(0, Math.min(100, systemMetrics.gpuPercent)) : 0}%`}}/></div><small>{systemMetrics?.gpuName || hardwareInfo?.gpus.map((gpu) => gpu.name).filter(Boolean).join(", ") || ui.monitorNoGpu}</small><div className="monitor-sparkline">{systemMetricsHistory.length > 1 && <svg viewBox="0 0 100 28" preserveAspectRatio="none" aria-hidden="true"><polyline points={systemMetricsHistory.map((item,index) => `${(index / Math.max(1, systemMetricsHistory.length - 1))*100},${27 - Math.max(0,Math.min(100,item.gpuPercent ?? 0))*0.25}`).join(" ")} fill="none" stroke="currentColor" strokeWidth="1.7" vectorEffect="non-scaling-stroke"/></svg>}</div></article>
              <article className="panel monitor-metric-card monitor-vram-card"><div className="monitor-metric-head"><span><Icon name="hard-drive" size={16}/>{ui.monitorVram}</span><strong>{systemMetrics?.vramUsedMb != null ? (systemMetrics.vramTotalMb != null ? `${formatAppNumber(Math.round(systemMetrics.vramUsedMb), config.language)} / ${formatAppNumber(Math.round(systemMetrics.vramTotalMb), config.language)} MB` : `${formatAppNumber(Math.round(systemMetrics.vramUsedMb), config.language)} MB`) : ui.monitorUnavailable}</strong></div><div className="monitor-meter"><i style={{width: `${systemMetrics?.vramUsedMb != null && systemMetrics?.vramTotalMb ? Math.max(0, Math.min(100, systemMetrics.vramUsedMb / systemMetrics.vramTotalMb * 100)) : 0}%`}}/></div>{systemMetrics?.vramUsedMb != null && systemMetrics.vramTotalMb == null && <small className="monitor-vram-note">{formatAppMessage(ui.monitorVramUsedOnly, { used: formatAppNumber(Math.round(systemMetrics.vramUsedMb), config.language) })}</small>}<small className="monitor-metric-source" title={systemMetrics?.gpuSource || ui.monitorGpuMetricsUnavailable}>{getGpuTelemetrySourceLabel(systemMetrics?.gpuSource) || ui.monitorGpuMetricsUnavailable}</small><div className="monitor-sparkline">{systemMetricsHistory.length > 1 && <svg viewBox="0 0 100 28" preserveAspectRatio="none" aria-hidden="true"><polyline points={getVramSparklinePoints(systemMetricsHistory)} fill="none" stroke="currentColor" strokeWidth="1.7" vectorEffect="non-scaling-stroke"/></svg>}</div></article>
            </div>
            {hardwareInfo?.gpus.length && (systemMetrics?.gpuPercent == null || systemMetrics?.vramUsedMb == null || systemMetrics?.vramTotalMb == null) ? <div className="inline-note monitor-gpu-diagnostic"><Icon name="info" size={14}/><span>{ui.monitorGpuTelemetryHelp}</span></div> : null}
            <div className="monitor-detail-grid">
              <section className="panel monitor-process-panel"><div className="panel-title"><div><strong>{ui.monitorProcesses}</strong><small>{ui.monitorProcessesDescription}</small></div><Icon name="monitor" size={18}/></div>
                {systemMetrics?.processes?.length ? <div className="monitor-process-list"><div className="monitor-process-row monitor-process-header"><span>{ui.monitorProcessName}</span><span>PID</span><span>{ui.monitorProcessCpuShare}</span><span>RAM</span></div>{systemMetrics.processes.map((process) => {
                  const logicalCores = Math.max(1, systemMetrics.cpuLogicalCores || 1);
                  const coreEquivalent = process.cpuCoresEquivalent ?? process.cpuPercent / 100;
                  const cpuShare = process.cpuSharePercent ?? process.cpuPercent / logicalCores;
                  return <div className="monitor-process-row" key={`${process.pid}-${process.name}`}><strong title={process.name}>{process.name}</strong><span>{process.pid}</span><span className="monitor-process-cpu" title={formatAppMessage(ui.monitorProcessCpuRawHelp, { raw: process.cpuPercent.toFixed(1), count: coreEquivalent.toFixed(1) })}><strong>{Math.max(0, Math.min(100, cpuShare)).toFixed(1)}%</strong><small>{formatAppMessage(ui.monitorProcessCpuCores, { count: coreEquivalent.toFixed(1) })}</small></span><span>{formatBytes(process.memoryBytes, config.language)}</span></div>;
                })}</div> : <div className="monitor-empty">{systemMetrics ? ui.monitorNoProcesses : ui.monitorNoData}</div>}
              </section>
              <section className="panel monitor-secondary-panel"><div className="panel-title"><div><strong>{ui.monitorAdditionalMetrics}</strong><small>{ui.monitorAdditionalDescription}</small></div><Icon name="monitor" size={18}/></div>
                <div className="monitor-secondary-list"><div><span>{ui.monitorCpuFrequency}</span><strong>{systemMetrics?.cpuFrequencyMhz != null ? `${(systemMetrics.cpuFrequencyMhz/1000).toFixed(2)} GHz` : ui.monitorUnavailable}</strong></div><div><span>{ui.monitorCpuTemperature}</span><strong>{systemMetrics?.cpuTemperatureC != null ? `${systemMetrics.cpuTemperatureC.toFixed(0)} °C` : ui.monitorUnavailable}</strong></div><div><span>{ui.monitorGpuTemperature}</span><strong>{systemMetrics?.gpuTemperatureC != null ? `${systemMetrics.gpuTemperatureC.toFixed(0)} °C` : ui.monitorUnavailable}</strong></div><div><span>{ui.monitorSwap}</span><strong>{systemMetrics ? `${formatBytes(systemMetrics.swapUsedBytes, config.language)} / ${formatBytes(systemMetrics.swapTotalBytes, config.language)}` : "—"}</strong></div></div>
                <div className="monitor-disk-list">{systemMetrics?.disks?.map((disk) => <div key={disk.mount}><span>{disk.mount}</span><strong>{formatBytes(disk.freeBytes, config.language)} {ui.monitorFree}</strong></div>)}</div>
              </section>
            </div>
            <small className="monitor-footnote">{ui.monitorAccuracyNote}</small>
          </section>}

          {section === "journal" && <section className="page-section journal-page">
            <div className="page-heading"><div><div className="eyebrow">{journalCopy.eventHistory}</div><h1>{ui.activityLogTitle}</h1><p>{ui.activityLogDescription}</p></div><button className="secondary-button" disabled={journalRefreshing} onClick={async () => { if (journalRefreshing) return; setJournalRefreshing(true); try { const snapshot = await loadAppState(configRef.current.language); setJournal(snapshot.journal); notify(journalCopy.refreshSuccess, "success"); } catch (error) { notify(`${journalCopy.refreshFailed} ${getBackendErrorMessage(error, configRef.current.language)}`, "error"); } finally { setJournalRefreshing(false); } }}>{journalRefreshing ? <><span className="button-spinner"/> {locale.actions.refreshing}</> : <><Icon name="refresh"/> {locale.actions.refresh}</>}</button></div>
            <div className="journal-stat-grid"><div className="panel stat-card"><span>{journalCopy.totalRecords}</span><strong>{journal.length}</strong><small>{journalCopy.eventHistory}</small></div><div className="panel stat-card"><span>{journalCopy.activeTasks}</span><strong>{new Set(journal.filter((x) => x.status === "running").map((x) => x.taskId)).size}</strong><small>{journalCopy.runningNow}</small></div><div className="panel stat-card"><span>{journalCopy.warnings}</span><strong>{journal.filter((x) => ["warning","error"].includes(x.level) || ["failed","cancelled"].includes(x.status)).length}</strong><small>{journalCopy.errorsAndStops}</small></div></div>
            <div className="panel journal-table-panel"><div className="journal-toolbar-v2"><div className="journal-filter-list" role="group" aria-label={journalCopy.filters}><button className={`journal-filter-button ${journalFilter === "all" ? "selected" : ""}`} onClick={() => setJournalFilter("all")}>{journalCopy.all}</button><button className={`journal-filter-button ${journalFilter === "training" ? "selected" : ""}`} onClick={() => setJournalFilter("training")}>{journalCopy.training}</button><button className={`journal-filter-button ${journalFilter === "image_generation" ? "selected" : ""}`} onClick={() => setJournalFilter("image_generation")}>{journalCopy.images}</button><button className={`journal-filter-button ${journalFilter === "video_generation" ? "selected" : ""}`} onClick={() => setJournalFilter("video_generation")}>{journalCopy.video}</button><button className={`journal-filter-button ${journalFilter === "network" ? "selected" : ""}`} onClick={() => setJournalFilter("network")}>{journalCopy.network}</button><button className={`journal-filter-button ${journalFilter === "voice" ? "selected" : ""}`} onClick={() => setJournalFilter("voice")}>{journalCopy.voice}</button><button className={`journal-filter-button ${journalFilter === "errors" ? "selected" : ""}`} onClick={() => setJournalFilter("errors")}>{journalCopy.errors}</button></div><div className="journal-actions-v2"><div className="journal-search-v2"><Icon name="search" size={15}/><input value={journalQuery} onChange={(e) => setJournalQuery(e.target.value)} aria-description={journalCopy.search}/></div><button className="secondary-button compact journal-clear-v2" disabled={journalClearing || journal.length === 0} title={journalCopy.clearTitle} onClick={async () => { if (journalClearing || journal.length === 0) return; const approved = await requestProtectorApproval("clear_activity_log", () => confirm(journalCopy.clearConfirm, {title:journalCopy.clearTitle,kind:"warning"}), "activity-log"); if (!approved) return; setJournalClearing(true); try { const removed = await invoke<number>("clear_process_journal"); setJournal([]); setJournalQuery(""); setJournalFilter("all"); notify(journalCopy.clearSuccess.replace("{count}", String(removed)), "success"); } catch (error) { notify(`${journalCopy.clearFailed} ${getBackendErrorMessage(error, configRef.current.language)}`, "error"); } finally { setJournalClearing(false); } }}>{journalClearing ? <><span className="button-spinner"/> {journalCopy.clearing}</> : <><Icon name="trash" size={13}/> {journalCopy.clear}</>}</button></div></div>
              <div className="journal-table-scroll"><table className="journal-table"><thead><tr><th>{journalCopy.event}</th><th>{journalCopy.type}</th><th>{journalCopy.status}</th><th>{journalCopy.time}</th><th>{journalCopy.task}</th></tr></thead><tbody>{filteredJournal.map((entry) => { const localizedWorkerMessage = getWorkerJournalMessage(entry, config.language); const displayedMessage = localizedWorkerMessage ?? (entry.errorCode ? getBackendErrorMessageForCode(entry.errorCode, config.language) : getJournalEventFallback(entry.level, journalCopy)); return <tr key={entry.id}><td><div className="journal-message"><span className={`level-dot ${entry.level}`}/><span className="journal-message-text" title={displayedMessage}>{displayedMessage}</span>{entry.message && (!localizedWorkerMessage || !!entry.errorCode || entry.level === "warning") && entry.message !== displayedMessage && !["log", "stage", "progress"].includes(entry.message) && <details className="journal-row-details"><summary>{journalCopy.technicalDetails}</summary><p>{entry.message}</p></details>}</div></td><td><span className="type-pill">{getJournalTaskLabel(entry.taskType, journalCopy)}</span></td><td><span className={`status-text ${entry.status}`}>{getJournalStatusLabel(entry.status, journalCopy)}</span></td><td>{formatAppDateTime(new Date(entry.timestamp), config.language)}</td><td><code>{entry.taskId.slice(0,8)}</code></td></tr>; })}</tbody></table>{filteredJournal.length === 0 && <div className="empty-table">{journalCopy.empty}</div>}</div>
            </div>
          </section>}

          {section === "help" && <section className="page-section faq-page">
            <div className="page-heading"><div><div className="eyebrow">{ui.faqEyebrow}</div><h1>{ui.faqTitle}</h1><p>{ui.faqSubtitle}</p></div><Icon name="book" size={24}/></div>
            <div className="faq-grid">
              {[
                [ui.faqChatTitle, ui.faqChatAnswer], [ui.faqModelsTitle, ui.faqModelsAnswer],
                [ui.faqRefreshTitle, ui.faqRefreshAnswer], [ui.faqMediaTitle, ui.faqMediaAnswer],
                [ui.faqVoiceTitle, ui.faqVoiceAnswer], [ui.faqTrainingTitle, ui.faqTrainingAnswer],
                [ui.faqJournalTitle, ui.faqJournalAnswer], [ui.faqSettingsTitle, ui.faqSettingsAnswer],
              ].map(([question, answer]) => <details className="faq-item" key={question}><summary>{question}</summary><p>{answer}</p></details>)}
            </div>
          </section>}

          {section === "about" && <section className="page-section about-page">
            <div className="page-heading"><div><div className="eyebrow">{locale.aboutEyebrow}</div><h1>{locale.aboutTitle}</h1><p>{locale.project}</p></div><div className="about-brand-mark">AZ</div></div>
            <div className="panel about-panel">
              <div className="about-meta-row"><span>{locale.version}</span><strong>{APP_VERSION}</strong></div><div className="about-meta-row"><span>{ui.developmentBuildLabel}</span><strong>{APP_DEVELOPMENT_BUILD}</strong></div>
              <div className="about-meta-row"><span>{locale.telegram}</span><strong>{ui.telegramComingSoon}</strong></div>
              <label className="field-block about-language-field"><span>{locale.language}</span><select value={config.language || "en"} onChange={(event) => updateConfig({ language: event.target.value })}>{APP_LANGUAGE_OPTIONS.map(([code, name]) => <option value={code} key={code}>{name}</option>)}</select></label>
              <section className="about-theme-field" aria-labelledby="appearance-heading">
                <div className="theme-picker-heading">
                  <div>
                    <span id="appearance-heading">{getThemeUiCopy(config.language).appearance}</span>
                    <small>{getThemeUiCopy(config.language).note}</small>
                  </div>
                  <span className="theme-picker-current">{config.theme === "light-blue" ? getThemeUiCopy(config.language).lightBlue : getThemeUiCopy(config.language).darkEmerald}</span>
                </div>
                <div className="theme-choice-grid" role="group" aria-label={getThemeUiCopy(config.language).appearance}>
                  <button type="button" className={`theme-choice ${config.theme !== "light-blue" ? "selected" : ""}`} aria-pressed={config.theme !== "light-blue"} onClick={() => updateConfig({ theme: "dark-emerald" })}>
                    <span className="theme-preview theme-preview-dark" aria-hidden="true"><i/><span><b/><b/><em/></span></span>
                    <span className="theme-choice-copy"><strong>{getThemeUiCopy(config.language).darkEmerald}</strong><small>{getThemeUiCopy(config.language).darkDescription}</small></span>
                    <span className="theme-choice-check"><Icon name="check" size={14}/></span>
                  </button>
                  <button type="button" className={`theme-choice ${config.theme === "light-blue" ? "selected" : ""}`} aria-pressed={config.theme === "light-blue"} onClick={() => updateConfig({ theme: "light-blue" })}>
                    <span className="theme-preview theme-preview-light" aria-hidden="true"><i/><span><b/><b/><em/></span></span>
                    <span className="theme-choice-copy"><strong>{getThemeUiCopy(config.language).lightBlue}</strong><small>{getThemeUiCopy(config.language).lightDescription}</small></span>
                    <span className="theme-choice-check"><Icon name="check" size={14}/></span>
                  </button>
                </div>
              </section>
              <div className="info-row"><Icon name="info" size={16}/><span>{ui.mouseControlsHelp}</span></div>
              <p className="about-caption">{ui.aboutTechStack}</p>
            </div>
            <div className="panel about-panel qa-inline-panel"><div className="panel-title"><div><strong>{locale.qa.title}</strong><small>{locale.qa.description}</small></div><Icon name="shield"/></div>
              <div className="storage-location-row"><div><strong>{locale.qa.title}</strong><small>{qaStatus ? formatAppMessage(locale.qa.checks, { passed: qaStatus.passed, failed: qaStatus.failed, skipped: qaStatus.skipped, events: qaStatus.eventCount }) : locale.qa.unknown}</small></div><span className={`qa-state ${qaStatus?.overall ?? "unknown"}`}>{qaStatus?.overall === "healthy" ? locale.qa.healthy : qaStatus?.overall === "degraded" ? locale.qa.degraded : qaStatus?.overall === "critical" ? locale.qa.critical : locale.qa.unknown}</span></div>
              {qaStatus?.events.slice(-3).reverse().map((event) => {
                const eventSource = event.source === "model_endpoint" ? locale.qa.events.eventEndpoint : event.source === "model_generation" ? locale.qa.events.eventGeneration : locale.qa.events.eventOther;
                const eventStatus = event.status === "catalog_empty" ? locale.qa.events.eventCatalogEmpty : event.status === "catalog_available" ? locale.qa.events.eventCatalogAvailable : event.status === "catalog_probe_failed" ? locale.qa.events.eventCatalogFailed : event.status === "generation_verified" ? locale.qa.events.eventGenerationVerified : event.status === "cancelled" ? locale.qa.events.eventCancelled : event.status === "generation_failed" ? locale.qa.events.eventGenerationFailed : locale.qa.events.eventOther;
                return <div className="qa-event-row" key={event.id}><span className={`qa-event-severity ${event.severity}`}/><div><strong>{eventSource} · {eventStatus}</strong></div></div>;
              })}
            </div>
            <div className="panel about-panel"><div className="panel-title"><div><strong>{ui.currentConfigurationTitle}</strong><small>{ui.currentConfigurationDescription}</small></div><Icon name="info"/></div><div className="storage-location-row"><div><strong>{ui.configurationLanguageModel}</strong><small>{activeProfile ? `${activeProfile.name} · ${activeProfile.baseUrl}` : ui.connectionNotSelected}</small></div><span>{activeProfile?.model || ui.modelNotSelected}</span></div><div className="storage-location-row"><div><strong>{ui.configurationImageGeneration}</strong><small>{config.image.enginePath || ui.configurationEngineNotSelected}</small></div><span>{config.image.modelPath ? config.image.modelPath.split(/[\\/]/).pop() : ui.modelNotSelected}</span></div><div className="storage-location-row"><div><strong>{ui.configurationVideoGeneration}</strong><small>{config.video.baseUrl || ui.configurationEndpointNotSet}</small></div><span>{config.video.workflowGeneratePath ? ui.configurationWorkflowSet : ui.configurationWorkflowNotSelected}</span></div><div className="storage-location-row"><div><strong>{ui.configurationSpeechRecognition}</strong><small>{config.voice.whisperExecutable || ui.configurationWhisperNotConfigured}</small></div><span>{config.voice.whisperModelPath ? config.voice.whisperModelPath.split(/[\\/]/).pop() : ui.modelNotSelected}</span></div><div className="storage-location-row"><div><strong>{ui.speechSynthesis}</strong><small>{config.voice.piperExecutable || ui.configurationPiperNotConfigured}</small></div><span>{config.voice.piperModelPath ? config.voice.piperModelPath.split(/[\\/]/).pop() : ui.configurationNoVoiceSelected}</span></div><div className="storage-location-row"><div><strong>{ui.musicGeneration}</strong><small>{config.audio.baseUrl || ui.configurationEndpointNotSet}</small></div><span>{config.audio.workflowPath ? ui.configurationWorkflowSet : ui.configurationWorkflowNotSelected}</span></div><div className="storage-location-row"><div><strong>{ui.configurationContextManagement}</strong><small>{ui.configurationContextManagement}</small></div><span>{config.contextManagementEnabled ? formatAppMessage(ui.configurationEnabledWindow, {count:config.contextWindowMessages}) : ui.configurationDisabled}</span></div></div>
            <div className="panel about-panel storage-about-panel">
              <div className="panel-title"><div><strong>{ui.storageAndDataTitle}</strong><small>{ui.storageAndDataDescription}</small></div><Icon name="hard-drive"/></div>
              <div className="storage-root-row"><span>{ui.storageRootFolder}</span><code>{storageInfo?.root || ui.pathsNotLoaded}</code></div>
              <div className="storage-refresh-meta" role="status" aria-live="polite"><span><Icon name="clock" size={13}/>{ui.storageLastUpdated}: {storageLastSuccessfulAt ? formatAppDateTime(storageLastSuccessfulAt, config.language) : ui.pathsNotLoaded}</span><button type="button" className="text-button" disabled={storageRefreshBusy || storageBusy} onClick={() => void refreshStorageInfo({ force: true })}>{storageRefreshBusy ? locale.actions.refreshing : locale.actions.refresh}</button></div>
              <div className="storage-location-row"><div><strong>{ui.storageContextSummaryTitle}</strong><small>{ui.storageContextSummaryHelp}</small></div><span>{config.contextManagementEnabled ? formatAppMessage(ui.storageContextEnabledCount, {count:config.contextWindowMessages}) : ui.configurationDisabled}</span></div>
              {storageInfo?.locations.filter((location) => !location.isWorkspaceRoot).map((location) => <div className="storage-location-row" key={location.id}><div><strong>{storageLocationLabels[location.id] ?? location.id}</strong><small>{location.path}</small></div><span className={location.exists ? "positive-text" : "muted-text"}>{location.exists ? formatBytes(location.bytes, config.language) : ui.notCreated}</span></div>)}
              <div className="info-row"><Icon name="shield" size={16}/><span>{ui.storageDataPrivacyNotice}</span></div>
              {activeProfile && <div className="info-row"><Icon name="info" size={16}/><span>{formatAppMessage(ui.storageActiveEndpoint, {endpoint:(() => { try { const endpoint = new URL(activeProfile.baseUrl); const host = endpoint.hostname; const isLocal = host === "localhost" || host.endsWith(".localhost") || host === "127.0.0.1" || host === "::1"; return `${host}${endpoint.port ? `:${endpoint.port}` : ""} · ${isLocal ? ui.storageEndpointLocal : ui.storageEndpointExternal}`; } catch { return ui.storageEndpointUnrecognized; } })()})}.</span></div>}
              {!activeProfile && <div className="info-row"><Icon name="info" size={16}/><span>{ui.storageNoEndpointSelected}</span></div>}
            </div>
          </section>}

          {section === "settings" && <section className="page-section settings-page">
            <div className="page-heading"><div><div className="eyebrow">{ui.settingsEyebrow}</div><h1>{ui.settingsTitle}</h1><p>{ui.settingsDescription}</p></div><span className="saved-indicator"><Icon name="check" size={14}/> {ui.savedAutomatically}</span></div>
            <div className="settings-layout">
              <div className="settings-main">
                <div className="panel settings-panel"><div className="panel-title"><div><strong>{ui.activeLanguageModel} <i className="help-dot" title={ui.activeModelHelp}>?</i></strong><small>{ui.modelSwitchAvailable}</small></div><Icon name="brain"/></div><label className="field-block"><span>{ui.connectionProfile}</span><select value={config.activeProfileId} onChange={(e) => updateConfig({activeProfileId:e.target.value})}><option value="">{ui.profileNotSelected}</option>{config.profiles.map((profile) => <option key={profile.id} value={profile.id}>{profile.name}</option>)}</select></label>{activeProfile && <><label className="field-block"><span>{ui.modelOnServer}</span><select value={activeProfile.model} onChange={(e) => updateProfile(activeProfile.id,{model:e.target.value})}><option value="">{ui.profileNotSelected}</option>{activeProfile.model.trim() && !(modelsByProfile[activeProfile.id] ?? []).some((model) => model.id === activeProfile.model || model.name === activeProfile.model) && <option value={activeProfile.model}>{activeProfile.model}</option>}{(modelsByProfile[activeProfile.id] ?? []).map((model) => <option key={model.id} value={model.id}>{model.name}</option>)}</select></label><div className="settings-row"><span title={ui.modelEndpointDiscoveryHelp}>{locale.probe.refreshModels}</span><button className="secondary-button compact" onClick={() => void refreshProfileModels(activeProfile).catch((error) => notify(getBackendErrorMessageWithDetail(error, configRef.current.language), "error"))}><Icon name="refresh" size={14}/> {locale.actions.refresh}</button></div></>}
                  {activeProfile && <label className="toggle-row"><input type="checkbox" checked={activeProfile.allowInsecureHttp} onChange={(e) => updateProfile(activeProfile.id,{allowInsecureHttp:e.target.checked})}/><span><strong>{ui.allowHttpRemote}</strong><small>{ui.allowHttpWarning}</small></span></label>}
                  <label className="field-block"><span>{ui.providerPolicy}</span><textarea rows={2} value={activeProfile?.policyNote ?? ""} onChange={(e) => activeProfile && updateProfile(activeProfile.id,{policyNote:e.target.value})} aria-description={ui.policyUnknownPlaceholder}/></label><div className="info-row"><Icon name="shield" size={16}/><span>{ui.policyUnknownMeaning}</span></div>
                </div>
                <div className="panel settings-panel"><div className="panel-title"><div><strong>{ui.workingEnvironment} <i className="help-dot" title={ui.workingEnvironmentDescription}>?</i></strong><small>{ui.workingEnvironmentDescription}</small></div><Icon name="folder"/></div>
                  <div className="path-field"><label><span>{ui.dataRootLabel} <i className="help-dot" title={ui.storageAndDataDescription}>?</i></span><input value={dataRoot} readOnly aria-description={ui.storageAndDataDescription}/></label><button className="secondary-button" disabled={storageBusy} onClick={() => void changeDataRoot()}>{ui.dataRootChooseDrive}</button></div>
                  <small className="helper-note">{ui.storageAndDataDescription}</small>
                  <div className="path-field"><label>{ui.workspace}<input value={workspacePathDisplay} onChange={(e) => updateConfig({workspaceDir:e.target.value})} aria-description={ui.workspacePlaceholder}/></label><button className="secondary-button" onClick={async () => { const path = await chooseDirectory(); if (path) updateConfig({workspaceDir:path}); }}>{locale.actions.browse}</button></div>
                  <div className="path-field"><label>{ui.pythonExecutable}<input value={config.pythonExecutable} onChange={(e) => updateConfig({pythonExecutable:e.target.value})} aria-description="python"/></label><button className="secondary-button" onClick={async () => { const paths = await choosePaths(["exe"], false); if (paths[0]) updateConfig({pythonExecutable:paths[0]}); }}>{locale.actions.browse}</button></div>
                </div>
                <div className="panel settings-panel storage-management-panel">
                  <div className="panel-title"><div><strong>{ui.storage} <i className="help-dot" title={ui.storageAndDataDescription}>?</i></strong><small>{ui.storageDescription}</small></div><Icon name="hard-drive"/></div>
                  <div className="storage-root-row"><span>{ui.rootDirectory}</span><code>{storageInfo?.root || ui.loadingPath}</code></div>
                  <div className="storage-refresh-meta" role="status" aria-live="polite"><span><Icon name="clock" size={13}/>{ui.storageLastUpdated}: {storageLastSuccessfulAt ? formatAppDateTime(storageLastSuccessfulAt, config.language) : ui.pathsNotLoaded}</span><button type="button" className="text-button" disabled={storageRefreshBusy || storageBusy} onClick={() => void refreshStorageInfo({ force: true })}>{storageRefreshBusy ? locale.actions.refreshing : locale.actions.refresh}</button></div>
                  {storageInfo ? <div className="storage-location-list">{storageInfo.locations.map((location) => <div className="storage-location-row" key={`${location.id}-${location.path}`}><div><strong>{storageLocationLabels[location.id] ?? location.id}</strong><small title={location.path}>{location.path}</small></div><span className={location.exists ? "positive-text" : "muted-text"}>{!location.exists ? ui.notCreated : location.isWorkspaceRoot ? ui.rootDirectory : formatBytes(location.bytes, config.language)}</span><button className="icon-button" title={ui.openFolder} disabled={!location.exists} onClick={() => void invoke("open_in_file_manager", { path: location.path }).catch((error) => notify(getBackendErrorMessage(error, configRef.current.language), "error"))}><Icon name="external" size={14}/></button></div>)}</div> : <div className="empty-table">{ui.pathsNotLoaded}</div>}
                  <div className="storage-actions"><button className="secondary-button" disabled={storageBusy} onClick={() => void prepareStorageFolders()}>{storageBusy ? <><span className="button-spinner"/> {ui.storagePreparingFolders}</> : <><Icon name="folder" size={14}/> {ui.createDefaultFolders}</>}</button><button className="secondary-button danger-action" disabled={storageBusy || !storageInfo?.cacheExists || storageInfo.cacheBytes === 0} onClick={() => void clearStorageCache()}><Icon name="trash" size={14}/> {ui.clearCache} ({formatBytes(storageInfo?.cacheBytes ?? 0, config.language)})</button></div>
                  <small className="helper-note">{ui.storageFolderLifecycleHelp}</small>
                </div>

              </div>
              <aside className="settings-side">
                <div className="panel settings-info-panel identity-settings-panel">
                  <div className="panel-title"><div><strong>{ui.identitySettingsTitle}</strong><small>{ui.identitySettingsDescription}</small></div><Icon name="brain"/></div>
                  <label className="field-block"><span>{ui.identityAssistantLabel}</span><select value={config.identityMode} onChange={(event) => updateConfig({ identityMode: event.target.value as AppConfig["identityMode"] })}><option value="askozero">ASKOZERO</option><option value="base_model">{ui.identityBaseModelOption}</option><option value="custom">{ui.identityCustomOption}</option></select></label>
                  {config.identityMode === "custom" && <label className="field-block"><span>{ui.identityNameLabel}</span><input value={config.assistantName} onChange={(event) => updateConfig({ assistantName: event.target.value })} aria-description={ui.identityNamePlaceholder}/></label>}
                  <label className="field-block"><span>{ui.identitySystemInstruction}</span><textarea rows={5} value={getAssistantPromptForLanguage(config.assistantSystemPrompt, config.language)} onChange={(event) => updateConfig({ assistantSystemPrompt: event.target.value })} aria-description={ui.identitySystemPlaceholder}/></label>
                  <small className="helper-note">{ui.identitySystemHelp}</small>
                </div>
                <div className="panel settings-info-panel resource-policy-panel"><div className="panel-title"><div><strong>{ui.resourcePolicyTitle}</strong><small>{ui.resourcePolicyDescription}</small></div><Icon name="cpu"/></div><label className="field-block"><span>{ui.resourcePolicyModeLabel}</span><select value={config.resourceMode} onChange={(event) => updateConfig({resourceMode:event.target.value as AppConfig["resourceMode"]})}><option value="automatic">{ui.resourcePolicyAutomatic}</option><option value="balanced">{ui.resourcePolicyBalanced}</option><option value="performance">{ui.resourcePolicyMinimum}</option></select></label><small className="helper-note">{ui.resourcePolicyHelp}</small></div>
                <div className="panel settings-info-panel context-settings-panel"><div className="panel-title"><div><strong>{ui.contextPanelTitle}</strong><small>{ui.contextPanelDescription}</small></div><Icon name="chat"/></div><label className="toggle-row"><input type="checkbox" checked={config.contextManagementEnabled} onChange={(event) => updateConfig({contextManagementEnabled:event.target.checked})}/><span><strong>{ui.contextAutoCompress}</strong><small>{ui.contextAutoCompressHelp}</small></span></label><label className="field-block"><span>{ui.contextRecentMessagesLabel}</span><NumberField min={6} max={100} step={2} emptyValue={24} value={config.contextWindowMessages} onChange={(value) => updateConfig({contextWindowMessages:Math.max(6, Math.min(100, Math.round(value / 2) * 2))})}/></label><small className="helper-note">{ui.contextSummaryHelp}</small></div>
                <div id="voice-engine-settings" className="panel settings-info-panel voice-settings-panel voice-engine-settings-panel">
                  <div className="panel-title"><div><strong>{ui.voiceInputSettingsTitle}</strong><small>{ui.voiceInputSettingsDescription}</small></div><Icon name="mic"/></div>
                  <div className="path-field"><label>{ui.voiceWhisperExecutableLabel}<input value={config.voice.whisperExecutable} onChange={(event) => updateConfig({voice:{...config.voice, whisperExecutable:event.target.value}})} aria-description={ui.voiceWhisperExecutablePlaceholder}/></label><button className="secondary-button" onClick={async () => { const paths = await choosePaths(["exe"], false); if (paths[0]) updateConfig({voice:{...config.voice, whisperExecutable:paths[0]}}); }}>{locale.actions.browse}</button></div>
                  <div className="path-field"><label>{ui.voiceWhisperModelLabel}<input value={config.voice.whisperModelPath} onChange={(event) => updateConfig({voice:{...config.voice, whisperModelPath:event.target.value}})} aria-description={ui.voiceWhisperModelPlaceholder}/></label><button className="secondary-button" onClick={async () => { const paths = await choosePaths(undefined, false); if (paths[0]) updateConfig({voice:{...config.voice, whisperModelPath:paths[0]}}); }}>{locale.actions.browse}</button></div>
                  <label className="field-block"><span>{ui.voiceRecognitionArgumentsLabel}</span><textarea rows={3} value={config.voice.recognitionArgumentsJson} onChange={(event) => updateConfig({voice:{...config.voice, recognitionArgumentsJson:event.target.value}})} spellCheck={false}/></label>
                  <small className="helper-note">{ui.voiceRecognitionArgumentsHelp}</small>
                  <div className="settings-grid compact-grid"><label><span>{ui.voiceRecognitionLanguage}</span><select value={config.voice.language} onChange={(event) => updateConfig({voice:{...config.voice, language:event.target.value}})}><option value="auto">{ui.voiceAutoDetect}</option><option value="ru">Русский</option><option value="en">English</option><option value="zh">中文</option><option value="es">Español</option><option value="de">Deutsch</option><option value="fr">Français</option><option value="pt">Português</option><option value="hi">हिन्दी</option><option value="bn">বাংলা</option><option value="id">Bahasa Indonesia</option><option value="ur">اردو</option><option value="ja">日本語</option><option value="ko">한국어</option><option value="ar">العربية</option></select></label><label><span>{ui.voiceCpuThreadsLabel} <i className="help-dot" title={ui.voiceCpuThreadsTooltip}>?</i></span><NumberField min={1} max={16} step={1} value={config.voice.threads} onChange={(value) => updateConfig({voice:{...config.voice, threads:Math.max(1, Math.min(16, Math.trunc(value)))}})}/></label></div>
                  <div className="settings-row voice-model-folder-actions"><button className="secondary-button compact" onClick={() => void invoke<string>("open_voice_models_folder", { engine: "recognition" }).then((path) => notify(formatAppMessage(ui.voiceFolderPathNotice, { path }))).catch((error) => notify(`${ui.voiceModelsFolderOpenFailed} ${getBackendErrorMessage(error, configRef.current.language)}`, "error"))}><Icon name="folder" size={13}/> {ui.voiceWhisperDirectoryButton}</button><button className="secondary-button compact" onClick={() => void invoke<string>("open_voice_models_folder", { engine: "synthesis" }).then((path) => notify(formatAppMessage(ui.voiceFolderPathNotice, { path }))).catch((error) => notify(`${ui.voiceModelsFolderOpenFailed} ${getBackendErrorMessage(error, configRef.current.language)}`, "error"))}><Icon name="folder" size={13}/> {ui.voicePiperDirectoryButton}</button><button className="secondary-button compact" disabled={voiceChecking} onClick={() => void checkVoiceEngine()}>{voiceChecking ? <><span className="button-spinner"/> {locale.actions.checking}</> : <><Icon name="check" size={14}/> {ui.voiceCheckWhisperButton}</>}</button></div>
                  <small className="helper-note">{ui.voiceRecognizedSpeechHelp}</small>
                  <div className="voice-tts-settings"><strong>{ui.voiceCurrentTtsEngine}</strong><small className="helper-note">{ui.voicePiperInstallHelp}</small><div className="path-field"><label>{ui.voicePiperExecutableLabel}<input value={config.voice.piperExecutable} onChange={(event) => updateConfig({voice:{...config.voice,piperExecutable:event.target.value}})} aria-description={ui.voicePiperExecutablePlaceholder}/></label><button className="secondary-button" onClick={async () => { const paths = await choosePaths(["exe"], false); if (paths[0]) updateConfig({voice:{...config.voice,piperExecutable:paths[0]}}); }}>{locale.actions.browse}</button></div><div className="path-field"><label>{ui.voicePiperModelLabel}<input value={config.voice.piperModelPath} onChange={(event) => updateConfig({voice:{...config.voice,piperModelPath:event.target.value}})} aria-description={ui.voicePiperModelPlaceholder}/></label><button className="secondary-button" onClick={async () => { const paths = await choosePaths(undefined, false); if (paths[0]) updateConfig({voice:{...config.voice,piperModelPath:paths[0]}}); }}>{locale.actions.browse}</button></div><label className="field-block"><span>{ui.voiceSynthesisArgumentsLabel}</span><textarea rows={3} value={config.voice.synthesisArgumentsJson} onChange={(event) => updateConfig({voice:{...config.voice, synthesisArgumentsJson:event.target.value}})} spellCheck={false}/></label><small className="helper-note">{ui.voiceSynthesisArgumentsHelp}</small><label className="field-block"><span>{ui.voiceSpeakerIdLabel}</span><input value={config.voice.piperSpeaker} onChange={(event) => updateConfig({voice:{...config.voice,piperSpeaker:event.target.value}})} aria-description={ui.voiceOptional}/></label><label className="field-block"><span>{formatAppMessage(ui.voiceSpeechSpeedLabel, { speed: config.voice.piperLengthScale.toFixed(2) })}</span><input type="range" min="0.75" max="1.35" step="0.05" value={config.voice.piperLengthScale} onChange={(event) => updateConfig({voice:{...config.voice,piperLengthScale:Number(event.target.value)}})}/><small className="helper-note">{ui.voiceSpeechSpeedHelp}</small></label></div>
                  <button className="text-button full-button" onClick={() => setSection("voice")}>{ui.voiceOpenVoiceStudio} <Icon name="arrow" size={13}/></button>
                </div>
                <div className="panel settings-info-panel planned-provider-panel"><div className="panel-title"><div><strong>{ui.providerPlannedTitle}</strong><small>{ui.providerPlannedStatus}</small></div><Icon name="external"/></div><p>{ui.providerPlannedHelp}</p></div>
                <div className="panel settings-info-panel"><div className="panel-title"><div><strong>{ui.activeModelPanelTitle}</strong><small>{ui.activeModelPanelHelp}</small></div><Icon name="brain"/></div><label className="field-block"><span>{ui.connectionProfile}</span><select value={config.activeProfileId} onChange={(e) => setActiveProfile(e.target.value)}><option value="">{ui.profileNotSelected}</option>{config.profiles.map((profile) => <option key={profile.id} value={profile.id}>{profile.name}</option>)}</select></label>{activeProfile && <label className="field-block"><span>{ui.mediaModelLabel}</span><select value={activeProfile.model} onChange={(e) => updateProfile(activeProfile.id,{model:e.target.value})}><option value="">{ui.profileNotSelected}</option>{activeProfile.model.trim() && !(modelsByProfile[activeProfile.id] ?? []).some((model) => model.id === activeProfile.model || model.name === activeProfile.model) && <option value={activeProfile.model}>{activeProfile.model}</option>}{(modelsByProfile[activeProfile.id] ?? []).map((model) => <option key={model.id} value={model.id}>{model.name}</option>)}</select></label>}<button className="secondary-button full-button" disabled={refreshingAll} onClick={() => void refreshAllModels()}>{refreshingAll ? <><span className="button-spinner"/> {locale.actions.checking}</> : <><Icon name="refresh"/> {locale.probe.refreshModels}</>}</button></div>
                <div className="panel settings-info-panel"><div className="panel-title"><div><strong>{ui.migrationPanelTitle}</strong><small>{ui.migrationPanelDescription}</small></div><Icon name="arrow"/></div><p>{ui.migrationPanelHelp}</p><button className="secondary-button full-button" disabled={migrationBusy} onClick={() => void migrateV04()}>{migrationBusy ? <><span className="button-spinner"/> {ui.migrationBusy}</> : <><Icon name="folder"/> {ui.migrationImportButton}</>}</button></div>
                <div className="panel settings-info-panel"><div className="panel-title"><div><strong>{ui.autoDiscoveryTitle}</strong><small>{ui.autoDiscoveryDescription}</small></div><Icon name="search"/></div><p>{ui.autoDiscoveryHelp}</p>{config.modelScanPaths.length > 0 && <div className="scan-path-list">{config.modelScanPaths.map((path) => <div className="scan-path-row" key={path}><span title={path}>{path}</span><button className="icon-button" title={ui.autoDiscoveryRemoveFolder} onClick={() => void removeModelScanPath(path)}>×</button></div>)}</div>}<button className="secondary-button full-button" onClick={autoDiscoverLocalServers}><Icon name="search"/> {ui.autoDiscoveryScanButton}</button><button className="text-button full-button" onClick={() => void runManualAiInspection()}>{ui.autoDiscoveryManualButton}</button></div>
                <div className="info-card"><Icon name="shield"/><div><strong>{ui.secretsLocalTitle}</strong><p>{ui.secretsLocalHelp}</p></div></div>
              </aside>
            </div>
          </section>}
        </div>
        {liveWorkspaceOpen && <section
          ref={liveWorkspaceDockRef}
          id="live-workspace-dock"
          className={`live-workspace-dock live-workspace-dock-${liveWorkspaceMode}`}
          style={liveWorkspaceDockStyle}
          role="region"
          aria-label={ui.liveWorkspaceTitle}
        >
          <div
            className="live-workspace-dock-header"
            onPointerDown={(event) => beginLiveWorkspacePointer(event, "drag")}
            onPointerMove={moveLiveWorkspacePointer}
            onPointerUp={finishLiveWorkspacePointer}
            onPointerCancel={finishLiveWorkspacePointer}
          >
            <div className="live-workspace-dock-heading"><strong>{ui.liveWorkspaceTitle}</strong><small>{ui.liveWorkspaceDescription}</small><span>{ui.liveWorkspaceMoveHint}</span></div>
            <div className="live-workspace-dock-actions">
              <span className={`monitor-live-state ${systemMetrics ? "is-live" : ""}`}><i/>{systemMetrics ? ui.monitorLive : systemMonitorStarting ? locale.actions.loading : ui.monitorWaiting}</span>
              <button type="button" className={`icon-button live-workspace-mode-button ${liveWorkspaceMode === "compact" ? "selected" : ""}`} title={ui.liveWorkspaceCompact} aria-label={ui.liveWorkspaceCompact} aria-pressed={liveWorkspaceMode === "compact"} onClick={() => changeLiveWorkspaceMode("compact")}><Icon name="layers" size={15}/></button>
              <button type="button" className={`icon-button live-workspace-mode-button ${liveWorkspaceMode === "full" ? "selected" : ""}`} title={ui.liveWorkspaceFull} aria-label={ui.liveWorkspaceFull} aria-pressed={liveWorkspaceMode === "full"} onClick={() => changeLiveWorkspaceMode("full")}><Icon name="monitor" size={15}/></button>
              <button type="button" className="icon-button" title={ui.liveWorkspaceDetach} aria-label={ui.liveWorkspaceDetach} onClick={() => void detachLiveWorkspace()}><Icon name="external" size={15}/></button>
              <button type="button" className="icon-button" title={ui.liveWorkspaceMinimize} aria-label={ui.liveWorkspaceMinimize} onClick={() => changeLiveWorkspaceMode("collapsed")}><Icon name="chevron" size={15}/></button>
            </div>
          </div>
          <div className="live-workspace-dock-body">
            <section className="live-workspace-resources">
              <div className="live-workspace-section-heading"><strong>{ui.monitorTitle}</strong><button type="button" className="text-button" onClick={() => setSection("monitor")}>{ui.monitorTitle} <Icon name="arrow" size={12}/></button></div>
              <div className="live-workspace-metric-grid">
                <article className="live-workspace-metric"><div><span>{ui.monitorCpu}</span><strong>{systemMetrics ? `${systemMetrics.cpuPercent.toFixed(0)}%` : "—"}</strong></div><svg viewBox="0 0 100 28" preserveAspectRatio="none" aria-hidden="true"><polyline points={getPercentSparklinePoints(systemMetricsHistory, (sample) => sample.cpuPercent)} fill="none" stroke="currentColor" strokeWidth="1.7" vectorEffect="non-scaling-stroke"/></svg></article>
                <article className="live-workspace-metric"><div><span>{ui.monitorRam}</span><strong>{systemMetrics ? `${systemMetrics.ramPercent.toFixed(0)}%` : "—"}</strong></div><svg viewBox="0 0 100 28" preserveAspectRatio="none" aria-hidden="true"><polyline points={getPercentSparklinePoints(systemMetricsHistory, (sample) => sample.ramPercent)} fill="none" stroke="currentColor" strokeWidth="1.7" vectorEffect="non-scaling-stroke"/></svg><small className="live-workspace-metric-detail">{systemMetrics ? `${formatBytes(systemMetrics.ramUsedBytes, config.language)} / ${formatBytes(systemMetrics.ramTotalBytes, config.language)}` : ui.monitorNoData}</small></article>
                <article className="live-workspace-metric"><div><span>{ui.monitorGpu}</span><strong>{systemMetrics?.gpuPercent != null ? `${systemMetrics.gpuPercent.toFixed(0)}%` : "—"}</strong></div><svg viewBox="0 0 100 28" preserveAspectRatio="none" aria-hidden="true"><polyline points={getPercentSparklinePoints(systemMetricsHistory, (sample) => sample.gpuPercent)} fill="none" stroke="currentColor" strokeWidth="1.7" vectorEffect="non-scaling-stroke"/></svg><small title={systemMetrics?.gpuName || ""}>{systemMetrics?.gpuName || hardwareInfo?.gpus.map((gpu) => gpu.name).filter(Boolean).join(", ") || ui.monitorNoGpu}</small></article>
                <article className="live-workspace-metric"><div><span>{ui.monitorVram}</span><strong>{systemMetrics?.vramUsedMb != null ? `${formatAppNumber(Math.round(systemMetrics.vramUsedMb), config.language)} MB` : "—"}</strong></div><svg viewBox="0 0 100 28" preserveAspectRatio="none" aria-hidden="true"><polyline points={getVramSparklinePoints(systemMetricsHistory)} fill="none" stroke="currentColor" strokeWidth="1.7" vectorEffect="non-scaling-stroke"/></svg><small className="live-workspace-metric-detail">{systemMetrics?.vramTotalMb != null ? `${formatAppNumber(Math.round(systemMetrics.vramTotalMb), config.language)} MB total` : systemMetrics?.vramUsedMb != null ? formatAppMessage(ui.monitorVramUsedOnly, { used: formatAppNumber(Math.round(systemMetrics.vramUsedMb), config.language) }) : ui.monitorUnavailable}</small></article>
              </div>
            </section>
            <section className="live-workspace-training live-workspace-activity">
              <div className="live-workspace-section-heading"><div><strong>{journalCopy.eventHistory}</strong><small>{formatAppMessage(ui.trainingMessageCount, { count: journal.length })}</small></div><button type="button" className="text-button" onClick={() => setSection("journal")}>{ui.activityLogTitle} <Icon name="arrow" size={12}/></button></div>
              <div className="live-workspace-activity-toolbar">
                <div className="live-workspace-activity-filters" role="group" aria-label={journalCopy.filters}>
                  {(["all", "training", "image_generation", "video_generation", "network", "voice", "errors"] as const).map((filter) => {
                    const label = filter === "all" ? journalCopy.all : filter === "training" ? journalCopy.training : filter === "image_generation" ? journalCopy.images : filter === "video_generation" ? journalCopy.video : filter === "network" ? journalCopy.network : filter === "voice" ? journalCopy.voice : journalCopy.errors;
                    return <button type="button" key={filter} className={`journal-filter-button ${journalFilter === filter ? "selected" : ""}`} aria-pressed={journalFilter === filter} onClick={() => setJournalFilter(filter)}>{label}</button>;
                  })}
                </div>
                <label className="live-workspace-activity-search"><Icon name="search" size={13}/><input value={journalQuery} onChange={(event) => setJournalQuery(event.target.value)} aria-label={journalCopy.search} title={journalCopy.search}/></label>
              </div>
              <div ref={liveWorkspaceLogScrollRef} className="live-workspace-log live-workspace-journal-log" role="log" aria-live="polite" aria-relevant="additions text" onScroll={(event) => { const node = event.currentTarget; liveWorkspaceLogFollowRef.current = node.scrollHeight - node.scrollTop - node.clientHeight < 36; }}>
                {filteredJournal.slice(0, 100).map((entry) => {
                  const localizedMessage = getWorkerJournalMessage(entry, config.language);
                  const message = localizedMessage ?? (entry.errorCode ? getBackendErrorMessageForCode(entry.errorCode, config.language) : getJournalEventFallback(entry.level, journalCopy));
                  return <article className="live-workspace-journal-entry" key={entry.id}>
                    <div className="live-workspace-journal-entry-main"><span className={`level-dot ${entry.level}`}/><strong title={message}>{message}</strong></div>
                    <small>{getJournalTaskLabel(entry.taskType, journalCopy)} · {getJournalStatusLabel(entry.status, journalCopy)} · {formatAppTime(new Date(entry.timestamp), config.language)} · #{entry.taskId.slice(0, 8)}</small>
                  </article>;
                })}
                {filteredJournal.length === 0 && <span className="muted-text">{journalCopy.empty}</span>}
              </div>
            </section>
          </div>
          <button
            type="button"
            className="live-workspace-resize-grip"
            aria-label={ui.liveWorkspaceResizeHint}
            aria-keyshortcuts="ArrowUp ArrowDown ArrowLeft ArrowRight"
            title={ui.liveWorkspaceResizeHint}
            onPointerDown={(event) => beginLiveWorkspacePointer(event, "resize")}
            onPointerMove={moveLiveWorkspacePointer}
            onPointerUp={finishLiveWorkspacePointer}
            onPointerCancel={finishLiveWorkspacePointer}
            onKeyDown={resizeLiveWorkspaceWithKeyboard}
          />
        </section>}
        <footer className="statusbar"><div><span className="status-indicator"/> {isTauriRuntime() ? locale.statusBar.desktop : locale.statusBar.browser}</div><div>{activeProfile?.providerId ?? locale.statusBar.noProvider} <span>·</span> {activeModelLabel}</div><div>ASKOZERO AI Hub <strong>{APP_VERSION}</strong></div></footer>
      </main>
      {setupOpen && !isLoading && <div className="first-run-overlay" role="dialog" aria-modal="true" aria-labelledby="first-run-title">
        <div className="first-run-dialog">
          <div className="first-run-brand"><div className="brand-mark"><span>AZ</span><i /></div><div><div className="eyebrow">ASKOZERO</div><h2 id="first-run-title">{setupLocale.firstRun.title}</h2></div></div>
          <p className="first-run-intro">{setupLocale.firstRun.intro}</p>
          <div className="first-run-grid">
            <label><span>{setupLocale.firstRun.language}</span><select value={setupLanguage} onChange={(event) => setSetupLanguage(event.target.value)}>{APP_LANGUAGE_OPTIONS.map(([code, name]) => <option value={code} key={code}>{name}</option>)}</select></label>
            <div className="first-run-workspace"><label><span>{ui.dataRootLabel} <i className="help-dot" title={ui.storageAndDataDescription}>?</i></span><input value={dataRoot} readOnly aria-description={ui.storageAndDataDescription}/></label><button className="secondary-button" disabled={storageBusy} onClick={() => void changeDataRoot()}>{ui.dataRootChooseDrive}</button></div>
            <div className="first-run-workspace"><label><span>{setupLocale.firstRun.workspace}</span><input value={setupWorkspacePathDisplay} onChange={(event) => setSetupWorkspace(event.target.value)} aria-description={setupLocale.firstRun.workspacePlaceholder}/></label><button className="secondary-button" onClick={async () => { const path = await chooseDirectory(); if (path) setSetupWorkspace(path); }}>{setupLocale.firstRun.browse}</button></div>
            <label><span>{setupLocale.firstRun.engine}</span><select value={setupEngine} onChange={(event) => { setSetupEngine(event.target.value as SetupEngine); }}><option value="none">{setupLocale.firstRun.later} — {setupLocale.statusBar.noProvider.toLocaleLowerCase()}</option>{MODEL_ADAPTERS.map((adapter) => <option value={adapter.id} key={adapter.id}>{adapter.label}</option>)}</select></label>
            {setupEngine !== "none" && <><label><span>{setupLocale.firstRun.profileName}</span><input value={setupProfileName} onChange={(event) => setSetupProfileName(event.target.value)} /></label><label className="first-run-full"><span>{setupLocale.firstRun.endpoint}</span><input value={setupEndpoint} onChange={(event) => setSetupEndpoint(event.target.value)}/></label></>}
          </div>
          <div className="first-run-hardware"><div><strong>{setupLocale.firstRun.hardware}</strong><small>{hardwareInfo ? `${hardwareInfo.cpuName || ui.cpuNotDetected} · ${(hardwareInfo.ramTotalMb / 1024).toFixed(1)} GB RAM · ${hardwareInfo.gpus.length} GPU` : setupLocale.firstRun.hardwareUnknown}</small></div><button className="secondary-button compact" disabled={hardwareLoading} onClick={() => void loadHardwareInfo()}>{hardwareLoading ? setupLocale.firstRun.checking : hardwareInfo ? setupLocale.firstRun.refresh : setupLocale.firstRun.detect}</button></div>
          <div className="first-run-note"><Icon name="shield" size={15}/> <span>{setupLocale.firstRun.note}</span><span>{ui.dataRootRequired}</span></div>
          <div className="first-run-actions"><button className="secondary-button" disabled={setupSaving || !dataRoot.trim()} onClick={() => void completeFirstRun(true)}>{setupLocale.firstRun.later}</button><button className="primary-button" disabled={setupSaving || !dataRoot.trim()} onClick={() => void completeFirstRun()}>{setupSaving ? <><span className="button-spinner"/> {setupLocale.firstRun.saving}</> : <><Icon name="check" size={15}/> {setupLocale.firstRun.finish}</>}</button></div>
        </div>
      </div>}
      {mediaViewer && typeof document !== "undefined" && createPortal(
        <div className="media-viewer-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) setMediaViewer(null); }}>
          <section className="media-viewer-dialog" role="dialog" aria-modal="true" aria-labelledby="media-viewer-title">
            <header className="media-viewer-header"><div><strong id="media-viewer-title">{ui.mediaPreviewTitle}</strong><small title={mediaViewer.path}>{mediaViewer.path.split(/[\\/]/).pop()}</small></div><button type="button" className="icon-button" title={ui.mediaPreviewClose} aria-label={ui.mediaPreviewClose} onClick={() => setMediaViewer(null)}><Icon name="close" size={18}/></button></header>
            <div className="media-viewer-content">{mediaViewer.kind === "image" ? <img className="media-viewer-image" src={mediaViewer.url} alt={mediaViewer.alt || mediaViewer.path.split(/[\\/]/).pop() || ui.mediaPreviewTitle} draggable={false}/> : <video className="media-viewer-video" src={mediaViewer.url} controls autoPlay={false} playsInline preload="metadata"/>}</div>
          </section>
        </div>,
        document.body
      )}
      {toast && <div className={`toast-message ${toast.kind} ${toastVisible ? "visible" : "hiding"}`} role="status" aria-live="polite"><Icon name={toast.kind === "success" ? "check" : toast.kind === "error" ? "warning" : "info"} size={16}/><span>{toast.message}</span></div>}
    </div>
  );
}

export default function App() {
  const isLiveWorkspaceWindow = typeof window !== "undefined"
    && new URLSearchParams(window.location.search).get("window") === "live-workspace";
  return isLiveWorkspaceWindow ? <LiveWorkspaceWindow /> : <MainApp />;
}
