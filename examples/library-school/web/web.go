// Package web sono le schermate (Module:Interazione) nel layout "Classico", preparate dal server (D-03),
// l'accesso (D-04) e il servizio Disponibilità libro (D-08).
package web

import (
	"bytes"
	"embed"
	"encoding/json"
	"errors"
	"html/template"
	"log"
	"net/http"
	"net/url"
	"strconv"
	"strings"
	"sync"
	"time"

	"library-school/library"
)

//go:embed templates static
var files embed.FS

const cookieName = "biblioteca"

type action struct {
	Page                             *page
	Label, Action, Field, Of, Cannot string
	ID                               int64
	Main                             bool
}

var templates = template.Must(template.New("").Funcs(template.FuncMap{
	"genres": func() []string { return library.Genres },
	"join":   func(s []string) string { return strings.Join(s, ", ") },
	"action": func(p *page, label, to, field string, id int64, of, cannot string, main bool) action {
		return action{p, label, to, field, of, cannot, id, main}
	},
}).ParseFS(files, "templates/pages.html"))

// page è ciò che una pagina mostra.
type page struct {
	By                  library.By
	Title, Path         string
	Data                any
	Refused, Fine       string // esito dell'azione appena eseguita
	Search, SearchLabel string
	SearchRefused       string
	Searched            bool
	Previous, Next      int
	Form                url.Values // ciò che si era scritto, se il modulo è rifiutato
	FormRefused         string
}

// outcome è l'esito di un'azione, da mostrare una volta nella pagina che segue.
type outcome struct{ refused, fine string }

// Server risponde alle richieste.
type Server struct {
	Library *library.Library
	Base    string // indirizzo con cui i Soci raggiungono il servizio
	Wake    func() // c'è un messaggio da inviare

	mutex    sync.Mutex
	outcomes map[string]outcome     // per sessione
	failures map[string][]time.Time // password sbagliate, per nome
}

type screen func(*http.Request, *page) (name string, err error)

// Handler dà tutte le pagine.
func (s *Server) Handler() http.Handler {
	s.outcomes, s.failures = map[string]outcome{}, map[string][]time.Time{}
	m := http.NewServeMux()
	m.Handle("GET /static/", http.FileServerFS(files))
	m.HandleFunc("GET /api/availability", s.availability)

	m.HandleFunc("GET /{$}", s.show(s.home))
	m.HandleFunc("GET /soci", s.show(s.members))
	m.HandleFunc("GET /socio/{id}", s.show(s.member))
	m.HandleFunc("GET /restituzione", s.show(s.giveBack))
	m.HandleFunc("GET /catalogo", s.show(s.catalogue))
	m.HandleFunc("GET /libro/{id}", s.show(s.book))
	m.HandleFunc("GET /prestiti-scaduti", s.show(s.overdue))

	l := s.Library
	m.HandleFunc("POST /iscrivi-socio", s.create("/socio/", s.members, func(by library.By, f url.Values) (int64, error) {
		x, err := l.Enrol(by, library.NewMember{Name: f.Get("name"), Surname: f.Get("surname"), Email: f.Get("email"), Phone: f.Get("phone")})
		return x.ID, err
	}))
	m.HandleFunc("POST /aggiungi-libro", s.create("/libro/", s.catalogue, func(by library.By, f url.Values) (int64, error) {
		lines := strings.Split(strings.ReplaceAll(f.Get("authors"), "\r\n", "\n"), "\n")
		return l.AddBook(by, library.NewBook{ISBN: f.Get("isbn"), Title: f.Get("title"), Authors: lines, Year: f.Get("year"), Genre: f.Get("genre")})
	}))
	simple := func(path, field string, run func(library.By, int64) error) {
		m.HandleFunc("POST "+path, s.act(field, func(by library.By, _ *http.Request, id int64) (string, error) { return "", run(by, id) }))
	}
	simple("/sospendi-socio", "member", l.Suspend)
	simple("/riattiva-socio", "member", l.Reactivate)
	simple("/cessa-socio", "member", l.Cease)
	simple("/manda-in-riparazione", "copy", l.Repair)
	simple("/rientro-da-riparazione", "copy", l.EndRepair)
	simple("/dismetti-copia", "copy", l.Dismiss)
	simple("/aggiungi-copia", "book", func(by library.By, id int64) error { _, err := l.AddCopy(by, id); return err })
	m.HandleFunc("POST /presta-copia/{id}", s.act("copy", func(by library.By, r *http.Request, id int64) (string, error) {
		_, err := l.Lend(by, number(r.PathValue("id")), id)
		return "", err
	}))
	m.HandleFunc("POST /restituisci-copia", s.act("loan", func(by library.By, _ *http.Request, id int64) (string, error) {
		fine, err := l.GiveBack(by, id)
		return fine.String(), err
	}))

	m.HandleFunc("GET /entra", func(w http.ResponseWriter, r *http.Request) {
		s.render(w, http.StatusOK, "access", &page{Title: "Biblioteca", Data: access{Key: r.URL.Query().Get("k")}})
	})
	m.HandleFunc("POST /entra", s.enterMember)
	m.HandleFunc("POST /entra-bibliotecario", s.enterStaff)
	m.HandleFunc("POST /collegamento", s.sendLink)
	m.HandleFunc("POST /esci", func(w http.ResponseWriter, r *http.Request) {
		if err := l.Leave(session(r)); err != nil {
			s.broken(w, err)
			return
		}
		s.setCookie(w, "", -1)
		http.Redirect(w, r, "/", http.StatusSeeOther)
	})

	// Un altro sito non può far eseguire azioni a chi è collegato.
	guarded := http.NewCrossOriginProtection().Handler(m)
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		h := w.Header()
		h.Set("Content-Security-Policy", "default-src 'none'; script-src 'self'; style-src 'self'; img-src data:; base-uri 'none'; form-action 'self'; frame-ancestors 'none'")
		h.Set("X-Content-Type-Options", "nosniff")
		h.Set("Referrer-Policy", "same-origin")
		if !strings.HasPrefix(r.URL.Path, "/static/") {
			h.Set("Cache-Control", "no-store")
		}
		r.Body = http.MaxBytesReader(w, r.Body, 100_000)
		guarded.ServeHTTP(w, r)
	})
}

