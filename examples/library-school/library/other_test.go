package library_test

// Prove non derivate da esempi: regole che nessun esempio copre, accesso, coda della Posta, copie di sicurezza.

import (
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"regexp"
	"strings"
	"testing"
	"time"

	. "library-school/library"
)

func TestAltreRegole(t *testing.T) {
	t.Run("un Socio non esegue azioni né vede dati degli altri", func(t *testing.T) {
		w := start(t, "2026-03-10")
		w.member(mario)
		w.member(anna)
		w.copy("C-001", theRose)
		w.copy("C-002", theRose)
		w.loan(mario, "C-001", "2026-03-10")
		w.loan(anna, "C-002", "2026-03-10")
		me := By{Name: "Mario", Label: "T-00001", Member: w.members[mario]}
		loans, err := w.MyLoans(me)
		w.ok(err)
		equal(w, []any{len(loans), loans[0].Code}, []any{1, "C-001"})
		for _, who := range []By{me, {}} {
			errs := []error{w.Suspend(who, 1), w.Reactivate(who, 1), w.Cease(who, 1), w.Repair(who, 1), w.EndRepair(who, 1), w.Dismiss(who, 1)}
			_, e1 := w.Enrol(who, NewMember{})
			_, e2 := w.AddBook(who, rose())
			_, e3 := w.AddCopy(who, 1)
			_, e4 := w.Lend(who, 1, 1)
			_, e5 := w.GiveBack(who, 1)
			_, e6 := w.Members(who, "", 1)
			_, e7 := w.MemberSheet(who, 1)
			_, e8 := w.Copies(who, "a", 1, 0)
			_, e9 := w.BookSheet(who, 1)
			_, e10 := w.Overdue(who, 1)
			_, e11 := w.OverdueCount(who)
			for i, err := range append(errs, e1, e2, e3, e4, e5, e6, e7, e8, e9, e10, e11) {
				if !errors.Is(err, ErrNotAllowed) {
					t.Fatalf("%d: %v", i, err)
				}
			}
		}
	})
	t.Run("un Prestito è scaduto dal giorno dopo la Data di scadenza", func(t *testing.T) {
		w := start(t, "2026-03-10")
		w.member(mario)
		w.copy("C-001", theRose)
		w.loan(mario, "C-001", "2026-03-10")
		for day, want := range map[string]int{"2026-04-09": 0, "2026-04-10": 1} {
			w.at(day + " 12:00")
			n, err := w.OverdueCount(bruna)
			w.ok(err)
			equal(w, []any{n, w.sheet(mario).Overdue}, []any{want, want == 1})
		}
		w.at("2026-04-10 12:00")
		p, err := w.Overdue(bruna, 1)
		w.ok(err)
		o := p.Rows[0]
		equal(w, []any{len(p.Rows), o.Member.FullName(), o.Title, o.Due.String(), o.Late}, []any{1, mario, theRose, "09/04/2026", 1})
	})
	t.Run("ordinamenti: Elenco soci, Prestiti scaduti, Catalogo", func(t *testing.T) {
		w := start(t, "2026-01-02")
		for i, n := range []string{"Zoe Èmili", "Ada Verdi", "Bea Emiliani", "Ada èmili", "Carlo Fabbri"} {
			name, surname, _ := strings.Cut(n, " ")
			m, err := w.Enrol(bruna, NewMember{Name: name, Surname: surname, Email: fmt.Sprintf("m%d@example.org", i)})
			w.ok(err)
			w.members[n] = m.ID
		}
		p, err := w.Members(bruna, "", 1)
		w.ok(err)
		var got []string
		for _, m := range p.Rows {
			got = append(got, m.FullName())
		}
		equal(w, got, []string{"Ada èmili", "Zoe Èmili", "Bea Emiliani", "Carlo Fabbri", "Ada Verdi"})
		for _, c := range []string{"C-001", "C-002", "C-003"} {
			w.copy(c, theRose)
		}
		w.loan("Ada Verdi", "C-001", "2026-01-02")
		w.loan("Carlo Fabbri", "C-002", "2026-01-02")
		w.loan("Zoe Èmili", "C-003", "2026-01-01")
		w.at("2026-03-10 12:00")
		o, err := w.Overdue(bruna, 1)
		w.ok(err)
		equal(w, []string{o.Rows[0].Member.Surname, o.Rows[1].Member.Surname, o.Rows[2].Member.Surname}, []string{"Èmili", "Fabbri", "Verdi"})
		for _, title := range []string{"Zanna Bianca", "È sera", "Ettore"} {
			w.book(title)
		}
		b, err := w.Catalogue(bruna, "", 1)
		w.ok(err)
		equal(w, []string{b.Rows[0].Title, b.Rows[1].Title, b.Rows[2].Title, b.Rows[3].Title}, []string{"È sera", "Ettore", theRose, "Zanna Bianca"})
	})
	t.Run("ricerche: Cognome, Numero di tessera, Codice inventario; una lettera accentata vale comunque sia codificata", func(t *testing.T) {
		w := start(t, "2026-03-10")
		w.member(mario)
		w.member("Rossana Bianchi")
		w.member("Ugo Però")
		w.copy("C-003", theRose)
		for q, want := range map[string]string{" ROSS ": "Rossi", "t-00002": "Bianchi", "pero\u0300": "Però"} {
			p, err := w.Members(bruna, q, 1)
			w.ok(err)
			equal(w, []any{len(p.Rows), p.Rows[0].Surname}, []any{1, want})
		}
		p, err := w.Copies(bruna, "c-00", 1, 0)
		w.ok(err)
		equal(w, []any{len(p.Rows), p.Rows[0].Code}, []any{1, "C-003"})
		_, err = w.Copies(bruna, "  ", 1, 0)
		w.rejected(err, "Scrivi il testo di ricerca, al più 200 caratteri.")
	})
	t.Run("gli elenchi lunghi sono divisi in pagine, senza perdere né ripetere", func(t *testing.T) {
		w := start(t, "2026-03-10")
		seen := map[string]bool{}
		for i := range 120 {
			w.book(fmt.Sprintf("Libro %d", i))
		}
		for n, more := 1, true; more; n++ {
			p, err := w.Catalogue(bruna, "", n)
			w.ok(err)
			for _, b := range p.Rows {
				if seen[b.Title] {
					t.Fatal("ripetuto", b.Title)
				}
				seen[b.Title] = true
			}
			more = p.More
		}
		equal(w, len(seen), 120)
	})
	t.Run("Presta copia dice perché non si può", func(t *testing.T) {
		w := start(t, "2026-03-10")
		id := w.member(mario)
		w.ok(w.Repair(bruna, w.copy("C-001", theRose)))
		reason := func() string {
			p, err := w.Copies(bruna, "c-001", 1, id)
			w.ok(err)
			return p.Rows[0].CannotLend
		}
		equal(w, reason(), "La copia non è disponibile.")
		w.ok(w.Suspend(bruna, id))
		equal(w, reason(), "La tessera del socio non è attiva.")
	})
	t.Run("valori non validi: rifiutati senza effetti", func(t *testing.T) {
		w := start(t, "2026-03-10")
		good := NewMember{"Mario", "Rossi", "m@example.org", ""}
		for i, change := range []func(*NewMember){
			func(m *NewMember) { m.Name = " " }, func(m *NewMember) { m.Name = strings.Repeat("a", 101) }, func(m *NewMember) { m.Surname = "a\nb" },
			func(m *NewMember) { m.Surname = "a\xff" }, func(m *NewMember) { m.Email = "mario" }, func(m *NewMember) { m.Email = "a b@c.it" },
			func(m *NewMember) { m.Phone = "abc" }, func(m *NewMember) { m.Phone = "12" }} {
			m := good
			change(&m)
			_, err := w.Enrol(bruna, m)
			var r *Refused
			if !errors.As(err, &r) {
				t.Fatalf("socio %d: %v", i, err)
			}
		}
		for i, change := range []func(*NewBook){
			func(b *NewBook) { b.ISBN = "9788845200015" }, func(b *NewBook) { b.ISBN = "123" }, func(b *NewBook) { b.Title = "" },
			func(b *NewBook) { b.Title = strings.Repeat("a", 301) }, func(b *NewBook) { b.Authors = nil }, func(b *NewBook) { b.Authors = []string{" "} },
			func(b *NewBook) { b.Year = "mille" }, func(b *NewBook) { b.Year = "1.5" }, func(b *NewBook) { b.Genre = "giallo" }} {
			b := rose()
			change(&b)
			_, err := w.AddBook(bruna, b)
			var r *Refused
			if !errors.As(err, &r) {
				t.Fatalf("libro %d: %v", i, err)
			}
		}
		m, err := w.Members(bruna, "", 1)
		w.ok(err)
		b, err := w.Catalogue(bruna, "", 1)
		w.ok(err)
		equal(w, []int{len(m.Rows), len(b.Rows)}, []int{0, 0})
		good.Name, good.Phone = strings.Repeat("à", 100)+"  ", "+39 02 1234567"
		_, err = w.Enrol(bruna, good)
		w.ok(err)
	})
	t.Run("un codice ISBN di 10 cifre e il suo di 13 sono lo stesso, anche con la X finale", func(t *testing.T) {
		w := start(t, "2026-03-10")
		b := rose()
		b.ISBN = "080442957X"
		_, err := w.AddBook(bruna, b)
		w.ok(err)
		b.ISBN = "978-0-8044-2957-3"
		_, err = w.AddBook(bruna, b)
		w.rejected(err, "Il libro è già in catalogo.")
	})
	t.Run("garanzia: ogni azione su Prestiti e Copie si registra con chi e quando", func(t *testing.T) {
		w := start(t, "2026-03-10")
		w.member(mario)
		c := w.copy("C-001", theRose)
		w.ok(w.Repair(bruna, c))
		w.ok(w.EndRepair(bruna, c))
		_, err := w.GiveBack(bruna, w.loan(mario, "C-001", "2026-03-10"))
		w.ok(err)
		w.ok(w.Dismiss(bruna, c))
		if w.Dismiss(bruna, c) == nil {
			t.Fatal("dismessa due volte")
		}
		list, err := w.Journal()
		w.ok(err)
		var got []string
		for _, j := range list {
			equal(w, j.Who+" "+j.At, "Bruna 2026-03-10 12:00")
			got = append(got, j.Action)
		}
		equal(w, got, []string{"Dismetti copia", "Restituisci copia", "Presta copia", "Rientro da riparazione", "Manda in riparazione", "Aggiungi copia"})
	})
	t.Run("fuso orario: le 08:00 sono quelle di Roma, con e senza ora legale", func(t *testing.T) {
		for early, late := range map[string]string{"2026-01-10T06:59:00Z": "2026-01-10T07:00:00Z", "2026-07-10T05:59:00Z": "2026-07-10T06:00:00Z"} {
			w := start(t, early[:10])
			w.member(mario)
			w.copy("C-001", theRose)
			w.now, _ = time.Parse(time.RFC3339, early)
			start := w.now.AddDate(0, 0, -27).Format("2006-01-02")
			w.loan(mario, "C-001", start)
			w.tick()
			equal(w, len(w.inbox), 0)
			w.now, _ = time.Parse(time.RFC3339, late)
			w.tick()
			w.tick()
			equal(w, len(w.inbox), 1)
		}
	})
}

