use std::collections::HashMap;

use chrono::{NaiveDateTime, TimeDelta};

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Lease {
    /// the name of the process that took the lease the client's buckets are purged under
    pub worker: String,
    pub client: String,
    pub until: NaiveDateTime,
}

/// Returns a new lease on the client for the worker, or `None` while another worker's lease on
/// it holds.
pub fn take(
    leases: &mut HashMap<String, Lease>,
    client: &str,
    worker: &str,
    now: NaiveDateTime,
    ttl: TimeDelta,
) -> Option<Lease> {
    if leases
        .get(client)
        .is_some_and(|held| held.until > now && held.worker != worker)
    {
        return None;
    }
    let lease = Lease {
        worker: worker.to_owned(),
        client: client.to_owned(),
        until: now + ttl,
    };
    leases.insert(client.to_owned(), lease.clone());
    Some(lease)
}

#[cfg(test)]
mod tests {
    use std::collections::HashMap;

    use chrono::{NaiveDate, NaiveDateTime, TimeDelta};

    use super::take;
    use crate::model::{Event, Retention};
    use crate::store::Store;
    use crate::sweep::purge_client;

    #[test]
    fn second_worker_waits_for_the_lease() {
        let mut leases = HashMap::new();
        let now: NaiveDateTime = "2026-01-10T00:00:00".parse().unwrap();
        let ttl = TimeDelta::minutes(5);
        assert!(take(&mut leases, "acme", "w1", now, ttl).is_some());
        assert!(take(&mut leases, "acme", "w2", now, ttl).is_none());
        let later = now + TimeDelta::minutes(6);
        assert!(take(&mut leases, "acme", "w2", later, ttl).is_some());
    }

    #[test]
    fn purge_touches_only_the_leased_client() {
        let mut store = Store::default();
        for (client, body) in [("acme", "a"), ("other", "b")] {
            store.add(Event {
                client: client.into(),
                at: "2026-01-01T00:00:00".parse().unwrap(),
                body: body.into(),
            });
        }
        let now: NaiveDateTime = "2026-01-10T00:00:00".parse().unwrap();
        let lease = take(
            &mut HashMap::new(),
            "acme",
            "w1",
            now,
            TimeDelta::minutes(5),
        )
        .unwrap();
        let today: NaiveDate = "2026-01-10".parse().unwrap();
        assert_eq!(
            purge_client(&mut store, Retention { days: 7 }, today, &lease),
            1
        );
        let clients: Vec<String> = store.buckets().into_iter().map(|b| b.client).collect();
        assert_eq!(clients, ["other"]);
    }
}
