import type { ComputeBackendRequest } from "./compute_backends";

export type Section = "chat" | "studio" | "voice" | "training" | "models" | "journal" | "monitor" | "help" | "settings" | "about";

export interface ModelProfile {
  id: string;
  name: string;
  providerId: string;
  apiProtocol: "auto" | "openai_compatible" | "ollama_native";
  baseUrl: string;
  model: string;
  serverPath: string;
  modelPath: string;
  contextLength: number;
  /** 0 means engine default / automatic. */
  threads: number;
  threadsBatch: number;
  batchSize: number;
  ubatchSize: number;
  gpuLayers: number;
  computeDevice: string;
  flashAttention: "auto" | "on" | "off";
  kvCacheTypeK: string;
  kvCacheTypeV: string;
  loadMode: "auto" | "mmap" | "none" | "mlock" | "mmap+mlock" | "dio";
  kvOffload: boolean;
  fitMode: "auto" | "on" | "off";
  cpuMoe: boolean;
  cpuMoeLayers: number;
  moeCacheMiB: number;
  /** Optional llama.cpp-compatible GGUF LoRA adapter; empty disables it. */
  loraAdapterPath: string;
  /** LoRA multiplier. */
  loraAdapterScale: number;
  apiKeyEnv: string;
  allowInsecureHttp: boolean;
  policyNote: string;
  enabledForSynthesis: boolean;
  enabled: boolean;
  /** Local llama-server automatic start remains enabled until the user explicitly stops it. */
  serverAutoStart: boolean;
}

export interface TrainingSettings {
  baseModel: string;
  method: string;
  optimizer: string;
  epochs: number;
  maxSeqLen: number;
  batchSize: number;
  gradAccum: number;
  learningRate: number;
  minSamples: number;
  valRatio: number;
  seed: number;
  resumeCheckpoint: string;
  /** Legacy CPU flag remains for old saved configurations. The device field is authoritative when set. */
  cpu: boolean;
  /** auto, cpu, or a detected PyTorch accelerator device such as cuda:0 or rocm_hip:0. */
  device: string;
  /** 0 lets PyTorch choose; otherwise limits CPU worker threads. */
  cpuThreads: number;
  /** Requested fraction of accelerator memory for a compatible PyTorch runtime (0.1–1.0); not every backend can enforce a hard limit. */
  gpuMemoryFraction: number;
  gradientCheckpointing: boolean;
  pipelinePath: string;
  trainingPython: string;
  datasetPath: string;
  /** User-facing label for the trained output; does not rename weight files. */
  displayName: string;
}

export interface ImageSettings {
  enginePath: string;
  modelPath: string;
  clipPath: string;
  textEncoderPath: string;
  vaePath: string;
  outputDir: string;
  width: number;
  height: number;
  steps: number;
  cfgScale: number;
  /** Backend policy is capability-driven and engine-scoped; Auto delegates to the selected engine. */
  computeBackend: ComputeBackendRequest;
  /** @deprecated Legacy compatibility field; explicit computeBackend is authoritative. */
  useVulkan: boolean;
  vaeTiling: boolean;
  clipOnCpu: boolean;
  vaeOnCpu: boolean;
  flashAttn: boolean;
  cpuThreads: number;
  /** Positive GiB budget for managed GPU memory; 0 leaves budgeting to the engine. */
  vramBudgetGb: number;
  /** @deprecated Legacy free-memory reserve kept only for config compatibility. */
  vramReserveGb: number;
  /** GiB budget for managed model-weight buffers in host RAM; 0 leaves it to the engine. */
  ramLimitGb: number;
  negativePrompt: string;
}

export interface VideoSettings {
  providerId: string;
  baseUrl: string;
  enginePath: string;
  apiKeyEnv: string;
  allowInsecureHttp: boolean;
  outputDir: string;
  workflowGeneratePath: string;
  workflowEditPath: string;
  workflowReferencePath: string;
  width: number;
  height: number;
  frames: number;
  fps: number;
  steps: number;
  seed: number;
  negativePrompt: string;
}

export interface AudioSettings {
  providerId: string;
  baseUrl: string;
  workflowPath: string;
  outputDir: string;
  apiKeyEnv: string;
  allowInsecureHttp: boolean;
  model: string;
  engineRoot: string;
  pythonExecutable: string;
  autoStart: boolean;
  lmModel: string;
}

export interface VoiceSettings {
  whisperExecutable: string;
  whisperModelPath: string;
  recognitionArgumentsJson: string;
  language: string;
  threads: number;
  piperExecutable: string;
  piperModelPath: string;
  piperSpeaker: string;
  synthesisArgumentsJson: string;
  piperLengthScale: number;
}

