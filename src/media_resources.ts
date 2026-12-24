/** Hardware-aware, conservative resource suggestions for Media Studio.
 * These are recommendations only: runtime capability discovery remains authoritative.
 */
export interface MediaHardwareInventory {
  ramTotalMb?: number | null;
  ramAvailableMb?: number | null;
  gpus?: Array<{ name?: string | null; dedicatedVideoMemoryMb?: number | null; reportedAdapterRamMb?: number | null }>;
}

export interface MediaRuntimeMetrics {
  ramTotalBytes?: number | null;
  ramAvailableBytes?: number | null;
  gpuName?: string | null;
  vramTotalMb?: number | null;
}

export interface MediaResourceRecommendation {
  vramBudgetGb: number;
  ramLimitGb: number;
  vramTotalGb: number | null;
  ramTotalGb: number | null;
  ramAvailableGb: number | null;
  gpuName: string | null;
  vramSource: "runtime_telemetry" | "hardware_inventory" | "unknown";
  vaeTiling: boolean;
  clipOnCpu: boolean;
  vaeOnCpu: boolean;
}

const positive = (value: number | null | undefined): number | null =>
  typeof value === "number" && Number.isFinite(value) && value > 0 ? value : null;

const roundQuarter = (value: number): number => Math.round(value * 4) / 4;

/**
 * WMI AdapterRAM is a 32-bit field and commonly saturates at 4095–4096 MiB.
 * Treat values at that boundary as unconfirmed; only DXGI's 64-bit dedicated
 * memory field can authoritatively represent larger adapters.
 */
export function getInventoryDedicatedVramMb(gpu: { dedicatedVideoMemoryMb?: number | null; reportedAdapterRamMb?: number | null } | null | undefined): number | null {
  const dxgi = positive(gpu?.dedicatedVideoMemoryMb);
  if (dxgi !== null) return dxgi;
  const legacyWmi = positive(gpu?.reportedAdapterRamMb);
  return legacyWmi !== null && legacyWmi < 4090 ? legacyWmi : null;
}

