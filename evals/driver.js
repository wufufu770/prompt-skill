#!/usr/bin/env node
/**
 * promptfoo prompt driver —— 行为评测的"宿主近似"：
 * 把内核三件套 + 指定领域薄壳拼进 system 侧提示词，再注入需求，
 * 近似宿主 agent（opencode/Claude Code）按需加载 SKILL.md 的方式。
 * [待验证]：driver 拼接 ≠ 宿主真实加载（无工具调用、无注册表），基线数据需在真实宿主抽样复核。
 */
const { readFileSync } = require('node:fs');
const { join } = require('node:path');

module.exports = async function ({ vars }) {
  const skill = vars.domain || 'fs-spec-frontend';
  const skillsDir = join(__dirname, '..', 'skills');
  const kernelFiles = ['core-laws.md', 'protocol.md', 'structure.md'];
  const readKernel = () =>
    kernelFiles.map((f) => readFileSync(join(skillsDir, '_spec-core', f), 'utf8')).join('\n\n');
  const kernelBlock = vars.kernel === 'none' ? '' : `<kernel>\n${readKernel()}\n</kernel>\n\n`;
  const domainText = readFileSync(join(skillsDir, skill, 'SKILL.md'), 'utf8');
  return [
    '你是严格遵循以下规程的规格生成器，只输出规程要求的交付物，不输出额外解释。',
    '',
    kernelBlock,
    `<domain-skill>\n${domainText}\n</domain-skill>`,
    '',
    `需求：${vars.requirement}`,
  ].join('\n');
};
