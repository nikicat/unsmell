use std::collections::BTreeMap;

use chrono::NaiveDate;

use crate::model::{Bucket, Event};

#[derive(Debug, Default)]
pub struct Store {
    buckets: BTreeMap<(String, NaiveDate), Bucket>,
}

impl Store {
    pub fn add(&mut self, event: Event) {
        let day = event.at.date();
        self.buckets
            .entry((event.client.clone(), day))
            .or_insert_with(|| Bucket {
                client: event.client.clone(),
                day,
                events: Vec::new(),
            })
            .events
            .push(event);
    }

    pub fn buckets(&self) -> Vec<Bucket> {
        self.buckets.values().cloned().collect()
    }

    pub fn delete(&mut self, bucket: &Bucket) {
        self.buckets.remove(&(bucket.client.clone(), bucket.day));
    }
}
