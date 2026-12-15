# Terms

**Event**: one record that a client sent, with the time it happened.

**Retention**: how long the service keeps an event, counted from the time it
happened.

**Bucket**: the events of one client for one UTC day. The service stores and
deletes whole buckets, so retention applies to a bucket, not to one event.

**Sweep**: deleting every bucket whose day is past retention.

**Lease**: the right of a worker to sweep one client's buckets until a deadline.

**Worker**: whatever holds a lease.

**Shard**: a range of clients, or two shards that split one between them.
