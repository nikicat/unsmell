package lease

import "time"

type Lease struct {
	// the name of the process that took the lease the client's buckets are purged under
	Worker string
	Client string
	Until  time.Time
}

// Returns a new lease on the client for the worker, or false while another
// worker's lease on it holds.
func Take(leases map[string]Lease, client, worker string, now time.Time, ttl time.Duration) (Lease, bool) {
	held, ok := leases[client]
	if ok && held.Until.After(now) && held.Worker != worker {
		return Lease{}, false
	}
	l := Lease{Worker: worker, Client: client, Until: now.Add(ttl)}
	leases[client] = l
	return l, true
}
