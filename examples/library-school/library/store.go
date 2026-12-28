package library

import (
	"database/sql"
	"errors"
	"fmt"
	"net/url"
	"os"
	"path/filepath"
	"sort"
	"time"

	_ "modernc.org/sqlite"
)

// Tabelle: un concetto per tabella. `id` crescente = ordine di creazione (linguaggio §6.5).
// Le colonne `…_key` servono a confrontare (convenzione "Confronto testi"), le `…_sort` a ordinare.
const schema = `
CREATE TABLE IF NOT EXISTS member (id INTEGER PRIMARY KEY AUTOINCREMENT, number INTEGER NOT NULL UNIQUE,
  card TEXT NOT NULL, name TEXT NOT NULL, surname TEXT NOT NULL, email TEXT NOT NULL, phone TEXT NOT NULL,
  joined TEXT NOT NULL, status TEXT NOT NULL, surname_key TEXT NOT NULL, email_key TEXT NOT NULL UNIQUE,
  surname_sort TEXT NOT NULL, name_sort TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS book (id INTEGER PRIMARY KEY AUTOINCREMENT, isbn TEXT NOT NULL,
  isbn_key TEXT NOT NULL UNIQUE, title TEXT NOT NULL, title_key TEXT NOT NULL, title_sort TEXT NOT NULL,
  year INTEGER, genre TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS author (id INTEGER PRIMARY KEY AUTOINCREMENT, book_id INTEGER NOT NULL REFERENCES book (id),
  name TEXT NOT NULL, name_key TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS author_book ON author (book_id);
CREATE TABLE IF NOT EXISTS copy (id INTEGER PRIMARY KEY AUTOINCREMENT, number INTEGER NOT NULL UNIQUE,
  code TEXT NOT NULL, book_id INTEGER NOT NULL REFERENCES book (id), status TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS copy_book ON copy (book_id, status);
CREATE TABLE IF NOT EXISTS loan (id INTEGER PRIMARY KEY AUTOINCREMENT, member_id INTEGER NOT NULL REFERENCES member (id),
  copy_id INTEGER NOT NULL REFERENCES copy (id), start TEXT NOT NULL, returned TEXT, fine_cents INTEGER);
CREATE INDEX IF NOT EXISTS loan_member ON loan (member_id) WHERE returned IS NULL;
CREATE INDEX IF NOT EXISTS loan_copy ON loan (copy_id) WHERE returned IS NULL;
CREATE INDEX IF NOT EXISTS loan_start ON loan (start) WHERE returned IS NULL;
-- Garanzia: ogni azione su Prestiti e Copie, con chi e quando (D-09).
CREATE TABLE IF NOT EXISTS journal (id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL, who TEXT NOT NULL,
  action TEXT NOT NULL, subject TEXT NOT NULL);
-- Messaggi da inviare tramite Posta (D-05). status: pending, sent, undeliverable, expired.
CREATE TABLE IF NOT EXISTS message (id INTEGER PRIMARY KEY AUTOINCREMENT, address TEXT NOT NULL, subject TEXT NOT NULL,
  body TEXT NOT NULL, status TEXT NOT NULL, attempts INTEGER NOT NULL, next_at INTEGER NOT NULL, expires_at INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS message_next ON message (next_at) WHERE status = 'pending';
-- Il giorno dell'ultimo Promemoria di scadenza (D-06).
CREATE TABLE IF NOT EXISTS reminder_day (day TEXT PRIMARY KEY);
-- Accesso (D-04): dei segreti si conserva solo l'impronta.
CREATE TABLE IF NOT EXISTS librarian (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, name_key TEXT NOT NULL UNIQUE,
  salt BLOB NOT NULL, hash BLOB NOT NULL);
CREATE TABLE IF NOT EXISTS ticket (hash TEXT PRIMARY KEY, member_id INTEGER NOT NULL, created_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS session (hash TEXT PRIMARY KEY, member_id INTEGER, librarian_id INTEGER, expires_at INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS service_key (name TEXT PRIMARY KEY, hash TEXT NOT NULL);
`

// Library sono i dati della biblioteca e l'orologio.
type Library struct {
	db  *sql.DB
	Now func() time.Time
}

// Open apre (o crea) il file dei dati.
func Open(file string) (*Library, error) {
	dsn := (&url.URL{Scheme: "file", Opaque: (&url.URL{Path: filepath.ToSlash(file)}).EscapedPath()}).String()
	db, err := sql.Open("sqlite", dsn+"?_pragma=journal_mode(WAL)&_pragma=synchronous(FULL)&_pragma=busy_timeout(5000)&_pragma=foreign_keys(1)&_txlock=immediate")
	if err != nil {
		return nil, err
	}
	db.SetMaxOpenConns(1) // le azioni passano una alla volta (D-02)
	if _, err := db.Exec(schema); err != nil {
		db.Close()
		return nil, err
	}
	return &Library{db: db, Now: time.Now}, nil
}

// Close chiude i dati.
func (l *Library) Close() error { return l.db.Close() }

// Backup scrive una copia di sicurezza del giorno e tiene le ultime `keep` (D-07); se c'è già non fa nulla.
func (l *Library) Backup(folder string, keep int) error {
	if err := os.MkdirAll(folder, 0o700); err != nil {
		return err
	}
	target := filepath.Join(folder, "biblioteca-"+string(dayOf(l.Now()))+".db")
	if _, err := os.Stat(target); err == nil {
		return nil
	}
	partial := target + ".parziale"
	os.Remove(partial)
	if _, err := l.db.Exec("VACUUM INTO ?", partial); err != nil {
		return err
	}
	if err := os.Rename(partial, target); err != nil {
		return err
	}
	old, err := filepath.Glob(filepath.Join(folder, "biblioteca-????-??-??.db"))
	if err != nil {
		return err
	}
	sort.Strings(old)
	for len(old) > keep {
		if err := os.Remove(old[0]); err != nil {
			return err
		}
		old = old[1:]
	}
	return nil
}

// tx è un'azione o una lettura in corso: o tutta, o niente.
type tx struct {
	*sql.Tx
	now time.Time
	by  By
}

func (t *tx) today() Date { return dayOf(t.now) }

func (l *Library) atomically(by By, run func(*tx) error) error {
	s, err := l.db.Begin()
	if err != nil {
		return err
	}
	defer s.Rollback()
	if err := run(&tx{s, l.Now(), by}); err != nil {
		return err
	}
	return s.Commit()
}

// rows legge tutto il risultato: così dentro un elenco si possono fare altre letture.
func rows[T any](t *tx, scan func(*sql.Rows, *T) error, query string, args ...any) ([]T, error) {
	r, err := t.Query(query, args...)
	if err != nil {
		return nil, err
	}
	defer r.Close()
	var out []T
	for r.Next() {
		var x T
		if err := scan(r, &x); err != nil {
			return nil, err
		}
		out = append(out, x)
	}
	return out, r.Err()
}

func (t *tx) count(query string, args ...any) (n int, err error) {
	err = t.QueryRow(query, args...).Scan(&n)
	return
}

func (t *tx) insert(query string, args ...any) (int64, error) {
	r, err := t.Exec(query, args...)
	if err != nil {
		return 0, err
	}
	return r.LastInsertId()
}

func found(err error, message string) error {
	if errors.Is(err, sql.ErrNoRows) {
		return refuse(message)
	}
	return err
}

func numbered(prefix string, digits, n int) string { return fmt.Sprintf("%s%0*d", prefix, digits, n) }
