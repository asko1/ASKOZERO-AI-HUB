#!/usr/bin/env node
'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const ts = require('typescript');

const root = path.resolve(__dirname, '..');
const read = (relative) => fs.readFileSync(path.join(root, relative), 'utf8');
const app = read('src/App.tsx');
const styles = read('src/styles.css');
const locale = read('src/ui_localization.ts');
const resourcesSource = read('src/media_resources.ts');
const imageRuntime = read('python/image_runtime.py');
const worker = read('python/az_worker.py');
const rustTasks = read('src-tauri/src/tasks.rs');
const rustConfig = read('src-tauri/src/config.rs');

function check(name, fn) {
  fn();
  process.stdout.write(`PASS ${name}\n`);
}


check('Media Studio permits up to 20 requested images without adding a lower UI clamp', () => {
  const countPosition = app.indexOf('ui.mediaImageCount');
  assert.ok(countPosition >= 0, 'Media Studio image-count label must exist');
  const countField = app.slice(countPosition, countPosition + 600);
  assert.match(countField, /NumberField min=\{1\} max=\{20\}/);
  assert.match(countField, /Math\.min\(20, Math\.trunc\(value\)\)/);
  assert.ok(!countField.includes('Math.min(8'), 'the previous hard-coded 8-image clamp must be gone');
});

check('Settings no longer contains image/video engine tiles', () => {
  const settingsStart = app.indexOf('section === "settings" && <section');
  assert.ok(settingsStart >= 0, 'Settings section must exist');
  const settingsBlock = app.slice(settingsStart);
  assert.ok(!settingsBlock.includes('settingsImageEngineTitle'));
  assert.ok(!settingsBlock.includes('settingsVideoEngineTitle'));
  assert.ok(!settingsBlock.includes('settingsImageExecutableLabel'));
  assert.ok(!settingsBlock.includes('settingsVideoComfyPath'));
});

check('Media Studio owns compact image/video engine settings', () => {
  const studioStart = app.indexOf('section === "studio" && <section');
  const studioEnd = app.indexOf('section === "voice" && <section', studioStart);
  assert.ok(studioStart >= 0 && studioEnd > studioStart, 'Media Studio section boundaries must exist');
  const studioBlock = app.slice(studioStart, studioEnd);
  for (const token of ['studio-engine-settings', 'settingsImageExecutableLabel', 'settingsImageBaseModelLabel', 'settingsVideoComfyPath', 'mediaVideoResourceManagedByEngine']) {
    assert.ok(studioBlock.includes(token), `Media Studio must contain ${token}`);
  }
  assert.ok(studioBlock.includes('studio-image-advanced'), 'Image-specific advanced controls should be collapsed');
  assert.ok(studioBlock.includes('studio-extra-components'), 'Auxiliary model components should be collapsed');
});