export function recommendMediaResources(
  hardware: MediaHardwareInventory | null | undefined,
  metrics: MediaRuntimeMetrics | null | undefined,
): MediaResourceRecommendation {
  const gpuName = metrics?.gpuName?.trim()
    || (hardware?.gpus?.length === 1 ? hardware.gpus[0]?.name?.trim() || null : null)
    || null;

  let inventoryVramMb: number | null = null;
  let telemetryAdapterMatched = !hardware?.gpus?.length;
  if (hardware?.gpus?.length === 1) {
    inventoryVramMb = getInventoryDedicatedVramMb(hardware.gpus[0]);
    // A single adapter is unambiguous unless the telemetry explicitly names
    // a different device (for example, a virtual/display adapter).
    telemetryAdapterMatched = !metrics?.gpuName
      || hardware.gpus[0].name?.trim().toLocaleLowerCase() === metrics.gpuName.trim().toLocaleLowerCase();
  } else if (hardware?.gpus?.length && gpuName) {
    const match = hardware.gpus.find((gpu) => gpu.name?.trim().toLocaleLowerCase() === gpuName.toLocaleLowerCase());
    inventoryVramMb = getInventoryDedicatedVramMb(match);
    telemetryAdapterMatched = Boolean(match);
  }
  // DXGI inventory is the adapter's physical dedicated capacity. Prefer it to
  // runtime counters, which can reflect a different WDDM memory segment or GPU.
  // Runtime capacity is usable only when its adapter identity is unambiguous.
  const telemetryCandidateMb = positive(metrics?.vramTotalMb);
  // A 4090–4096 MiB telemetry value is not independent confirmation when the
  // physical inventory has no trusted capacity. It may be another projection
  // of the same legacy 32-bit limit (even if WMI inventory itself was absent).
  // Do not let Windows telemetry recreate the false 4 GiB cap that DXGI is
  // intended to remove. A DXGI value, when present, remains authoritative above.
  const telemetryAtLegacyBoundary = telemetryCandidateMb !== null
    && telemetryCandidateMb >= 4090
    && telemetryCandidateMb <= 4096;
  const telemetryVramMb = telemetryAdapterMatched
    && !(inventoryVramMb === null && telemetryAtLegacyBoundary)
    ? telemetryCandidateMb
    : null;
  const vramMb = inventoryVramMb ?? telemetryVramMb;
  const vramTotalGb = vramMb === null ? null : roundQuarter(vramMb / 1024);

  const telemetryRamTotalMb = positive(metrics?.ramTotalBytes)
    ? metrics!.ramTotalBytes! / (1024 * 1024)
    : null;
  const telemetryRamAvailableMb = positive(metrics?.ramAvailableBytes)
    ? metrics!.ramAvailableBytes! / (1024 * 1024)
    : null;
  const ramTotalMb = telemetryRamTotalMb ?? positive(hardware?.ramTotalMb);
  const ramAvailableMb = telemetryRamAvailableMb ?? positive(hardware?.ramAvailableMb);
  const ramTotalGb = ramTotalMb === null ? null : roundQuarter(ramTotalMb / 1024);
  const ramAvailableGb = ramAvailableMb === null ? null : roundQuarter(ramAvailableMb / 1024);

  // Keep a useful amount free for the OS, desktop compositor and other programs.
  // A positive sd-cli --max-vram value is a managed per-device budget.
  // Keep roughly 20% (at least 0.75 GiB) outside that managed budget for
  // Windows, the display, driver allocations and unrelated applications.
  // Zero means Auto when physical adapter capacity is not confirmed.
  const vramBudgetGb = vramTotalGb === null
    ? 0
    : roundQuarter(Math.max(0, Math.min(64, vramTotalGb - Math.max(0.75, vramTotalGb * 0.2))));

  // --max-ram limits managed model-weight buffers; use only a conservative
  // fraction of currently available host RAM. 0 means leave it to the engine.
  const safeHostBudget = ramAvailableGb !== null
    ? Math.min((ramTotalGb ?? ramAvailableGb) * 0.75, ramAvailableGb * 0.8)
    : ramTotalGb !== null ? ramTotalGb * 0.55 : 0;
  const ramLimitGb = safeHostBudget >= 4 ? Math.max(4, Math.floor(safeHostBudget)) : 0;

  return {
    vramBudgetGb,
    ramLimitGb,
    vramTotalGb,
    ramTotalGb,
    ramAvailableGb,
    gpuName,
    vramSource: inventoryVramMb !== null ? "hardware_inventory" : telemetryVramMb !== null ? "runtime_telemetry" : "unknown",
    // Prefer conservative low-VRAM defaults when capacity is unknown or at/below 8 GiB.
    vaeTiling: vramTotalGb === null || vramTotalGb <= 8,
    clipOnCpu: vramTotalGb === null || vramTotalGb <= 8,
    vaeOnCpu: vramTotalGb === null || vramTotalGb <= 8,
  };
}

/**
 * Range ceiling for the manual VRAM budget slider. When inventory is unknown,
 * 8 GiB is only a manual control ceiling (not a detected-capacity claim); Auto
 * remains the safe default until a DXGI/runtime capacity is confirmed.
 */
export function getVramBudgetSliderMaxMb(vramTotalGb: number | null | undefined): number {
  // The persisted/runtime representation remains GiB for backwards compatibility;
  // the user-facing GPU controls use integer MiB (displayed as MB) for precision.
  if (typeof vramTotalGb !== "number" || !Number.isFinite(vramTotalGb) || vramTotalGb <= 0) return 8192;
  const capacityMb = Math.floor(vramTotalGb * 1024);
  return Math.max(64, Math.min(65536, Math.floor(capacityMb / 64) * 64));
}
