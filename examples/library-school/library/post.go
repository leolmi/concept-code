package library

import (
	"database/sql"
	"log"
	"time"
)

// Outcome è l'esito di Posta, Invia messaggio (External:Posta).
type Outcome string

// Gli esiti di External:Posta. Un errore vuol dire che non risponde: si riprova.
const (
	Sent          Outcome = "sent"
	Undeliverable Outcome = "undeliverable"
	expired       Outcome = "expired"
)

// Message è un'email da inviare.
type Message struct{ To, Subject, Body string }

// Post invia un messaggio.
type Post func(Message) (Outcome, error)

// queue mette il messaggio in coda, nella stessa transazione dei dati (D-05).
func (t *tx) queue(m Message, expires int64) error {
	_, err := t.Exec("INSERT INTO message (address, subject, body, status, attempts, next_at, expires_at) VALUES (?, ?, ?, 'pending', 0, ?, ?)",
		m.To, m.Subject, m.Body, t.now.Unix(), expires)
	return err
}

// Remind è Reaction:Promemoria di scadenza: una volta al giorno, dalle 08:00 in poi. Se il sistema era
// fermo si esegue appena riparte nello stesso giorno; i giorni persi non si recuperano.
func (l *Library) Remind() error {
	return l.atomically(By{}, func(t *tx) error {
		if t.now.In(Rome).Hour() < 8 {
			return nil
		}
		r, err := t.Exec("INSERT OR IGNORE INTO reminder_day (day) VALUES (?)", string(t.today()))
		if err != nil {
			return err
		}
		if n, err := r.RowsAffected(); err != nil || n == 0 {
			return err
		}
		loans, err := rows(t, func(r *sql.Rows, l *Loan) error { return scanLoan(r, l) },
			"SELECT "+loanColumns+" FROM loan WHERE returned IS NULL AND start = ? ORDER BY id", string(t.today().addDays(remindBefore-loanDays)))
		if err != nil {
			return err
		}
		for _, p := range loans {
			m, err := t.member(p.member)
			if err != nil {
				return err
			}
			c, err := t.copy(p.copy)
			if err != nil {
				return err
			}
			title, err := t.title(c.book)
			if err != nil {
				return err
			}
			// Message:Promemoria scadenza
			due := p.Due().String()
			if err := t.queue(Message{m.Email, "Il tuo prestito scade il " + due,
				"Ciao " + m.Name + ", ti ricordiamo di restituire «" + title + "»\nentro il " + due + "."}, 0); err != nil {
				return err
			}
		}
		return nil
	})
}

type queued struct {
	id, expires int64
	attempts    int
	Message
}

// Deliver invia i messaggi in coda. Se la Posta non risponde si riprova, a intervalli crescenti fino a 6 ore.
// Va chiamata da un solo punto alla volta.
func (l *Library) Deliver(post Post) error {
	var pending []queued
	now := l.Now().Unix()
	if err := l.atomically(By{}, func(t *tx) (err error) {
		pending, err = rows(t, func(r *sql.Rows, q *queued) error {
			return r.Scan(&q.id, &q.To, &q.Subject, &q.Body, &q.attempts, &q.expires)
		}, "SELECT id, address, subject, body, attempts, expires_at FROM message WHERE status = 'pending' AND next_at <= ? ORDER BY id LIMIT 50", now)
		return
	}); err != nil {
		return err
	}
	for _, q := range pending {
		outcome := expired
		if q.expires == 0 || q.expires >= now {
			var err error
			if outcome, err = post(q.Message); err != nil {
				log.Printf("Posta: %v", err)
				wait := min(int64(1)<<min(q.attempts, 9), 360) * int64(time.Minute/time.Second)
				if _, err := l.db.Exec("UPDATE message SET attempts = attempts + 1, next_at = ? WHERE id = ?", now+wait, q.id); err != nil {
					return err
				}
				continue
			}
		}
		// Del messaggio concluso resta l'esito, non il testo: può contenere un collegamento per entrare.
		if _, err := l.db.Exec("UPDATE message SET status = ?, body = '' WHERE id = ?", string(outcome), q.id); err != nil {
			return err
		}
	}
	return nil
}

// Undelivered dà i messaggi non recapitabili, dal più recente.
func (l *Library) Undelivered() (out []Message, err error) {
	err = l.atomically(By{}, func(t *tx) (err error) {
		out, err = rows(t, func(r *sql.Rows, m *Message) error { return r.Scan(&m.To, &m.Subject) },
			"SELECT address, subject FROM message WHERE status = 'undeliverable' ORDER BY id DESC")
		return
	})
	return
}
