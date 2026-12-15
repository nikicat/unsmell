import unittest
from datetime import date, datetime

from retention.model import Event, Retention
from retention.store import Store
from retention.sweep import sweep


class SweepTest(unittest.TestCase):
    def test_deletes_only_expired_buckets(self) -> None:
        store = Store()
        store.add(Event("acme", datetime(2026, 1, 1, 12), "old"))
        store.add(Event("acme", datetime(2026, 1, 9, 12), "new"))
        self.assertEqual(sweep(store, Retention(days=7), date(2026, 1, 10)), 1)
        self.assertEqual([b.day for b in store.buckets()], [date(2026, 1, 9)])


if __name__ == "__main__":
    unittest.main()
