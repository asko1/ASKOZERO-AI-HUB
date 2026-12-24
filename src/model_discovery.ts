import type { AiAsset, ModelProfile } from "./types";

export type DiscoveredLlmProfileDraft = Pick<
  ModelProfile,
  "name" | "providerId" | "apiProtocol" | "baseUrl" | "serverPath" | "model" | "modelPath"
>;

const IMAGE_MODEL_MARKERS = /flux|stable[._ -]?diffusion|sdxl|(?:^|[._ -])sd[._ -]?[123](?:[._ -]|$)|diffusion|dreamshaper|pony(?:[._ -]?diffusion)?|kolors|pixart|auraflow|hunyuan[._ -]?image|qwen[._ -]?image|hunyuan[._ -]?video|\bwan[._ -]?\d*/i;

function isImageModelCandidate(asset: AiAsset): boolean {
  return IMAGE_MODEL_MARKERS.test(`${asset.name} ${asset.path}`);
}

/**
 * Build an unsaved LLM profile draft from conservative discovery evidence.
 * Discovery never selects image/video/training engines or persists settings.
 */
export function getDiscoveredLlmProfileDraft(
  assets: readonly AiAsset[],
  fallbackName: string,
): DiscoveredLlmProfileDraft | null {
  const llamaServer = assets.find((asset) =>
    asset.kind === "llm_server" && /llama-server/i.test(asset.name),
  );
  const ollamaServer = assets.find((asset) =>
    asset.kind === "llm_server" && /ollama/i.test(asset.name),
  );
  const ggufModel = assets.find((asset) =>
    asset.kind === "model" && asset.format.toLowerCase() === "gguf" && !isImageModelCandidate(asset),
  );

  if (llamaServer || ggufModel) {
    return {
      name: ggufModel?.name || llamaServer?.name || fallbackName,
      providerId: "llama_cpp",
      apiProtocol: "openai_compatible",
      baseUrl: "",
      serverPath: llamaServer?.path ?? "",
      model: ggufModel?.name ?? "",
      modelPath: ggufModel?.path ?? "",
    };
  }

  if (ollamaServer) {
    return {
      name: ollamaServer.name || "Ollama",
      providerId: "ollama",
      apiProtocol: "ollama_native",
      baseUrl: "",
      serverPath: "",
      model: "",
      modelPath: "",
    };
  }

  return null;
}
