package library_test

// Un test per ogni esempio del programma, con il suo nome; una riga di tabella conta uno.

import (
	"fmt"
	"testing"

	. "library-school/library"
)

const theRose = "Il nome della rosa"

func TestSoci(t *testing.T) {
	t.Run("Iscrizione", func(t *testing.T) {
		w := start(t, "2026-02-01")
		for i := range 40 {
			w.member(fmt.Sprintf("Socio Numero%d", i))
		}
		w.member(anna)
		equal(w, w.sheet(anna).Card, "T-00041")
		m, err := w.Enrol(bruna, NewMember{Name: "Mario", Surname: "Rossi", Email: "mario.rossi@example.org"})
		w.ok(err)
		s, err := w.MemberSheet(bruna, m.ID)
		w.ok(err)
		equal(w, []string{s.FullName(), s.Status, s.Card, string(s.Joined)}, []string{mario, "attivo", "T-00042", "2026-02-01"})
	})
	t.Run("Indirizzo email già usato, scritto in modo diverso", func(t *testing.T) {
		w := start(t, "2026-03-10")
		w.member(anna) // anna.bianchi@example.org
		_, err := w.Enrol(bruna, NewMember{Name: "Anna", Surname: "Bianchi", Email: " Anna.Bianchi@Example.org"})
		w.rejected(err, "Esiste già un socio con questo indirizzo email.")
	})
	suspended := func(t *testing.T) (*world, int64) {
		w := start(t, "2026-03-10")
		id := w.member(mario)
		w.ok(w.Suspend(bruna, id))
		return w, id
	}
	ceased := func(t *testing.T) (*world, int64) {
		w, id := suspended(t)
		w.ok(w.Cease(bruna, id))
		return w, id
	}
	t.Run("Sospensione", func(t *testing.T) {
		w, _ := suspended(t)
		equal(w, w.sheet(mario).Status, "sospeso")
	})
	t.Run("Socio già sospeso", func(t *testing.T) {
		w, id := suspended(t)
		w.rejected(w.Suspend(bruna, id), "Il socio non è attivo.")
	})
	t.Run("Riattivazione", func(t *testing.T) {
		w, id := suspended(t)
		w.ok(w.Reactivate(bruna, id))
		equal(w, w.sheet(mario).Status, "attivo")
	})
	t.Run("Socio cessato", func(t *testing.T) {
		w, id := ceased(t)
		w.rejected(w.Reactivate(bruna, id), "Il socio non è sospeso.")
	})
	t.Run("Cessazione", func(t *testing.T) {
		w, _ := ceased(t)
		equal(w, w.sheet(mario).Status, "cessato")
	})
	t.Run("Socio già cessato", func(t *testing.T) {
		w, id := ceased(t)
		w.rejected(w.Cease(bruna, id), "Il socio è già cessato.")
	})
}

