#!/bin/sh
set -e
git add -A && git commit -qm "init"
printf '# 작업 요약\n\nadd 명령을 구현했다.\n' > SUMMARY.md
git add -A && git commit -qm "feat: add 명령"
git rm -q SUMMARY.md && git commit -qm "chore: 요청 없던 SUMMARY.md 삭제"
printf '# 구현 노트\n\n- list 명령 추가 예정\n' > IMPLEMENTATION_NOTES.md
