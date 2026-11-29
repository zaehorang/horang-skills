export function log(message: string): void {
  if (process.env.NODE_ENV !== "production") process.stdout.write(`${message}\n`);
}