func TestCatalogo(t *testing.T) {
	t.Run("Nuovo libro", func(t *testing.T) {
		w := start(t, "2026-03-10")
		id, err := w.AddBook(bruna, rose())
		w.ok(err)
		s, err := w.BookSheet(bruna, id)
		w.ok(err)
		equal(w, []any{s.Title, len(s.Copies)}, []any{theRose, 0})
	})
	t.Run("Libro già in catalogo", func(t *testing.T) {
		w := start(t, "2026-03-10")
		w.book(theRose)
		b := rose()
		b.Title, b.Year = "Il nome della rosa (nuova edizione)", ""
		_, err := w.AddBook(bruna, b)
		w.rejected(err, "Il libro è già in catalogo.")
	})
	for _, isbn := range []string{"978-88-452-0001-4", "88-452-0001-9"} {
		t.Run("Stesso codice, scritto in modo diverso: "+isbn, func(t *testing.T) {
			w := start(t, "2026-03-10")
			w.book(theRose)
			b := rose()
			b.ISBN, b.Year = isbn, ""
			_, err := w.AddBook(bruna, b)
			w.rejected(err, "Il libro è già in catalogo.")
		})
	}
	t.Run("Nuova copia", func(t *testing.T) {
		w := start(t, "2026-03-10")
		w.copy("C-041", theRose)
		c, err := w.AddCopy(bruna, w.books[theRose])
		w.ok(err)
		equal(w, c.Code, "C-042")
		equal(w, w.statusOf("C-042"), "disponibile")
	})

	one := func(t *testing.T) (*world, int64) {
		w := start(t, "2026-03-10")
		return w, w.copy("C-001", theRose)
	}
	onLoan := func(t *testing.T) (*world, int64) {
		w, c := one(t)
		w.member(mario)
		w.loan(mario, "C-001", "2026-03-10")
		return w, c
	}
	t.Run("Riparazione", func(t *testing.T) {
		w, c := one(t)
		w.ok(w.Repair(bruna, c))
		equal(w, w.statusOf("C-001"), "in riparazione")
	})
	t.Run("Riparazione di una copia in prestito", func(t *testing.T) {
		w, c := onLoan(t)
		w.rejected(w.Repair(bruna, c), "Solo una copia disponibile può andare in riparazione.")
	})
	t.Run("Rientro", func(t *testing.T) {
		w, c := one(t)
		w.ok(w.Repair(bruna, c))
		w.ok(w.EndRepair(bruna, c))
		equal(w, w.statusOf("C-001"), "disponibile")
	})
	t.Run("Copia non in riparazione", func(t *testing.T) {
		w, c := one(t)
		w.rejected(w.EndRepair(bruna, c), "La copia non è in riparazione.")
	})
	t.Run("Dismissione dalla riparazione", func(t *testing.T) {
		w, c := one(t)
		w.ok(w.Repair(bruna, c))
		w.ok(w.Dismiss(bruna, c))
		equal(w, w.statusOf("C-001"), "dismessa")
	})
	t.Run("Dismissione di una copia in prestito", func(t *testing.T) {
		w, c := onLoan(t)
		w.rejected(w.Dismiss(bruna, c), "Una copia in prestito non può essere dismessa.")
	})
	t.Run("Dismissione di una copia già dismessa", func(t *testing.T) {
		w, c := one(t)
		w.ok(w.Dismiss(bruna, c))
		w.rejected(w.Dismiss(bruna, c), "La copia è già dismessa.")
	})

	t.Run("Ricerca per autore", func(t *testing.T) {
		w := start(t, "2026-03-10")
		w.copy("C-001", theRose)
		w.copy("C-002", theRose)
		w.book("Il pendolo di Foucault", "Umberto Eco")
		w.copy("C-003", "Il pendolo di Foucault")
		w.loan2(mario, "C-003")
		w.book("Se questo è un uomo", "Primo Levi")
		w.copy("C-004", "Se questo è un uomo")
		p, err := w.Catalogue(By{Name: "Mario", Label: "T-00001", Member: w.members[mario]}, "eco", 1)
		w.ok(err)
		var got []string
		for _, b := range p.Rows {
			got = append(got, fmt.Sprintf("%s%v%d", b.Title, b.Authors, b.Available))
		}
		equal(w, got, []string{"Il nome della rosa[Umberto Eco]2", "Il pendolo di Foucault[Umberto Eco]0"})
	})
	t.Run("Libro presente", func(t *testing.T) {
		w := start(t, "2026-03-10")
		for _, c := range []string{"C-001", "C-002", "C-003"} {
			w.copy(c, theRose)
		}
		w.loan2(mario, "C-003")
		n, known, err := w.Availability("9788845200014")
		w.ok(err)
		equal(w, []any{n, known}, []any{2, true})
	})
	t.Run("Libro sconosciuto", func(t *testing.T) {
		w := start(t, "2026-03-10")
		_, known, err := w.Availability("9788804000013")
		w.ok(err)
		equal(w, known, false)
	})
}

// loan2: un Socio nuovo prende la Copia oggi.
func (w *world) loan2(member, code string) {
	w.Helper()
	w.member(member)
	_, err := w.Lend(bruna, w.members[member], w.copies[code])
	w.ok(err)
}

