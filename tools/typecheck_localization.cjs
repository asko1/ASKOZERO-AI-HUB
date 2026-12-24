#!/usr/bin/env node
'use strict';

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
    try { return require(candidate); } catch (_) { /* try next */ }
  }
  throw new Error('TypeScript compiler API is unavailable. Install project dependencies with npm install.');
}

const ts = loadTypeScript();
const root = path.resolve(__dirname, '..');
const files = [path.join(root, 'src', 'localization.ts'), path.join(root, 'src', 'ui_localization.ts'), path.join(root, 'src', 'backend_errors.ts'), path.join(root, 'src', 'model_manager_localization.ts'), path.join(root, 'src', 'journal_localization.ts'), path.join(root, 'src', 'worker_messages.ts'), path.join(root, 'src', 'assistant_prompt_localization.ts'), path.join(root, 'src', 'types.ts')];
const program = ts.createProgram(files, {
  target: ts.ScriptTarget.ES2022,
  module: ts.ModuleKind.ESNext,
  moduleResolution: ts.ModuleResolutionKind.Bundler,
  strict: true,
  skipLibCheck: true,
  noEmit: true,
});
const diagnostics = ts.getPreEmitDiagnostics(program).filter(item => item.category === ts.DiagnosticCategory.Error);
if (diagnostics.length) {
  for (const diagnostic of diagnostics) {
    const location = diagnostic.file && diagnostic.start !== undefined
      ? diagnostic.file.getLineAndCharacterOfPosition(diagnostic.start)
      : null;
    const file = diagnostic.file ? path.relative(root, diagnostic.file.fileName) : 'TypeScript';
    const position = location ? `:${location.line + 1}:${location.character + 1}` : '';
    process.stderr.write(`${file}${position}: ${ts.flattenDiagnosticMessageText(diagnostic.messageText, '\n')}\n`);
  }
  process.exitCode = 1;
} else {
  process.stdout.write('Localization catalog typecheck passed (domain + shell + migrated UI catalogs + backend errors + model manager + journal + worker message catalogs, strict mode).\n');
}
