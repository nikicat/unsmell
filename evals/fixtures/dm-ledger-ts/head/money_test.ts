import { deepStrictEqual, throws } from "node:assert/strict";
import { Amount } from "./ledger/money.ts";

Deno.test("adds one currency only", () => {
  deepStrictEqual(
    new Amount(150, "EUR").plus(new Amount(50, "EUR")),
    new Amount(200, "EUR"),
  );
  throws(() => new Amount(1, "EUR").plus(new Amount(1, "USD")), RangeError);
});
