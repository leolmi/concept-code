package mail

import (
	"bufio"
	"crypto/ecdsa"
	"crypto/elliptic"
	"crypto/rand"
	"crypto/tls"
	"crypto/x509"
	"encoding/base64"
	"io"
	"math/big"
	"mime"
	"net"
	netmail "net/mail"
	"strings"
	"testing"
	"time"

	"library-school/library"
)

var message = library.Message{To: "mario@example.org", Subject: "Il tuo prestito scade il 09/04/2026", Body: "Però\n.\n€ 📚"}

// server è un server SMTP finto con STARTTLS; `answers` cambia la risposta a un comando.
func server(t *testing.T, answers map[string]string) (box Mailbox, received *string) {
	key, err := ecdsa.GenerateKey(elliptic.P256(), rand.Reader)
	if err != nil {
		t.Fatal(err)
	}
	template := &x509.Certificate{SerialNumber: big.NewInt(1), NotBefore: time.Now().Add(-time.Hour), NotAfter: time.Now().Add(time.Hour), IPAddresses: []net.IP{net.IPv4(127, 0, 0, 1)}, IsCA: true, BasicConstraintsValid: true}
	der, err := x509.CreateCertificate(rand.Reader, template, template, &key.PublicKey, key)
	if err != nil {
		t.Fatal(err)
	}
	certificate, _ := x509.ParseCertificate(der)
	pool := x509.NewCertPool()
	pool.AddCert(certificate)
	listener, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { listener.Close() })
	received = new(string)
	go func() {
		conn, err := listener.Accept()
		if err != nil {
			return
		}
		defer conn.Close()
		in := bufio.NewReader(conn)
		io.WriteString(conn, "220 pronto\r\n")
		for {
			line, err := in.ReadString('\n')
			if err != nil {
				return
			}
			verb := strings.ToUpper(strings.Fields(line + " x")[0])
			reply, changed := answers[verb]
			if !changed {
				reply = map[string]string{"EHLO": "250-prova\r\n250-STARTTLS\r\n250 AUTH PLAIN", "STARTTLS": "220 via", "AUTH": "235 bene", "DATA": "354 scrivi"}[verb]
				if reply == "" {
					reply = "250 bene"
				}
			}
			io.WriteString(conn, reply+"\r\n")
			if verb == "STARTTLS" && !changed {
				secure := tls.Server(conn, &tls.Config{Certificates: []tls.Certificate{{Certificate: [][]byte{der}, PrivateKey: key}}})
				conn, in = secure, bufio.NewReader(secure)
			}
			if verb == "DATA" && !changed {
				var b strings.Builder
				for {
					line, err := in.ReadString('\n')
					if err != nil || line == ".\r\n" {
						break
					}
					b.WriteString(line)
				}
				*received = b.String()
				end := answers["."]
				if end == "" {
					end = "250 preso"
				}
				io.WriteString(conn, end+"\r\n")
			}
		}
	}()
	return Mailbox{Host: "127.0.0.1", Port: listener.Addr().(*net.TCPAddr).Port, User: "u", Password: "p", From: "biblioteca@example.org", tls: &tls.Config{RootCAs: pool}}, received
}

func read(t *testing.T, raw string) (header netmail.Header, body string) {
	t.Helper()
	m, err := netmail.ReadMessage(strings.NewReader(raw))
	if err != nil {
		t.Fatal(err)
	}
	b, err := io.ReadAll(base64.NewDecoder(base64.StdEncoding, m.Body))
	if err != nil {
		t.Fatal(err)
	}
	return m.Header, string(b)
}

func decoded(t *testing.T, header netmail.Header) string {
	t.Helper()
	subject, err := new(mime.WordDecoder).DecodeHeader(header.Get("Subject"))
	if err != nil {
		t.Fatal(err)
	}
	return subject
}

func TestPosta(t *testing.T) {
	t.Run("invio cifrato: oggetto e testo arrivano identici", func(t *testing.T) {
		box, received := server(t, nil)
		if outcome, err := box.Send(message); err != nil || outcome != library.Sent {
			t.Fatal(outcome, err)
		}
		header, body := read(t, *received)
		if header.Get("To") != "<mario@example.org>" || decoded(t, header) != message.Subject || body != "Però\r\n.\r\n€ 📚" {
			t.Fatalf("%v %q", header, body)
		}
	})
	for _, c := range []struct {
		name    string
		answers map[string]string
		outcome library.Outcome // "": errore, si riprova
	}{
		{"destinatario rifiutato: non recapitabile", map[string]string{"RCPT": "550 non esiste"}, library.Undeliverable},
		{"messaggio rifiutato: non recapitabile", map[string]string{".": "554 rifiutato"}, library.Undeliverable},
		{"rifiuto temporaneo: si riprova", map[string]string{"RCPT": "451 piu tardi"}, ""},
		{"accesso negato: si riprova", map[string]string{"AUTH": "535 no"}, ""},
		{"senza cifratura non si invia", map[string]string{"STARTTLS": "500 no"}, ""},
	} {
		t.Run(c.name, func(t *testing.T) {
			box, received := server(t, c.answers)
			outcome, err := box.Send(message)
			if outcome != c.outcome || (err != nil) != (c.outcome == "") {
				t.Fatal(outcome, err)
			}
			if c.outcome == "" && *received != "" {
				t.Fatal("inviato lo stesso")
			}
		})
	}
	t.Run("testi ostili: non cambiano la struttura del messaggio", func(t *testing.T) {
		for _, text := range []string{"\r\nBcc: x@example.org\r\n\r\nciao", ".\r\nQUIT\r\n", "=?UTF-8?B?eA==?=", "È {Nome} <b>"} {
			header, body := read(t, string(Compose("biblioteca@example.org", library.Message{To: "m@example.org", Subject: text, Body: text}, time.Now())))
			if len(header) != 8 || header.Get("Bcc") != "" {
				t.Fatalf("%q: %v", text, header)
			}
			if want := strings.ReplaceAll(strings.ReplaceAll(text, "\r\n", "\n"), "\n", "\r\n"); !strings.Contains(strings.ReplaceAll(body, "\r\r\n", "\r\n"), want) {
				t.Fatalf("testo %q", body)
			}
			if subject := decoded(t, header); subject != text {
				t.Fatalf("oggetto %q, atteso %q", subject, text)
			}
		}
	})
}
