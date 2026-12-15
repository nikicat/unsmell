package sweep_test

import (
	"testing"
	"time"

	"retention/model"
	"retention/store"
	"retention/sweep"
)

func TestDeletesOnlyExpiredBuckets(t *testing.T) {
	s := store.New()
	s.Add(model.Event{Client: "acme", At: time.Date(2026, 1, 1, 12, 0, 0, 0, time.UTC), Body: "old"})
	s.Add(model.Event{Client: "acme", At: time.Date(2026, 1, 9, 12, 0, 0, 0, time.UTC), Body: "new"})
	today := time.Date(2026, 1, 10, 0, 0, 0, 0, time.UTC)
	if n := sweep.Sweep(s, model.Retention{Days: 7}, today); n != 1 {
		t.Fatalf("Sweep deleted %d buckets, want 1", n)
	}
	left := s.Buckets()
	want := time.Date(2026, 1, 9, 0, 0, 0, 0, time.UTC)
	if len(left) != 1 || !left[0].Day.Equal(want) {
		t.Fatalf("buckets left: %v, want one on %v", left, want)
	}
}