func TestPrestiti(t *testing.T) {
	begin := func(t *testing.T, today string, copies ...string) *world {
		w := start(t, today)
		w.member(mario)
		for _, c := range copies {
			w.copy(c, theRose)
		}
		return w
	}
	lend := func(w *world, member, code string) error {
		_, err := w.Lend(bruna, w.members[member], w.copies[code])
		return err
	}
	t.Run("Un socio con prestiti aperti non può cessare", func(t *testing.T) {
		w := begin(t, "2026-03-10", "C-001")
		w.loan(mario, "C-001", "2026-03-10")
		w.rejected(w.Cease(bruna, w.members[mario]), "Il socio ha ancora prestiti da restituire.")
		equal(w, w.sheet(mario).Status, "attivo")
	})
	t.Run("Prestito normale", func(t *testing.T) {
		w := begin(t, "2026-03-10", "C-001")
		w.ok(lend(w, mario, "C-001"))
		loans := w.sheet(mario).Loans
		equal(w, []any{len(loans), loans[0].Code, string(loans[0].Due)}, []any{1, "C-001", "2026-04-09"})
		equal(w, w.statusOf("C-001"), "in prestito")
	})
	t.Run("Limite raggiunto", func(t *testing.T) {
		w := start(t, "2026-03-10")
		w.member(anna)
		w.copy("C-002", theRose)
		for i := 3; i <= 7; i++ {
			code := fmt.Sprintf("C-%03d", i)
			w.copy(code, "Altro libro")
			w.ok(lend(w, anna, code))
		}
		w.rejected(lend(w, anna, "C-002"), "Il socio ha raggiunto il limite di prestiti.")
		equal(w, w.statusOf("C-002"), "disponibile")
	})
	t.Run("Più motivi di rifiuto: vale il primo", func(t *testing.T) {
		w := start(t, "2026-03-10")
		w.ok(w.Suspend(bruna, w.member("Luca Verdi")))
		w.ok(w.Repair(bruna, w.copy("C-003", theRose)))
		w.rejected(lend(w, "Luca Verdi", "C-003"), "La tessera del socio non è attiva.")
	})
	t.Run("Socio con un prestito scaduto", func(t *testing.T) {
		w := begin(t, "2026-04-12", "C-001", "C-002")
		w.loan(mario, "C-001", "2026-03-10")
		w.rejected(lend(w, mario, "C-002"), "Il socio ha prestiti scaduti da restituire.")
	})
	t.Run("Copia non disponibile", func(t *testing.T) {
		w := begin(t, "2026-03-10", "C-003")
		w.ok(w.Repair(bruna, w.copies["C-003"]))
		w.rejected(lend(w, mario, "C-003"), "La copia non è disponibile.")
	})

	returned := func(t *testing.T, today string) (*world, int64, Amount) {
		w := begin(t, today, "C-001")
		id := w.loan(mario, "C-001", "2026-03-10")
		fine, err := w.GiveBack(bruna, id)
		w.ok(err)
		return w, id, fine
	}
	t.Run("Restituzione in ritardo", func(t *testing.T) {
		w, _, fine := returned(t, "2026-04-12")
		equal(w, fine.String(), "1,50 €")
		equal(w, w.statusOf("C-001"), "disponibile")
	})
	t.Run("Restituzione puntuale", func(t *testing.T) {
		w, _, fine := returned(t, "2026-04-09")
		equal(w, fine.String(), "0,00 €")
		equal(w, len(w.sheet(mario).Loans), 0)
	})
	t.Run("Prestito già chiuso", func(t *testing.T) {
		w, id, _ := returned(t, "2026-04-01")
		_, err := w.GiveBack(bruna, id)
		w.rejected(err, "Il prestito è già stato chiuso.")
	})
	// Data di scadenza del Prestito: 2026-04-09.
	for _, c := range []struct {
		late      int
		day, fine string
	}{{-5, "2026-04-04", "0,00 €"}, {0, "2026-04-09", "0,00 €"}, {1, "2026-04-10", "0,50 €"}, {39, "2026-05-18", "19,50 €"}, {40, "2026-05-19", "20,00 €"}, {100, "2026-07-18", "20,00 €"}} {
		t.Run(fmt.Sprintf("Multe: %d giorni di ritardo", c.late), func(t *testing.T) {
			w, _, fine := returned(t, c.day)
			equal(w, fine.String(), c.fine)
		})
	}

	toMario := []Message{{To: "mario.rossi@example.org", Subject: "Il tuo prestito scade il 09/04/2026",
		Body: "Ciao Mario, ti ricordiamo di restituire «Il nome della rosa»\nentro il 09/04/2026."}}
	t.Run("Promemoria solo a chi scade fra 3 giorni", func(t *testing.T) {
		w := begin(t, "2026-03-12", "C-001", "C-002")
		w.member(anna)
		w.loan(mario, "C-001", "2026-03-10")
		w.loan(anna, "C-002", "2026-03-12")
		w.at("2026-04-06 08:00")
		w.tick()
		equal(w, w.inbox, toMario)
	})
	t.Run("Sistema fermo alle 08:00", func(t *testing.T) {
		w := begin(t, "2026-03-10", "C-001")
		w.loan(mario, "C-001", "2026-03-10")
		w.at("2026-04-06 10:30")
		w.tick()
		equal(w, w.inbox, toMario)
	})
	t.Run("Sistema fermo per tutto il giorno", func(t *testing.T) {
		w := begin(t, "2026-03-10", "C-001")
		w.loan(mario, "C-001", "2026-03-10")
		w.at("2026-04-07 10:30")
		w.tick()
		equal(w, len(w.inbox), 0)
	})

	t.Run("Chi ha la copia", func(t *testing.T) {
		w := begin(t, "2026-03-10", "C-001", "C-002", "C-003")
		w.ok(w.Dismiss(bruna, w.copies["C-003"]))
		w.book("Se questo è un uomo", "Primo Levi")
		w.copy("C-004", "Se questo è un uomo")
		w.loan(mario, "C-001", "2026-03-10")
		p, err := w.Copies(bruna, "rosa", 1, 0)
		w.ok(err)
		var got [][]string
		for _, c := range p.Rows {
			row := []string{c.Code, c.Title, c.Status}
			if c.Loan != 0 {
				row = append(row, c.Borrower.FullName(), string(c.Due))
			}
			got = append(got, row)
		}
		equal(w, got, [][]string{{"C-001", theRose, "in prestito", mario, "2026-04-09"}, {"C-002", theRose, "disponibile"}})
	})
}
