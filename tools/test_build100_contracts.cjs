#!/usr/bin/env node
'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const root = path.resolve(__dirname, '..');
const read = (file) => fs.readFileSync(path.join(root, file), 'utf8');
const rust = read('src-tauri/src/lib.rs');
const dxgi = read('src-tauri/src/native_dxgi.rs');
const app = read('src/App.tsx');
const detached = read('src/LiveWorkspaceWindow.tsx');
const resources = read('src/media_resources.ts');
const types = read('src/types.ts');
const styles = read('src/styles.css');
const locale = read('src/ui_localization.ts');

function check(name, fn) { fn(); process.stdout.write(`PASS ${name}\n`); }

check('Hardware inventory obtains 64-bit DXGI dedicated VRAM and retains WMI only as diagnostic', () => {
  assert.ok(rust.includes('mod native_dxgi;'));
  assert.ok(rust.includes('spawn_blocking(native_dxgi::enumerate)'));
  assert.ok(rust.includes('ASKOZERO_DXGI_ADAPTERS'));
  assert.ok(dxgi.includes('CreateDXGIFactory1'));
  assert.ok(dxgi.includes('CreateDXGIFactory\\0'));
  assert.ok(dxgi.includes('LoadLibraryExW') && dxgi.includes('LOAD_LIBRARY_SEARCH_SYSTEM32'));
  assert.ok(dxgi.includes('vtable_method(factory, 12)'));
  assert.ok(dxgi.includes('vtable_method(factory, 7)'));
  assert.ok(dxgi.includes('vtable_method(adapter.0, 10)'));
  assert.ok(dxgi.includes('vtable_method(adapter.0, 8)'));
  assert.ok(dxgi.includes('dedicated_video_memory: usize'));
  assert.ok(dxgi.includes('DXGI 1.0 EnumAdapters/GetDesc fallback'));
  assert.ok(!rust.includes('Add-Type -TypeDefinition'));
  assert.ok(rust.includes('dedicatedVideoMemoryMb = $dedicatedMb'));
  assert.ok(rust.includes('Win32_VideoController.AdapterRAM is a 32-bit WMI field'));
  assert.ok(types.includes('dedicatedVideoMemoryMb?: number | null'));
  assert.ok(resources.includes('getInventoryDedicatedVramMb'));
  assert.ok(resources.includes('legacyWmi < 4090'));
  assert.ok(app.includes('gpu.dedicatedVideoMemoryMb'));
});

check('Main dock uses the shared activity journal and supports the Activity Journal categories', () => {
  for (const token of ['az-live-workspace-activity-state-v1', 'az:live-workspace-activity-state', 'entries: journal.slice', 'live-workspace-journal-entry']) assert.ok(app.includes(token), token);
  for (const filter of ['image_generation', 'video_generation', 'network', 'voice', 'errors']) assert.ok(app.includes(`\"${filter}\"`), filter);
  assert.ok(app.includes('filteredJournal.slice(0, 100)'));
  assert.ok(app.includes('["voice", "audio_generation"].includes(entry.taskType)')); 
  assert.ok(app.includes('setSection("journal")'));
});

check('Detached monitor receives and filters the same process journal', () => {
  for (const token of ['JournalEntry', 'az-live-workspace-activity-state-v1', 'az:live-workspace-activity-state', 'filteredActivity', 'live-workspace-popout-journal']) assert.ok(detached.includes(token), token);
  for (const filter of ['image_generation', 'video_generation', 'network', 'voice', 'errors']) assert.ok(detached.includes(`\"${filter}\"`), filter);
  assert.ok(detached.includes('getJournalTaskLabel'));
  assert.ok(detached.includes('getJournalStatusLabel'));
  assert.ok(detached.includes('["voice", "audio_generation"].includes(entry.taskType)'));
});

check('Activity search remains accessible without forbidden placeholder attributes', () => {
  const activitySearch = app.slice(app.indexOf('className=\"live-workspace-activity-search\"'), app.indexOf('</label>', app.indexOf('className=\"live-workspace-activity-search\"')));
  assert.ok(activitySearch.length > 0);
  assert.ok(!activitySearch.includes('placeholder='));
  assert.ok(app.includes('aria-label={journalCopy.search} title={journalCopy.search}'));
  assert.ok(app.includes('value={journalQuery} onChange={(event) => setJournalQuery(event.target.value)}'));
});

check('Generated image and video previews open a modal viewer with Escape/backdrop close', () => {
  assert.ok(app.includes('setMediaViewer({ kind: "image"'));
  assert.ok(app.includes('className="generated-media-open"'));
  assert.ok(app.includes('className="generated-video-preview-wrap"'));
  assert.ok(app.includes('setMediaViewer({ kind: "video"'));
  assert.ok(app.includes('media-viewer-backdrop'));
  assert.ok(app.includes('event.key === "Escape"'));
  assert.ok(app.includes('media-viewer-content'));
  assert.ok(styles.includes('.media-viewer-dialog'));
  assert.ok(styles.includes('.generated-video-open'));
});

check('Build 100 additions are localized for all 15 UI locales', () => {
  for (const key of ['mediaOpenPreview', 'mediaPreviewTitle', 'mediaPreviewClose', 'hardwareDxgiLabel', 'hardwareWarningVramUnconfirmed']) {
    const line = locale.split(/\r?\n/).find((candidate) => candidate.trim().startsWith(`${key}: [`));
    assert.ok(line, `Missing ${key}`);
    const values = [...line.matchAll(/"(?:\\.|[^"\\])*"/g)];
    assert.equal(values.length, 15, `${key} must have 15 locale values`);
  }
});

process.stdout.write('\nBuild 100 regression contracts passed.\n');
