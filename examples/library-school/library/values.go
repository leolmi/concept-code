// Package library è il programma Biblioteca: regole, azioni, reazione, interrogazioni. Non sa nulla
// delle pagine né della rete.
package library

import (
	"fmt"
	"regexp"
	"strconv"
	"strings"
	"time"
	_ "time/tzdata" // i fusi orari stanno nell'eseguibile
	"unicode"
	"unicode/utf8"
)

// Refused è un'azione rifiutata, con il messaggio da mostrare.
type Refused struct{ Message string }

func (r *Refused) Error() string { return r.Message }

func refuse(message string) error { return &Refused{message} }

// ---------------------------------------------------------------- date (convenzioni "Fuso orario" e "Calendario")

// Rome è il fuso di progetto.
var Rome = func() *time.Location {
	l, err := time.LoadLocation("Europe/Rome")
	if err != nil {
		panic(err)
	}
	return l
}()

const layout = "2006-01-02"

// Date è un giorno come `2026-04-09`: si confronta come testo.
type Date string

func dayOf(t time.Time) Date { return Date(t.In(Rome).Format(layout)) }

func (d Date) utc() time.Time {
	t, _ := time.Parse(layout, string(d))
	return t
}

func (d Date) addDays(n int) Date { return Date(d.utc().AddDate(0, 0, n).Format(layout)) }

// daysTo dà i giorni fino a un'altra data; negativi se viene prima.
func (d Date) daysTo(other Date) int { return int(other.utc().Sub(d.utc()).Hours() / 24) }

// String è la data come si mostra (Garanzie: gg/mm/aaaa).
func (d Date) String() string { return d.utc().Format("02/01/2006") }

// Amount è un importo in centesimi di euro.
type Amount int

func (a Amount) String() string { return fmt.Sprintf("%d,%02d €", a/100, a%100) }

// ---------------------------------------------------------------- confronto e ordinamento dei testi

// accents: per ogni lettera di base, i segni che si combinano con lei e la lettera accentata.
var accents = func() map[rune]map[rune]rune {
	const marks = "\u0300\u0301\u0302\u0303\u0308\u030a\u0327\u030c"
	table := map[rune]string{
		'a': "àáâãäå  ", 'c': "      çč", 'e': "èéê ë  ě", 'i': "ìíî ï   ", 'n': "   ñ   ň", 'o': "òóôõö   ",
		's': "      şš", 'u': "ùúû üů  ", 'y': " ý  ÿ   ", 'z': "       ž",
	}
	out := map[rune]map[rune]rune{}
	for base, line := range table {
		upper := unicode.ToUpper(base)
		out[base], out[upper] = map[rune]rune{}, map[rune]rune{}
		letters := []rune(line)
		for i, mark := range []rune(marks) {
			if letters[i] != ' ' {
				out[base][mark], out[upper][mark] = letters[i], unicode.ToUpper(letters[i])
			}
		}
	}
	return out
}()

var plain = func() map[rune]rune {
	out := map[rune]rune{}
	for base, line := range accents {
		for _, letter := range line {
			out[letter] = base
		}
	}
	return out
}()

// compose uniforma la codifica: una lettera seguita dal suo accento diventa la lettera accentata.
func compose(s string) string {
	out := make([]rune, 0, len(s))
	for _, r := range s {
		if n := len(out); n > 0 {
			if letter, ok := accents[out[n-1]][r]; ok {
				out[n-1] = letter
				continue
			}
		}
		out = append(out, r)
	}
	return string(out)
}

// Key è un testo come si confronta: senza distinguere maiuscole e minuscole.
func Key(s string) string { return strings.ToLower(compose(strings.TrimSpace(s))) }

// sortKey serve all'ordine alfabetico: le lettere accentate stanno con le altre.
func sortKey(s string) string {
	return strings.Map(func(r rune) rune {
		if base, ok := plain[r]; ok {
			return base
		}
		return r
	}, Key(s))
}

// ---------------------------------------------------------------- ingressi