export interface AppConfig {
  version: number;
  contextManagementEnabled: boolean;
  contextWindowMessages: number;
  setupCompleted: boolean;
  profiles: ModelProfile[];
  modelScanPaths: string[];
  activeProfileId: string;
  synthesisProfileIds: string[];
  synthesisFinalProfileId: string;
  workspaceDir: string;
  pythonExecutable: string;
  theme: "dark-emerald" | "light-blue";
  language: string;
  identityMode: "askozero" | "base_model" | "custom";
  assistantName: string;
  assistantSystemPrompt: string;
  chatTone: "friendly" | "meme" | "professional" | "none";
  voice: VoiceSettings;
  training: TrainingSettings;
  image: ImageSettings;
  video: VideoSettings;
  audio: AudioSettings;
  trainingDataDirectory: string;
  trainingDataCollectChat: boolean;
  /** Independent consent flags; legacy trainingDataCollectMedia remains for migration. */
  trainingDataCollectImages: boolean;
  trainingDataCollectVideo: boolean;
  trainingDataCollectAudio: boolean;
  trainingDataCollectMedia: boolean;
  resourceMode: "automatic" | "balanced" | "performance";
}

export type AiAssetKind = "model" | "model_component" | "llm_server" | "image_engine" | "python_runtime" | "video_engine" | "workflow" | "media_tool";
export type CompatibilityStatus = "good" | "normal" | "poor" | "unknown";

export interface AiAsset {
  path: string;
  name: string;
  kind: AiAssetKind;
  format: string;
  status: CompatibilityStatus;
  details: string;
  sourceUrl?: string;
  detailsKey?: string;
}

export interface AiDiscoveryResult {
  root: string;
  scannedDirectories: number;
  assets: AiAsset[];
  warnings: string[];
  warningDetails?: Array<{ code: "directory_unavailable"; path: string; error: string }>;
  reachedLimit: boolean;
}

export interface LocalModelFile {
  path: string;
  name: string;
  format: string;
  sizeBytes: number;
  modifiedAtUnix: number | null;
  requiresEngine: boolean;
}

export interface SystemHardware {
  osName: string;
  osVersion: string;
  osArchitecture: string;
  cpuName: string;
  cpuManufacturer: string;
  cpuArchitecture: string;
  physicalCores: number | null;
  logicalCores: number | null;
  ramTotalMb: number;
  ramAvailableMb: number;
  gpus: Array<{ name: string; driverVersion?: string | null; dedicatedVideoMemoryMb?: number | null; memorySource?: string | null; reportedAdapterRamMb?: number | null; dxgiDiagnostic?: string | null }>;
  disks: Array<{ name: string; filesystem?: string | null; totalMb: number; freeMb: number }>;
  detectedTools: string[];
  source: string;
  warnings: string[];
  warningCodes?: string[];
}

export interface SystemProcessMetric {
  pid: number;
  name: string;
  /** psutil's raw process CPU percentage; may exceed 100 when multiple logical cores are used. */
  cpuPercent: number;
  /** Percentage of total machine logical-CPU capacity (0..100). */
  cpuSharePercent?: number;
  /** Approximate number of logical CPU cores occupied by this process. */
  cpuCoresEquivalent?: number;
  memoryBytes: number;
  status: string;
}

export interface SystemDiskMetric {
  mount: string;
  totalBytes: number;
  usedBytes: number;
  freeBytes: number;
}

export interface SystemGpuMetric {
  name: string;
  gpuPercent: number | null;
  vramUsedMb: number | null;
  vramTotalMb: number | null;
  gpuTemperatureC?: number | null;
  source?: string | null;
}

export interface SystemMetrics {
  protocolNamespace: "askozero.worker";
  protocolVersion: 1;
  requestId: string;
  workerId: string;
  timestampMs: number;
  type: "system_metrics";
  sequence: number;
  cpuPercent: number;
  cpuLogicalCores: number;
  cpuPhysicalCores: number;
  cpuFrequencyMhz: number | null;
  cpuTemperatureC: number | null;
  ramTotalBytes: number;
  ramUsedBytes: number;
  ramAvailableBytes: number;
  ramPercent: number;
  swapTotalBytes: number;
  swapUsedBytes: number;
  swapPercent: number;
  gpuAvailable: boolean;
  gpuName: string | null;
  gpuPercent: number | null;
  gpuTemperatureC: number | null;
  vramUsedMb: number | null;
  vramTotalMb: number | null;
  gpuDevices: SystemGpuMetric[];
  gpuSource: string | null;
  gpuMessageCode: string;
  processes: SystemProcessMetric[];
  disks: SystemDiskMetric[];
}

