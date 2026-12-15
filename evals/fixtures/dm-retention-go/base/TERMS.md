# Terms

**Event**: one record that a client sent, with the time it happened.

**Retention**: how long the service keeps an event, counted from the time it
happened.

**Bucket**: the events of one client for one UTC day. The service stores and
deletes whole buckets, so retention applies to a bucket, not to one event.

**Sweep**: deleting every bucket whose day is past retention.
