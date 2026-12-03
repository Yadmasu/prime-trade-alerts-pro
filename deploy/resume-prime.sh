#!/usr/bin/env bash
set -euo pipefail
target=/opt/yoyo-prime/scanner.py
test -f "$target"
test -x /opt/yoyo-prime/.venv/bin/python
systemctl show yoyo-prime.service -p ExecStart --value | grep -Fq /opt/yoyo-prime/scanner.py
stage=$(mktemp -d)
git clone --quiet --depth 1 --branch fix/global-api-cache-dec01 https://github.com/Yadmasu/prime-trade-alerts-pro.git "$stage/repo"
git -C "$stage/repo" cat-file blob 954845aefb83cb6f0af052761b31465161529d14 > "$stage/scanner.py"
test "$(git hash-object "$stage/scanner.py")" = 954845aefb83cb6f0af052761b31465161529d14
/opt/yoyo-prime/.venv/bin/python -m py_compile "$stage/scanner.py"
backup=$(mktemp -d /opt/yoyo-prime/deploy-backup.XXXXXX)
cp -p "$target" "$backup/scanner.py"
cp -p "$target" "$target.staged"
cat "$stage/scanner.py" > "$target.staged"
mv "$target.staged" "$target"
if ! systemctl restart yoyo-prime.service; then
    cp -p "$backup/scanner.py" "$target"
    systemctl restart yoyo-prime.service
    exit 1
fi
sleep 3
if ! systemctl is-active --quiet yoyo-prime.service; then
    cp -p "$backup/scanner.py" "$target"
    systemctl restart yoyo-prime.service
    exit 1
fi
printf 'Deployed scanner blob %s; backup %s\n' "$(git hash-object "$target")" "$backup"
systemctl show yoyo-prime.service -p ActiveState -p SubState -p MainPID
systemctl list-timers --all --no-pager | grep -Ei 'yoyo|prime|whale|finder|coin' || true
systemctl list-units --all --type=service --no-pager | grep -Ei 'yoyo|prime|whale|finder|coin' || true
journalctl -u yoyo-prime.service --since '3 minutes ago' --no-pager -n 50
