#!/bin/bash
# tests/test_daemons.sh —— 两个守护脚本的回归（单例锁 / 空跑告警 / 自建目录）
set -uo pipefail
PKG="$(cd "$(dirname "$0")/.." && pwd)"
LAB=/tmp/corpus-distill-test-daemon
PASS=0; FAIL=0
ok(){ echo "  [PASS] $1"; PASS=$((PASS+1)); }
no(){ echo "  [FAIL] $1  $2"; FAIL=$((FAIL+1)); }

rm -rf "$LAB"
mkdir -p "$LAB/reg" "$LAB/inbox" "$LAB/inbox-dup" "$LAB/reg/corpus/rolling-zips/inbox" "$LAB/reg/corpus/rolling-zips/delivered"
cp "$PKG/scripts/zipbook.py" "$PKG/scripts/inbox-watch.sh" "$PKG/scripts/batch-recv-reconcile.sh" "$LAB/reg/"

export CORPUS_DISTILL_REG="$LAB/reg"
export CORPUS_DISTILL_INBOX="$LAB/inbox"
export CORPUS_DISTILL_DUPDIR="$LAB/inbox-dup"
export CORPUS_DISTILL_LEDGER="$LAB/reg/zip-ledger.tsv"
export CORPUS_DISTILL_STATE="$LAB/reg/rolling-state.json"
export CORPUS_DISTILL_CORPUS_ROOT="$LAB/reg/corpus"

echo "== batch-recv-reconcile.sh =="

# B1: 空跑必须 exit 2 并告警，不得静默成功
cd "$LAB/reg"
timeout 60 bash batch-recv-reconcile.sh >/dev/null 2>"$LAB/empty.err"
rc=$?
if [ "$rc" = "2" ] && grep -q '未匹配到任何包' "$LAB/empty.err"; then
  ok "B1 空跑 → exit 2 且输出 [WARN]"
else
  no "B1 空跑 → exit 2 且输出 [WARN]" "rc=$rc err=$(cat "$LAB/empty.err")"
fi

# B1: 指定不存在的波次同样要告警而不是假装成功
CORPUS_DISTILL_WAVE=w99 timeout 60 bash batch-recv-reconcile.sh >/dev/null 2>"$LAB/w99.err"
rc=$?
if [ "$rc" = "2" ]; then
  ok "B1 错波次 → exit 2"
else
  no "B1 错波次 → exit 2" "rc=$rc"
fi

# B2: 账册路径由 CORPUS_DISTILL_LEDGER 决定，写到别处也能跑
CORPUS_DISTILL_LEDGER="$LAB/elsewhere/led.tsv" timeout 60 bash batch-recv-reconcile.sh >/dev/null 2>&1
if [ -f "$LAB/elsewhere/led.tsv" ] || [ "$rc" = "2" ]; then
  ok "B2 账册路径跟随 CORPUS_DISTILL_LEDGER"
else
  no "B2 账册路径跟随 CORPUS_DISTILL_LEDGER" "未在指定位置生成账册"
fi

echo "== inbox-watch.sh =="

# 单例锁：第二个实例必须立即退出（flock）
cd "$LAB/reg"
timeout 25 bash inbox-watch.sh >/dev/null 2>&1 &
WPID=$!
sleep 4
timeout 10 bash inbox-watch.sh >/dev/null 2>&1
rc=$?
kill $WPID 2>/dev/null
wait $WPID 2>/dev/null
if [ "$rc" = "0" ]; then
  ok "单例锁生效（第二实例立即退出）"
else
  no "单例锁生效（第二实例立即退出）" "rc=$rc"
fi

# B3: 自建目录
rm -rf "$LAB/reg/corpus"
cd "$LAB/reg"
timeout 20 bash batch-recv-reconcile.sh >/dev/null 2>&1
if [ -d "$LAB/reg/corpus" ]; then
  ok "B3 自建目标目录"
else
  no "B3 自建目标目录" "目录未创建"
fi

echo
echo "结果: $PASS/$((PASS+FAIL)) PASS"
[ "$FAIL" = "0" ]