check('Hardware suggestions are conservative and do not aggregate unknown multi-GPU memory', () => {
  const js = ts.transpileModule(resourcesSource, {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2020 },
  }).outputText;
  const moduleObject = { exports: {} };
  vm.runInNewContext(js, { exports: moduleObject.exports, module: moduleObject, require });
  const recommend = moduleObject.exports.recommendMediaResources;
  const inventoryVram = moduleObject.exports.getInventoryDedicatedVramMb;
  const sliderMax = moduleObject.exports.getVramBudgetSliderMaxMb;
  assert.equal(typeof recommend, 'function');
  assert.equal(typeof sliderMax, 'function');

  const rx580 = recommend({
    ramTotalMb: 32768,
    ramAvailableMb: 20480,
    gpus: [{ name: 'Radeon RX 580 Series', dedicatedVideoMemoryMb: 8192, memorySource: 'DXGI', reportedAdapterRamMb: 4095 }],
  }, null);
  assert.equal(rx580.vramTotalGb, 8);
  assert.equal(rx580.vramBudgetGb, 6.5, '8 GiB GPU gets a conservative 6.5 GiB managed budget, leaving headroom');
  assert.equal(sliderMax(rx580.vramTotalGb), 8192, 'an RX 580 confirmed at 8 GiB must expose the full 0–8192 MB slider range');
  assert.equal(sliderMax(4), 4096, 'a confirmed 4 GiB adapter must not expose a budget above its 4096 MB capacity');
  assert.equal(sliderMax(null), 8192, 'unknown hardware uses a manual 8192 MB ceiling without claiming it was detected');
  assert.equal(rx580.ramTotalGb, 32);
  assert.equal(rx580.ramAvailableGb, 20);
  assert.equal(rx580.ramLimitGb, 16);
  assert.equal(rx580.vramSource, 'hardware_inventory');
  assert.equal(rx580.vaeTiling, true);
  assert.equal(rx580.clipOnCpu, true);
  assert.equal(rx580.vaeOnCpu, true);
  const rx580ConflictingTelemetry = recommend({
    ramTotalMb: 32768,
    ramAvailableMb: 20480,
    gpus: [{ name: 'Radeon RX 580 Series', dedicatedVideoMemoryMb: 8192, memorySource: 'DXGI', reportedAdapterRamMb: 4095 }],
  }, { gpuName: 'Radeon RX 580 Series', vramTotalMb: 4096 });
  assert.equal(rx580ConflictingTelemetry.vramTotalGb, 8, 'DXGI physical capacity wins over a conflicting WDDM total');
  assert.equal(rx580ConflictingTelemetry.vramSource, 'hardware_inventory');
  const rx580CappedWmiAndTelemetry = recommend({
    ramTotalMb: 32768,
    ramAvailableMb: 20480,
    gpus: [{ name: 'Radeon RX 580 Series', reportedAdapterRamMb: 4095 }],
  }, { gpuName: 'Radeon RX 580 Series', vramTotalMb: 4096 });
  assert.equal(rx580CappedWmiAndTelemetry.vramTotalGb, null, 'WDDM telemetry repeating the WMI 4 GiB boundary is not independent confirmation');
  assert.equal(rx580CappedWmiAndTelemetry.vramBudgetGb, 0, 'unconfirmed 4 GiB must remain Auto');
  assert.equal(rx580CappedWmiAndTelemetry.vramSource, 'unknown');
  assert.equal(sliderMax(rx580CappedWmiAndTelemetry.vramTotalGb), 8192, 'unconfirmed capacity gets manual 8192 MB range, not a false 4 GiB cap');
  const telemetryOnlyAtBoundary = recommend(null, { gpuName: 'Radeon RX 580 Series', vramTotalMb: 4096 });
  assert.equal(telemetryOnlyAtBoundary.vramTotalGb, null, 'a bare 4 GiB telemetry boundary is not treated as physical capacity without DXGI');
  assert.equal(telemetryOnlyAtBoundary.vramBudgetGb, 0, 'unconfirmed telemetry boundary remains Auto');

  assert.equal(inventoryVram({ dedicatedVideoMemoryMb: 8192, reportedAdapterRamMb: 4095 }), 8192, '64-bit DXGI memory wins over capped WMI AdapterRAM');
  assert.equal(inventoryVram({ reportedAdapterRamMb: 4095 }), null, 'WMI values at the 4 GiB boundary remain unconfirmed');
  assert.equal(inventoryVram({ reportedAdapterRamMb: 3072 }), 3072, 'sub-4-GiB legacy WMI values may be used as a fallback');

  const uncertainMultiGpu = recommend({
    ramTotalMb: 32768,
    ramAvailableMb: 20000,
    gpus: [
      { name: 'Adapter A', dedicatedVideoMemoryMb: 8192 },
      { name: 'Adapter B', dedicatedVideoMemoryMb: 16384 },
    ],
  }, null);
  assert.equal(uncertainMultiGpu.vramTotalGb, null, 'Do not sum unrelated GPU memory');
  assert.equal(uncertainMultiGpu.vramBudgetGb, 0, 'Unknown GPU capacity must remain engine-managed');
  assert.equal(uncertainMultiGpu.vramSource, 'unknown');
  assert.equal(uncertainMultiGpu.vaeTiling, true, 'unknown VRAM must use conservative settings');

  const telemetry = recommend({
    ramTotalMb: 32768,
    ramAvailableMb: 18000,
    gpus: [{ name: 'Adapter A', reportedAdapterRamMb: 8192 }, { name: 'Adapter B', reportedAdapterRamMb: 12288 }],
  }, {
    gpuName: 'Adapter B',
    vramTotalMb: 12288,
    ramTotalBytes: 32 * 1024 ** 3,
    ramAvailableBytes: 16 * 1024 ** 3,
  });
  assert.equal(telemetry.gpuName, 'Adapter B');
  assert.equal(telemetry.vramTotalGb, 12);
  assert.equal(telemetry.vramBudgetGb, 9.5);
  assert.equal(telemetry.vaeTiling, false);
  assert.equal(telemetry.clipOnCpu, false);
  assert.equal(telemetry.vramSource, 'runtime_telemetry');
});

check('GPU budget slider follows confirmed VRAM and uses positive managed budget semantics', () => {
  const helper = resourcesSource.match(/export function getVramBudgetSliderMaxMb[\s\S]*?\n}/)?.[0] || '';
  assert.ok(helper.includes('return 8'), 'unknown capacity gets an explicitly documented manual ceiling');
  assert.ok(app.includes('max={mediaVramBudgetSliderMaxMb}'));
  assert.ok(app.includes('step="64"'));
  assert.ok(app.includes('vramBudgetGb:Number(event.target.value) / 1024'));
  assert.ok(app.includes('mediaVramBudgetValueMb'));
  assert.equal(Math.round(6.5 * 1024), 6656, '6.5 GiB is shown and entered as 6656 MB');
  assert.ok(app.includes('GPU memory budget (MB)') || locale.includes('GPU memory budget (MB)'));
  assert.ok(app.includes('formatAppNumber(Math.round(systemMetrics.vramUsedMb), config.language)'));
  assert.ok(read('src/types.ts').includes('dxgiDiagnostic?: string | null'));
  assert.ok(!app.includes('max=\"4\"'), 'the old hard-coded 4 GiB slider ceiling must be gone');
  assert.ok(!app.includes('Math.min(4, config.image.vramReserveGb)'));
  assert.ok(resourcesSource.includes('vramBudgetGb'));
  assert.ok(resourcesSource.includes('return 8192'));
  assert.ok(locale.includes('GPU memory budget (MB)'));
  assert.ok(locale.includes('Бюджет видеопамяти GPU (МБ)'));
});

