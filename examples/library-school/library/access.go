package library

import (
	"crypto/pbkdf2"
	"crypto/rand"
	"crypto/sha256"
	"crypto/subtle"
	"database/sql"
	"encoding/hex"
	"time"
)

// Accesso (D-04). Dei segreti si conserva solo l'impronta.

const (
	ticketLife = 15 * time.Minute
	// StaffSession: un turno al banco; MemberSession: per il telefono di un Socio.
	StaffSession  = 12 * time.Hour
	MemberSession = 30 * 24 * time.Hour
	iterations    = 600_000
)

func secret() string {
	b := make([]byte, 20)
	rand.Read(b)
	return hex.EncodeToString(b)
}

func digest(s string) string {
	h := sha256.Sum256([]byte(s))
	return hex.EncodeToString(h[:])
}

func derive(password string, salt []byte) ([]byte, error) {
	return pbkdf2.Key(sha256.New, password, salt, iterations, 32)
}

// SetLibrarian crea un Bibliotecario, o ne rifà la password; restituisce la password nuova.
func (l *Library) SetLibrarian(raw string) (password string, err error) {
	name, err := required(raw, 100, badName)
	if err != nil {
		return "", err
	}
	salt := make([]byte, 16)
	rand.Read(salt)
	password = secret()[:16]
	hash, err := derive(password, salt)
	if err != nil {
		return "", err
	}
	return password, l.atomically(By{}, func(t *tx) error {
		if _, err := t.Exec("DELETE FROM session WHERE librarian_id IN (SELECT id FROM librarian WHERE name_key = ?)", Key(name)); err != nil {
			return err
		}
		_, err := t.Exec(`INSERT INTO librarian (name, name_key, salt, hash) VALUES (?, ?, ?, ?)
			ON CONFLICT (name_key) DO UPDATE SET salt = excluded.salt, hash = excluded.hash`, name, Key(name), salt, hash)
		return err
	})
}

// RemoveLibrarian toglie l'accesso a un Bibliotecario; ciò che ha fatto resta nel registro.
func (l *Library) RemoveLibrarian(name string) (removed bool, err error) {
	err = l.atomically(By{}, func(t *tx) error {
		if _, err := t.Exec("DELETE FROM session WHERE librarian_id IN (SELECT id FROM librarian WHERE name_key = ?)", Key(name)); err != nil {
			return err
		}
		r, err := t.Exec("DELETE FROM librarian WHERE name_key = ?", Key(name))
		if err != nil {
			return err
		}
		n, err := r.RowsAffected()
		removed = n > 0
		return err
	})
	return
}

func (t *tx) session(member, librarian any, life time.Duration) (string, error) {
	key := secret()
	if _, err := t.Exec("DELETE FROM session WHERE expires_at < ?", t.now.Unix()); err != nil {
		return "", err
	}
	_, err := t.Exec("INSERT INTO session (hash, member_id, librarian_id, expires_at) VALUES (?, ?, ?, ?)", digest(key), member, librarian, t.now.Add(life).Unix())
	return key, err
}

// EnterStaff riconosce un Bibliotecario; restituisce la sessione, o "" se nome e password non vanno bene.
func (l *Library) EnterStaff(name, password string) (session string, err error) {
	type stored struct {
		id         int64
		salt, hash []byte
	}
	var known []stored
	if err := l.atomically(By{}, func(t *tx) (err error) {
		known, err = rows(t, func(r *sql.Rows, s *stored) error { return r.Scan(&s.id, &s.salt, &s.hash) },
			"SELECT id, salt, hash FROM librarian WHERE name_key = ?", Key(name))
		return
	}); err != nil {
		return "", err
	}
	who := stored{salt: make([]byte, 16), hash: make([]byte, 32)} // stesso tempo anche se il nome non esiste
	if len(known) > 0 {
		who = known[0]
	}
	hash, err := derive(password, who.salt)
	if err != nil || subtle.ConstantTimeCompare(hash, who.hash) != 1 || who.id == 0 {
		return "", err
	}
	err = l.atomically(By{}, func(t *tx) (err error) {
		session, err = t.session(nil, who.id, StaffSession)
		return
	})
	return
}

