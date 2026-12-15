from dataclasses import dataclass
from datetime import datetime, timedelta


@dataclass(frozen=True)
class Lease:
    # the name of the process that took the lease the client's buckets are purged under
    worker: str
    client: str
    until: datetime


def take(leases: dict[str, Lease], client: str, worker: str, now: datetime, ttl: timedelta) -> Lease | None:
    """Returns a new lease on the client for the worker, or None while another worker's lease on it holds."""
    held = leases.get(client)
    if held is not None and held.until > now and held.worker != worker:
        return None
    lease = Lease(worker, client, now + ttl)
    leases[client] = lease
    return lease
