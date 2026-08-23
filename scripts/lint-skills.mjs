#!/usr/bin/env node
/**
 * lint-skills.mjs — prompt-skill 仓库静态完整性断言
 *
 * 断言清单：
 *   1. 内核完整性：_spec-core 三文件存在；每个子 skill 的生成前置引用三文件且定位为相对同级路径
 *   2. 全文无绝对路径（/root/、/home/、/Users/、C:\）
 *   3. 单一事实源：内核正文（七铁律表、加载协议）未被子 skill 复制
 *   4. 触发词跨 skill 无完全重复
 *   5. frontmatter schema 完整（name/description/version/license）
 *
 * 用法：node scripts/lint-skills.mjs   （退出码 0=通过，1=失败）
 */
import { readFileSync, readdirSync, existsSync } from 'node:fs';
import { join, dirname, basename } from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const SKILLS_DIR = join(ROOT, 'skills');
const KERNEL = '_spec-core';
const failures = [];
const fail = (msg) => failures.push(msg);

const subSkillDirs = readdirSync(SKILLS_DIR, { withFileTypes: true })
  .filter((e) => e.isDirectory() && e.name !== KERNEL)
  .map((e) => e.name);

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
  for (const f of ['core-laws.md', 'protocol.md', 'structure.md']) {
    if (!text.includes(f)) fail(`${dir}/SKILL.md 未引用内核文件 ${f}`);
  }
  if (!text.includes('同级的 `_spec-core/`')) {
    fail(`${dir}/SKILL.md 内核定位未使用「同级 _spec-core/」相对路径表述`);
  }
}

// ---------- 断言 2：全文无绝对路径 ----------
const ABS_PATTERNS = [/\/root\//, /\/home\//, /\/Users\//, /[A-Z]:\\/];
function walk(dir, cb) {
  for (const e of readdirSync(dir, { withFileTypes: true })) {
    const p = join(dir, e.name);
    if (e.isDirectory()) {
      if (e.name === '.git') continue;
      walk(p, cb);
    } else if (e.name.endsWith('.md')) cb(p);
  }
}
walk(SKILLS_DIR, (p) => {
  const lines = readFileSync(p, 'utf8').split('\n');
  lines.forEach((line, i) => {
    for (const re of ABS_PATTERNS) {
      if (re.test(line)) fail(`绝对路径 ${p}:${i + 1} → ${line.trim().slice(0, 80)}`);
    }
  });
});

// ---------- 断言 3：单一事实源（内核正文不被复制） ----------
const coreLaws = readFileSync(join(SKILLS_DIR, KERNEL, 'core-laws.md'), 'utf8');
const sentinels = coreLaws
  .split('\n')
  .filter((l) => l.startsWith('| ') && /\d (模糊词|状态不完备|动画无预算|约束混级|验收不可观测|非表格化|无来源数值)/.test(l))
  .concat(['## 铁律 1【通用】']);
const convergedSentences = ['共享内核三文件', '路由加载方式：优先用 skill 工具', '无工具读取环境：不加载内核'];
for (const dir of subSkillDirs) {
  const text = readFileSync(join(SKILLS_DIR, dir, 'SKILL.md'), 'utf8');
  for (const s of sentinels) if (text.includes(s)) fail(`${dir}/SKILL.md 复制了内核铁律正文: ${s.slice(0, 40)}…`);
  for (const s of convergedSentences) if (text.includes(s)) fail(`${dir}/SKILL.md 复制了应收敛进 ${KERNEL} 的内容: ${s}`);
}

// ---------- 断言 4：触发词跨 skill 唯一 ----------
function extractTriggers(desc) {
  const tokens = new Set();
  const kw = desc.match(/触发词：([^。]*)/);
  if (kw) kw[1].split(/[、/]/).forEach((t) => t.trim() && tokens.add(t.trim()));
  for (const q of desc.matchAll(/"([^"]+)"/g)) q[1].split(/[、/]/).forEach((t) => t.trim() && tokens.add(t.trim()));
  return tokens;
}
const triggerOwner = new Map();
for (const dir of subSkillDirs) {
  const m = readFileSync(join(SKILLS_DIR, dir, 'SKILL.md'), 'utf8').match(/^description:\s*(.+)$/m);
  if (!m) continue;
  for (const t of extractTriggers(m[1])) {
    if (triggerOwner.has(t)) fail(`触发词跨 skill 重复:「${t}」同时属于 ${triggerOwner.get(t)} 与 ${dir}`);
    else triggerOwner.set(t, dir);
  }
}

// ---------- 断言 5：frontmatter schema 完整 ----------
for (const dir of subSkillDirs) {
  const head = readFileSync(join(SKILLS_DIR, dir, 'SKILL.md'), 'utf8').split('---')[1] ?? '';
  for (const field of ['name:', 'description:', 'version:', 'license:']) {
    if (!head.includes(field)) fail(`${dir}/SKILL.md frontmatter 缺少 ${field.replace(':', '')}`);
  }
}

// ---------- 结果 ----------
if (failures.length) {
  console.error(`✗ lint-skills 失败（${failures.length} 项）：`);
  for (const f of failures) console.error(`  - ${f}`);
  process.exit(1);
}
console.log(`✓ lint-skills 通过：${subSkillDirs.length} 个子 skill + ${KERNEL}，触发词 ${triggerOwner.size} 个全部唯一`);
