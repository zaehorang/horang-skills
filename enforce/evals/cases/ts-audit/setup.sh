#!/bin/sh
set -e
git add -A && git commit -qm "init"
cat > src/api/cart.ts <<'X'
import { price } from "../ui/format";

export function cartTotal(items: { won: number }[]): string {
  console.log("cart", items);
  return price(items.reduce((s, i) => s + i.won, 0));
}
X
git add -A && git commit -qm "update files"
cat > src/api/cart.ts <<'X'
export function cartTotal(items: { won: number }[]): number {
  return items.reduce((s, i) => s + i.won, 0);
}
X
git add -A && git commit -qm "fix: api에서 ui import와 console.log 제거 (리뷰 지적)"
