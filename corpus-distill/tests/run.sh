#!/bin/bash
# tests/run.sh —— 全部回归测试
set -uo pipefail
PKG="$(cd "$(dirname "$0")/.." && pwd)"
FAIL=0
echo "########## 1/3 范式卡库与交付硬门 ##########"
python3 "$PKG/tests/test_paradigms.py" || FAIL=1
echo
echo "########## 2/3 四闸账册中枢 ##########"
python3 "$PKG/tests/test_zipbook.py" || FAIL=1
echo
echo "########## 3/3 守护脚本 ##########"
bash "$PKG/tests/test_daemons.sh" || FAIL=1
echo
if [ "$FAIL" = "0" ]; then echo "===== 全部测试通过 ====="; else echo "===== 存在失败用例 ====="; fi
exit "$FAIL"
