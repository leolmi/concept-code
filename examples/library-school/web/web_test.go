package web

// Le pagine dall'esterno, con richieste HTTP: accesso, schermate, servizio; e i testi ostili (contati a parte).

import (
	"fmt"
	"html"
	"io"
	"net/http"
	"net/http/cookiejar"
	"net/http/httptest"
	"net/url"
	"path/filepath"
	"regexp"
	"slices"
	"strings"
	"testing"
	"time"

	"library-school/library"
)

type site struct {
	*testing.T
	address string
	library *library.Library
	now     time.Time
	inbox   []library.Message
}

type browser struct {
	*site
	http.Client
}

func open(t *testing.T) *site {
	l, err := library.Open(filepath.Join(t.TempDir(), "biblioteca.db"))
	if err != nil {
		t.Fatal(err)
	}
	s := &site{T: t, library: l, now: time.Date(2026, 3, 10, 12, 0, 0, 0, library.Rome)}
	l.Now = func() time.Time { return s.now }
	server := &Server{Library: l, Wake: func() {}}
	h := httptest.NewServer(server.Handler())
	s.address, server.Base = h.URL, h.URL
	t.Cleanup(func() { h.Close(); l.Close() })
	return s
}

func (s *site) browser() *browser {
	jar, _ := cookiejar.New(nil)
	return &browser{s, http.Client{Jar: jar}}
}

func (s *site) mail() {
	if err := s.library.Deliver(func(m library.Message) (library.Outcome, error) {
		s.inbox = append(s.inbox, m)
		return library.Sent, nil
	}); err != nil {
		s.Fatal(err)
	}
}

func (b *browser) read(r *http.Response, err error) (int, string) {
	b.Helper()
	if err != nil {
		b.Fatal(err)
	}
	defer r.Body.Close()
	text, _ := io.ReadAll(r.Body)
	return r.StatusCode, string(text)
}
func (b *browser) see(path string) (int, string) { b.Helper(); return b.read(b.Get(b.address + path)) }
func (b *browser) send(path string, pairs ...string) (int, string) {
	b.Helper()
	form := url.Values{}
	for i := 0; i < len(pairs); i += 2 {
		form.Set(pairs[i], pairs[i+1])
	}
	return b.read(b.PostForm(b.address+path, form))
}

func (b *browser) enterStaff() {
	b.Helper()
	password, err := b.library.SetLibrarian("Bruna")
	if err != nil {
		b.Fatal(err)
	}
	if status, _ := b.send("/entra-bibliotecario", "name", "Bruna", "password", password); status != 200 {
		b.Fatal("non è entrata")
	}
}

func (b *browser) enterMember(address string) string {
	b.Helper()
	b.send("/collegamento", "email", address)
	b.mail()
	if len(b.inbox) == 0 {
		return ""
	}
	key := regexp.MustCompile(`k=([0-9a-f]+)`).FindStringSubmatch(b.inbox[len(b.inbox)-1].Body)[1]
	_, text := b.send("/entra", "k", key)
	return text
}

func has(t *testing.T, text string, wanted ...string) {
	t.Helper()
	for _, w := range wanted {
		if !strings.Contains(text, w) {
			t.Fatalf("manca %q in:\n%s", w, text)
		}
	}
}

var paths = []string{"/", "/soci", "/socio/1", "/restituzione", "/catalogo", "/libro/1", "/prestiti-scaduti"}
var actions = []string{"/iscrivi-socio", "/aggiungi-libro", "/sospendi-socio", "/riattiva-socio", "/cessa-socio", "/manda-in-riparazione",
	"/rientro-da-riparazione", "/dismetti-copia", "/aggiungi-copia", "/presta-copia/1", "/restituisci-copia"}

