#!/usr/bin/env node
/**
 * lint-skills.mjs — prompt-skill 仓库静态完整性断言
 *
 * 断言清单：
 *   1. 内核完整性：_spec-core 三文件存在；每个子 skill 的生成前置引用三文件且定位为相对同级路径
 *      （frontmatter 声明 `kernel: none` 的独立 skill 不属该体系，跳过内核引用断言）
 *   2. 全文无绝对路径（/root/、/home/、/Users/、C:\），扫描范围 = 仓库根全部 .md（含 README/ROADMAP 与 skills/**）
 *   3. 单一事实源：内核正文未被复制——铁律哨兵从 core-laws.md 的「## 铁律 N」标题与铁律表行动态提取，
 *      内核新增铁律自动纳入保护，无需改本脚本
 *   4. 触发词跨 skill 无完全重复（切分符：、 / ， , ； ;）
 *   5. frontmatter schema 完整（name/description/version/license），闭合式解析，正文 --- 分隔线不误切
 *
 * 用法：node scripts/lint-skills.mjs   （退出码 0=通过，1=失败）
 */
import { readFileSync, readdirSync, existsSync } from 'node:fs';
import { join, dirname, relative } from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const SKILLS_DIR = join(ROOT, 'skills');
const KERNEL = '_spec-core';
const failures = [];
const fail = (msg) => failures.push(msg);

const subSkillDirs = readdirSync(SKILLS_DIR, { withFileTypes: true })
  .filter((e) => e.isDirectory() && e.name !== KERNEL)
  .map((e) => e.name);

// frontmatter 闭合式解析：仅在文件以 --- 开头时，取首个 --- 到下一个行首 --- 之间的块
function frontmatterBlock(text, label) {
  if (!text.startsWith('---')) {
    fail(`${label} 缺少 frontmatter（需以 --- 开头）`);
    return '';
  }
  const end = text.indexOf('\n---', 3);
  if (end === -1) {
    fail(`${label} frontmatter 未闭合`);
    return '';
  }
  return text.slice(3, end);
}

