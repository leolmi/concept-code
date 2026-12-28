package library_test

// Il mondo degli esempi: si costruisce e si guarda solo con azioni e interrogazioni, come farebbe un attore.

import (
	"errors"
	"fmt"
	"path/filepath"
	"strings"
	"testing"
	"time"

	. "library-school/library"
)

var bruna = By{Name: "Bruna", Label: "Bruna"}

const mario, anna = "Mario Rossi", "Anna Bianchi"

func rose() NewBook {
	return NewBook{ISBN: "9788845200014", Title: "Il nome della rosa", Authors: []string{"Umberto Eco"}, Year: "1980", Genre: "romanzo"}
}

type world struct {
	*testing.T
	*Library
	now     time.Time
	inbox   []Message
	members map[string]int64
	copies  map[string]int64
	books   map[string]int64
}

func start(t *testing.T, today string) *world {
	t.Helper()
	l, err := Open(filepath.Join(t.TempDir(), "biblioteca è #1.db"))
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { l.Close() })
	w := &world{T: t, Library: l, members: map[string]int64{}, copies: map[string]int64{}, books: map[string]int64{}}
	l.Now = func() time.Time { return w.now }
	w.at(today + " 12:00")
	return w
}

func (w *world) at(moment string) {
	w.Helper()
	t, err := time.ParseInLocation("2006-01-02 15:04", moment, Rome)
	w.ok(err)
	w.now = t
}

func (w *world) ok(err error) {
	w.Helper()
	if err != nil {
		w.Fatal(err)
	}
}

func (w *world) rejected(err error, message string) {
	w.Helper()
	var r *Refused
	if !errors.As(err, &r) || r.Message != message {
		w.Fatalf("atteso il rifiuto %q, ottenuto %v", message, err)
	}
}

func equal[T any](w *world, got, want T) {
	w.Helper()
	if g, e := fmt.Sprintf("%+v", got), fmt.Sprintf("%+v", want); g != e {
		w.Fatalf("\nottenuto %s\natteso   %s", g, e)
	}
}

// ---------------------------------------------------------------- Dato

// un Socio "Mario Rossi" attivo
func (w *world) member(full string) int64 {
	w.Helper()
	name, surname, _ := strings.Cut(full, " ")
	m, err := w.Enrol(bruna, NewMember{Name: name, Surname: surname, Email: strings.ToLower(name + "." + strings.ReplaceAll(surname, " ", "") + "@example.org")})
	w.ok(err)
	w.members[full] = m.ID
	return m.ID
}

func validISBN(n int) string {
	body, sum := fmt.Sprintf("978%09d", n), 0
	for i, c := range body {
		sum += int(c-'0') * (1 + 2*(i%2))
	}
	return fmt.Sprint(body, (10-sum%10)%10)
}

// un Libro con questo titolo; gli altri dati, se non detti, sono qualsiasi.
func (w *world) book(title string, authors ...string) int64 {
	w.Helper()
	b := rose()
	if title != b.Title {
		b.ISBN, b.Title = validISBN(len(w.books)+1), title
	}
	if len(authors) > 0 {
		b.Authors = authors
	}
	id, err := w.AddBook(bruna, b)
	w.ok(err)
	w.books[title] = id
	return id
}

// una Copia "C-00N" del Libro: i codici li assegna il sistema, quindi si creano anche le precedenti, dismesse.
func (w *world) copy(code, title string) int64 {
	w.Helper()
	if _, ok := w.books[title]; !ok {
		w.book(title)
	}
	for {
		c, err := w.AddCopy(bruna, w.books[title])
		w.ok(err)
		w.copies[c.Code] = c.ID
		if c.Code == code {
			return c.ID
		}
		w.ok(w.Dismiss(bruna, c.ID))
	}
}

// un Prestito attivo con Data di inizio; poi si torna al momento di prima.
func (w *world) loan(member, code, day string) int64 {
	w.Helper()
	now := w.now
	w.at(day + " 12:00")
	l, err := w.Lend(bruna, w.members[member], w.copies[code])
	w.ok(err)
	w.now = now
	return l.ID
}

// ---------------------------------------------------------------- Allora

func (w *world) sheet(member string) MemberSheet {
	w.Helper()
	s, err := w.MemberSheet(bruna, w.members[member])
	w.ok(err)
	return s
}

func (w *world) statusOf(code string) string {
	w.Helper()
	for _, id := range w.books {
		s, err := w.BookSheet(bruna, id)
		w.ok(err)
		for _, c := range s.Copies {
			if c.Code == code {
				return c.Status
			}
		}
	}
	return ""
}

// tick è il lavoro a tempo, come lo fa il servizio.
func (w *world) tick() {
	w.Helper()
	w.ok(w.Remind())
	w.ok(w.Deliver(func(m Message) (Outcome, error) { w.inbox = append(w.inbox, m); return Sent, nil }))
}