func number(s string) int64 {
	n, _ := strconv.ParseInt(s, 10, 64)
	return n
}

// ---------------------------------------------------------------- pagine

func (s *Server) render(w http.ResponseWriter, status int, name string, p *page) {
	if p.Form == nil {
		p.Form = url.Values{}
	}
	var b bytes.Buffer
	if err := templates.ExecuteTemplate(&b, name, p); err != nil {
		s.broken(w, err)
		return
	}
	w.Header().Set("Content-Type", "text/html; charset=utf-8")
	w.WriteHeader(status)
	w.Write(b.Bytes())
}

func (s *Server) broken(w http.ResponseWriter, err error) {
	log.Print(err)
	http.Error(w, "Qualcosa non ha funzionato: riprova.", http.StatusInternalServerError)
}

func session(r *http.Request) string {
	if c, err := r.Cookie(cookieName); err == nil {
		return c.Value
	}
	return ""
}

func (s *Server) setCookie(w http.ResponseWriter, value string, age int) {
	http.SetCookie(w, &http.Cookie{Name: cookieName, Value: value, Path: "/", MaxAge: age, HttpOnly: true,
		SameSite: http.SameSiteStrictMode, Secure: strings.HasPrefix(s.Base, "https:")})
}

// who dice chi esegue; se nessuno è collegato mostra l'accesso.
func (s *Server) who(w http.ResponseWriter, r *http.Request) (library.By, bool) {
	by, ok, err := s.Library.Who(session(r))
	if err != nil {
		s.broken(w, err)
	} else if !ok {
		s.render(w, http.StatusUnauthorized, "access", &page{Title: "Biblioteca", Data: access{}})
	}
	return by, ok && err == nil
}

// answer mostra una schermata, o il motivo per cui non si può.
func (s *Server) answer(w http.ResponseWriter, r *http.Request, p *page, show screen) {
	name, err := show(r, p)
	status := http.StatusOK
	var refused *library.Refused
	switch {
	case errors.Is(err, library.ErrNotAllowed):
		http.NotFound(w, r)
		return
	case errors.As(err, &refused):
		p.Title, p.Refused, name, status = "Biblioteca", refused.Message, "message", http.StatusConflict
	case err != nil:
		s.broken(w, err)
		return
	case p.FormRefused != "":
		status = http.StatusConflict
	}
	s.render(w, status, name, p)
}

func (s *Server) show(show screen) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		by, ok := s.who(w, r)
		if !ok {
			return
		}
		s.mutex.Lock()
		o := s.outcomes[session(r)]
		delete(s.outcomes, session(r))
		s.mutex.Unlock()
		s.answer(w, r, &page{By: by, Path: r.URL.Path, Refused: o.refused, Fine: o.fine, Search: r.URL.Query().Get("q")}, show)
	}
}

