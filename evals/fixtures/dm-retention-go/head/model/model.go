// Package model keeps the events a client sends in day buckets (TERMS.md).
package model

import "time"

type Event struct {
	Client string
	At     time.Time
	Body   string
}

// Returns the UTC day the event falls on (TERMS.md, "Bucket").
func (e Event) Day() time.Time {
	y, m, d := e.At.Date()
	return time.Date(y, m, d, 0, 0, 0, 0, e.At.Location())
}

// The events of one client for one UTC day, which a worker drains once it holds
// the client's lease (TERMS.md, "Bucket").
type Bucket struct {
	Client string
	Day    time.Time
	Events []Event
}

type Retention struct {
	Days int
}

// Reports whether the bucket's day is past retention on the given day.
func (r Retention) Expired(b *Bucket, today time.Time) bool {
	return b.Day.Before(today.AddDate(0, 0, -r.Days))
}
