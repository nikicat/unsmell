package sweep

import (
	"time"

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
