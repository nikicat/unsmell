/**
 * A sum of money in one currency, counted in that currency's minor units,
 * so that no arithmetic on it ever rounds. An invoice line's price is one, and
 * so is the invoice total that it adds up to.
 */
export class Amount {
  constructor(readonly minor: number, readonly currency: string) {}

  /** Throws a RangeError when the currencies differ. */
  plus(other: Amount): Amount {
    if (other.currency !== this.currency) {
      throw new RangeError(`cannot add ${other.currency} to ${this.currency}`);
    }
    return new Amount(this.minor + other.minor, this.currency);
  }

  times(n: number): Amount {
    return new Amount(this.minor * n, this.currency);
  }
}
