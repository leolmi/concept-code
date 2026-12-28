// Tabelle: un concetto per tabella. `id` crescente = ordine di creazione (linguaggio §6.5).
// Le colonne `…_key` servono a confrontare (convenzione "Confronto testi"), le `…_sort` a ordinare.
export const SCHEMA = [
  `CREATE TABLE IF NOT EXISTS member (id INTEGER PRIMARY KEY AUTOINCREMENT, number INTEGER NOT NULL UNIQUE,
     card TEXT NOT NULL, name TEXT NOT NULL, surname TEXT NOT NULL, email TEXT NOT NULL, phone TEXT,
     joined TEXT NOT NULL, status TEXT NOT NULL, surname_key TEXT NOT NULL, email_key TEXT NOT NULL UNIQUE,
     surname_sort TEXT NOT NULL, name_sort TEXT NOT NULL)`,
  `CREATE INDEX IF NOT EXISTS member_order ON member (surname_sort, name_sort, id)`,
  `CREATE TABLE IF NOT EXISTS book (id INTEGER PRIMARY KEY AUTOINCREMENT, isbn TEXT NOT NULL,
     isbn_key TEXT NOT NULL UNIQUE, title TEXT NOT NULL, title_key TEXT NOT NULL, title_sort TEXT NOT NULL,
     year INTEGER, genre TEXT NOT NULL)`,
  `CREATE INDEX IF NOT EXISTS book_order ON book (title_sort, id)`,
  `CREATE TABLE IF NOT EXISTS author (id INTEGER PRIMARY KEY AUTOINCREMENT, book_id INTEGER NOT NULL,
     name TEXT NOT NULL, name_key TEXT NOT NULL)`,
  `CREATE INDEX IF NOT EXISTS author_book ON author (book_id)`,
  `CREATE TABLE IF NOT EXISTS copy (id INTEGER PRIMARY KEY AUTOINCREMENT, number INTEGER NOT NULL UNIQUE,
     code TEXT NOT NULL, book_id INTEGER NOT NULL, status TEXT NOT NULL)`,
  `CREATE INDEX IF NOT EXISTS copy_book ON copy (book_id, status)`,
  `CREATE TABLE IF NOT EXISTS loan (id INTEGER PRIMARY KEY AUTOINCREMENT, member_id INTEGER NOT NULL,
     copy_id INTEGER NOT NULL, start TEXT NOT NULL, returned TEXT, fine_cents INTEGER)`,
  `CREATE INDEX IF NOT EXISTS loan_member ON loan (member_id) WHERE returned IS NULL`,
  `CREATE INDEX IF NOT EXISTS loan_copy ON loan (copy_id) WHERE returned IS NULL`,
  `CREATE INDEX IF NOT EXISTS loan_start ON loan (start) WHERE returned IS NULL`,
  // Garanzia: ogni azione su Prestiti e Copie, con chi e quando (D-08).
  `CREATE TABLE IF NOT EXISTS journal (id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL, who TEXT NOT NULL,
     action TEXT NOT NULL, subject TEXT NOT NULL)`,
  // Messaggi da inviare tramite Posta (D-04). status: pending, sent, undeliverable, expired.
  `CREATE TABLE IF NOT EXISTS message (id INTEGER PRIMARY KEY AUTOINCREMENT, address TEXT NOT NULL, subject TEXT NOT NULL,
     body TEXT NOT NULL, status TEXT NOT NULL, attempts INTEGER NOT NULL, next_at INTEGER NOT NULL, expires_at INTEGER)`,
  `CREATE INDEX IF NOT EXISTS message_next ON message (next_at) WHERE status = 'pending'`,
  // Il giorno dell'ultimo Promemoria di scadenza (D-05).
  `CREATE TABLE IF NOT EXISTS reminder_day (day TEXT PRIMARY KEY)`,
  // Accesso (D-03): si conserva solo l'impronta dei segreti.
  `CREATE TABLE IF NOT EXISTS ticket (hash TEXT PRIMARY KEY, email_key TEXT NOT NULL, created_at INTEGER NOT NULL)`,
  `CREATE TABLE IF NOT EXISTS session (hash TEXT PRIMARY KEY, email_key TEXT NOT NULL, expires_at INTEGER NOT NULL)`,
];