check('DXGI diagnostics report adapter matching and PCI identity without trusting WMI capacity', () => {
  const rust = read('src-tauri/src/lib.rs');
  assert.ok(rust.includes('dxgiDiagnostic = $dxgiDiagnostic'));
  assert.ok(rust.includes('VEN_([0-9A-F]{4})'));
  assert.ok(rust.includes('DEV_([0-9A-F]{4})'));
  assert.ok(rust.includes("'PCI vendor/device'"));
  assert.ok(rust.includes('Native DXGI enumeration failed. Error: {0}'));
  assert.ok(!rust.includes('PowerShell process bitness'));
  assert.ok(!rust.includes('Add-Type -TypeDefinition'));
  assert.ok(rust.includes('dxgi_diagnostic: item.get("dxgiDiagnostic")'));
  assert.ok(app.includes('ui.hardwareDxgiDiagnostic'));
});

check('Resource limits travel through Rust and Worker without changing IPC', () => {
  assert.ok(rustTasks.includes('"--vram-budget-gb"'));
  assert.ok(rustTasks.includes('settings.vram_budget_gb.clamp(0.0, 64.0)'));
  assert.ok(rustTasks.includes('"--ram-limit-gb"'));
  assert.ok(rustConfig.includes('pub vram_budget_gb: f64'));
  assert.ok(rustConfig.includes('pub vram_reserve_gb: f64'), 'legacy reserve config remains readable for compatibility');
  assert.ok(rustConfig.includes('pub ram_limit_gb: f64'));
  assert.ok(worker.includes('vram_budget_gib=args.vram_budget_gb'));
  assert.ok(worker.includes('vram_reserve_gib=args.vram_reserve_gb'));
  assert.ok(worker.includes('ram_limit_gib=args.ram_limit_gb'));
  assert.ok(worker.includes('gen.add_argument("--vram-budget-gb"'));
  assert.ok(worker.includes('gen.add_argument("--vram-reserve-gb"'));
  assert.ok(worker.includes('gen.add_argument("--ram-limit-gb"'));
  assert.ok(imageRuntime.includes('"--max-vram"'));
  assert.ok(imageRuntime.includes('max_vram_budget_gib'));
  assert.ok(imageRuntime.includes('f"{max_vram_budget_gib:g}"'));
  assert.ok(imageRuntime.includes('"--max-ram"'));
  assert.ok(imageRuntime.includes('"--max-ram" in supported_options'));
});

check('All new UI translations have 15 values and placeholder parity', () => {
  const required = [
    'mediaEngineAndResources',
    'mediaGpuBudgetLabel',
    'mediaGpuBudgetTooltip',
    'mediaVramBudgetManualRange',
    'mediaRecommendationValues',
    'mediaRamAutomatic',
    'mediaVideoResourceManagedByEngine',
    'mediaOpenPreview',
    'mediaPreviewTitle',
    'mediaPreviewClose',
    'hardwareDxgiLabel',
    'hardwareDxgiDiagnostic',
    'hardwareWarningVramUnconfirmed',
    'mediaHardwareSummary',
    'settingsImageVaeTilingLabel',
  ];
  for (const key of required) {
    const line = locale.split(/\r?\n/).find((candidate) => candidate.trim().startsWith(`${key}: [`));
    assert.ok(line, `Missing localization row ${key}`);
    const values = [...line.matchAll(/"(?:\\.|[^"\\])*"/g)].map((match) => match[0]);
    assert.equal(values.length, 15, `${key} must cover all 15 locales`);
    const placeholders = values.map((value) => [...value.matchAll(/\{([A-Za-z0-9_]+)\}/g)].map((match) => match[1]).sort().join(','));
    assert.ok(placeholders.every((value) => value === placeholders[0]), `${key} placeholder parity`);
  }
});

check('Compact responsive styling and help tooltips are present', () => {
  for (const selector of ['.studio-engine-settings', '.studio-resource-panel', '.studio-resource-controls', '.studio-video-resource-note', '@media (max-width: 700px)']) {
    assert.ok(styles.includes(selector), `Missing style ${selector}`);
  }
  assert.ok(app.includes('title={ui.mediaGpuBudgetTooltip}'));
  assert.ok(app.includes('title={ui.mediaRamLimitTooltip}'));
  assert.ok(app.includes('title={ui.mediaRecommendationNote}'));
});

process.stdout.write('\nMedia Studio settings contracts passed.\n');
