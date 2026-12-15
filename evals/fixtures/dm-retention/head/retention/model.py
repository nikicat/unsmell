"""The events a client sends, kept in day buckets (TERMS.md)."""

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta


@dataclass(frozen=True)
class Event:
    client: str
    at: datetime
    body: str

    def day(self) -> date:
        """Returns the UTC day the event falls on (TERMS.md, "Bucket")."""
        return self.at.date()


@dataclass
class Bucket:
    """The events of one client for one UTC day, which a worker drains once it
    holds the client's lease (TERMS.md, "Bucket")."""

    client: str
    day: date
    events: list[Event] = field(default_factory=list)


@dataclass(frozen=True)
class Retention:
    days: int

    def expired(self, bucket: Bucket, today: date) -> bool:
        """Checks whether the bucket's day is past retention on the given day."""
        return bucket.day < today - timedelta(days=self.days)
