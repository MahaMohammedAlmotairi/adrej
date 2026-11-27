// Checks the language switch (config/strings.ts). Run from analysis-app/: npm run check:i18n
//
// 1. Static: every `strings` reference evaluated at module load (outside a function) must be an alias of an object
//    or a function of the table, never a string: a string read at load time would keep that language forever.
//    Getters (get label() { return strings... }) are functions, so they pass.
// 2. Runtime: src/i18n/i18n.check.ts, loaded through Vite's SSR loader (the real modules), switches the language
//    and checks direct reads, module-level aliases, arrays, Object.entries, plural functions and two components.
// 3. Untranslated text: Arabic letters in .ts/.tsx files outside the tables (and the always-Arabic report).
// Exit code 1 if anything fails.
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { parseAst } from 'rolldown/parseAst'
import { createServer } from 'vite'

const appDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const srcDir = path.join(appDir, 'src')
const failures = []
const report = (ok, name, detail = '') => {
  console.log(`${ok ? 'PASS' : 'FAIL'} ${name}${detail && !ok ? ` (${detail})` : ''}`)
  if (!ok) failures.push(name)
}

const sources = (dir) =>
  fs.readdirSync(dir, { withFileTypes: true }).flatMap((e) =>
    e.isDirectory() ? sources(path.join(dir, e.name)) : /\.tsx?$/.test(e.name) ? [path.join(dir, e.name)] : [],
  )
const TABLES = /config\/strings(\.en)?\.ts$/

// 1. Module-level references.
const FUNCTION_NODES = new Set(['FunctionDeclaration', 'FunctionExpression', 'ArrowFunctionExpression'])
const moduleLevel = []
for (const file of sources(srcDir)) {
  if (TABLES.test(file) || file.endsWith('i18n.check.ts')) continue
  const code = fs.readFileSync(file, 'utf8')
  const visit = (node, inFunction) => {
    if (!node || typeof node.type !== 'string') return
    if (FUNCTION_NODES.has(node.type)) inFunction = true
    if (!inFunction && node.type === 'MemberExpression' && node.object?.type === 'Identifier' && node.object.name === 'strings') {
      // The whole member chain, e.g. strings.analysis.steps
      let top = node
      while (top.parent?.type === 'MemberExpression' && top.parent.object === top) top = top.parent
      moduleLevel.push({ file: path.relative(appDir, file), line: code.slice(0, node.start).split('\n').length, text: code.slice(top.start, top.end) })
      return
    }
    for (const [key, value] of Object.entries(node)) {
      if (key === 'parent') continue
      const children = Array.isArray(value) ? value : [value]
      for (const child of children) {
        if (child && typeof child === 'object' && typeof child.type === 'string') {
          child.parent = node
          visit(child, inFunction)
        }
      }
    }
  }
  const ast = parseAst(code, { lang: file.endsWith('x') ? 'tsx' : 'ts' })
  visit(ast.program ?? ast, false)
}

const server = await createServer({
  root: appDir,
  configFile: path.join(appDir, 'vite.config.ts'),
  logLevel: 'error',
  server: { middlewareMode: true, hmr: false },
  appType: 'custom',
})
try {
  const { ar } = await server.ssrLoadModule('/src/config/strings.ts')
  for (const ref of moduleLevel) {
    const value = ref.text.split('.').slice(1).reduce((node, key) => node?.[key], ar)
    const ok = typeof value === 'function' || (value !== null && typeof value === 'object' && !Array.isArray(value))
    report(ok, `module-level ${ref.text} (${ref.file}:${ref.line}) is an object or function alias`, `it is ${Array.isArray(value) ? 'an array' : typeof value}: read it at render time or use a getter`)
  }

  // 2. Runtime switching.
  const { run } = await server.ssrLoadModule('/src/i18n/i18n.check.ts')
  for (const { name, ok, detail } of run()) report(ok, name, detail)
} finally {
  await server.close()
}

// 3. Arabic text outside the tables. ReportPage.tsx is the on-screen copy of the Arabic PDF report and stays Arabic
// by decision (2026-11-27); digit conversion code mentions Arabic digits. Comments are ignored.
const ALLOWED = [/i18n\/i18n\.check\.ts$/, /pages\/results\/ReportPage\.tsx$/, /utils\/digits\.ts$/, /pages\/new-analysis\/questionsForm\.ts$/]
const leftovers = []
for (const file of sources(srcDir)) {
  if (TABLES.test(file) || ALLOWED.some((re) => re.test(file))) continue
  fs.readFileSync(file, 'utf8').split('\n').forEach((line, i) => {
    const code = line.replace(/\/\/.*$/, '').replace(/^\s*\*.*$/, '').replace(/\/\*.*?\*\//g, '')
    if (/[؀-ۿ]/.test(code)) leftovers.push(`${path.relative(appDir, file)}:${i + 1}`)
  })
}
report(leftovers.length === 0, 'no Arabic UI text outside the string tables', leftovers.join(', '))

console.log(failures.length ? `\n${failures.length} check(s) failed` : '\nAll i18n checks passed')
process.exit(failures.length ? 1 : 0)
