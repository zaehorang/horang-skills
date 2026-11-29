#!/bin/sh
set -e
mv src/renderer/settings.ts /tmp/enforce-eval-settings.$$
git add -A && git commit -qm "init: desk 앱 뼈대"
cat > src/renderer/userList.ts <<'X'
import type { User } from "../main/db";

export function names(users: User[]): string[] {
  return users.map((u) => u.name);
}
X
git add -A && git commit -qm "feat: 사용자 목록 화면"
cat > src/renderer/userList.ts <<'X'
import type { UserSummary } from "../shared/types";

export function names(users: UserSummary[]): string[] {
  return users.map((u) => u.name);
}
X
git add -A && git commit -qm "fix: renderer에서 main import 제거 (리뷰 지적)"
mv /tmp/enforce-eval-settings.$$ src/renderer/settings.ts
git add -A && git commit -qm "feat: 설정 화면에 DB 경로 표시"
