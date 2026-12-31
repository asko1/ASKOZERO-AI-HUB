/**
 * Canonical, vendor-neutral compute backend identities for persisted settings and
 * runtime capability payloads. Availability is engine- and model-specific; the
 * catalog itself is never treated as proof that an installed engine supports a row.
 */
export const COMPUTE_BACKEND_IDS = [
  "cpu",
  "cuda",
  "rocm_hip",
  "vulkan",
  "directml",
  "opencl",
  "openvino",
  "sycl",
  "xpu",
  "metal",
] as const;

export type ComputeBackendId = (typeof COMPUTE_BACKEND_IDS)[number];
export type ComputeBackendRequest = "auto" | "engine_default" | ComputeBackendId;
export type BackendEvidenceLevel = "runtime_verified" | "build_marker" | "advertised" | "installed_unverified" | "unknown";

export interface RuntimeBackendDevice {
  index: number;
  name: string;
  totalMemoryMb?: number;
  integrated?: boolean;
  deviceApi?: string;
}

export interface RuntimeBackendCapability {
  id: ComputeBackendId;
  label?: string;
  available: boolean;
  selectable: boolean;
  evidence: BackendEvidenceLevel;
  deviceApi?: string;
  devices?: RuntimeBackendDevice[];
  reason?: string;
}

const ALIASES: Readonly<Record<string, ComputeBackendRequest>> = {
  default: "auto",
  automatic: "auto",
  rocm: "rocm_hip",
  hip: "rocm_hip",
  amd_hip: "rocm_hip",
  direct_ml: "directml",
  oneapi: "sycl",
};

export function normalizeComputeBackend(value: unknown): ComputeBackendRequest | null {
  const raw = String(value ?? "").trim().toLowerCase().replaceAll("-", "_");
  const normalized: string = ALIASES[raw] ?? raw;
  if (normalized === "" || normalized === "auto" || normalized === "engine_default") return "auto";
  return (COMPUTE_BACKEND_IDS as readonly string[]).includes(normalized)
    ? normalized as ComputeBackendId
    : null;
}

export function computeBackendLabel(id: string): string {
  const labels: Record<string, string> = {
    auto: "Auto (engine-managed)",
    cpu: "CPU",
    cuda: "CUDA",
    rocm_hip: "ROCm / HIP",
    vulkan: "Vulkan",
    directml: "DirectML",
    opencl: "OpenCL",
    openvino: "OpenVINO",
    sycl: "SYCL",
    xpu: "PyTorch XPU",
    metal: "Metal",
  };
  return labels[id] ?? id;
}

/** User-facing Windows image-engine requests. These are preferences, not
 * claims that the currently selected binary implements every option. The
 * Python adapter validates an explicit choice against that exact engine. */
export const IMAGE_BACKEND_OPTIONS = [
  { id: "auto", label: "Auto (engine-managed)" },
  { id: "cpu", label: "CPU" },
  { id: "cuda", label: "CUDA" },
  { id: "rocm_hip", label: "ROCm / HIP" },
  { id: "vulkan", label: "Vulkan" },
  { id: "directml", label: "DirectML" },
  { id: "opencl", label: "OpenCL" },
  { id: "openvino", label: "OpenVINO" },
  { id: "sycl", label: "SYCL" },
] as const;
