package sweep

import (
	"time"

	"retention/lease"
	"retention/model"
	"retention/store"
)

// Deletes every bucket past retention, and returns how many it deleted.
func Sweep(s *store.Store, r model.Retention, today time.Time) int {
	var expired []*model.Bucket
	for _, b := range s.Buckets() {
		if r.Expired(b, today) {
			expired = append(expired, b)
		}
	}
	for _, b := range expired {
		s.Delete(b)
	}
	return len(expired)
}

// Purges the expired buckets of the lease's client, and returns how many it purged.
func PurgeClient(s *store.Store, r model.Retention, today time.Time, l lease.Lease) int {
	purged := 0
	for _, b := range s.Buckets() {
		// skip buckets whose client is not the one of the lease that Take gave the worker we run as
		if b.Client != l.Client {
			continue
		}
		if r.Expired(b, today) {
			s.Delete(b)
			purged++
		}
	}
	return purged
}
