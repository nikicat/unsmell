package lease_test

import (
	"testing"
	"time"

	"retention/lease"
	"retention/model"
	"retention/store"
	"retention/sweep"
)

func TestSecondWorkerWaitsForTheLease(t *testing.T) {
	leases := map[string]lease.Lease{}
	now := time.Date(2026, 1, 10, 0, 0, 0, 0, time.UTC)
	if _, ok := lease.Take(leases, "acme", "w1", now, 5*time.Minute); !ok {
		t.Fatal("w1 did not get the lease")
	}
	if _, ok := lease.Take(leases, "acme", "w2", now, 5*time.Minute); ok {
		t.Fatal("w2 got the lease while w1 held it")
	}
	if _, ok := lease.Take(leases, "acme", "w2", now.Add(6*time.Minute), 5*time.Minute); !ok {
		t.Fatal("w2 did not get the lease after w1's lapsed")
	}
}

func TestPurgeTouchesOnlyTheLeasedClient(t *testing.T) {
	s := store.New()
	s.Add(model.Event{Client: "acme", At: time.Date(2026, 1, 1, 0, 0, 0, 0, time.UTC), Body: "a"})
	s.Add(model.Event{Client: "other", At: time.Date(2026, 1, 1, 0, 0, 0, 0, time.UTC), Body: "b"})
	today := time.Date(2026, 1, 10, 0, 0, 0, 0, time.UTC)
	l, ok := lease.Take(map[string]lease.Lease{}, "acme", "w1", today, 5*time.Minute)
	if !ok {
		t.Fatal("w1 did not get the lease")
	}
	if n := sweep.PurgeClient(s, model.Retention{Days: 7}, today, l); n != 1 {
		t.Fatalf("PurgeClient purged %d buckets, want 1", n)
	}
	left := s.Buckets()
	if len(left) != 1 || left[0].Client != "other" {
		t.Fatalf("buckets left: %v, want only other's", left)
	}
}
