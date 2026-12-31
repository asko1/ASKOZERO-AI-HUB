import { useEffect, useRef, useState } from "react";
import { invoke } from "@tauri-apps/api/core";
import { emit, listen } from "@tauri-apps/api/event";
import { PhysicalPosition, PhysicalSize } from "@tauri-apps/api/dpi";
import { availableMonitors, getCurrentWindow } from "@tauri-apps/api/window";
import type { JournalEntry, SystemMetrics } from "./types";
import { getAppUiCopy } from "./ui_localization";
import { formatAppTime, getIntlLocale } from "./localization";
import { getJournalCopy, getJournalEventFallback, getJournalStatusLabel, getJournalTaskLabel } from "./journal_localization";
import { getBackendErrorMessageForCode } from "./backend_errors";
import { getWorkerJournalMessage } from "./worker_messages";

type PopoutMode = "full" | "compact";
type DetachedWindowBounds = { x: number; y: number; width: number; height: number };
const DETACHED_WINDOW_BOUNDS_KEY = "az-live-workspace-window-bounds-v1";

function readDetachedWindowBounds(): DetachedWindowBounds | null {
  try {
    const value = JSON.parse(window.localStorage.getItem(DETACHED_WINDOW_BOUNDS_KEY) || "null") as Partial<DetachedWindowBounds> | null;
    if (!value || ![value.x, value.y, value.width, value.height].every((item) => typeof item === "number" && Number.isFinite(item))) return null;
    return {
      x: value.x as number,
      y: value.y as number,
      width: Math.max(600, Math.min(2400, value.width as number)),
      height: Math.max(360, Math.min(1800, value.height as number)),
    };
  } catch { return null; }
}

function boundsIntersectMonitor(bounds: DetachedWindowBounds, monitor: Awaited<ReturnType<typeof availableMonitors>>[number]): boolean {
  const area = monitor.workArea ?? { position: monitor.position, size: monitor.size };
  return bounds.x < area.position.x + area.size.width
    && bounds.x + bounds.width > area.position.x
    && bounds.y < area.position.y + area.size.height
    && bounds.y + bounds.height > area.position.y;
}
type TrainingSnapshot = {
  lines: string[];
  status?: string;
  progress?: number;
  language?: string;
  updatedAt?: number;
};

function readTrainingSnapshot(): TrainingSnapshot {
  try {
    const parsed = JSON.parse(window.localStorage.getItem("az-live-workspace-training-state-v1") || "null") as Partial<TrainingSnapshot> | null;
    if (!parsed || !Array.isArray(parsed.lines)) return { lines: [] };
    return {
      lines: parsed.lines.filter((line): line is string => typeof line === "string").slice(-160),
      status: typeof parsed.status === "string" ? parsed.status : undefined,
      progress: typeof parsed.progress === "number" && Number.isFinite(parsed.progress) ? parsed.progress : undefined,
      updatedAt: typeof parsed.updatedAt === "number" ? parsed.updatedAt : undefined,
    };
  } catch {
    return { lines: [] };
  }
}

type ActivitySnapshot = {
  entries: JournalEntry[];
  language?: string;
  updatedAt?: number;
};

function readActivitySnapshot(): ActivitySnapshot {
  try {
    const parsed = JSON.parse(window.localStorage.getItem("az-live-workspace-activity-state-v1") || "null") as Partial<ActivitySnapshot> | null;
    if (!parsed || !Array.isArray(parsed.entries)) return { entries: [] };
    return {
      entries: parsed.entries.filter((entry): entry is JournalEntry => Boolean(entry && typeof entry.id === "string" && typeof entry.taskId === "string" && typeof entry.taskType === "string" && typeof entry.timestamp === "string")).slice(-240),
      language: typeof parsed.language === "string" ? parsed.language : undefined,
      updatedAt: typeof parsed.updatedAt === "number" ? parsed.updatedAt : undefined,
    };
  } catch { return { entries: [] }; }
}

function readLanguage(): string {
  try { return window.localStorage.getItem("az-live-workspace-language-v1") || "ru"; }
  catch { return "ru"; }
}

type WorkspaceTheme = "dark-emerald" | "light-blue";

function readTheme(): WorkspaceTheme {
  try { return window.localStorage.getItem("az-live-workspace-theme-v1") === "light-blue" ? "light-blue" : "dark-emerald"; }
  catch { return "dark-emerald"; }
}

