package library

import (
	"database/sql"
	"errors"
	"slices"
)

// ErrNotAllowed: per il ruolo di chi esegue, l'azione o l'interrogazione non esiste.
var ErrNotAllowed = errors.New("non permesso")

// By è chi esegue: Actor:Bibliotecario se Member è 0, altrimenti Actor:Socio.
type By struct {
	Name, Label string
	Member      int64
}

// Staff dice se chi esegue è un Bibliotecario.
func (b By) Staff() bool { return b.Label != "" && b.Member == 0 }

// Genres sono i valori di Genere.
var Genres = []string{"romanzo", "saggio", "poesia", "ragazzi", "altro"}

const (
	loanDays     = 30
	maxLoans     = 5
	remindBefore = 3

	active, suspended, ceased              = "attivo", "sospeso", "cessato"
	available, onLoan, inRepair, dismissed = "disponibile", "in prestito", "in riparazione", "dismessa"
)

// Messaggi del programma, alla lettera.
const (
	emailTaken          = "Esiste già un socio con questo indirizzo email."
	notActive           = "Il socio non è attivo."
	notSuspended        = "Il socio non è sospeso."
	alreadyCeased       = "Il socio è già cessato."
	bookTaken           = "Il libro è già in catalogo."
	repairOnlyAvailable = "Solo una copia disponibile può andare in riparazione."
	notInRepair         = "La copia non è in riparazione."
	dismissOnLoan       = "Una copia in prestito non può essere dismessa."
	alreadyDismissed    = "La copia è già dismessa."
	cardNotActive       = "La tessera del socio non è attiva."
	hasOverdue          = "Il socio ha prestiti scaduti da restituire."
	copyNotAvailable    = "La copia non è disponibile."
	limitReached        = "Il socio ha raggiunto il limite di prestiti."
	stillOnLoan         = "Il socio ha ancora prestiti da restituire."
	loanClosed          = "Il prestito è già stato chiuso."
)

// ---------------------------------------------------------------- concetti

// Member è Concept:Socio.
type Member struct {
	ID                                        int64
	Card, Name, Surname, Email, Phone, Status string
	Joined                                    Date
}

// FullName è come si indica un Socio (`Identificato da:`).
func (m Member) FullName() string { return m.Name + " " + m.Surname }

// Copy è Concept:Copia.
type Copy struct {
	ID, book     int64
	Code, Status string
}

// Loan è Concept:Prestito.
type Loan struct {
	ID, member, copy int64
	Start            Date
	returned         sql.NullString
}

// Due è la Data di scadenza: la Data di inizio più 30 giorni.
func (l Loan) Due() Date { return l.Start.addDays(loanDays) }

func (l Loan) active() bool { return !l.returned.Valid }

func (l Loan) overdue(today Date) bool { return l.active() && l.Due() < today }

// fine è Procedure:Calcola multa.
func fine(l Loan) Amount {
	late := l.Due().daysTo(Date(l.returned.String))
	if late <= 0 {
		return 0
	}
	return Amount(min(late*50, 2000))
}

const memberColumns = "id, card, name, surname, email, phone, joined, status"

type scanner interface{ Scan(...any) error }

func scanMember(r scanner, m *Member) error {
	return r.Scan(&m.ID, &m.Card, &m.Name, &m.Surname, &m.Email, &m.Phone, &m.Joined, &m.Status)
}
func scanLoan(r scanner, l *Loan) error {
	return r.Scan(&l.ID, &l.member, &l.copy, &l.Start, &l.returned)
}
func scanCopy(r scanner, c *Copy) error { return r.Scan(&c.ID, &c.Code, &c.book, &c.Status) }

func (t *tx) member(id int64) (m Member, err error) {
	err = found(scanMember(t.QueryRow("SELECT "+memberColumns+" FROM member WHERE id = ?", id), &m), noMember)
	return
}
func (t *tx) copy(id int64) (c Copy, err error) {
	err = found(scanCopy(t.QueryRow("SELECT id, code, book_id, status FROM copy WHERE id = ?", id), &c), noCopy)
	return
}

const loanColumns = "id, member_id, copy_id, start, returned"

func (t *tx) loan(id int64) (l Loan, err error) {
	err = found(scanLoan(t.QueryRow("SELECT "+loanColumns+" FROM loan WHERE id = ?", id), &l), noLoan)
	return
}
func (t *tx) title(book int64) (s string, err error) {
	err = found(t.QueryRow("SELECT title FROM book WHERE id = ?", book).Scan(&s), noBook)
	return
}
func (t *tx) activeLoans(member int64) ([]Loan, error) {
	return rows(t, func(r *sql.Rows, l *Loan) error { return scanLoan(r, l) },
		"SELECT "+loanColumns+" FROM loan WHERE member_id = ? AND returned IS NULL ORDER BY start, id", member)
}

