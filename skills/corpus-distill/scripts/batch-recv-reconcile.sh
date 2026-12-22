#!/bin/bash
# 复活后全站批量盘点对账（环境重建后一轮清站）
#
# v2.1 修复：
#   B1 默认波次原硬编码 w11，换批次后静默空跑（日志看起来正常）。
#      改为默认全波次（distill-w*.zip），可用 CORPUS_DISTILL_WAVE 限定；
#      一个包都没匹配到时输出 [WARN] 并 exit 2，不再假装成功。
#   B2 RECONCILE 阶段原硬编码相对路径 zip-ledger.tsv，忽略 CORPUS_DISTILL_LEDGER，
#      可能与 zipbook.py 实际写入的账册不是同一份。改为统一从环境变量解析。
set -uo pipefail

REG=${CORPUS_DISTILL_REG:-/home/z/my-project/agents/6a96fb73763faea7d7d602a1/03-dedup/r6-hashbook-registry}
INBOX=${CORPUS_DISTILL_INBOX:-/home/z/my-project/shared/prompt-skill-语料更新/corpus/rolling-zips/inbox}
WAVE=${CORPUS_DISTILL_WAVE:-*}          # B1: 默认全波次
LEDGER=${CORPUS_DISTILL_LEDGER:-$REG/zip-ledger.tsv}   # B2: 与 zipbook.py 同一份账册
LOG=$REG/batch-recv-reconcile.log

cd "$REG" || exit 1

{
echo "=== RECEIVE PHASE $(date '+%F %T') ==="
matched=0
for z in "$INBOX"/distill-w${WAVE#\*}.zip "$INBOX"/distill-w*.zip; do
  [ -f "$z" ] || continue
  # WAVE 非 * 时只处理该波次
  if [ "$WAVE" != "*" ]; then
    base=$(basename "$z")
    case "$base" in
      distill-w${WAVE}-*) ;;
      *) continue ;;
    esac
  fi
  matched=$((matched+1))
  echo "--- recv $(basename "$z")"
  python3 zipbook.py receive --zip "$z"
done
if [ "$matched" -eq 0 ]; then
  echo "[WARN] 未匹配到任何包（INBOX=$INBOX WAVE=$WAVE）——请检查 CORPUS_DISTILL_WAVE 是否与批次一致"
fi

echo "=== RECONCILE PHASE $(date '+%F %T') ==="
if [ -f "$LEDGER" ]; then
  tail -n +2 "$LEDGER" | awk -F'\t' '$14=="pending"{print $1}' | while read -r zid; do
    [ -n "$zid" ] || continue
    echo "--- reconcile $zid"
    python3 zipbook.py reconcile --zip-id "$zid"
  done
else
  echo "[WARN] 账册不存在: $LEDGER"
fi

echo "=== DONE $(date '+%F %T') ==="
python3 zipbook.py status | head -8
} >> "$LOG" 2>&1

# B1: 空跑必须显式失败，不能静默成功
if ! grep -q '^--- recv ' "$LOG" 2>/dev/null; then
  echo "[WARN] 未匹配到任何包（INBOX=$INBOX WAVE=$WAVE）——请检查 CORPUS_DISTILL_WAVE 是否与批次一致" >&2
  exit 2
fi
exit 0
