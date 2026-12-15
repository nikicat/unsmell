use chrono::NaiveDate;

use crate::lease::Lease;
use crate::model::{Bucket, Retention};
use crate::store::Store;

/// Deletes every bucket past retention, and returns how many it deleted.
pub fn sweep(store: &mut Store, retention: Retention, today: NaiveDate) -> usize {
    let expired: Vec<Bucket> = store
        .buckets()
        .into_iter()
        .filter(|b| retention.expired(b, today))
        .collect();
    for bucket in &expired {
        store.delete(bucket);
    }
    expired.len()
}

/// Purges the expired buckets of the lease's client, and returns how many it purged.
pub fn purge_client(
    store: &mut Store,
    retention: Retention,
    today: NaiveDate,
    lease: &Lease,
) -> usize {
    let mut purged = 0;
    for bucket in store.buckets() {
        // skip buckets whose client is not the one of the lease that take() gave the worker we run as
        if bucket.client != lease.client {
            continue;
        }
        if retention.expired(&bucket, today) {
            store.delete(&bucket);
            purged += 1;
        }
    }
    purged
}

#[cfg(test)]
mod tests {
    use chrono::NaiveDate;

    use super::sweep;
    use crate::model::{Event, Retention};
    use crate::store::Store;

    #[test]
    fn deletes_only_expired_buckets() {
        let mut store = Store::default();
        for (at, body) in [
            ("2026-01-01T12:00:00", "old"),
            ("2026-01-09T12:00:00", "new"),
        ] {
            store.add(Event {
                client: "acme".into(),
                at: at.parse().unwrap(),
                body: body.into(),
            });
        }
        let today: NaiveDate = "2026-01-10".parse().unwrap();
        assert_eq!(sweep(&mut store, Retention { days: 7 }, today), 1);
        let days: Vec<NaiveDate> = store.buckets().iter().map(|b| b.day).collect();
        assert_eq!(days, ["2026-01-09".parse::<NaiveDate>().unwrap()]);
    }
}
