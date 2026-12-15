import unittest
from datetime import date, datetime, timedelta

from retention.lease import take
from retention.model import Event, Retention
from retention.store import Store
from retention.sweep import purge_client


class LeaseTest(unittest.TestCase):
    def test_second_worker_waits_for_the_lease(self) -> None:
        leases = {}
        now = datetime(2026, 1, 10)
        self.assertIsNotNone(take(leases, "acme", "w1", now, timedelta(minutes=5)))
        self.assertIsNone(take(leases, "acme", "w2", now, timedelta(minutes=5)))
        self.assertIsNotNone(take(leases, "acme", "w2", now + timedelta(minutes=6), timedelta(minutes=5)))

    def test_purge_touches_only_the_leased_client(self) -> None:
        store = Store()
        store.add(Event("acme", datetime(2026, 1, 1), "a"))
        store.add(Event("other", datetime(2026, 1, 1), "b"))
        lease = take({}, "acme", "w1", datetime(2026, 1, 10), timedelta(minutes=5))
        assert lease is not None
        self.assertEqual(purge_client(store, Retention(days=7), date(2026, 1, 10), lease), 1)
        self.assertEqual([b.client for b in store.buckets()], ["other"])


if __name__ == "__main__":
    unittest.main()
