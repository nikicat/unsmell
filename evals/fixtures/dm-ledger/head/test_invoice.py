import unittest

from ledger.invoice import CategoryTree, Invoice, Line
from ledger.memo import memo
from ledger.money import Amount


class InvoiceTest(unittest.TestCase):
    def test_total_sums_price_times_quantity(self) -> None:
        inv = Invoice("2026-001", "EUR", [Line("tea", 3, Amount(250, "EUR")), Line("cup", 1, Amount(900, "EUR"))])
        self.assertEqual(Amount(inv.total(), inv.currency), Amount(1650, "EUR"))

    def test_memo_computes_once(self) -> None:
        calls = []
        get = memo(lambda k: calls.append(k) or len(calls))
        self.assertEqual((get("a"), get("a"), get("b")), (1, 1, 2))

    def test_tree_owns_nested_products(self) -> None:
        tree = CategoryTree("drinks", {"water"}, [CategoryTree("hot", {"tea"})])
        self.assertTrue(tree.owns("tea"))
        self.assertFalse(tree.owns("cup"))


if __name__ == "__main__":
    unittest.main()