// create esegue un'azione di creazione e va alla scheda di ciò che ha creato; se è rifiutata, rimostra il modulo.
func (s *Server) create(sheet string, back screen, run func(library.By, url.Values) (int64, error)) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		by, ok := s.who(w, r)
		if !ok {
			return
		}
		if err := r.ParseForm(); err != nil {
			http.Error(w, "", http.StatusBadRequest)
			return
		}
		id, err := run(by, r.PostForm)
		var refused *library.Refused
		switch {
		case err == nil:
			http.Redirect(w, r, sheet+strconv.FormatInt(id, 10), http.StatusSeeOther)
		case errors.As(err, &refused):
			path := map[string]string{"/socio/": "/soci", "/libro/": "/catalogo"}[sheet]
			s.answer(w, r, &page{By: by, Path: path, Form: r.PostForm, FormRefused: refused.Message}, back)
		default:
			s.answer(w, r, &page{By: by}, func(*http.Request, *page) (string, error) { return "", err })
		}
	}
}

// act esegue un'azione su un elemento e torna alla schermata da cui è partita, che mostra l'esito.
func (s *Server) act(field string, run func(library.By, *http.Request, int64) (string, error)) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		by, ok := s.who(w, r)
		if !ok {
			return
		}
		fine, err := run(by, r, number(r.PostFormValue(field)))
		o := outcome{fine: fine}
		var refused *library.Refused
		if errors.As(err, &refused) {
			o = outcome{refused: refused.Message}
		} else if err != nil {
			s.answer(w, r, &page{By: by}, func(*http.Request, *page) (string, error) { return "", err })
			return
		}
		s.mutex.Lock()
		s.outcomes[session(r)] = o
		s.mutex.Unlock()
		back := url.URL{Path: "/" + strings.TrimLeft(r.PostFormValue("back"), "/\\")} // sempre una pagina di qui
		if q := r.PostFormValue("q"); q != "" {
			back.RawQuery = url.Values{"q": {q}}.Encode()
		}
		http.Redirect(w, r, back.String(), http.StatusSeeOther)
	}
}

// ---------------------------------------------------------------- schermate

func pageNumber(r *http.Request) int {
	return int(max(1, min(number(r.URL.Query().Get("p")), 1_000_000)))
}

func turn[T any](p *page, list library.Page[T]) {
	p.Data = list
	p.Previous = list.Number - 1
	if list.More {
		p.Next = list.Number + 1
	}
}

// searching: una ricerca rifiutata si dice accanto alla ricerca, e la schermata resta.
func searching(p *page, err error) error {
	var refused *library.Refused
	if errors.As(err, &refused) {
		p.SearchRefused = refused.Message
		return nil
	}
	return err
}

// Screen:Banco e Screen:I miei prestiti, le schermate iniziali.
func (s *Server) home(r *http.Request, p *page) (name string, err error) {
	if p.By.Staff() {
		p.Title = "Banco"
		p.Data, err = s.Library.OverdueCount(p.By)
		return "desk", err
	}
	p.Title = "I miei prestiti"
	p.Data, err = s.Library.MyLoans(p.By)
	return "my-loans", err
}

func (s *Server) members(r *http.Request, p *page) (string, error) {
	p.Title, p.SearchLabel = "Elenco soci", "Cognome o numero di tessera"
	list, err := s.Library.Members(p.By, p.Search, pageNumber(r))
	turn(p, list)
	return "members", searching(p, err)
}

type memberData struct {
	Sheet library.MemberSheet
	Found library.Page[library.FoundCopy]
}

func (s *Server) member(r *http.Request, p *page) (string, error) {
	p.SearchLabel = "Codice inventario o titolo"
	id := number(r.PathValue("id"))
	sheet, err := s.Library.MemberSheet(p.By, id)
	if err != nil {
		return "", err
	}
	p.Title = sheet.FullName()
	data := memberData{Sheet: sheet}
	if r.URL.Query().Has("q") {
		data.Found, err = s.Library.Copies(p.By, p.Search, pageNumber(r), id)
		p.Searched = err == nil
		turn(p, data.Found)
	}
	p.Data = data
	return "member", searching(p, err)
}

func (s *Server) giveBack(r *http.Request, p *page) (name string, err error) {
	p.Title, p.SearchLabel = "Restituzione", "Codice inventario o titolo"
	if !p.By.Staff() {
		return "", library.ErrNotAllowed
	}
	if r.URL.Query().Has("q") {
		var list library.Page[library.FoundCopy]
		list, err = s.Library.Copies(p.By, p.Search, pageNumber(r), 0)
		p.Searched = err == nil
		turn(p, list)
	}
	return "return", searching(p, err)
}