func TestAccesso(t *testing.T) {
	key := func(w *world, address string) string {
		w.Helper()
		w.ok(w.SendLink(address, "http://b.lan"))
		w.tick()
		if len(w.inbox) == 0 {
			return ""
		}
		body := w.inbox[0].Body
		w.inbox = nil
		return regexp.MustCompile(`http://b\.lan/entra\?k=([0-9a-f]+)`).FindStringSubmatch(body)[1]
	}
	t.Run("il collegamento vale una volta sola e 15 minuti, solo per chi è conosciuto", func(t *testing.T) {
		w := start(t, "2026-03-10")
		w.member(mario)
		equal(w, key(w, "nessuno@example.org"), "")
		k := key(w, " Mario.Rossi@example.org")
		equal(w, key(w, "mario.rossi@example.org"), "") // al più uno al minuto
		s, err := w.EnterMember(k)
		w.ok(err)
		by, ok, err := w.Who(s)
		w.ok(err)
		equal(w, []any{ok, by.Name, by.Staff()}, []any{true, "Mario", false})
		s, err = w.EnterMember(k)
		w.ok(err)
		equal(w, s, "")
		w.now = w.now.Add(2 * time.Minute)
		k = key(w, "mario.rossi@example.org")
		w.now = w.now.Add(16 * time.Minute)
		s, err = w.EnterMember(k)
		w.ok(err)
		equal(w, s, "")
	})
	t.Run("un Socio cessato non entra, e chi era collegato non lo è più", func(t *testing.T) {
		w := start(t, "2026-03-10")
		id := w.member(mario)
		s, err := w.EnterMember(key(w, "mario.rossi@example.org"))
		w.ok(err)
		inside := func() bool { _, ok, err := w.Who(s); w.ok(err); return ok }
		w.ok(w.Suspend(bruna, id))
		equal(w, inside(), true)
		w.now = w.now.Add(2 * time.Minute)
		late := key(w, "mario.rossi@example.org")
		w.ok(w.Cease(bruna, id))
		equal(w, inside(), false)
		s, err = w.EnterMember(late)
		w.ok(err)
		equal(w, s, "")
		w.now = w.now.Add(2 * time.Minute)
		equal(w, key(w, "mario.rossi@example.org"), "")
	})
	t.Run("password dei Bibliotecari: rifatta, tolta, scaduta dopo il turno", func(t *testing.T) {
		w := start(t, "2026-03-10")
		old, err := w.SetLibrarian("Bruna Neri")
		w.ok(err)
		s, err := w.EnterStaff("bruna neri", old)
		w.ok(err)
		by, ok, err := w.Who(s)
		w.ok(err)
		equal(w, []any{ok, by.Label, by.Staff()}, []any{true, "Bruna Neri", true})
		w.now = w.now.Add(13 * time.Hour)
		_, ok, _ = w.Who(s)
		equal(w, ok, false)
		s, _ = w.EnterStaff("Bruna Neri", old)
		_, err = w.SetLibrarian("bruna neri")
		w.ok(err)
		_, ok, _ = w.Who(s)
		equal(w, ok, false)
		for _, name := range []string{"Bruna Neri", "nessuno"} {
			s, err = w.EnterStaff(name, old)
			w.ok(err)
			equal(w, s, "")
		}
		removed, err := w.RemoveLibrarian("Bruna Neri")
		w.ok(err)
		equal(w, removed, true)
	})
}