// checkMember: i vincoli su un Socio e i suoi Prestiti, da controllare dopo gli effetti.
func (t *tx) checkMember(id int64) error {
	loans, err := t.activeLoans(id)
	if err != nil {
		return err
	}
	if len(loans) > maxLoans {
		return refuse(limitReached)
	}
	m, err := t.member(id)
	if err == nil && m.Status == ceased && len(loans) > 0 {
		err = refuse(stillOnLoan)
	}
	return err
}

// ---------------------------------------------------------------- precondizioni: il primo motivo di rifiuto, o ""

func when(ok bool, message string) string {
	if ok {
		return ""
	}
	return message
}

func first(reasons ...string) string {
	for _, r := range reasons {
		if r != "" {
			return r
		}
	}
	return ""
}

func cannotSuspend(m Member) string    { return when(m.Status == active, notActive) }
func cannotReactivate(m Member) string { return when(m.Status == suspended, notSuspended) }
func cannotCease(m Member) string      { return when(m.Status != ceased, alreadyCeased) }
func cannotRepair(c Copy) string       { return when(c.Status == available, repairOnlyAvailable) }
func cannotEndRepair(c Copy) string    { return when(c.Status == inRepair, notInRepair) }
func cannotDismiss(c Copy) string {
	return first(when(c.Status != onLoan, dismissOnLoan), when(c.Status != dismissed, alreadyDismissed))
}
func (t *tx) cannotLend(m Member, loans []Loan, c Copy) string {
	late := slices.ContainsFunc(loans, func(l Loan) bool { return l.overdue(t.today()) })
	return first(when(m.Status == active, cardNotActive), when(!late, hasOverdue), when(c.Status == available, copyNotAvailable))
}

func demand(reason string) error {
	if reason != "" {
		return refuse(reason)
	}
	return nil
}

// ---------------------------------------------------------------- azioni: tutte di un Bibliotecario

func (l *Library) act(by By, run func(*tx) error) error {
	if !by.Staff() {
		return ErrNotAllowed
	}
	return l.atomically(by, run)
}

// record: chi ha eseguito l'azione e quando (Garanzie).
func (t *tx) record(action, subject string) error {
	_, err := t.Exec("INSERT INTO journal (at, who, action, subject) VALUES (?, ?, ?, ?)", t.now.In(Rome).Format("2006-01-02 15:04"), t.by.Label, action, subject)
	return err
}

// NewMember sono gli ingressi di Iscrivi socio.
type NewMember struct{ Name, Surname, Email, Phone string }

// Enrol è Action:Iscrivi socio.
func (l *Library) Enrol(by By, in NewMember) (m Member, err error) {
	err = l.act(by, func(t *tx) error {
		name, err := required(in.Name, 100, badName)
		if err != nil {
			return err
		}
		surname, err := required(in.Surname, 100, badSurname)
		if err != nil {
			return err
		}
		address, err := email(in.Email)
		if err != nil {
			return err
		}
		number, err := phone(in.Phone)
		if err != nil {
			return err
		}
		if n, err := t.count("SELECT COUNT(*) FROM member WHERE email_key = ?", Key(address)); err != nil {
			return err
		} else if n > 0 {
			return refuse(emailTaken)
		}
		n, err := t.count("SELECT COALESCE(MAX(number), 0) + 1 FROM member")
		if err != nil {
			return err
		}
		id, err := t.insert(`INSERT INTO member (number, card, name, surname, email, phone, joined, status, surname_key, email_key, surname_sort, name_sort)
			VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`, n, numbered("T-", 5, n), name, surname, address, number, string(t.today()), active,
			Key(surname), Key(address), sortKey(surname), sortKey(name))
		if err != nil {
			return err
		}
		m, err = t.member(id)
		return err
	})
	return
}

func (l *Library) changeMember(by By, id int64, cannot func(Member) string, status string) error {
	return l.act(by, func(t *tx) error {
		m, err := t.member(id)
		if err != nil {
			return err
		}
		if err := demand(cannot(m)); err != nil {
			return err
		}
		if _, err := t.Exec("UPDATE member SET status = ? WHERE id = ?", status, id); err != nil {
			return err
		}
		return t.checkMember(id)
	})
}

// Suspend è Action:Sospendi socio.
func (l *Library) Suspend(by By, member int64) error {
	return l.changeMember(by, member, cannotSuspend, suspended)
}

// Reactivate è Action:Riattiva socio.
func (l *Library) Reactivate(by By, member int64) error {
	return l.changeMember(by, member, cannotReactivate, active)
}

// Cease è Action:Cessa socio.
func (l *Library) Cease(by By, member int64) error {
	return l.changeMember(by, member, cannotCease, ceased)
}

// NewBook sono gli ingressi di Aggiungi libro.
type NewBook struct {
	ISBN, Title string
	Authors     []string
	Year, Genre string
}

