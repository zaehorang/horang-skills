import { openDb } from "../main/db";

export function dbPathLabel(): string {
  return openDb("desk.sqlite").path;
}