func TestPostaECopie(t *testing.T) {
	t.Run("se non risponde si riprova, e il messaggio parte una volta sola", func(t *testing.T) {
		w := reminder(t)
		calls := 0
		fail := func(Message) (Outcome, error) { calls++; return "", errors.New("prova") }
		w.ok(w.Remind())
		w.ok(w.Deliver(fail))
		w.ok(w.Deliver(fail))
		equal(w, calls, 1)
		w.now = w.now.Add(time.Minute)
		w.tick()
		w.now = w.now.Add(24 * time.Hour)
		w.tick()
		equal(w, len(w.inbox), 1)
	})
	t.Run("se non recapitabile si registra e non si riprova", func(t *testing.T) {
		w := reminder(t)
		w.ok(w.Remind())
		w.ok(w.Deliver(func(Message) (Outcome, error) { return Undeliverable, nil }))
		w.now = w.now.Add(time.Hour)
		w.tick()
		equal(w, len(w.inbox), 0)
		list, err := w.Undelivered()
		w.ok(err)
		equal(w, list, []Message{{To: "mario.rossi@example.org", Subject: "Il tuo prestito scade il 09/04/2026"}})
	})
	t.Run("copia di sicurezza: una al giorno, le ultime, e si riapre", func(t *testing.T) {
		w := start(t, "2026-03-10")
		w.member(mario)
		folder := filepath.Join(t.TempDir(), "copie")
		for range 4 {
			w.ok(w.Backup(folder, 3))
			w.ok(w.Backup(folder, 3))
			w.now = w.now.AddDate(0, 0, 1)
		}
		files, err := os.ReadDir(folder)
		w.ok(err)
		var names []string
		for _, f := range files {
			names = append(names, f.Name())
		}
		equal(w, names, []string{"biblioteca-2026-03-11.db", "biblioteca-2026-03-12.db", "biblioteca-2026-03-13.db"})
		copied, err := Open(filepath.Join(folder, names[2]))
		w.ok(err)
		defer copied.Close()
		p, err := copied.Members(bruna, "", 1)
		w.ok(err)
		equal(w, p.Rows[0].FullName(), mario)
	})
}

// reminder: alle 08:00 del giorno in cui si ricorda a Mario la scadenza del 2026-04-09.
func reminder(t *testing.T) *world {
	w := start(t, "2026-03-10")
	w.member(mario)
	w.copy("C-001", theRose)
	w.loan(mario, "C-001", "2026-03-10")
	w.at("2026-04-06 08:00")
	return w
}