func (s *Server) catalogue(r *http.Request, p *page) (string, error) {
	p.Title, p.SearchLabel = "Catalogo", "Titolo o autore"
	list, err := s.Library.Catalogue(p.By, p.Search, pageNumber(r))
	turn(p, list)
	return "catalogue", searching(p, err)
}

func (s *Server) book(r *http.Request, p *page) (string, error) {
	sheet, err := s.Library.BookSheet(p.By, number(r.PathValue("id")))
	p.Title, p.Data = sheet.Title, sheet
	return "book", err
}

func (s *Server) overdue(r *http.Request, p *page) (string, error) {
	p.Title = "Prestiti scaduti"
	list, err := s.Library.Overdue(p.By, pageNumber(r))
	turn(p, list)
	return "overdue", err
}

// ---------------------------------------------------------------- accesso (D-04)

type access struct {
	Sent bool
	Key  string
}

const (
	maxFailures = 5
	pause       = time.Minute
)

func (s *Server) enterStaff(w http.ResponseWriter, r *http.Request) {
	name := r.PostFormValue("name")
	refuse := func(message string) {
		s.render(w, http.StatusConflict, "access", &page{Title: "Biblioteca", Data: access{}, Form: url.Values{"name": {name}}, FormRefused: message})
	}
	if !s.mayTry(library.Key(name)) {
		refuse("Troppi tentativi: riprova fra un minuto.")
		return
	}
	key, err := s.Library.EnterStaff(name, r.PostFormValue("password"))
	switch {
	case err != nil:
		s.broken(w, err)
	case key == "":
		refuse("Nome o password non corretti.")
	default:
		s.mutex.Lock()
		delete(s.failures, library.Key(name))
		s.mutex.Unlock()
		s.setCookie(w, key, int(library.StaffSession.Seconds()))
		http.Redirect(w, r, "/", http.StatusSeeOther)
	}
}

// mayTry conta il tentativo: al più 5 al minuto per nome.
func (s *Server) mayTry(name string) bool {
	s.mutex.Lock()
	defer s.mutex.Unlock()
	now := s.Library.Now()
	for k, times := range s.failures {
		if now.Sub(times[len(times)-1]) > pause {
			delete(s.failures, k)
		}
	}
	if len(s.failures[name]) >= maxFailures {
		return false
	}
	s.failures[name] = append(s.failures[name], now)
	return true
}

func (s *Server) enterMember(w http.ResponseWriter, r *http.Request) {
	key, err := s.Library.EnterMember(r.PostFormValue("k"))
	if err != nil {
		s.broken(w, err)
		return
	}
	if key == "" {
		s.render(w, http.StatusConflict, "access", &page{Title: "Biblioteca", Refused: "Il collegamento non vale più: chiedine un altro.", Data: access{}})
		return
	}
	s.setCookie(w, key, int(library.MemberSession.Seconds()))
	http.Redirect(w, r, "/", http.StatusSeeOther)
}

func (s *Server) sendLink(w http.ResponseWriter, r *http.Request) {
	if err := s.Library.SendLink(r.PostFormValue("email"), s.Base); err != nil {
		s.broken(w, err)
		return
	}
	s.Wake()
	s.render(w, http.StatusOK, "access", &page{Title: "Biblioteca", Data: access{Sent: true}})
}

// ---------------------------------------------------------------- Service:Disponibilità libro (D-08)

func (s *Server) availability(w http.ResponseWriter, r *http.Request) {
	reply := func(status int, body any) {
		w.Header().Set("Content-Type", "application/json; charset=utf-8")
		w.WriteHeader(status)
		json.NewEncoder(w).Encode(body)
	}
	key, bearer := strings.CutPrefix(r.Header.Get("Authorization"), "Bearer ")
	allowed, err := s.Library.ServiceAllowed(key)
	if err != nil {
		s.broken(w, err)
		return
	}
	if !bearer || !allowed {
		reply(http.StatusUnauthorized, struct{}{})
		return
	}
	n, known, err := s.Library.Availability(r.URL.Query().Get("isbn"))
	var refused *library.Refused
	switch {
	case errors.As(err, &refused):
		reply(http.StatusConflict, map[string]string{"refused": refused.Message})
	case err != nil:
		s.broken(w, err)
	case !known:
		reply(http.StatusOK, map[string]any{"available": "sconosciuto"})
	default:
		reply(http.StatusOK, map[string]any{"available": n})
	}
}