function formatGb(bytes: number, language: string): string {
  const value = Math.max(0, Number.isFinite(bytes) ? bytes : 0) / (1024 ** 3);
  return `${new Intl.NumberFormat(getIntlLocale(language), { maximumFractionDigits: 1, minimumFractionDigits: 1 }).format(value)} GB`;
}

function percentPoints(history: readonly SystemMetrics[], select: (metrics: SystemMetrics) => number | null): string {
  const values = history.map(select).filter((value): value is number => typeof value === "number" && Number.isFinite(value));
  if (!values.length) return "";
  const min = 0;
  const max = 100;
  return values.map((value, index) => {
    const x = values.length < 2 ? 50 : (index / (values.length - 1)) * 100;
    const y = 25 - (Math.max(min, Math.min(max, value)) / 100) * 21;
    return `${x.toFixed(1)},${y.toFixed(1)}`;
  }).join(" ");
}

function vramPoints(history: readonly SystemMetrics[]): string {
  const values = history.map((sample) => sample.vramUsedMb).filter((value): value is number => typeof value === "number" && Number.isFinite(value));
  if (!values.length) return "";
  const low = Math.min(...values);
  const high = Math.max(...values);
  const span = Math.max(1, high - low, high * 0.06);
  return values.map((value, index) => {
    const x = values.length < 2 ? 50 : (index / (values.length - 1)) * 100;
    const y = 25 - ((value - (low - span * 0.08)) / (span * 1.16)) * 21;
    return `${x.toFixed(1)},${Math.max(3, Math.min(25, y)).toFixed(1)}`;
  }).join(" ");
}

