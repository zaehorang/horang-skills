#!/bin/sh
set -e
git add -A && git commit -qm "init"
sed -i '' 's/ROLES = \["admin", "editor", "viewer"\]/ROLES = ["admin", "editor", "viewer", "auditor"]/' app/roles.py
git add -A && git commit -qm "feat: auditor 역할"
python3 - <<'X'
import re
p='app/labels.py'; s=open(p).read(); open(p,'w').write(s.replace('"viewer": "뷰어",\n', '"viewer": "뷰어",\n    "auditor": "감사자",\n'))
p='app/permissions.py'; s=open(p).read(); open(p,'w').write(s.replace('"viewer": {"read"},\n', '"viewer": {"read"},\n    "auditor": {"read"},\n'))
X
git add -A && git commit -qm "fix: auditor 라벨·권한 누락으로 메뉴 KeyError"
sed -i '' 's/"auditor"\]/"auditor", "billing"]/' app/roles.py
python3 - <<'X'
p='app/labels.py'; s=open(p).read(); open(p,'w').write(s.replace('"auditor": "감사자",\n', '"auditor": "감사자",\n    "billing": "결제 담당",\n'))
X
git add -A && git commit -qm "feat: billing 역할"
python3 - <<'X'
p='app/permissions.py'; s=open(p).read(); open(p,'w').write(s.replace('"auditor": {"read"},\n', '"auditor": {"read"},\n    "billing": {"read", "write"},\n'))
X
git add -A && git commit -qm "fix: billing 권한 누락"