// ---------- 断言 1：内核完整性 ----------
for (const f of ['core-laws.md', 'protocol.md', 'structure.md']) {
  if (!existsSync(join(SKILLS_DIR, KERNEL, f))) fail(`内核文件缺失: ${KERNEL}/${f}`);
}
// 内核加载协议（单一事实源本体）必须存在于 protocol.md，防止被误删后子 skill 引用悬空
const protocolText = readFileSync(join(SKILLS_DIR, KERNEL, 'protocol.md'), 'utf8');
if (!/##\s*内核加载协议/.test(protocolText)) fail(`${KERNEL}/protocol.md 缺少「内核加载协议」章节（单一事实源本体）`);
if (!/无内核降级模式/.test(protocolText)) fail(`${KERNEL}/protocol.md 缺少无内核降级模式定义`);
for (const dir of subSkillDirs) {
  const text = readFileSync(join(SKILLS_DIR, dir, 'SKILL.md'), 'utf8');
  // 独立 skill（frontmatter 声明 kernel: none）不属 _spec-core 体系，跳过内核引用断言
  const head = frontmatterBlock(text, `${dir}/SKILL.md`);
  if (/^kernel:\s*none\s*$/m.test(head)) continue;
  for (const f of ['core-laws.md', 'protocol.md', 'structure.md']) {
    if (!text.includes(f)) fail(`${dir}/SKILL.md 未引用内核文件 ${f}`);
  }
  if (!text.includes('同级的 `_spec-core/`')) {
    fail(`${dir}/SKILL.md 内核定位未使用「同级 _spec-core/」相对路径表述`);
  }
}

// ---------- 断言 2：全文无绝对路径（仓库根全部 .md） ----------
const ABS_PATTERNS = [/\/root\//, /\/home\//, /\/Users\//, /[A-Z]:\\/];
function walkMdFiles(dir) {
  const out = [];
  for (const e of readdirSync(dir, { withFileTypes: true })) {
    const p = join(dir, e.name);
    if (e.isDirectory()) {
      if (e.name === '.git' || e.name === 'node_modules') continue;
      out.push(...walkMdFiles(p));
    } else if (e.name.endsWith('.md')) out.push(p);
  }
  return out;
}
for (const p of walkMdFiles(ROOT)) {
  const lines = readFileSync(p, 'utf8').split('\n');
  lines.forEach((line, i) => {
    for (const re of ABS_PATTERNS) {
      if (re.test(line)) fail(`绝对路径 ${relative(ROOT, p)}:${i + 1} → ${line.trim().slice(0, 80)}`);
    }
  });
}

// ---------- 断言 3：单一事实源（内核正文不被复制；哨兵动态提取） ----------
const coreLaws = readFileSync(join(SKILLS_DIR, KERNEL, 'core-laws.md'), 'utf8');
const coreLawLines = coreLaws.split('\n');
const lawHeadings = coreLawLines.filter((l) => /^## 铁律 \d+/.test(l));
const lawTableRows = coreLawLines.filter((l) => /^\| \d+ [^|]*\|/.test(l));
const sentinels = lawHeadings.concat(lawTableRows);
if (sentinels.length < 8) {
  fail(`${KERNEL}/core-laws.md 哨兵提取异常（仅 ${sentinels.length} 条，铁律标题+表行应 ≥ 8），请检查内核格式`);
}
const convergedSentences = ['共享内核三文件', '路由加载方式：优先用 skill 工具', '路由加载方式：Read 直读磁盘', '无工具读取环境：不加载内核'];
for (const dir of subSkillDirs) {
  const text = readFileSync(join(SKILLS_DIR, dir, 'SKILL.md'), 'utf8');
  for (const s of sentinels) if (text.includes(s)) fail(`${dir}/SKILL.md 复制了内核铁律正文: ${s.slice(0, 40)}…`);
  for (const s of convergedSentences) if (text.includes(s)) fail(`${dir}/SKILL.md 复制了应收敛进 ${KERNEL} 的内容: ${s}`);
}

// ---------- 断言 4：触发词跨 skill 唯一 ----------
const TRIGGER_SPLIT = /[、/，,;；]/;
function extractTriggers(desc) {
  const tokens = new Set();
  const kw = desc.match(/触发词：([^。]*)/);
  if (kw) kw[1].split(TRIGGER_SPLIT).forEach((t) => t.trim() && tokens.add(t.trim()));
  for (const q of desc.matchAll(/[""“”]([^""“”]+)[""“”]/g)) {
    q[1].split(TRIGGER_SPLIT).forEach((t) => t.trim() && tokens.add(t.trim()));
  }
  return tokens;
}
const triggerOwner = new Map();
for (const dir of subSkillDirs) {
  const raw = readFileSync(join(SKILLS_DIR, dir, 'SKILL.md'), 'utf8');
  const head = frontmatterBlock(raw, `${dir}/SKILL.md`);
  const m = head.match(/^description:\s*(.+)$/m);
  if (!m) continue;
  for (const t of extractTriggers(m[1])) {
    if (triggerOwner.has(t)) fail(`触发词跨 skill 重复:「${t}」同时属于 ${triggerOwner.get(t)} 与 ${dir}`);
    else triggerOwner.set(t, dir);
  }
}

// ---------- 断言 5：frontmatter schema 完整 ----------
for (const dir of subSkillDirs) {
  const head = frontmatterBlock(readFileSync(join(SKILLS_DIR, dir, 'SKILL.md'), 'utf8'), `${dir}/SKILL.md`);
  for (const field of ['name:', 'description:', 'version:', 'license:']) {
    if (!new RegExp(`^${field}`, 'm').test(head)) fail(`${dir}/SKILL.md frontmatter 缺少 ${field.replace(':', '')}`);
  }
}

// ---------- 断言 6：agentskills.io 官方规范对齐 + 触发边界 ----------
const NAME_RE = /^[a-z0-9]+(-[a-z0-9]+)*$/;
for (const dir of subSkillDirs) {
  const raw = readFileSync(join(SKILLS_DIR, dir, 'SKILL.md'), 'utf8');
  const head = frontmatterBlock(raw, `${dir}/SKILL.md`);
  const name = head.match(/^name:\s*(\S+)\s*$/m)?.[1];
  if (!name) fail(`${dir}/SKILL.md frontmatter 缺少 name`);
  else if (name !== dir) fail(`${dir}/SKILL.md name「${name}」与目录名不一致（官方规范要求）`);
  else if (!NAME_RE.test(name)) fail(`${dir}/SKILL.md name「${name}」不符合 kebab-case（官方规范）`);
  const desc = head.match(/^description:\s*(.+)$/m)?.[1] ?? '';
  if (desc.length > 1024) fail(`${dir}/SKILL.md description 超长（${desc.length} > 1024 字符，官方规范上限）`);
  const lineCount = raw.split('\n').length;
  if (lineCount >= 500) fail(`${dir}/SKILL.md 体量 ${lineCount} 行（官方建议 < 500 行，超出应下沉内核或 references）`);
  if (!/^## 不适用/m.test(raw)) fail(`${dir}/SKILL.md 缺少「## 不适用（When NOT to use）」触发边界段`);
}

// ---------- 结果 ----------
if (failures.length) {
  console.error(`✗ lint-skills 失败（${failures.length} 项）：`);
  for (const f of failures) console.error(`  - ${f}`);
  process.exit(1);
}
console.log(
  `✓ lint-skills 通过：${subSkillDirs.length} 个子 skill + ${KERNEL}，触发词 ${triggerOwner.size} 个全部唯一，` +
    `铁律哨兵 ${sentinels.length} 条（动态提取），官方规范对齐断言通过`
);
