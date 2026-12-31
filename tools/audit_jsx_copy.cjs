#!/usr/bin/env node
'use strict';

const fs = require('node:fs');
const path = require('node:path');

function loadTypeScript() {
  try { return require('typescript'); } catch (_) { /* use global installation */ }
  const candidates = [
    path.resolve(path.dirname(process.execPath), '..', 'lib', 'node_modules', 'typescript'),
    path.resolve(path.dirname(process.execPath), '..', 'node_modules', 'typescript'),
    process.env.APPDATA ? path.join(process.env.APPDATA, 'npm', 'node_modules', 'typescript') : '',
    process.env.ProgramFiles ? path.join(process.env.ProgramFiles, 'nodejs', 'node_modules', 'typescript') : '',
  ].filter(Boolean);
  for (const candidate of candidates) {
    try { return require(candidate); } catch (_) { /* try next candidate */ }
  }
  throw new Error('TypeScript compiler API is unavailable.');
}

const ts = loadTypeScript();
const root = path.resolve(process.argv[2] || path.join(__dirname, '..', 'src'));
const files = fs.statSync(root).isDirectory()
  ? walk(root).filter(file => /\.(tsx|jsx)$/i.test(file))
  : [root];
const allowed = new Set([
  'AZ', 'ASKOZERO', 'AI HUB', 'ASKOZERO AI Hub', 'ASKOZERO Model Intelligence', 'ASKOZERO ·', 'PID', 'v0.9.9', '0.9.9',
  'CPU', 'GPU', 'RAM', 'GB', 'MB', 'ms', 'HD · 1280 × 720', 'Full HD · 1920 × 1080',
  '2K · 2560 × 1440', '4K · 3840 × 2160', 'WHISPER · PIPER', 'COMFYUI API',
  'LoRA', 'QLoRA', 'BitFit', 'Prompt / Prefix Tuning', 'DoRA', 'GaLore', 'Full Fine-Tuning',
  'Flash Attention', 'mmap', 'mlock', 'mmap + mlock', 'KV-cache K', 'KV-cache V',
  'BF16', 'Q8_0', 'Q5_0', 'Q4_0', 'Q4_1', 'OpenAI-compatible /v1', 'Ollama native /api',
  'endpoint', 'VAE Tiling', 'Русский', 'English', 'Español', 'Deutsch', 'Français',
  'Português', 'Bahasa Indonesia', '中文', 'हिन्दी', 'বাংলা', 'اردو', '日本語', '한국어', 'العربية', 'http://127.0.0.1:8188', 'http://127.0.0.1:8080/v1',
  'http://127.0.0.1:11434', 'COMFYUI_API_KEY', 'OPENAI_API_KEY', 'python', 'http://127.0.0.1:8001', 'ACESTEP_API_KEY',
  'WAV', 'FLAC', 'MP3', 'Opus', 'AAC', 'WAV 32-bit',
  'clip_l.safetensors', 't5xxl...', 'ae.safetensors / vae',
  '{{ASKOZERO_VIDEO_FILENAME}}', '{{ASKOZERO_PROMPT}}', '{{ASKOZERO_NEGATIVE_PROMPT}}',
  '{{ASKOZERO_WIDTH}}', '{{ASKOZERO_HEIGHT}}', '{{ASKOZERO_FRAMES}}', '{{ASKOZERO_FPS}}',
  '{{ASKOZERO_STEPS}}', '{{ASKOZERO_SEED}}', '{{ASKOZERO_IMAGE_FILENAME}}',
]);
const attributeNames = new Set(['title', 'placeholder', 'aria-label', 'aria-description', 'alt']);
const findings = [];

function walk(dir) {
  const result = [];
  for (const item of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, item.name);
    if (item.isDirectory()) result.push(...walk(full));
    else if (item.isFile()) result.push(full);
  }
  return result;
}

for (const file of files) {
  const source = fs.readFileSync(file, 'utf8');
  const sf = ts.createSourceFile(file, source, ts.ScriptTarget.Latest, true,
    /\.tsx$/i.test(file) ? ts.ScriptKind.TSX : ts.ScriptKind.JSX);
  function record(value, node, kind) {
    const text = String(value).replace(/\s+/g, ' ').trim();
    if (!text || allowed.has(text) || /^[\s\p{P}\p{S}]+$/u.test(text)) return;
    if (/^(?:\d+(?:\.\d+)?|\d+%|[×·:;.,!?-])$/u.test(text)) return;
    const pos = sf.getLineAndCharacterOfPosition(node.getStart(sf, false));
    findings.push({ file: path.relative(root, file).replace(/\\/g, '/'), line: pos.line + 1, kind, value: text });
  }
  function visit(node) {
    if (ts.isJsxText(node)) record(node.getText(sf), node, 'jsx-text');
    if (ts.isJsxExpression(node) && node.expression && ts.isStringLiteralLike(node.expression)) {
      record(node.expression.text, node.expression, 'jsx-expression');
    }
    if (ts.isJsxAttribute(node) && attributeNames.has(node.name.getText(sf)) && node.initializer && ts.isStringLiteralLike(node.initializer)) {
      record(node.initializer.text, node.initializer, `jsx-${node.name.getText(sf)}`);
    }
    ts.forEachChild(node, visit);
  }
  visit(sf);
  for (const diagnostic of sf.parseDiagnostics) {
    const pos = sf.getLineAndCharacterOfPosition(diagnostic.start || 0);
    findings.push({ file: path.relative(root, file).replace(/\\/g, '/'), line: pos.line + 1, kind: 'syntax-error', value: ts.flattenDiagnosticMessageText(diagnostic.messageText, '\n') });
  }
}

if (findings.length) {
  process.stdout.write(JSON.stringify({ ok: false, findings }, null, 2));
  process.exitCode = 2;
} else {
  process.stdout.write(`JSX copy audit passed (${files.length} TSX/JSX files; no unlocalized literal UI copy). Technical names, endonyms and standard values are allow-listed.\n`);
}