func TestPagine(t *testing.T) {
	t.Run("senza accesso si vede solo l'accesso", func(t *testing.T) {
		b := open(t).browser()
		for _, p := range paths {
			if status, text := b.see(p); status != 401 || !strings.Contains(text, "Mandami il collegamento") {
				t.Fatal(p, status)
			}
		}
		for _, p := range actions {
			if status, _ := b.send(p); status != 401 {
				t.Fatal(p, status)
			}
		}
	})
	t.Run("password sbagliata, e pausa dopo 5 tentativi", func(t *testing.T) {
		b := open(t).browser()
		for i := range 6 {
			status, text := b.send("/entra-bibliotecario", "name", "Bruna", "password", "x")
			if status != 409 || strings.Contains(text, "Troppi tentativi") != (i == 5) {
				t.Fatal(i, status, text)
			}
		}
	})
	t.Run("il giro di un prestito, dalle schermate del Bibliotecario a quella del Socio", func(t *testing.T) {
		s := open(t)
		b := s.browser()
		b.enterStaff()
		status, text := b.send("/iscrivi-socio", "name", "Mario", "surname", "Rossi", "email", "mario")
		if status != 409 {
			t.Fatal(status)
		}
		has(t, text, "Scrivi un indirizzo email valido.", `value="Rossi"`, "<details class=\"create\" open>")
		_, text = b.send("/iscrivi-socio", "name", "Mario", "surname", "Rossi", "email", "mario@example.org", "phone", "")
		has(t, text, "<h1>Mario Rossi</h1>", "T-00001", "attivo", "Il socio non è sospeso.", "Nessun prestito attivo.")
		_, text = b.send("/aggiungi-libro", "isbn", "88-452-0001-9", "title", "Il nome della rosa", "authors", "Umberto Eco\r\n\r\nAltro Autore\r\n", "year", "1980", "genre", "romanzo")
		has(t, text, "<h1>Il nome della rosa</h1>", "Umberto Eco, Altro Autore", "1980", "88-452-0001-9", "Nessuna copia.")
		_, text = b.send("/aggiungi-copia", "book", "1", "back", "/libro/1")
		has(t, text, "C-001", "disponibile", "La copia non è in riparazione.")
		_, text = b.see("/socio/1?q=rosa")
		has(t, text, `action="/presta-copia/1"`)
		_, text = b.send("/presta-copia/1", "copy", "1", "back", "/socio/1", "q", "rosa")
		has(t, text, "09/04/2026", "in prestito", "La copia non è disponibile.", `value="rosa"`)
		_, text = b.send("/cessa-socio", "member", "1", "back", "/socio/1")
		has(t, text, "Il socio ha ancora prestiti da restituire.")

		m := s.browser()
		has(t, m.enterMember("mario@example.org"), "<h1>I miei prestiti</h1>", "Il nome della rosa", "09/04/2026", `<body class="member">`)
		_, text = m.see("/catalogo?q=eco")
		has(t, text, "Il nome della rosa")
		if strings.Contains(text, "Aggiungi libro") || strings.Contains(text, "/libro/") {
			t.Fatal("un Socio vede azioni del Bibliotecario")
		}
		for _, p := range paths {
			if status, _ := m.see(p); (status == 200) != (p == "/" || p == "/catalogo") {
				t.Fatal(p, status)
			}
		}
		for _, p := range actions {
			if status, _ := m.send(p, "member", "1", "copy", "1", "loan", "1", "book", "1"); status != 404 {
				t.Fatal(p, status)
			}
		}

		s.now = s.now.AddDate(0, 0, 33)
		b.enterStaff()
		_, text = b.see("/")
		has(t, text, "<h1>Prestiti scaduti: 1</h1>", `href="/soci"`, `href="/restituzione"`)
		_, text = b.see("/prestiti-scaduti")
		has(t, text, "Mario Rossi", ">3</td>")
		has(t, m.enterMember("mario@example.org"), `<span class="late">scaduto</span>`)
		_, text = b.see("/restituzione?q=c-001")
		has(t, text, "Mario Rossi", `action="/restituisci-copia"`)
		_, text = b.send("/restituisci-copia", "loan", "1", "back", "/restituzione", "q", "c-001")
		has(t, text, "Multa: 1,50 €", "disponibile")
		_, text = b.see("/restituzione")
		if strings.Contains(text, "Multa") {
			t.Fatal("l'esito si vede due volte")
		}
		b.send("/esci")
		if status, _ := b.see("/"); status != 401 {
			t.Fatal("ancora collegata")
		}
	})
	t.Run("un altro sito non può far eseguire azioni, né farsi raggiungere", func(t *testing.T) {
		s := open(t)
		b := s.browser()
		b.enterStaff()
		r, _ := http.NewRequest("POST", s.address+"/sospendi-socio", strings.NewReader("member=1"))
		r.Header.Set("Content-Type", "application/x-www-form-urlencoded")
		r.Header.Set("Origin", "http://altro.example")
		if status, _ := b.read(b.Do(r)); status != 403 {
			t.Fatal(status)
		}
		b.CheckRedirect = func(*http.Request, []*http.Request) error { return http.ErrUseLastResponse }
		for _, back := range []string{"//altro.example", "https://altro.example", `/\altro.example`, ""} {
			res, err := b.PostForm(s.address+"/sospendi-socio", url.Values{"member": {"9"}, "back": {back}})
			if err != nil {
				t.Fatal(err)
			}
			res.Body.Close()
			to, _ := url.Parse(res.Header.Get("Location"))
			if to.Host != "" || !strings.HasPrefix(to.Path, "/") || strings.HasPrefix(res.Header.Get("Location"), "//") {
				t.Fatalf("%q porta a %q", back, res.Header.Get("Location"))
			}
		}
	})
	t.Run("Disponibilità libro solo con una chiave", func(t *testing.T) {
		s := open(t)
		key, err := s.library.NewServiceKey("comune")
		if err != nil {
			t.Fatal(err)
		}
		staff := library.By{Name: "Bruna", Label: "Bruna"}
		id, _ := s.library.AddBook(staff, library.NewBook{ISBN: "9788845200014", Title: "x", Authors: []string{"y"}, Genre: "altro"})
		s.library.AddCopy(staff, id)
		ask := func(key, isbn string) string {
			r, _ := http.NewRequest("GET", s.address+"/api/availability?isbn="+isbn, nil)
			r.Header.Set("Authorization", "Bearer "+key)
			status, text := s.browser().read(http.DefaultClient.Do(r))
			return fmt.Sprint(status, strings.TrimSpace(text))
		}
		for got, want := range map[string]string{
			ask(key, "9788845200014"): `200{"available":1}`, ask(key, "9788804000013"): `200{"available":"sconosciuto"}`, ask("altra", "9788845200014"): `401{}`,
			ask(key, "abc"): `409{"refused":"Scrivi un codice ISBN valido, di 10 o 13 cifre."}`,
		} {
			if strings.ReplaceAll(got, " {", "{") != want {
				t.Fatal(got, want)
			}
		}
	})
}

