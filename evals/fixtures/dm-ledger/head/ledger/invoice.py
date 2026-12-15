from dataclasses import dataclass, field

from ledger.money import Amount


@dataclass(frozen=True)
class Line:
    """One row of an invoice."""

    product: str
    quantity: int
    price: Amount


@dataclass
class Invoice:
    """A request for payment, made of the lines that belong to it."""

    number: str
    currency: str
    lines: list[Line] = field(default_factory=list)

    def total(self) -> int:
        """Returns the sum, in the minor units of the invoice's currency, of the
        prices of the lines' products times the lines' quantities."""
        sum_minor = 0
        for line in self.lines:
            sum_minor += line.price.times(line.quantity).minor
        return sum_minor


@dataclass
class CategoryTree:
    """A category tree is a named category and the category trees under it."""

    name: str
    products: set[str] = field(default_factory=set)
    children: list["CategoryTree"] = field(default_factory=list)

    def owns(self, product: str) -> bool:
        """Checks whether the product is in this category or in one under it."""
        return product in self.products or any(c.owns(product) for c in self.children)
