import type { UserSummary } from "../shared/types";

export function title(user: UserSummary): string {
  return `Hello, ${user.name}`;
}