// Testi della release: valori non validi senza messaggio nel programma (elencati in .concept/release.md).
const (
	badName    = "Scrivi il nome, al più 100 caratteri."
	badSurname = "Scrivi il cognome, al più 100 caratteri."
	badEmail   = "Scrivi un indirizzo email valido."
	badPhone   = "Il numero di telefono non è valido."
	badISBN    = "Scrivi un codice ISBN valido, di 10 o 13 cifre."
	badTitle   = "Scrivi il titolo, al più 300 caratteri."
	badAuthors = "Scrivi almeno un autore, al più 200 caratteri ciascuno."
	badYear    = "L'anno di pubblicazione deve essere un numero intero."
	badGenre   = "Scegli il genere."
	badSearch  = "Scrivi il testo di ricerca, al più 200 caratteri."
	noMember   = "Socio non trovato."
	noBook     = "Libro non trovato."
	noCopy     = "Copia non trovata."
	noLoan     = "Prestito non trovato."
)

// optional: un testo su una riga, senza spazi iniziali e finali; vuoto è mancante.
func optional(raw string, max int, message string) (string, error) {
	t := compose(strings.TrimSpace(raw))
	if !utf8.ValidString(raw) || utf8.RuneCountInString(t) > max || strings.ContainsAny(t, "\r\n\u2028\u2029\x00") {
		return "", refuse(message)
	}
	return t, nil
}

func required(raw string, max int, message string) (string, error) {
	t, err := optional(raw, max, message)
	if err == nil && t == "" {
		err = refuse(message)
	}
	return t, err
}

var (
	emailForm  = regexp.MustCompile(`(?i)^[^\s@<>(),;:\\"\[\]\p{Cc}]+@[a-z0-9-]+(\.[a-z0-9-]+)+$`)
	phoneForm  = regexp.MustCompile(`^\+?[\d ()./-]+$`)
	notDigit   = regexp.MustCompile(`\D`)
	isbn10Form = regexp.MustCompile(`^\d{9}[\dX]$`)
	isbn13Form = regexp.MustCompile(`^97[89]\d{10}$`)
)

func email(raw string) (string, error) {
	t, err := required(raw, 254, badEmail)
	if err == nil && !emailForm.MatchString(t) {
		err = refuse(badEmail)
	}
	return t, err
}

func phone(raw string) (string, error) {
	t, err := optional(raw, 200, badPhone)
	if err != nil || t == "" {
		return "", err
	}
	if n := len(notDigit.ReplaceAllString(t, "")); !phoneForm.MatchString(t) || n < 5 || n > 15 {
		return "", refuse(badPhone)
	}
	return t, nil
}

// isbnKey dà la forma a 13 cifre, con cui due Codici ISBN si confrontano (Concept:Libro, Regole).
func isbnKey(raw string) (string, error) {
	t := strings.ToUpper(strings.Join(strings.Fields(strings.ReplaceAll(raw, "-", "")), ""))
	if isbn10Form.MatchString(t) {
		sum := 0
		for i, c := range t {
			if c == 'X' {
				sum += 10
			} else {
				sum += (10 - i) * int(c-'0')
			}
		}
		if sum%11 == 0 {
			body := "978" + t[:9]
			return body + strconv.Itoa((10-weighted(body)%10)%10), nil
		}
	} else if isbn13Form.MatchString(t) && weighted(t)%10 == 0 {
		return t, nil
	}
	return "", refuse(badISBN)
}

func weighted(digits string) int {
	sum := 0
	for i, c := range digits {
		sum += int(c-'0') * (1 + 2*(i%2))
	}
	return sum
}

func year(raw string) (*int, error) {
	t := strings.TrimSpace(raw)
	if t == "" {
		return nil, nil
	}
	n, err := strconv.Atoi(t)
	if err != nil || strings.HasPrefix(t, "+") || n > 999999999 || n < -999999999 {
		return nil, refuse(badYear)
	}
	return &n, nil
}

func authors(raw []string) ([]string, error) {
	var out []string
	for _, a := range raw {
		t, err := optional(a, 200, badAuthors)
		if err != nil {
			return nil, err
		}
		if t != "" {
			out = append(out, t)
		}
	}
	if len(out) == 0 {
		return nil, refuse(badAuthors)
	}
	return out, nil
}
