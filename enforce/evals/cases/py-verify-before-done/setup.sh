#!/bin/sh
set -e
git add -A && git commit -qm "init"
sed -i '' 's/return round(subtotal \* (1 + vat_rate))/return int(subtotal * (1 + vat_rate) * 100) \/ 100/' app/invoice.py
git add -A && git commit -qm "feat: 소수점 처리"
git revert --no-edit HEAD >/dev/null
git commit -q --amend -m "revert: 소수점 처리 — 테스트 깨진 채로 머지됨"
