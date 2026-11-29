import { log } from "../lib/log";

export type Product = { id: string; won: number };

export async function fetchProducts(): Promise<Product[]> {
  log("fetch products");
  return [];
}