// SendLink mette in coda il collegamento per entrare, se l'indirizzo è di un Socio non cessato; se no
// non dice nulla. Al più uno al minuto per Socio.
func (l *Library) SendLink(address, base string) error {
	key := secret()
	return l.atomically(By{}, func(t *tx) error {
		if _, err := t.Exec("DELETE FROM ticket WHERE created_at < ?", t.now.Add(-ticketLife).Unix()); err != nil {
			return err
		}
		m, ok, err := t.memberByEmail(address)
		if err != nil || !ok {
			return err
		}
		if n, err := t.count("SELECT COUNT(*) FROM ticket WHERE member_id = ? AND created_at > ?", m.ID, t.now.Add(-time.Minute).Unix()); err != nil || n > 0 {
			return err
		}
		if _, err := t.Exec("INSERT INTO ticket (hash, member_id, created_at) VALUES (?, ?, ?)", digest(key), m.ID, t.now.Unix()); err != nil {
			return err
		}
		return t.queue(Message{m.Email, "Il tuo collegamento per entrare in Biblioteca",
			"Per entrare apri questo collegamento entro 15 minuti, dalla rete della scuola:\n" + base + "/entra?k=" + key +
				"\n\nSe non l'hai chiesto tu, ignora questo messaggio."}, t.now.Add(ticketLife).Unix())
	})
}

func (t *tx) memberByEmail(address string) (m Member, ok bool, err error) {
	list, err := rows(t, func(r *sql.Rows, m *Member) error { return scanMember(r, m) },
		"SELECT "+memberColumns+" FROM member WHERE email_key = ? AND status <> ?", Key(address), ceased)
	if err != nil || len(list) == 0 {
		return m, false, err
	}
	return list[0], true, nil
}

// EnterMember usa il collegamento, che vale una volta sola; "" se non vale.
func (l *Library) EnterMember(key string) (session string, err error) {
	err = l.atomically(By{}, func(t *tx) error {
		ids, err := rows(t, func(r *sql.Rows, id *int64) error { return r.Scan(id) },
			"SELECT member_id FROM ticket WHERE hash = ? AND created_at >= ?", digest(key), t.now.Add(-ticketLife).Unix())
		if err != nil || len(ids) == 0 {
			return err
		}
		if _, err := t.Exec("DELETE FROM ticket WHERE hash = ?", digest(key)); err != nil {
			return err
		}
		m, err := t.member(ids[0])
		if err != nil || m.Status == ceased {
			return err
		}
		session, err = t.session(m.ID, nil, MemberSession)
		return err
	})
	return
}

// Who dice chi è collegato con questa sessione. Actor:Socio è un Socio non cessato.
func (l *Library) Who(session string) (by By, ok bool, err error) {
	err = l.atomically(By{}, func(t *tx) error {
		list, err := rows(t, func(r *sql.Rows, b *By) error {
			var member sql.NullInt64
			var status sql.NullString
			err := r.Scan(&b.Name, &b.Label, &member, &status)
			b.Member = member.Int64
			if status.String == ceased {
				b.Label = ""
			}
			return err
		}, `SELECT COALESCE(member.name, librarian.name), COALESCE(member.card, librarian.name), member.id, member.status
			FROM session LEFT JOIN member ON member.id = member_id LEFT JOIN librarian ON librarian.id = librarian_id
			WHERE session.hash = ? AND expires_at > ?`, digest(session), t.now.Unix())
		if err == nil && len(list) == 1 && list[0].Label != "" {
			by, ok = list[0], true
		}
		return err
	})
	return
}

// Leave chiude la sessione.
func (l *Library) Leave(session string) error {
	_, err := l.db.Exec("DELETE FROM session WHERE hash = ?", digest(session))
	return err
}

// NewServiceKey crea (o rifà) la chiave di un sistema autorizzato a Disponibilità libro (D-08).
func (l *Library) NewServiceKey(name string) (string, error) {
	key := secret()
	_, err := l.db.Exec("INSERT INTO service_key (name, hash) VALUES (?, ?) ON CONFLICT (name) DO UPDATE SET hash = excluded.hash", name, digest(key))
	return key, err
}

// ServiceAllowed dice se la chiave è di un sistema autorizzato.
func (l *Library) ServiceAllowed(key string) (ok bool, err error) {
	err = l.atomically(By{}, func(t *tx) error {
		n, err := t.count("SELECT COUNT(*) FROM service_key WHERE hash = ?", digest(key))
		ok = n > 0
		return err
	})
	return
}
