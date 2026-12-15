import { Amount } from "./money.ts";

/** One row of an invoice. */
export class Line {
  constructor(
    readonly product: string,
    readonly quantity: number,
    readonly price: Amount,
  ) {}
}

/** A request for payment, made of the lines that belong to it. */
export class Invoice {
  constructor(
    readonly number: string,
    readonly currency: string,
    readonly lines: Line[] = [],
  ) {}

  /**
   * Returns the sum, in the minor units of the invoice's currency, of the
   * prices of the lines' products times the lines' quantities.
   */
  total(): number {
    let sumMinor = 0;
    for (const line of this.lines) {
      sumMinor += line.price.times(line.quantity).minor;
    }
    return sumMinor;
  }
}

/** A category tree is a named category and the category trees under it. */
export class CategoryTree {
  constructor(
    readonly name: string,
    readonly products: Set<string> = new Set(),
    readonly children: CategoryTree[] = [],
  ) {}

  /** Checks whether the product is in this category or in one under it. */
  owns(product: string): boolean {
    return this.products.has(product) ||
      this.children.some((c) => c.owns(product));
  }
}
