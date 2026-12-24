/**
 * ASKO PROTECTOR is the app-wide, software-level risk policy.
 * It deliberately has no UI and never blocks a user action by itself. Existing
 * localized confirmations remain the user-facing decision point; this module
 * classifies those actions and coalesces duplicate in-flight prompts.
 */
export type ProtectorAction =
  | "clear_cache"
  | "delete_generated_media"
  | "clear_activity_log"
  | "start_training"
  | "send_files_to_remote_endpoint"
  | "run_media_workflow"
  | "enable_training_data_collection";

export type ProtectorRisk = "routine" | "elevated" | "high";

export interface ProtectorPolicy {
  risk: ProtectorRisk;
  requiresConfirmation: boolean;
}

const POLICIES: Record<ProtectorAction, ProtectorPolicy> = {
  clear_cache: { risk: "high", requiresConfirmation: true },
  delete_generated_media: { risk: "high", requiresConfirmation: true },
  clear_activity_log: { risk: "elevated", requiresConfirmation: true },
  start_training: { risk: "elevated", requiresConfirmation: true },
  send_files_to_remote_endpoint: { risk: "high", requiresConfirmation: true },
  run_media_workflow: { risk: "high", requiresConfirmation: true },
  enable_training_data_collection: { risk: "high", requiresConfirmation: true },
};

const pendingApprovals = new Set<string>();

export function evaluateProtectorAction(action: ProtectorAction): ProtectorPolicy {
  return POLICIES[action];
}

/**
 * Requests the existing localized approval once per action/scope.
 * A duplicate click while the native confirmation is open returns false
 * instead of opening a second dialog or launching the same operation twice.
 */
export async function requestProtectorApproval(
  action: ProtectorAction,
  prompt: () => Promise<boolean>,
  scope = "",
): Promise<boolean> {
  const policy = evaluateProtectorAction(action);
  if (!policy.requiresConfirmation) return true;

  const key = `${action}:${scope}`;
  if (pendingApprovals.has(key)) return false;
  pendingApprovals.add(key);
  try {
    return await prompt();
  } finally {
    pendingApprovals.delete(key);
  }
}
