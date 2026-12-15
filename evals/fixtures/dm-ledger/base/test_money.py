import unittest

from ledger.money import Amount


class AmountTest(unittest.TestCase):
    def test_adds_one_currency_only(self) -> None:
        self.assertEqual(Amount(150, "EUR") + Amount(50, "EUR"), Amount(200, "EUR"))
        with self.assertRaises(ValueError):
            Amount(1, "EUR") + Amount(1, "USD")


if __name__ == "__main__":
    unittest.main()
