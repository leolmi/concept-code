// Biblioteca 1.2, release per una biblioteca scolastica: un solo eseguibile (D-01).
package main

import (
	"encoding/json"
	"errors"
	"fmt"
	"io/fs"
	"log"
	"net/http"
	"os"
	"os/signal"
	"path/filepath"
	"strings"
	"time"

	"library-school/library"
	"library-school/mail"
	"library-school/web"
)

const version = "1.2.0"

const usage = `Biblioteca ` + version + `

  biblioteca                          avvia il servizio
  biblioteca librarian <nome>         crea un Bibliotecario, o ne rifà la password
  biblioteca remove-librarian <nome>  toglie l'accesso a un Bibliotecario
  biblioteca service-key <nome>       crea la chiave di un sistema autorizzato a Disponibilità libro
  biblioteca journal                  mostra le azioni registrate su Prestiti e Copie
  biblioteca undeliverable            mostra i messaggi non recapitabili
`

// config è biblioteca.json, accanto all'eseguibile; i percorsi relativi partono da lì.
type config struct {
	Listen  string       `json:"listen"`  // dove ascolta il servizio
	Address string       `json:"address"` // l'indirizzo con cui i Soci lo raggiungono
	Data    string       `json:"data"`
	Backups string       `json:"backups"` // meglio se su un altro disco (D-07)
	Mailbox mail.Mailbox `json:"mailbox"`
}

func load(folder string) (config, error) {
	c := config{Listen: ":8080", Address: "http://localhost:8080", Data: "data/biblioteca.db", Backups: "data/copie", Mailbox: mail.Mailbox{Port: 465}}
	file := filepath.Join(folder, "biblioteca.json")
	text, err := os.ReadFile(file)
	if errors.Is(err, fs.ErrNotExist) {
		text, _ = json.MarshalIndent(c, "", "  ")
		log.Printf("creato %s: da completare con l'indirizzo e la casella email", file)
		err = os.WriteFile(file, append(text, '\n'), 0o600)
	} else if err == nil {
		err = json.Unmarshal(text, &c)
	}
	if err != nil {
		return c, fmt.Errorf("%s: %w", file, err)
	}
	c.Address = strings.TrimRight(c.Address, "/")
	for _, p := range []*string{&c.Data, &c.Backups} {
		if !filepath.IsAbs(*p) {
			*p = filepath.Join(folder, *p)
		}
	}
	return c, os.MkdirAll(filepath.Dir(c.Data), 0o700)
}

func main() {
	if err := run(os.Args[1:]); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}

func run(args []string) error {
	command := ""
	if len(args) > 0 {
		command = args[0]
	}
	named := command == "librarian" || command == "remove-librarian" || command == "service-key"
	if !(command == "" || named && len(args) == 2 || (command == "journal" || command == "undeliverable") && len(args) == 1) {
		return errors.New(usage)
	}
	folder := os.Getenv("LIBRARY_HOME")
	if folder == "" {
		exe, err := os.Executable()
		if err != nil {
			return err
		}
		folder = filepath.Dir(exe)
	}
	c, err := load(folder)
	if err != nil {
		return err
	}
	l, err := library.Open(c.Data)
	if err != nil {
		return err
	}
	defer l.Close()

	switch command {
	case "":
		return serve(c, l)
	case "librarian":
		password, err := l.SetLibrarian(args[1])
		if err != nil {
			return err
		}
		fmt.Printf("Password di %s (non si vedrà più): %s\n", args[1], password)
	case "remove-librarian":
		removed, err := l.RemoveLibrarian(args[1])
		if err != nil {
			return err
		}
		if !removed {
			return fmt.Errorf("Bibliotecario non trovato: %s", args[1])
		}
	case "service-key":
		key, err := l.NewServiceKey(args[1])
		if err != nil {
			return err
		}
		fmt.Printf("Chiave di %s (non si vedrà più): %s\n", args[1], key)
	case "journal":
		list, err := l.Journal()
		for _, j := range list {
			fmt.Printf("%s  %q  %s  %q\n", j.At, j.Who, j.Action, j.Subject)
		}
		return err
	case "undeliverable":
		list, err := l.Undelivered()
		for _, m := range list {
			fmt.Printf("%q  %q\n", m.To, m.Subject)
		}
		return err
	}
	return nil
}

func serve(c config, l *library.Library) error {
	wake := make(chan struct{}, 1)
	server := &web.Server{Library: l, Base: c.Address, Wake: func() {
		select {
		case wake <- struct{}{}:
		default:
		}
	}}
	go work(c, l, wake)

	h := &http.Server{Addr: c.Listen, Handler: server.Handler(), ReadTimeout: 30 * time.Second, WriteTimeout: time.Minute, IdleTimeout: 2 * time.Minute}
	stop := make(chan os.Signal, 1)
	signal.Notify(stop, os.Interrupt)
	go func() { <-stop; h.Close() }()
	log.Printf("Biblioteca %s: %s  (Ctrl+C per chiudere)", version, c.Address)
	if err := h.ListenAndServe(); !errors.Is(err, http.ErrServerClosed) {
		return err
	}
	return nil
}

// work è il lavoro a tempo: promemoria (D-06), Posta (D-05) e copia di sicurezza (D-07).
func work(c config, l *library.Library, wake <-chan struct{}) {
	report := func(what string, err error) {
		if err != nil {
			log.Printf("%s: %v", what, err)
		}
	}
	for tick := time.Tick(30 * time.Second); ; {
		report("Promemoria", l.Remind())
		report("Posta", l.Deliver(c.Mailbox.Send))
		if l.Now().In(library.Rome).Hour() >= 2 {
			report("Copia di sicurezza", l.Backup(c.Backups, 30))
		}
		select {
		case <-tick:
		case <-wake:
		}
	}
}
