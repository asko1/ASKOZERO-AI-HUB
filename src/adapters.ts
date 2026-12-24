/** Declarative adapter catalog used by Model Hub.
 * Capabilities describe the protocol adapter, not every model behind it.
 * Model-specific features still require a runtime/server check.
 */
export type ModelAdapterId = "llama_cpp" | "ollama" | "lm_studio" | "vllm" | "openai_compatible";

export interface ModelAdapterDescriptor {
  id: ModelAdapterId;
  label: string;
  protocol: "openai_compatible" | "ollama_native";
  transport: "managed-local-process" | "native-http" | "openai-http";
  description: string;
  modelFormats: string[];
  capabilities: string[];
  localRuntimeControls: boolean;
}

export const MODEL_ADAPTERS: readonly ModelAdapterDescriptor[] = [
  {
    id: "llama_cpp", label: "llama.cpp", protocol: "openai_compatible", transport: "managed-local-process",
    description: "Локальный llama-server и GGUF. Нативные параметры включаются только при поддержке выбранной сборки.",
    modelFormats: ["GGUF"], capabilities: ["chat", "streaming", "model-list", "gpu-offload", "kv-cache", "mmap", "moe-offload", "adaptive-fit-if-supported"], localRuntimeControls: true,
  },
  {
    id: "ollama", label: "Ollama", protocol: "ollama_native", transport: "native-http",
    description: "Нативный API Ollama. Загрузка моделей и их распределение остаются под управлением Ollama.",
    modelFormats: ["Ollama library"], capabilities: ["chat", "streaming", "model-list", "vision-if-model-supports"], localRuntimeControls: false,
  },
  {
    id: "lm_studio", label: "LM Studio", protocol: "openai_compatible", transport: "openai-http",
    description: "OpenAI-compatible API LM Studio. Низкоуровневые параметры процесса настраиваются в LM Studio.",
    modelFormats: ["Formats supported by LM Studio"], capabilities: ["chat", "streaming", "model-list"], localRuntimeControls: false,
  },
  {
    id: "vllm", label: "vLLM", protocol: "openai_compatible", transport: "openai-http",
    description: "OpenAI-compatible API vLLM. Параметры загрузки и параллельной обработки задаются в vLLM.",
    modelFormats: ["Formats supported by vLLM"], capabilities: ["chat", "streaming", "model-list", "tools-if-server-supports"], localRuntimeControls: false,
  },
  {
    id: "openai_compatible", label: "Совместимый API", protocol: "openai_compatible", transport: "openai-http",
    description: "Общий адаптер для серверов, реализующих OpenAI-compatible endpoints.",
    modelFormats: ["Server-dependent"], capabilities: ["chat", "streaming-if-supported", "model-list-if-supported"], localRuntimeControls: false,
  },
] as const;

export const SPEECH_ADAPTERS = {
  stt: [{ id: "whisper_cpp", label: "whisper.cpp", status: "implemented" as const }],
  tts: [{ id: "piper", label: "Piper", status: "implemented" as const }],
} as const;

export function getModelAdapter(id: string): ModelAdapterDescriptor | undefined {
  return MODEL_ADAPTERS.find((item) => item.id === id);
}
