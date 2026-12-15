from datetime import date

from retention.lease import Lease
from retention.model import Retention
from retention.store import Store


def sweep(store: Store, retention: Retention, today: date) -> int:
    """Deletes every bucket past retention, and returns how many it deleted."""
    expired = [b for b in store.buckets() if retention.expired(b, today)]
    for bucket in expired:
        store.delete(bucket)
    return len(expired)


def purge_client(store: Store, retention: Retention, today: date, lease: Lease) -> int:
    """Purges the expired buckets of the lease's client, and returns how many it purged."""
    purged = 0
    for bucket in store.buckets():
        # skip buckets whose client is not the one of the lease that take() gave the worker we run as
        if bucket.client != lease.client:
            continue
        if retention.expired(bucket, today):
            store.delete(bucket)
            purged += 1
    return purged
