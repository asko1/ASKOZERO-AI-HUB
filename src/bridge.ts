import { invoke } from "@tauri-apps/api/core";
import { listen, type UnlistenFn } from "@tauri-apps/api/event";
import { open } from "@tauri-apps/plugin-dialog";
import type { AppConfig, ChatAttachment, ChatMessage, JournalEntry, ModelInfo } from "./types";
import { getBackendErrorMessageWithDetail } from "./backend_errors";
import { getAppUiCopy } from "./ui_localization";

export async function call<T>(command: string, args?: Record<string, unknown>, language = "en"): Promise<T> {
  try {
    return await invoke<T>(command, args);
  } catch (error) {
    throw new Error(getBackendErrorMessageWithDetail(error, language));
  }
}

export async function subscribe<T>(event: string, handler: (payload: T) => void): Promise<UnlistenFn> {
  return listen<T>(event, (message) => handler(message.payload));
}

export async function chooseFiles(extensions?: string[], multiple = true, language = "en"): Promise<string[]> {
  const result = await open({ multiple, directory: false, filters: extensions?.length ? [{ name: getAppUiCopy(language).fileListLabel, extensions }] : undefined });
  if (!result) return [];
  return (Array.isArray(result) ? result : [result]).filter((item): item is string => typeof item === "string");
}

export async function chooseFolder(): Promise<string | null> {
  const result = await open({ directory: true, multiple: false });
  return typeof result === "string" ? result : null;
}

export async function loadAppState(language = "en"): Promise<{ config: AppConfig; journal: JournalEntry[] }> {
  return call("get_app_state", undefined, language);
}

export async function saveAppConfig(config: AppConfig, language = config.language): Promise<void> {
  await call("save_app_config", { config }, language);
}

export async function discoverModels(profileId: string): Promise<ModelInfo[]> {
  return call("discover_models", { profileId });
}

export type SelectedChatRequest = {
  requestId: string;
  profileId: string;
  messages: Pick<ChatMessage, "role" | "content">[];
  attachments: ChatAttachment[];
  temperature: number;
  maxTokens?: number;
};
