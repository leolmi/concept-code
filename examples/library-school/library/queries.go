package library

import (
	"database/sql"
)

// PageSize è quante righe sta in una pagina di un elenco lungo (D-03).
const PageSize = 50

// Page è una parte di un elenco.
type Page[T any] struct {
	Rows   []T
	Number int // da 1
	More   bool
}

func paged[T any](t *tx, page int, scan func(*sql.Rows, *T) error, query string, args ...any) (Page[T], error) {
	page = max(page, 1)
	list, err := rows(t, scan, query+" LIMIT ? OFFSET ?", append(args, PageSize+1, (page-1)*PageSize)...)
	if len(list) > PageSize {
		return Page[T]{list[:PageSize], page, true}, err
	}
	return Page[T]{list, page, false}, err
}

func search(raw string) (string, error) {
	q, err := optional(raw, 200, badSearch)
	return Key(q), err
}

// overdueBefore: un Prestito attivo è scaduto se è iniziato prima di questo giorno.
func (t *tx) overdueBefore() string { return string(t.today().addDays(-loanDays)) }

// OverdueCount è il numero di Prestiti scaduti (Screen:Banco).
func (l *Library) OverdueCount(by By) (n int, err error) {
	err = l.act(by, func(t *tx) (err error) {
		n, err = t.count("SELECT COUNT(*) FROM loan WHERE returned IS NULL AND start < ?", t.overdueBefore())
		return
	})
	return
}

// Members è Query:Elenco soci.
func (l *Library) Members(by By, text string, page int) (p Page[Member], err error) {
	err = l.act(by, func(t *tx) error {
		q, err := search(text)
		if err != nil {
			return err
		}
		p, err = paged(t, page, func(r *sql.Rows, m *Member) error { return scanMember(r, m) }, "SELECT "+memberColumns+` FROM member
			WHERE ?1 = '' OR instr(surname_key, ?1) > 0 OR instr(lower(card), ?1) > 0 ORDER BY surname_sort, name_sort, id`, q)
		return err
	})
	return
}

// MemberLoan è un Prestito attivo come si vede nella Scheda socio e in I miei prestiti.
type MemberLoan struct {
	ID          int64
	Code, Title string
	Due         Date
	Overdue     bool
}

func (t *tx) memberLoans(member int64) ([]MemberLoan, error) {
	loans, err := t.activeLoans(member)
	if err != nil {
		return nil, err
	}
	var out []MemberLoan
	for _, l := range loans {
		c, err := t.copy(l.copy)
		if err != nil {
			return nil, err
		}
		title, err := t.title(c.book)
		if err != nil {
			return nil, err
		}
		out = append(out, MemberLoan{l.ID, c.Code, title, l.Due(), l.overdue(t.today())})
	}
	return out, nil
}

// MemberSheet è Screen:Scheda socio; i `Cannot…` dicono perché un'azione non si può fare, o "".
type MemberSheet struct {
	Member
	Loans                                        []MemberLoan
	Overdue                                      bool
	CannotSuspend, CannotReactivate, CannotCease string
}

// MemberSheet dà i dati della Scheda socio.
func (l *Library) MemberSheet(by By, id int64) (s MemberSheet, err error) {
	err = l.act(by, func(t *tx) (err error) {
		if s.Member, err = t.member(id); err != nil {
			return err
		}
		if s.Loans, err = t.memberLoans(id); err != nil {
			return err
		}
		for _, x := range s.Loans {
			s.Overdue = s.Overdue || x.Overdue
		}
		s.CannotSuspend, s.CannotReactivate, s.CannotCease = cannotSuspend(s.Member), cannotReactivate(s.Member), cannotCease(s.Member)
		return nil
	})
	return
}

// FoundCopy è una riga di Cerca copia.
type FoundCopy struct {
	Copy
	Title      string
	Loan       int64 // 0 se la Copia non è in prestito
	Borrower   Member
	Due        Date
	CannotLend string // con un Socio scelto: perché non gli si può prestare, o ""
}

// Copies è Query:Cerca copia; se `lendTo` non è 0, dice anche se la Copia si può prestare a quel Socio.
func (l *Library) Copies(by By, text string, page int, lendTo int64) (p Page[FoundCopy], err error) {
	err = l.act(by, func(t *tx) error {
		q, err := search(text)
		if err != nil {
			return err
		}
		if q == "" {
			return refuse(badSearch)
		}
		p, err = paged(t, page, func(r *sql.Rows, f *FoundCopy) error {
			return r.Scan(&f.ID, &f.Code, &f.book, &f.Status, &f.Title)
		}, `SELECT copy.id, code, book_id, status, title FROM copy JOIN book ON book.id = book_id
			WHERE status <> 'dismessa' AND (instr(lower(code), ?1) > 0 OR instr(title_key, ?1) > 0) ORDER BY number`, q)
		if err != nil {
			return err
		}
		for i := range p.Rows {
			f := &p.Rows[i]
			loans, err := rows(t, func(r *sql.Rows, l *Loan) error { return scanLoan(r, l) }, "SELECT "+loanColumns+" FROM loan WHERE copy_id = ? AND returned IS NULL", f.ID)
			if err != nil {
				return err
			}
			if len(loans) > 0 {
				f.Loan, f.Due = loans[0].ID, loans[0].Due()
				if f.Borrower, err = t.member(loans[0].member); err != nil {
					return err
				}
			}
			if lendTo != 0 {
				m, err := t.member(lendTo)
				if err != nil {
					return err
				}
				own, err := t.activeLoans(lendTo)
				if err != nil {
					return err
				}
				f.CannotLend = t.cannotLend(m, own, f.Copy)
			}
		}
		return nil
	})
	return
}

