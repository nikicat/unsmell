//! The events a client sends, kept in day buckets (TERMS.md).

use chrono::{Days, NaiveDate, NaiveDateTime};

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Event {
    pub client: String,
    pub at: NaiveDateTime,
    pub body: String,
}

impl Event {
    /// Returns the UTC day the event falls on (TERMS.md, "Bucket").
    pub fn day(&self) -> NaiveDate {
        self.at.date()
    }
}

/// The events of one client for one UTC day, which a worker drains once it
/// holds the client's lease (TERMS.md, "Bucket").
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Bucket {
    pub client: String,
    pub day: NaiveDate,
    pub events: Vec<Event>,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Retention {
    pub days: u64,
}

impl Retention {
    /// Checks whether the bucket's day is past retention on the given day.
    pub fn expired(&self, bucket: &Bucket, today: NaiveDate) -> bool {
        bucket.day < today - Days::new(self.days)
    }
}
