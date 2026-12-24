import type { BackendErrorCode } from "./backend_errors";

export const WORKER_PROTOCOL_NAMESPACE = "askozero.worker" as const;
export const WORKER_PROTOCOL_VERSION = 1 as const;

export type WorkerLifecycleStatus = "starting" | "ready" | "busy" | "error" | "stopped";

export interface WorkerEnvelope {
  protocolNamespace: typeof WORKER_PROTOCOL_NAMESPACE;
  protocolVersion: typeof WORKER_PROTOCOL_VERSION;
  requestId: string;
  workerId: string;
  timestampMs: number;
  type: string;
  errorNamespace?: "askozero.worker-error";
  errorVersion?: 1;
  errorCode?: BackendErrorCode;
  [key: string]: unknown;
}

export interface WorkerStatusEvent {
  eventNamespace: "askozero.worker-lifecycle";
  eventVersion: 1;
  taskId: string;
  taskType: string;
  requestId: string;
  status: WorkerLifecycleStatus;
  pid: number | null;
  workerId?: string | null;
  errorCode?: BackendErrorCode | null;
  diagnostic?: string | null;
}

const LIFECYCLE_STATUSES = new Set<WorkerLifecycleStatus>([
  "starting", "ready", "busy", "error", "stopped",
]);

export function isWorkerEnvelope(value: unknown, expectedRequestId?: string): value is WorkerEnvelope {
  if (!value || typeof value !== "object") return false;
  const item = value as Record<string, unknown>;
  return item.protocolNamespace === WORKER_PROTOCOL_NAMESPACE
    && item.protocolVersion === WORKER_PROTOCOL_VERSION
    && typeof item.requestId === "string" && item.requestId.length > 0
    && (expectedRequestId === undefined || item.requestId === expectedRequestId)
    && typeof item.workerId === "string" && item.workerId.length > 0
    && typeof item.timestampMs === "number" && Number.isSafeInteger(item.timestampMs) && item.timestampMs >= 0
    && typeof item.type === "string" && item.type.length > 0;
}

export function parseWorkerStatusEvent(value: unknown): WorkerStatusEvent | null {
  if (!value || typeof value !== "object") return null;
  const item = value as Record<string, unknown>;
  if (item.eventNamespace !== "askozero.worker-lifecycle" || item.eventVersion !== 1) return null;
  if (typeof item.taskId !== "string" || !item.taskId || typeof item.taskType !== "string" || !item.taskType) return null;
  if (typeof item.requestId !== "string" || item.requestId !== item.taskId) return null;
  if (typeof item.status !== "string" || !LIFECYCLE_STATUSES.has(item.status as WorkerLifecycleStatus)) return null;
  if (item.pid !== null && (typeof item.pid !== "number" || !Number.isSafeInteger(item.pid) || item.pid < 0)) return null;
  if (item.workerId != null && typeof item.workerId !== "string") return null;
  if (item.errorCode != null && typeof item.errorCode !== "string") return null;
  if (item.diagnostic != null && typeof item.diagnostic !== "string") return null;
  return item as unknown as WorkerStatusEvent;
}
