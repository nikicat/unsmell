from dataclasses import dataclass


@dataclass(frozen=True)
class Amount:
    """A sum of money in one currency, counted in that currency's minor units,
    so that no arithmetic on it ever rounds. An invoice line's price is one, and
    so is the invoice total that it adds up to."""

    minor: int
    currency: str

    def __add__(self, other: "Amount") -> "Amount":
        """Errors with ValueError when the currencies differ."""
        if other.currency != self.currency:
            raise ValueError(f"cannot add {other.currency} to {self.currency}")
        return Amount(self.minor + other.minor, self.currency)

    def times(self, n: int) -> "Amount":
        return Amount(self.minor * n, self.currency)