// AddBook è Action:Aggiungi libro.
func (l *Library) AddBook(by By, in NewBook) (id int64, err error) {
	err = l.act(by, func(t *tx) error {
		isbn, err := required(in.ISBN, 200, badISBN)
		if err != nil {
			return err
		}
		key, err := isbnKey(isbn)
		if err != nil {
			return err
		}
		title, err := required(in.Title, 300, badTitle)
		if err != nil {
			return err
		}
		names, err := authors(in.Authors)
		if err != nil {
			return err
		}
		published, err := year(in.Year)
		if err != nil {
			return err
		}
		if !slices.Contains(Genres, in.Genre) {
			return refuse(badGenre)
		}
		if n, err := t.count("SELECT COUNT(*) FROM book WHERE isbn_key = ?", key); err != nil {
			return err
		} else if n > 0 {
			return refuse(bookTaken)
		}
		id, err = t.insert("INSERT INTO book (isbn, isbn_key, title, title_key, title_sort, year, genre) VALUES (?, ?, ?, ?, ?, ?, ?)",
			isbn, key, title, Key(title), sortKey(title), published, in.Genre)
		for _, a := range names {
			if err == nil {
				_, err = t.Exec("INSERT INTO author (book_id, name, name_key) VALUES (?, ?, ?)", id, a, Key(a))
			}
		}
		return err
	})
	return
}

// AddCopy è Action:Aggiungi copia.
func (l *Library) AddCopy(by By, book int64) (c Copy, err error) {
	err = l.act(by, func(t *tx) error {
		if _, err := t.title(book); err != nil {
			return err
		}
		n, err := t.count("SELECT COALESCE(MAX(number), 0) + 1 FROM copy")
		if err != nil {
			return err
		}
		code := numbered("C-", 3, n)
		id, err := t.insert("INSERT INTO copy (number, code, book_id, status) VALUES (?, ?, ?, ?)", n, code, book, available)
		if err != nil {
			return err
		}
		if c, err = t.copy(id); err != nil {
			return err
		}
		return t.record("Aggiungi copia", code)
	})
	return
}

func (l *Library) changeCopy(by By, id int64, cannot func(Copy) string, status, action string) error {
	return l.act(by, func(t *tx) error {
		c, err := t.copy(id)
		if err != nil {
			return err
		}
		if err := demand(cannot(c)); err != nil {
			return err
		}
		if _, err := t.Exec("UPDATE copy SET status = ? WHERE id = ?", status, id); err != nil {
			return err
		}
		return t.record(action, c.Code)
	})
}

// Repair è Action:Manda in riparazione.
func (l *Library) Repair(by By, copy int64) error {
	return l.changeCopy(by, copy, cannotRepair, inRepair, "Manda in riparazione")
}

// EndRepair è Action:Rientro da riparazione.
func (l *Library) EndRepair(by By, copy int64) error {
	return l.changeCopy(by, copy, cannotEndRepair, available, "Rientro da riparazione")
}

// Dismiss è Action:Dismetti copia.
func (l *Library) Dismiss(by By, copy int64) error {
	return l.changeCopy(by, copy, cannotDismiss, dismissed, "Dismetti copia")
}

// Lend è Action:Presta copia.
func (l *Library) Lend(by By, member, copy int64) (loan Loan, err error) {
	err = l.act(by, func(t *tx) error {
		m, err := t.member(member)
		if err != nil {
			return err
		}
		c, err := t.copy(copy)
		if err != nil {
			return err
		}
		loans, err := t.activeLoans(member)
		if err != nil {
			return err
		}
		if err := demand(t.cannotLend(m, loans, c)); err != nil {
			return err
		}
		id, err := t.insert("INSERT INTO loan (member_id, copy_id, start) VALUES (?, ?, ?)", member, copy, string(t.today()))
		if err != nil {
			return err
		}
		if _, err := t.Exec("UPDATE copy SET status = ? WHERE id = ?", onLoan, copy); err != nil {
			return err
		}
		if err := t.checkMember(member); err != nil {
			return err
		}
		if loan, err = t.loan(id); err != nil {
			return err
		}
		return t.record("Presta copia", c.Code+" a "+m.Card)
	})
	return
}

// GiveBack è Action:Restituisci copia; restituisce la Multa del Prestito.
func (l *Library) GiveBack(by By, loan int64) (due Amount, err error) {
	err = l.act(by, func(t *tx) error {
		p, err := t.loan(loan)
		if err != nil {
			return err
		}
		if err := demand(when(p.active(), loanClosed)); err != nil {
			return err
		}
		p.returned = sql.NullString{String: string(t.today()), Valid: true}
		due = fine(p)
		if _, err := t.Exec("UPDATE loan SET returned = ?, fine_cents = ? WHERE id = ?", p.returned, int(due), loan); err != nil {
			return err
		}
		if _, err := t.Exec("UPDATE copy SET status = ? WHERE id = ?", available, p.copy); err != nil {
			return err
		}
		c, err := t.copy(p.copy)
		if err != nil {
			return err
		}
		m, err := t.member(p.member)
		if err != nil {
			return err
		}
		return t.record("Restituisci copia", c.Code+" da "+m.Card)
	})
	return
}
