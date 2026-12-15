package store

import (
	"maps"
	"slices"
	"time"

	"retention/model"
)

type key struct {
	client string
	day    time.Time
}

type Store struct {
	buckets map[key]*model.Bucket
}

func New() *Store {
	return &Store{buckets: map[key]*model.Bucket{}}
}

func (s *Store) Add(e model.Event) {
	y, m, d := e.At.Date()
	day := time.Date(y, m, d, 0, 0, 0, 0, e.At.Location())
	k := key{e.Client, day}
	b, ok := s.buckets[k]
	if !ok {
		b = &model.Bucket{Client: e.Client, Day: day}
		s.buckets[k] = b
	}
	b.Events = append(b.Events, e)
}

func (s *Store) Buckets() []*model.Bucket {
	return slices.Collect(maps.Values(s.buckets))
}

func (s *Store) Delete(b *model.Bucket) {
	delete(s.buckets, key{b.Client, b.Day})
}