// Book è Concept:Libro, con il numero di Copie disponibili.
type Book struct {
	ID                 int64
	ISBN, Title, Genre string
	Year               *int
	Authors            []string
	Available          int
}

func (t *tx) complete(b *Book) (err error) {
	b.Authors, err = rows(t, func(r *sql.Rows, s *string) error { return r.Scan(s) }, "SELECT name FROM author WHERE book_id = ? ORDER BY id", b.ID)
	if err == nil {
		b.Available, err = t.count("SELECT COUNT(*) FROM copy WHERE book_id = ? AND status = ?", b.ID, available)
	}
	return err
}

func scanBook(r scanner, b *Book) error {
	return r.Scan(&b.ID, &b.ISBN, &b.Title, &b.Genre, &b.Year)
}

const bookColumns = "id, isbn, title, genre, year"

// Catalogue è Query:Catalogo, di un Bibliotecario o di un Socio.
func (l *Library) Catalogue(by By, text string, page int) (p Page[Book], err error) {
	if by.Label == "" {
		return p, ErrNotAllowed
	}
	err = l.atomically(by, func(t *tx) error {
		q, err := search(text)
		if err != nil {
			return err
		}
		p, err = paged(t, page, func(r *sql.Rows, b *Book) error { return scanBook(r, b) }, "SELECT "+bookColumns+` FROM book
			WHERE ?1 = '' OR instr(title_key, ?1) > 0 OR id IN (SELECT book_id FROM author WHERE instr(name_key, ?1) > 0)
			ORDER BY title_sort, id`, q)
		for i := range p.Rows {
			if err == nil {
				err = t.complete(&p.Rows[i])
			}
		}
		return err
	})
	return
}

// BookCopy è una Copia nella Scheda libro, con i motivi per cui le azioni non si possono fare.
type BookCopy struct {
	Copy
	CannotRepair, CannotEndRepair, CannotDismiss string
}

// BookSheet è Screen:Scheda libro.
type BookSheet struct {
	Book
	Copies []BookCopy
}

// BookSheet dà i dati della Scheda libro.
func (l *Library) BookSheet(by By, id int64) (s BookSheet, err error) {
	err = l.act(by, func(t *tx) error {
		if err := found(scanBook(t.QueryRow("SELECT "+bookColumns+" FROM book WHERE id = ?", id), &s.Book), noBook); err != nil {
			return err
		}
		if err := t.complete(&s.Book); err != nil {
			return err
		}
		var err error
		s.Copies, err = rows(t, func(r *sql.Rows, c *BookCopy) error {
			err := scanCopy(r, &c.Copy)
			c.CannotRepair, c.CannotEndRepair, c.CannotDismiss = cannotRepair(c.Copy), cannotEndRepair(c.Copy), cannotDismiss(c.Copy)
			return err
		}, "SELECT id, code, book_id, status FROM copy WHERE book_id = ? ORDER BY number", id)
		return err
	})
	return
}

// OverdueLoan è una riga di Prestiti scaduti.
type OverdueLoan struct {
	Member Member
	Title  string
	Due    Date
	Late   int
}

// Overdue è Query:Prestiti scaduti.
func (l *Library) Overdue(by By, page int) (p Page[OverdueLoan], err error) {
	err = l.act(by, func(t *tx) (err error) {
		p, err = paged(t, page, func(r *sql.Rows, o *OverdueLoan) error {
			var loan Loan
			err := r.Scan(&loan.Start, &o.Member.ID, &o.Member.Name, &o.Member.Surname, &o.Title)
			o.Due = loan.Due()
			o.Late = o.Due.daysTo(t.today())
			return err
		}, `SELECT start, member.id, name, surname, title FROM loan JOIN member ON member.id = member_id
			JOIN copy ON copy.id = copy_id JOIN book ON book.id = book_id
			WHERE returned IS NULL AND start < ? ORDER BY start, surname_sort, loan.id`, t.overdueBefore())
		return
	})
	return
}

// MyLoans è Query:I miei prestiti, del Socio che esegue.
func (l *Library) MyLoans(by By) (loans []MemberLoan, err error) {
	if by.Member == 0 {
		return nil, ErrNotAllowed
	}
	err = l.atomically(by, func(t *tx) (err error) {
		loans, err = t.memberLoans(by.Member)
		return
	})
	return
}

// Availability è Service:Disponibilità libro; `known` è falso se il Libro non esiste.
func (l *Library) Availability(isbn string) (n int, known bool, err error) {
	err = l.atomically(By{}, func(t *tx) error {
		key, err := isbnKey(isbn)
		if err != nil {
			return err
		}
		ids, err := rows(t, func(r *sql.Rows, id *int64) error { return r.Scan(id) }, "SELECT id FROM book WHERE isbn_key = ?", key)
		if err != nil || len(ids) == 0 {
			return err
		}
		known = true
		n, err = t.count("SELECT COUNT(*) FROM copy WHERE book_id = ? AND status = ?", ids[0], available)
		return err
	})
	return
}

// JournalEntry è un'azione registrata (D-09).
type JournalEntry struct{ At, Who, Action, Subject string }

// Journal dà le azioni registrate, dalla più recente.
func (l *Library) Journal() (out []JournalEntry, err error) {
	err = l.atomically(By{}, func(t *tx) (err error) {
		out, err = rows(t, func(r *sql.Rows, j *JournalEntry) error { return r.Scan(&j.At, &j.Who, &j.Action, &j.Subject) },
			"SELECT at, who, action, subject FROM journal ORDER BY id DESC")
		return
	})
	return
}