// ---------------------------------------------------------------- testi ostili (linguaggio §6.1)

// Punti in cui un testo potrebbe essere interpretato: l'archivio (SQL), le pagine (HTML, attributi, indirizzi), la Posta.
var hostile = []string{
	`<script>alert(1)</script>`, `<img src=x onerror=alert(1)>`, `"><b>Anna</b>`, `&lt;b&gt;Anna&amp;`, `'); DROP TABLE member; --`,
	`' OR '1'='1`, `%_? :id $1 @x`, `{Nome} {{.By}} {{template "top"}} ${alert(1)} $&`, `</textarea></title><svg onload=alert(1)>`, `=1+1`, `javascript:alert(1)`,
}

var tags = regexp.MustCompile(`<[a-zA-Z/!][^>]*>`)

// shown è il testo che il browser mostra; skeleton la marcatura, che non deve cambiare con i dati.
func shown(page string) string { return html.UnescapeString(tags.ReplaceAllString(page, "\x00")) }
func skeleton(page string) string {
	var names []string
	for _, tag := range tags.FindAllString(page, -1) {
		tag = regexp.MustCompile(`"[^"]*"`).ReplaceAllString(tag, `""`)
		names = append(names, regexp.MustCompile(`^</?[a-zA-Z!]+(?: |>)|\s[a-z-]+=`).FindAllString(tag, -1)...)
	}
	return strings.Join(names, "")
}