export interface JournalEntry {
  id: string;
  timestamp: string;
  taskId: string;
  taskType: string;
  level: string;
  status: string;
  message: string;
  /** Stable localized category; absent for older persisted journal records. */
  errorCode?: string | null;
  /** Stable, versioned worker progress/status identifier; absent in older records. */
  messageKey?: string | null;
  messageValueA?: number | null;
  messageValueB?: number | null;
  progress?: number | null;
}

export interface ChatAttachment {
  path: string;
  name: string;
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant" | "system";
  content: string;
  createdAt: string;
  attachments?: string[];
  /** Measured end-to-end duration for a completed assistant generation, in milliseconds. */
  durationMs?: number;
  /** Exact completion-token count supplied by the selected server, when available. */
  completionTokens?: number;
  /** Tokens/second calculated only from server-reported token counts and measured generation time. */
  tokensPerSecond?: number;
}

export interface ModelInfo {
  id: string;
  name: string;
  providerId: string;
  profileId: string;
  details?: string | null;
}

export const PROFILE_TEMPLATE: ModelProfile = {
  id: "custom-endpoint",
  name: "",
  providerId: "",
  apiProtocol: "auto",
  baseUrl: "",
  model: "",
  serverPath: "",
  modelPath: "",
  contextLength: 4096,
  threads: 0,
  threadsBatch: 0,
  batchSize: 0,
  ubatchSize: 0,
  gpuLayers: -1,
  computeDevice: "",
  flashAttention: "auto",
  kvCacheTypeK: "f16",
  kvCacheTypeV: "f16",
  loadMode: "auto",
  kvOffload: true,
  fitMode: "auto",
  cpuMoe: false,
  cpuMoeLayers: 0,
  moeCacheMiB: 0,
  loraAdapterPath: "",
  loraAdapterScale: 1.0,
  apiKeyEnv: "",
  allowInsecureHttp: false,
  policyNote: "",
  enabledForSynthesis: false,
  enabled: true,
  serverAutoStart: true,
};

export const DEFAULT_CONFIG: AppConfig = {
  version: 13,
  contextManagementEnabled: true,
  contextWindowMessages: 24,
  setupCompleted: false,
  // No server, model or GPU backend is silently selected on first launch.
  profiles: [],
  modelScanPaths: [],
  activeProfileId: "",
  synthesisProfileIds: [],
  synthesisFinalProfileId: "",
  workspaceDir: "",
  pythonExecutable: "python",
  theme: "dark-emerald",
  language: "ru",
  identityMode: "askozero",
  assistantName: "ASKOZERO",
  assistantSystemPrompt: "Ты — универсальный ИИ-ассистент. Отвечай по существу запроса. Помогай с программированием, анализом, обучением, творческими и повседневными задачами. Если спрашивают о базовой модели, честно называй её. Не выдумывай факты и обозначай неопределённость.",
  chatTone: "none",
  voice: { whisperExecutable: "", whisperModelPath: "", recognitionArgumentsJson: "", language: "auto", threads: 6, piperExecutable: "", piperModelPath: "", piperSpeaker: "", synthesisArgumentsJson: "", piperLengthScale: 1 },
  training: { baseModel: "", method: "LoRA", optimizer: "auto", epochs: 2, maxSeqLen: 2048, batchSize: 1, gradAccum: 4, learningRate: 0.0002, minSamples: 50, valRatio: 0.1, seed: 42, resumeCheckpoint: "", cpu: false, device: "", cpuThreads: 0, gpuMemoryFraction: 0.8, gradientCheckpointing: true, pipelinePath: "", trainingPython: "", datasetPath: "", displayName: "" },
  image: { enginePath: "", modelPath: "", clipPath: "", textEncoderPath: "", vaePath: "", outputDir: "", width: 1024, height: 1024, steps: 4, cfgScale: 1, computeBackend: "auto", useVulkan: false, vaeTiling: true, clipOnCpu: true, vaeOnCpu: true, flashAttn: false, cpuThreads: 0, vramBudgetGb: 0, vramReserveGb: 1, ramLimitGb: 0, negativePrompt: "" },
  video: { providerId: "workflow_api", baseUrl: "", enginePath: "", apiKeyEnv: "", allowInsecureHttp: false, outputDir: "", workflowGeneratePath: "", workflowEditPath: "", workflowReferencePath: "", width: 832, height: 480, frames: 97, fps: 24, steps: 20, seed: 0, negativePrompt: "" },
  audio: { providerId: "workflow_api", baseUrl: "", workflowPath: "", outputDir: "", apiKeyEnv: "", allowInsecureHttp: false, model: "", engineRoot: "", pythonExecutable: "", autoStart: true, lmModel: "" },
  trainingDataDirectory: "",
  trainingDataCollectChat: false,
  trainingDataCollectImages: false,
  trainingDataCollectVideo: false,
  trainingDataCollectAudio: false,
  trainingDataCollectMedia: false,
  resourceMode: "automatic",
};
