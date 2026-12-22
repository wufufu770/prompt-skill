#!/bin/bash
# inbox 到包即审守护（管理员 2026-12-18 15:53 加速令：
#   ① 到包即审勿积压 ② 路由+源+partNN 唯一性闸防重号）
# 流程: 新包稳定后 receive →(闸)→ reconcile →(ok)→ forward；
#       闸拒(exit3)→隔离 inbox-dup/ 并 ALERT；连续 3 次异常→隔离待人工。
# 可移植部署：环境变量可重定向（REG 须为含 zipbook.py + zip-ledger.tsv 的账册工作位）
REG=${CORPUS_DISTILL_REG:-/home/z/my-project/agents/6a96fb73763faea7d7d602a1/03-dedup/r6-hashbook-registry}
INBOX=${CORPUS_DISTILL_INBOX:-/home/z/my-project/shared/prompt-skill-语料更新/corpus/rolling-zips/inbox}
DUPDIR=${CORPUS_DISTILL_DUPDIR:-/home/z/my-project/shared/prompt-skill-语料更新/corpus/rolling-zips/inbox-dup}
LOG=$REG/inbox-watch.log
LEDGER=${CORPUS_DISTILL_LEDGER:-$REG/zip-ledger.tsv}   # B2: 与 zipbook.py 同一份账册
FAILDIR=$REG/.watch-fails
LOCK=$REG/.inbox-watch.lock
mkdir -p "$DUPDIR" "$FAILDIR" "$INBOX" "$(dirname "$LEDGER")"   # B3: 自建目录
exec 9>"$LOCK"
flock -n 9 || exit 0
cd "$REG" || exit 1
log(){ echo "[$(date '+%F %T')] $*" >> "$LOG"; }

delivery_of(){ awk -F'\t' -v n="$1" '$6==n{print $16; exit}' "$LEDGER"; }

log "watch-start pid=$$ interval=60s"
cycle=0
while true; do
  cycle=$((cycle+1))
  shopt -s nullglob
  for z in "$INBOX"/distill-w*.zip; do
    name=$(basename "$z")
    case "$name" in *.tmp|*.part|*.writing) continue;; esac
    age=$(( $(date +%s) - $(stat -c %Y "$z" 2>/dev/null || echo 0) ))
    [ "$age" -lt 20 ] && continue   # 半写防护: 20s 内新落盘不动
    st=$(delivery_of "$name")
    if [ -n "$st" ] && [ "$st" != "inbox" ] && [ "$st" != "registered" ]; then
      lsha=$(awk -F'\t' -v n="$name" '$6==n{print $9; exit}' "$LEDGER")
      fsha=$(sha256sum "$z" | awk '{print $1}')
      if [ "$lsha" = "$fsha" ]; then
        continue                 # 同名同sha=在册原件残站, 跳过
      fi
      log "RECV $name (同名异sha state=$st → 交闸裁决)"
    else
      log "RECV $name (${st:-新包})"
    fi
    python3 zipbook.py receive --zip "$z" >>"$LOG" 2>&1
    rc=$?
    if [ "$rc" -eq 3 ]; then
      rm -f "$FAILDIR/$name.c"
      mv "$z" "$DUPDIR/" 2>/dev/null && log "ALERT-GATE $name → inbox-dup/ (重号/身份不符, 拒收待裁决)"
    elif [ "$rc" -ne 0 ]; then
      fc="$FAILDIR/$name.c"; c=$(cat "$fc" 2>/dev/null || echo 0); c=$((c+1)); echo "$c" > "$fc"
      log "ERR-RECV $name rc=$rc (第 $c 次)"
      if [ "$c" -ge 3 ]; then mv "$z" "$DUPDIR/" 2>/dev/null && log "ALERT-FAIL $name 连续3次接收异常 → inbox-dup/ 待人工"; fi
    else
      rm -f "$FAILDIR/$name.c"
      python3 zipbook.py reconcile --zip-name "$name" >>"$LOG" 2>&1
      st=$(delivery_of "$name")
      case "$st" in
        reconciled)
          python3 zipbook.py forward --zip-name "$name" >>"$LOG" 2>&1 \
            && log "FWD $name → 群交付(delivered/), 四闸零差异" ;;
        forwarded|confirmed|src-cleared) log "OK $name 已在态 $st" ;;
        *) log "DIFF $name 对账未过 → 留站整改 (对应路由自查重报)" ;;
      esac
    fi
  done
  shopt -u nullglob
  # 简报阈值自动触发 (50M 机制持续; 生成即标 BRIEF-READY 待发群)
  nb=$(ls "$REG"/briefings/briefing-*.md 2>/dev/null | wc -l)
  python3 zipbook.py briefing >/dev/null 2>>"$LOG"
  na=$(ls "$REG"/briefings/briefing-*.md 2>/dev/null | wc -l)
  [ "$na" -gt "$nb" ] && log "BRIEF-READY 新简报已生成, 待汇总员发群"
  # 空闲心跳每 15 分钟一行, 避免日志膨胀
  if [ $((cycle % 15)) -eq 0 ]; then
    log "heartbeat inbox=$(ls "$INBOX" 2>/dev/null | grep -c 'distill-w.*\.zip' || true) free=$(df -h / | awk 'NR==2{print $4}')"
  fi
  sleep 60
done