func TestTestiOstili(t *testing.T) {
	s := open(t)
	b := s.browser()
	b.enterStaff()
	// La stessa sequenza con un testo innocuo dà la marcatura attesa di ogni pagina.
	expected := map[string]string{}
	for i, text := range append([]string{"innocuo"}, hostile...) {
		t.Run(text, func(t *testing.T) {
			id := fmt.Sprint(i + 1)
			q := url.QueryEscape(text)
			check := func(name, page string, times int) {
				t.Helper()
				if n := strings.Count(shown(page), text); n < times {
					t.Fatalf("%s: il testo si vede %d volte, attese %d:\n%s", name, n, times, page)
				}
				if i == 0 {
					expected[name] = skeleton(page)
				} else if skeleton(page) != expected[name] {
					t.Fatalf("%s: la marcatura è cambiata:\n%s", name, page)
				}
			}
			see := func(path string) string { _, p := b.see(path); return p }

			// Un modulo rifiutato ripropone ciò che si era scritto, anche negli attributi e nell'area di testo.
			_, page := b.send("/aggiungi-libro", "isbn", text, "title", text, "authors", text, "year", text, "genre", text)
			has(t, page, "Scrivi un codice ISBN valido, di 10 o 13 cifre.")
			if got := regexp.MustCompile(`name="title"[^>]*value="([^"]*)"`).FindStringSubmatch(page); got == nil || html.UnescapeString(got[1]) != text {
				t.Fatalf("valore riproposto: %q", got)
			}
			if got := regexp.MustCompile(`(?s)<textarea[^>]*>\n(.*?)</textarea>`).FindStringSubmatch(page); got == nil || html.UnescapeString(got[1]) != text {
				t.Fatalf("area riproposta: %q", got)
			}

			address := fmt.Sprintf("ospite%d@example.org", i)
			_, page = b.send("/iscrivi-socio", "name", text, "surname", text, "email", address, "phone", "")
			check("Scheda socio", page, 1)
			_, page = b.send("/aggiungi-libro", "isbn", isbn(i), "title", text, "authors", text+"\n"+text, "genre", "altro")
			check("Scheda libro", page, 3)
			b.send("/aggiungi-copia", "book", id)
			_, page = b.send("/presta-copia/"+id, "copy", id, "back", "/socio/"+id, "q", text)
			check("Scheda socio con prestito", page, 4)
			check("Elenco soci", see("/soci?q="+q), 2)
			check("Catalogo", see("/catalogo?q="+q), 3)
			check("Restituzione", see("/restituzione?q="+q), 3)

			m := s.browser()
			page = m.enterMember(address)
			check("I miei prestiti", page, 2)

			// Posta: il promemoria riporta i valori com'è scritto.
			s.inbox = nil
			today := s.now
			s.now = s.now.AddDate(0, 0, 27)
			if err := s.library.Remind(); err != nil {
				t.Fatal(err)
			}
			s.mail()
			want := "Ciao " + text + ", ti ricordiamo di restituire «" + text + "»\nentro il " + today.AddDate(0, 0, 30).Format("02/01/2006") + "."
			if len(s.inbox) != 1 || s.inbox[0].Body != want {
				t.Fatalf("%+v", s.inbox)
			}
			s.now = today.AddDate(0, 0, 31)
			b.enterStaff()
			check("Prestiti scaduti", see("/prestiti-scaduti"), 2)
			_, page = b.send("/restituisci-copia", "loan", id, "back", "/restituzione")
			has(t, page, "Multa: 0,50 €")

			// Dove non ci va un testo libero.
			for _, p := range slices.Concat(actions, []string{"/presta-copia/" + url.PathEscape(text)}) {
				if status, page := b.send(p, "member", text, "copy", text, "loan", text, "book", text, "back", "/", "email", text, "name", "a", "surname", "b"); status != 200 && status != 409 || strings.Contains(page, "T-00099") {
					t.Fatal(p, status)
				}
			}
			for _, p := range []string{"/socio/", "/libro/"} {
				if status, _ := b.see(p + url.PathEscape(text)); status != 409 && status != 404 {
					t.Fatal(p, status)
				}
			}
			m.send("/collegamento", "email", text)
			if status, _ := s.browser().send("/entra", "k", text); status != 409 {
				t.Fatal(status)
			}
		})
	}
	staff := library.By{Name: "Bruna", Label: "Bruna"}
	if p, err := s.library.Members(staff, "", 1); err != nil || len(p.Rows) != len(hostile)+1 {
		t.Fatal(len(p.Rows), err)
	}
}

func isbn(n int) string {
	body, sum := fmt.Sprintf("978%09d", n), 0
	for i, c := range body {
		sum += int(c-'0') * (1 + 2*(i%2))
	}
	return fmt.Sprint(body, (10-sum%10)%10)
}
