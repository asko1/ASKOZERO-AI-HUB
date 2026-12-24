#!/usr/bin/env node
'use strict';

const fs = require('node:fs');
const path = require('node:path');

function loadTypeScript() {
  try { return require('typescript'); } catch (_) { /* fall through to global installation */ }
  const candidates = [
    path.resolve(path.dirname(process.execPath), '..', 'lib', 'node_modules', 'typescript'),
    path.resolve(path.dirname(process.execPath), '..', 'node_modules', 'typescript'),
    process.env.APPDATA ? path.join(process.env.APPDATA, 'npm', 'node_modules', 'typescript') : '',
    process.env.ProgramFiles ? path.join(process.env.ProgramFiles, 'nodejs', 'node_modules', 'typescript') : '',
  ].filter(Boolean);
  for (const candidate of candidates) {
    try { return require(candidate); } catch (_) { /* try next candidate */ }
  }
  throw new Error('TypeScript compiler API is unavailable. Install project dependencies with npm install.');
}

const ts = loadTypeScript();
const input = path.resolve(process.argv[2] || path.join(__dirname, '..', 'src', 'App.tsx'));
const source = fs.readFileSync(input, 'utf8');
const sf = ts.createSourceFile(input, source, ts.ScriptTarget.Latest, true, ts.ScriptKind.TSX);
const cyrillic = /[\u0400-\u04FF]/;
const buckets = new Map();

function add(value, node, kind) {
  if (!value || !cyrillic.test(value)) return;
  const line = sf.getLineAndCharacterOfPosition(node.getStart(sf, false)).line + 1;
  const key = `${kind}\u0000${value}`;
  let row = buckets.get(key);
  if (!row) {
    row = { value, kind, lines: [] };
    buckets.set(key, row);
  }
  if (row.lines.length < 20 && !row.lines.includes(line)) row.lines.push(line);
}

function visit(node) {
  if (ts.isJsxText(node)) {
    add(node.getText(sf), node, 'jsx-text');
  } else if (ts.isStringLiteralLike(node)) {
    add(node.text, node, ts.isJsxAttribute(node.parent) ? 'jsx-attribute' : 'string-literal');
  } else if (ts.isNoSubstitutionTemplateLiteral(node)) {
    add(node.text, node, 'template-literal');
  } else if (ts.isTemplateExpression(node)) {
    add(node.head.text, node.head, 'template-literal');
    for (const span of node.templateSpans) add(span.literal.text, span.literal, 'template-literal');
  }
  ts.forEachChild(node, visit);
}

visit(sf);
const candidates = [...buckets.values()].sort((a, b) => a.kind.localeCompare(b.kind) || a.value.localeCompare(b.value, 'ru'));
const diagnostics = sf.parseDiagnostics.map(diagnostic => ({
  line: sf.getLineAndCharacterOfPosition(diagnostic.start || 0).line + 1,
  message: ts.flattenDiagnosticMessageText(diagnostic.messageText, '\n'),
}));
// Emit ASCII-only JSON so Windows subprocesses using a legacy console/code-page
// encoding cannot corrupt Unicode endonyms or localized strings before parsing.
// Escape UTF-16 code units individually; JSON.parse will reassemble surrogate pairs.
const payload = JSON.stringify({ file: path.basename(input), candidates, diagnostics });
const asciiJson = payload.replace(/[^\x00-\x7F]/g, (character) =>
  `\\u${character.charCodeAt(0).toString(16).padStart(4, '0')}`,
);
process.stdout.write(asciiJson);
