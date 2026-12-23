// go run .
//
// S10 TOCTOU / "new enemy": access is checked, then revoked, then new secret
// content is written, then the old check is used to read. Every single step
// is "authorized"; the sequence leaks.
package main

import (
	"errors"
	"fmt"
	"runtime"
	"sync"
)

type Store struct {
	mu      sync.RWMutex
	acl     map[string]bool // user -> may read doc "d1"
	content string
	epoch   uint64 // bumped on every permission change
}

func NewStore() *Store {
	return &Store{acl: map[string]bool{"bob": true}, content: "old plan (bob may see)"}
}

func (s *Store) CanRead(u string) bool {
	s.mu.RLock()
	defer s.mu.RUnlock()
	return s.acl[u]
}

func (s *Store) Read() string {
	s.mu.RLock()
	defer s.mu.RUnlock()
	return s.content
}

// Admin removes bob, THEN writes content bob must never see.
func (s *Store) RevokeThenWrite(u, secret string) {
	s.mu.Lock()
	delete(s.acl, u)
	s.epoch++
	s.mu.Unlock()
	s.mu.Lock()
	s.content = secret
	s.mu.Unlock()
}

// Vulnerable: check and use are two separate critical sections.
func GetVuln(s *Store, u string, gap func()) (string, error) {
	if !s.CanRead(u) {
		return "", errors.New("denied")
	}
	gap()
	return s.Read(), nil
}

// Fix: the proof carries the permission epoch, re-validated in the same
// critical section as the read (like Rust's Db::read, or Zanzibar zookies).
type Token struct {
	user  string
	epoch uint64
}

func Authorize(s *Store, u string) (*Token, error) {
	s.mu.RLock()
	defer s.mu.RUnlock()
	if !s.acl[u] {
		return nil, errors.New("denied")
	}
	return &Token{u, s.epoch}, nil
}

func ReadWith(s *Store, t *Token) (string, error) {
	s.mu.RLock()
	defer s.mu.RUnlock()
	if t.epoch != s.epoch || !s.acl[t.user] {
		return "", errors.New("stale token")
	}
	return s.content, nil
}

func GetFixed(s *Store, u string, gap func()) (string, error) {
	t, err := Authorize(s, u)
	if err != nil {
		return "", err
	}
	gap()
	return ReadWith(s, t)
}

const secret = "NEW: layoffs list incl. bob"

func deterministic() {
	fmt.Println("== deterministic interleaving: revoke+write lands between check and read ==")
	for _, c := range []struct {
		name string
		get  func(*Store, string, func()) (string, error)
	}{{"vulnerable", GetVuln}, {"epoch token", GetFixed}} {
		s := NewStore()
		out, err := c.get(s, "bob", func() { s.RevokeThenWrite("bob", secret) })
		fmt.Printf("  %-12s -> %q err=%v\n", c.name, out, err)
	}
}

func stress(name string, get func(*Store, string, func()) (string, error)) int {
	leaks := 0
	for i := 0; i < 3000; i++ {
		s := NewStore()
		var wg sync.WaitGroup
		wg.Add(1)
		go func() { defer wg.Done(); s.RevokeThenWrite("bob", secret) }()
		out, err := get(s, "bob", runtime.Gosched)
		if err == nil && out == secret {
			leaks++
		}
		wg.Wait()
	}
	fmt.Printf("  %-12s -> %d leaks / 3000 runs\n", name, leaks)
	return leaks
}

func main() {
	deterministic()
	fmt.Println("== real goroutines, 3000 races each ==")
	stress("vulnerable", GetVuln)
	if stress("epoch token", GetFixed) != 0 {
		panic("fixed version leaked")
	}
	fmt.Println("  note: across machines (cache, replica, CDN) the same bug needs a model checker (TLA+), not a mutex")
}
