import { deepStrictEqual, equal } from "node:assert/strict";
import { CategoryTree, Invoice, Line } from "./ledger/invoice.ts";
import { memo } from "./ledger/memo.ts";
import { Amount } from "./ledger/money.ts";

Deno.test("total sums price times quantity", () => {
  const inv = new Invoice("2026-001", "EUR", [
    new Line("tea", 3, new Amount(250, "EUR")),
    new Line("cup", 1, new Amount(900, "EUR")),
  ]);
  deepStrictEqual(
    new Amount(inv.total(), inv.currency),
    new Amount(1650, "EUR"),
  );
});

Deno.test("memo computes once", () => {
  const calls: string[] = [];
  const get = memo((k: string) => calls.push(k));
  deepStrictEqual([get("a"), get("a"), get("b")], [1, 1, 2]);
});

Deno.test("tree owns nested products", () => {
  const tree = new CategoryTree("drinks", new Set(["water"]), [
    new CategoryTree("hot", new Set(["tea"])),
  ]);
  equal(tree.owns("tea"), true);
  equal(tree.owns("cup"), false);
});
