from datetime import date

from retention.model import Retention
from retention.store import Store


def sweep(store: Store, retention: Retention, today: date) -> int:
    """Deletes every bucket past retention, and returns how many it deleted."""
    expired = [b for b in store.buckets() if retention.expired(b, today)]
    for bucket in expired:
        store.delete(bucket)
    return len(expired)
