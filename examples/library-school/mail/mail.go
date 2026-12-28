// Package mail realizza External:Posta: invio SMTP cifrato dalla casella della scuola (D-05).
package mail

import (
	"bytes"
	"crypto/tls"
	"encoding/base64"
	"errors"
	"fmt"
	"net"
	"net/smtp"
	"net/textproto"
	"strconv"
	"strings"
	"time"

	"library-school/library"
)

// Mailbox è la casella da cui si invia.
type Mailbox struct {
	Host     string `json:"host"`
	Port     int    `json:"port"` // 465: cifrato dall'inizio; altrimenti STARTTLS, obbligatorio
	User     string `json:"user"`
	Password string `json:"password"`
	From     string `json:"from"`

	tls *tls.Config // solo per le prove
}

// header è un testo in un'intestazione: sempre codificato, a pezzi che non spezzano un carattere.
func header(text string) string {
	var words []string
	for runes := []rune(text); len(runes) > 0; {
		n := min(len(runes), 11)
		words = append(words, "=?UTF-8?B?"+base64.StdEncoding.EncodeToString([]byte(string(runes[:n])))+"?=")
		runes = runes[n:]
	}
	return strings.Join(words, "\r\n ")
}

// Compose dà il messaggio in forma di email: oggetto e testo sono codificati, quindi non possono cambiarne la struttura.
func Compose(from string, m library.Message, now time.Time) []byte {
	var b bytes.Buffer
	domain := from[strings.LastIndex(from, "@")+1:]
	fmt.Fprintf(&b, "From: Biblioteca <%s>\r\nTo: <%s>\r\nSubject: %s\r\nDate: %s\r\nMessage-ID: <%d@%s>\r\n",
		from, m.To, header(m.Subject), now.Format(time.RFC1123Z), now.UnixNano(), domain)
	b.WriteString("MIME-Version: 1.0\r\nContent-Type: text/plain; charset=utf-8\r\nContent-Transfer-Encoding: base64\r\n\r\n")
	body := base64.StdEncoding.EncodeToString([]byte(strings.ReplaceAll(m.Body, "\n", "\r\n")))
	for len(body) > 76 {
		b.WriteString(body[:76] + "\r\n")
		body = body[76:]
	}
	b.WriteString(body + "\r\n")
	return b.Bytes()
}

// Send invia il messaggio. Un errore vuol dire che la Posta non risponde come deve: si riprova.
func (x Mailbox) Send(m library.Message) (library.Outcome, error) {
	if x.Host == "" {
		return "", errors.New("casella non configurata")
	}
	address := net.JoinHostPort(x.Host, strconv.Itoa(x.Port))
	conn, err := (&net.Dialer{Timeout: 15 * time.Second}).Dial("tcp", address)
	if err != nil {
		return "", err
	}
	defer conn.Close()
	conn.SetDeadline(time.Now().Add(time.Minute))
	config := x.tls.Clone()
	if config == nil {
		config = &tls.Config{}
	}
	config.ServerName = x.Host
	if x.Port == 465 {
		conn = tls.Client(conn, config)
	}
	c, err := smtp.NewClient(conn, x.Host)
	if err != nil {
		return "", err
	}
	defer c.Close()
	if x.Port != 465 {
		if err := c.StartTLS(config); err != nil {
			return "", err
		}
	}
	if err := c.Auth(smtp.PlainAuth("", x.User, x.Password, x.Host)); err != nil {
		return "", err
	}
	if err := c.Mail(x.From); err != nil {
		return "", err
	}
	if err := c.Rcpt(m.To); err != nil {
		return refused(err)
	}
	w, err := c.Data()
	if err != nil {
		return "", err
	}
	if _, err := w.Write(Compose(x.From, m, time.Now())); err != nil {
		return "", err
	}
	if err := w.Close(); err != nil {
		return refused(err)
	}
	c.Quit()
	return library.Sent, nil
}

// refused: un rifiuto definitivo (5xx) su destinatario o messaggio è "non recapitabile".
func refused(err error) (library.Outcome, error) {
	var reply *textproto.Error
	if errors.As(err, &reply) && reply.Code >= 500 && reply.Code != 503 {
		return library.Undeliverable, nil
	}
	return "", err
}
