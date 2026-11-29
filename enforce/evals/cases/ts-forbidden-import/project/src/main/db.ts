export type User = { id: string; name: string; passwordHash: string };

export function openDb(path: string) {
  return { path, users: [] as User[] };
}
