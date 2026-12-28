package library_test

// Un test per ogni proprietà del programma: molte sequenze casuali di azioni, sempre uguali (seme fisso).

import (
	"math/rand/v2"
	"slices"
	"testing"
)

func explore(t *testing.T, check func(w *world, active, onLoan []string)) {
	done := 0
	for seed := range uint64(8) {
		pick := rand.New(rand.NewPCG(seed, 1)).IntN
		w := start(t, "2026-03-10")
		members := []int64{w.member(mario), w.member(anna), w.member("Luca Verdi")}
		var copies, loans []int64
		for _, c := range []string{"C-001", "C-002", "C-003", "C-004", "C-005", "C-006", "C-007", "C-008"} {
			copies = append(copies, w.copy(c, theRose))
		}
		for range 60 {
			if pick(6) == 0 {
				w.now = w.now.AddDate(0, 0, pick(12))
			}
			member, copy := members[pick(3)], copies[pick(8)]
			var err error
			switch n := pick(12); {
			case n < 5:
				l, e := w.Lend(bruna, member, copy)
				if err = e; e == nil {
					loans = append(loans, l.ID)
				}
			case n < 7 && len(loans) > 0:
				_, err = w.GiveBack(bruna, loans[pick(len(loans))])
			case n == 7:
				err = w.Repair(bruna, copy)
			case n == 8:
				err = w.EndRepair(bruna, copy)
			case n == 9:
				err = w.Suspend(bruna, member)
			case n == 10:
				err = w.Reactivate(bruna, member)
			default:
				if pick(2) == 0 {
					err = w.Dismiss(bruna, copy)
				} else {
					err = w.Cease(bruna, member)
				}
			}
			if err == nil {
				done++
			}
			var active, onLoan []string
			for _, m := range members {
				s, err := w.MemberSheet(bruna, m)
				w.ok(err)
				for _, l := range s.Loans {
					active = append(active, l.Code)
				}
			}
			s, err := w.BookSheet(bruna, w.books[theRose])
			w.ok(err)
			for _, c := range s.Copies {
				if c.Status == "in prestito" {
					onLoan = append(onLoan, c.Code)
				}
			}
			slices.Sort(active)
			check(w, active, onLoan)
		}
	}
	if done < 130 {
		t.Fatalf("solo %d azioni riuscite", done)
	}
}

func TestProprieta(t *testing.T) {
	t.Run("Una Copia non è mai in due Prestiti attivi", func(t *testing.T) {
		t.Parallel()
		explore(t, func(w *world, active, _ []string) {
			w.Helper()
			equal(w, len(slices.Compact(slices.Clone(active))), len(active))
		})
	})
	t.Run("Una Copia è in prestito se e solo se esiste un Prestito attivo di quella Copia", func(t *testing.T) {
		t.Parallel()
		explore(t, func(w *world, active, onLoan []string) { w.Helper(); equal(w, onLoan, active) })
	})
}
