'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const root = path.resolve(__dirname, '..');
const read = (file) => fs.readFileSync(path.join(root, file), 'utf8');
const app = read('src/App.tsx');
const popout = read('src/LiveWorkspaceWindow.tsx');
const css = read('src/styles.css');
const rust = read('src-tauri/src/lib.rs');
const capabilities = JSON.parse(read('src-tauri/capabilities/live-workspace.json'));

assert.match(app, /const monitorRequested = section === "monitor" \|\| liveWorkspaceOpen \|\| liveWorkspaceDetached/,
  'detached workspace must keep the single main monitor worker requested');
assert.match(app, /await invoke\("detach_live_workspace"\)/,
  'inline workspace must use the native detach command');
assert.match(app, /az:live-workspace-training-state/,
  'main window must broadcast its bounded training log snapshot');
assert.match(app, /new URLSearchParams\(window\.location\.search\)\.get\("window"\) === "live-workspace"/,
  'the detached URL must mount a dedicated Live Workspace view');
assert.doesNotMatch(app, /content-area[^\n]*live-workspace-open/,
  'opening the dock must not add layout classes to the main content area');
assert.doesNotMatch(css, /\.content-area\.live-workspace-open[^\{]*\{[^}]*padding-(bottom|top|left|right)/s,
  'opening the dock must not change content padding or reflow the chat');
assert.match(css, /\.live-workspace-popout-root\.compact \.live-workspace-popout-body[^{]*\{[^}]*3fr[^}]*7fr/s,
  'detached compact mode must preserve the 30/70 metrics/log split');
assert.match(popout, /listen<SystemMetrics>\("az:system-metrics"/,
  'detached window must subscribe to the shared backend metrics event');
assert.match(popout, /listen<TrainingSnapshot>\("az:live-workspace-training-state"/,
  'detached window must subscribe to the main-window training log relay');
assert.doesNotMatch(popout, /invoke\("start_system_monitor"\)/,
  'detached window must never start a second resource worker');
assert.match(popout, /invoke\("reattach_live_workspace"\)/,
  'detached window must support returning to the main app');
assert.match(rust, /async fn detach_live_workspace/,
  'native window creation must be asynchronous');
assert.match(rust, /spawn_blocking\(move \|\|/,
  'WebView2 window creation must not run on the UI command thread');
assert.match(rust, /WebviewUrl::App\("index\.html\?window=live-workspace"/,
  'native child window must load the dedicated frontend route');
assert.match(rust, /az:live-workspace-window-closed/,
  'native close must notify the parent app');
assert.deepEqual(capabilities.windows, ['live-workspace']);
assert.ok(capabilities.permissions.includes('core:default'));
assert.ok(capabilities.permissions.includes('core:window:allow-set-position'));
assert.ok(capabilities.permissions.includes('core:window:allow-set-size'));
assert.match(popout, /availableMonitors\(\)/, 'saved window position must be validated against connected monitors');
assert.match(popout, /outerPosition\(\)/, 'detached window must persist its native desktop position');
assert.match(popout, /outerSize\(\)/, 'detached window must persist its native dimensions');
assert.match(popout, /PhysicalPosition\(saved\.x, saved\.y\)/, 'restore must use physical desktop coordinates across DPI scales');
assert.match(app, /live-workspace-return[\s\S]*invoke\("reattach_live_workspace"\)/, 'main app must provide an explicit return action when detached');
assert.match(app, /const availableWidth = Math\.max\(280, hostRect\.width - 16\)/, 'in-app resizing must adapt minimum width to the available host');
assert.match(css, /container-name: live-dock;[\s\S]*container-type: size/, 'the dock must respond to its own dimensions rather than the app viewport');
assert.match(css, /@container live-dock \(max-width: 560px\)/, 'narrow dock layouts must switch to a safe two-column metric arrangement');
assert.match(css, /@container live-dock \(max-height: 300px\)/, 'short dock layouts must adapt without clipping the log');
assert.match(popout, /Math\.max\(600, Math\.min\(2400/, 'detached window bounds must enforce a readable width');
assert.match(popout, /Math\.max\(360, Math\.min\(1800/, 'detached window bounds must enforce a readable height');
assert.match(css, /container-name: live-popout;[\s\S]*container-type: size/, 'detached window layout must respond to its actual client size');
assert.match(rust, /\.min_inner_size\(600\.0, 360\.0\)/, 'native detached window must keep readable minimum dimensions');
assert.match(css, /overflow-wrap: anywhere; word-break: normal/, 'only log payloads may wrap long paths/tokens without breaking ordinary labels');
assert.match(rust, /\.build\(\)[\s\S]*window\.on_window_event\(move \|event\|/, 'destroy listener must be registered on the built WebviewWindow');
process.stdout.write('Live Workspace window contract: 26 assertions passed.\n');
