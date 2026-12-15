from datetime import date

from retention.model import Bucket, Event


class Store:
    def __init__(self) -> None:
        self._buckets: dict[tuple[str, date], Bucket] = {}

    def add(self, event: Event) -> None:
        day = event.at.date()
        self._buckets.setdefault((event.client, day), Bucket(event.client, day)).events.append(event)

    def buckets(self) -> list[Bucket]:
        return list(self._buckets.values())

    def delete(self, bucket: Bucket) -> None:
        del self._buckets[(bucket.client, bucket.day)]