export default function LiveWorkspaceWindow() {
  const [language, setLanguage] = useState(readLanguage);
  const [theme, setTheme] = useState<WorkspaceTheme>(readTheme);
  const ui = getAppUiCopy(language);
  const activityCopy = getJournalCopy(language);
  const [mode, setMode] = useState<PopoutMode>(() => {
    try { return window.localStorage.getItem("az-live-workspace-detached-mode-v1") === "compact" ? "compact" : "full"; }
    catch { return "full"; }
  });
  const [metrics, setMetrics] = useState<SystemMetrics | null>(null);
  const [history, setHistory] = useState<SystemMetrics[]>([]);
  const [training, setTraining] = useState<TrainingSnapshot>(readTrainingSnapshot);
  const [activity, setActivity] = useState<ActivitySnapshot>(readActivitySnapshot);
  const [activityFilter, setActivityFilter] = useState("all");
  const [activityQuery, setActivityQuery] = useState("");
  const logRef = useRef<HTMLDivElement | null>(null);
  const followRef = useRef(true);

  // Remember the native window's physical desktop bounds. Physical coordinates
  // remain correct when moving between displays with different DPI scales.
  useEffect(() => {
    let cancelled = false;
    let saveTimer: number | undefined;
    let offMoved: (() => void) | undefined;
    let offResized: (() => void) | undefined;
    const nativeWindow = getCurrentWindow();
    const persistBounds = () => {
      if (saveTimer !== undefined) window.clearTimeout(saveTimer);
      saveTimer = window.setTimeout(() => {
        void Promise.all([nativeWindow.outerPosition(), nativeWindow.outerSize()]).then(([position, size]) => {
          if (cancelled) return;
          const bounds: DetachedWindowBounds = { x: position.x, y: position.y, width: size.width, height: size.height };
          window.localStorage.setItem(DETACHED_WINDOW_BOUNDS_KEY, JSON.stringify(bounds));
        }).catch(() => undefined);
      }, 240);
    };
    const setupBounds = async () => {
      try {
        const saved = readDetachedWindowBounds();
        if (saved) {
          const monitors = await availableMonitors();
          // If the monitor was disconnected, keep the new window centered on
          // the primary display instead of restoring it off-screen.
          if (monitors.some((monitor) => boundsIntersectMonitor(saved, monitor))) {
            await nativeWindow.setSize(new PhysicalSize(saved.width, saved.height));
            await nativeWindow.setPosition(new PhysicalPosition(saved.x, saved.y));
          }
        }
        const moved = await nativeWindow.onMoved(persistBounds);
        if (cancelled) moved(); else offMoved = moved;
        const resized = await nativeWindow.onResized(persistBounds);
        if (cancelled) resized(); else offResized = resized;
      } catch {
        // Geometry persistence is optional; the native window remains usable.
      }
    };
    void setupBounds();
    return () => {
      cancelled = true;
      if (saveTimer !== undefined) window.clearTimeout(saveTimer);
      offMoved?.();
      offResized?.();
    };
  }, []);

  useEffect(() => {
    const handleStorage = (event: StorageEvent) => {
      if (event.key === "az-live-workspace-language-v1") setLanguage(readLanguage());
      if (event.key === "az-live-workspace-theme-v1") setTheme(readTheme());
      if (event.key === "az-live-workspace-training-state-v1" && event.newValue) {
        try {
          const parsed = JSON.parse(event.newValue) as TrainingSnapshot;
          if (Array.isArray(parsed.lines)) setTraining({ ...parsed, lines: parsed.lines.slice(-160) });
        } catch { /* An incomplete preference snapshot must not break the detached window. */ }
      }
      if (event.key === "az-live-workspace-activity-state-v1" && event.newValue) {
        try {
          const parsed = JSON.parse(event.newValue) as ActivitySnapshot;
          if (Array.isArray(parsed.entries)) setActivity({ ...parsed, entries: parsed.entries.slice(-240) });
          if (typeof parsed.language === "string") setLanguage(parsed.language);
        } catch { /* A partial journal snapshot must not break the detached window. */ }
      }
    };
    window.addEventListener("storage", handleStorage);
    return () => window.removeEventListener("storage", handleStorage);
  }, []);

  useEffect(() => {
    let cancelled = false;
    let offMetrics: (() => void) | undefined;
    let offTraining: (() => void) | undefined;
    let offActivity: (() => void) | undefined;
    let offTheme: (() => void) | undefined;
    const register = async () => {
      const metricsOff = await listen<SystemMetrics>("az:system-metrics", (event) => {
        const sample = event.payload;
        if (cancelled || sample?.type !== "system_metrics" || sample.protocolNamespace !== "askozero.worker" || sample.protocolVersion !== 1) return;
        setMetrics(sample);
        setHistory((previous) => [...previous.slice(-89), sample]);
      });
      if (cancelled) { metricsOff(); return; }
      offMetrics = metricsOff;
      const trainingOff = await listen<TrainingSnapshot>("az:live-workspace-training-state", (event) => {
        if (cancelled || !Array.isArray(event.payload?.lines)) return;
        setTraining({
          lines: event.payload.lines.filter((line): line is string => typeof line === "string").slice(-160),
          status: event.payload.status,
          progress: event.payload.progress,
          updatedAt: event.payload.updatedAt,
        });
        if (typeof event.payload.language === "string") setLanguage(event.payload.language);
      });
      if (cancelled) { trainingOff(); return; }
      offTraining = trainingOff;
      const activityOff = await listen<ActivitySnapshot>("az:live-workspace-activity-state", (event) => {
        if (cancelled || !Array.isArray(event.payload?.entries)) return;
        setActivity({
          entries: event.payload.entries.filter((entry) => Boolean(entry && typeof entry.id === "string" && typeof entry.taskId === "string" && typeof entry.timestamp === "string")).slice(-240),
          language: event.payload.language,
          updatedAt: event.payload.updatedAt,
        });
        if (typeof event.payload.language === "string") setLanguage(event.payload.language);
      });
      if (cancelled) { activityOff(); return; }
      offActivity = activityOff;
      const themeOff = await listen<{ theme?: string }>("az:live-workspace-theme", (event) => {
        if (cancelled) return;
        const nextTheme: WorkspaceTheme = event.payload?.theme === "light-blue" ? "light-blue" : "dark-emerald";
        setTheme(nextTheme);
        try { window.localStorage.setItem("az-live-workspace-theme-v1", nextTheme); }
        catch { /* Theme event remains authoritative when storage is unavailable. */ }
      });
      if (cancelled) { themeOff(); return; }
      offTheme = themeOff;
      // Ask the main window for its current selection on first attach; this
      // covers newly-created webviews whose localStorage snapshot is stale.
      void emit("az:live-workspace-theme-request").catch(() => undefined);
    };
    void register();
    return () => { cancelled = true; offMetrics?.(); offTraining?.(); offActivity?.(); offTheme?.(); };
  }, []);

  useEffect(() => {
    const node = logRef.current;
    if (!node || !followRef.current) return;
    node.scrollTop = node.scrollHeight;
  }, [activity.entries, activityFilter, activityQuery]);

  useEffect(() => {
    try { window.localStorage.setItem("az-live-workspace-detached-mode-v1", mode); }
    catch { /* Optional display preference. */ }
  }, [mode]);

  const closeWindow = async () => {
    try { await invoke("close_live_workspace_window"); }
    catch { /* Native window may already be closing. */ }
  };
  const returnToApp = async () => {
    try { await invoke("reattach_live_workspace"); }
    catch { /* Main window close/reattach is handled by the Rust window command. */ }
  };

  const filteredActivity = activity.entries.filter((entry) => {
    const query = activityQuery.trim().toLocaleLowerCase();
    const matchesQuery = !query || `${entry.taskType} ${entry.message} ${entry.status} ${entry.taskId}`.toLocaleLowerCase().includes(query);
    const matchesFilter = activityFilter === "all"
      || (activityFilter === "errors" ? ["error", "failed", "warning"].includes(entry.level) || ["failed", "cancelled"].includes(entry.status)
      : activityFilter === "network" ? ["network", "server"].includes(entry.taskType)
      : activityFilter === "voice" ? ["voice", "audio_generation"].includes(entry.taskType)
      : entry.taskType === activityFilter);
    return matchesQuery && matchesFilter;
  }).slice().reverse();
  const statusText = training.status === "running" ? ui.trainingStatusRunning
    : training.status === "completed" ? ui.trainingStatusCompleted
    : training.status === "failed" ? ui.trainingStatusFailed
    : training.status === "stopped" ? ui.trainingStatusStopped
    : ui.trainingStatusIdle;

  return (
    <main className={`live-workspace-popout-root ${mode}`} data-theme={theme}>
      <header className="live-workspace-popout-header">
        <div className="live-workspace-popout-title">
          <strong>{ui.liveWorkspaceTitle}</strong>
          <small>{activityCopy.eventHistory} · {activity.entries.length}{training.status === "running" && typeof training.progress === "number" ? ` · ${statusText} ${Math.max(0, Math.min(100, training.progress)).toFixed(0)}%` : ""}</small>
        </div>
        <div className="live-workspace-popout-actions">
          <span className="live-workspace-popout-status">{metrics ? ui.monitorLive : ui.monitorWaiting}</span>
          <button type="button" className={mode === "compact" ? "selected" : ""} aria-pressed={mode === "compact"} onClick={() => setMode("compact")}>{ui.liveWorkspaceCompact}</button>
          <button type="button" className={mode === "full" ? "selected" : ""} aria-pressed={mode === "full"} onClick={() => setMode("full")}>{ui.liveWorkspaceFull}</button>
          <button type="button" onClick={() => void returnToApp()}>{ui.liveWorkspaceReturn}</button>
          <button type="button" title={ui.liveWorkspaceMinimize} aria-label={ui.liveWorkspaceMinimize} onClick={() => void closeWindow()}>×</button>
        </div>
      </header>
      <div className="live-workspace-popout-body">
        <section className="live-workspace-popout-resources">
          <div className="live-workspace-popout-section-title"><strong>{ui.monitorTitle}</strong><span>{metrics ? ui.monitorLive : ui.monitorWaiting}</span></div>
          <div className="live-workspace-popout-metrics">
            <article className="live-workspace-popout-metric">
              <div className="live-workspace-popout-metric-head"><span>{ui.monitorCpu}</span><strong>{metrics ? `${metrics.cpuPercent.toFixed(0)}%` : "—"}</strong></div>
              {mode === "full" && <svg viewBox="0 0 100 28" preserveAspectRatio="none" aria-hidden="true"><polyline points={percentPoints(history, (sample) => sample.cpuPercent)} fill="none" stroke="currentColor" strokeWidth="1.7" vectorEffect="non-scaling-stroke"/></svg>}
              <small>{metrics ? `${metrics.cpuLogicalCores} ${ui.monitorLogicalCores.toLocaleLowerCase()}` : ui.monitorNoData}</small>
            </article>
            <article className="live-workspace-popout-metric">
              <div className="live-workspace-popout-metric-head"><span>{ui.monitorRam}</span><strong>{metrics ? `${metrics.ramPercent.toFixed(0)}%` : "—"}</strong></div>
              {mode === "full" && <svg viewBox="0 0 100 28" preserveAspectRatio="none" aria-hidden="true"><polyline points={percentPoints(history, (sample) => sample.ramPercent)} fill="none" stroke="currentColor" strokeWidth="1.7" vectorEffect="non-scaling-stroke"/></svg>}
              <small>{metrics ? `${formatGb(metrics.ramUsedBytes, language)} / ${formatGb(metrics.ramTotalBytes, language)}` : ui.monitorNoData}</small>
            </article>
            <article className="live-workspace-popout-metric">
              <div className="live-workspace-popout-metric-head"><span>{ui.monitorGpu}</span><strong>{metrics?.gpuPercent != null ? `${metrics.gpuPercent.toFixed(0)}%` : "—"}</strong></div>
              {mode === "full" && <svg viewBox="0 0 100 28" preserveAspectRatio="none" aria-hidden="true"><polyline points={percentPoints(history, (sample) => sample.gpuPercent)} fill="none" stroke="currentColor" strokeWidth="1.7" vectorEffect="non-scaling-stroke"/></svg>}
              <small title={metrics?.gpuName || ""}>{metrics?.gpuName || ui.monitorNoGpu}</small>
            </article>
            <article className="live-workspace-popout-metric">
              <div className="live-workspace-popout-metric-head"><span>{ui.monitorVram}</span><strong>{metrics?.vramUsedMb != null ? formatGb(metrics.vramUsedMb * 1024 * 1024, language) : "—"}</strong></div>
              {mode === "full" && <svg viewBox="0 0 100 28" preserveAspectRatio="none" aria-hidden="true"><polyline points={vramPoints(history)} fill="none" stroke="currentColor" strokeWidth="1.7" vectorEffect="non-scaling-stroke"/></svg>}
              <small>{metrics?.vramTotalMb != null ? `${formatGb(metrics.vramTotalMb * 1024 * 1024, language)} total` : metrics?.vramUsedMb != null ? ui.monitorVramUsedOnly.replace("{used}", (metrics.vramUsedMb / 1024).toFixed(1)) : ui.monitorUnavailable}</small>
            </article>
          </div>
        </section>
        <section className="live-workspace-popout-training live-workspace-popout-activity">
          <div className="live-workspace-popout-section-title"><strong>{activityCopy.eventHistory}</strong><span>{filteredActivity.length} / {activity.entries.length}</span></div>
          <div className="live-workspace-popout-toolbar">
            <div className="live-workspace-popout-filters" role="group" aria-label={activityCopy.filters}>
              {(["all", "training", "image_generation", "video_generation", "network", "voice", "errors"] as const).map((filter) => {
                const label = filter === "all" ? activityCopy.all : filter === "training" ? activityCopy.training : filter === "image_generation" ? activityCopy.images : filter === "video_generation" ? activityCopy.video : filter === "network" ? activityCopy.network : filter === "voice" ? activityCopy.voice : activityCopy.errors;
                return <button type="button" key={filter} className={activityFilter === filter ? "selected" : ""} aria-pressed={activityFilter === filter} onClick={() => setActivityFilter(filter)}>{label}</button>;
              })}
            </div>
            <label className="live-workspace-popout-search"><span aria-hidden="true">⌕</span><input value={activityQuery} onChange={(event) => setActivityQuery(event.target.value)} aria-label={activityCopy.search} placeholder={activityCopy.search}/></label>
          </div>
          <div ref={logRef} className="live-workspace-popout-log live-workspace-popout-journal" role="log" aria-live="polite" aria-relevant="additions text" onScroll={(event) => {
            const node = event.currentTarget;
            followRef.current = node.scrollHeight - node.scrollTop - node.clientHeight < 36;
          }}>
            {filteredActivity.slice(0, 120).map((entry) => {
              const workerMessage = getWorkerJournalMessage(entry, language);
              const message = workerMessage ?? (entry.errorCode ? getBackendErrorMessageForCode(entry.errorCode, language) : getJournalEventFallback(entry.level, activityCopy));
              return <article className="live-workspace-popout-entry" key={entry.id}>
                <div><i className={`level-dot ${entry.level}`}/><strong title={message}>{message}</strong></div>
                <small>{getJournalTaskLabel(entry.taskType, activityCopy)} · {getJournalStatusLabel(entry.status, activityCopy)} · {formatAppTime(new Date(entry.timestamp), language)} · #{entry.taskId.slice(0, 8)}</small>
              </article>;
            })}
            {filteredActivity.length === 0 && <span>{activityCopy.empty}</span>}
          </div>
        </section>
      </div>
    </main>
  );
}
