# Modul: Verleih

# Konzept: Nachbar

Attribute:
- ein Name (Text)
- eine E-Mail (E-Mail-Adresse), eindeutig, sonst "Diese E-Mail wird schon verwendet."

Identifiziert durch: Name.

# Konzept: Kategorie

Attribute:
- ein Titel (Text), eindeutig

# Konzept: Werkzeug

Attribute:
- ein Titel (Text)
- eine oder mehrere Kategorien
- ein Status (eins von: verfügbar, verliehen)
- eine Notiz (langer Text), optional

Zustände: verfügbar, verliehen.
Anfangszustand: verfügbar.

# Konzept: Ausleihe

Attribute:
- ein Nachbar
- ein Werkzeug
- ein Startdatum (Datum), vom System vergeben
- ein Rückgabedatum (Datum), optional
- von 0 bis 3 Erinnerungen (ganze Zahl)

Regeln:
- eine Ausleihe ist aktiv, wenn das Rückgabedatum fehlt
- eine Ausleihe ist überfällig, wenn die Ausleihe aktiv ist und das Fälligkeitsdatum vorbei ist
- das Fälligkeitsdatum einer Ausleihe ist das Startdatum plus 14 Tage
- ein Nachbar darf nicht mehr als 3 aktive Ausleihen haben, sonst "Der Nachbar hat zu viele Ausleihen."
- das Startdatum darf sich nach der Erstellung nicht ändern, sonst "Das Startdatum steht fest."

# Akteur: Mitglied

Ist: ein Nachbar.

# Aktion: Beitreten

Wer: jeder.

Eingaben:
- die Daten eines Nachbarn

Wirkung:
- ein Nachbar wird mit den angegebenen Daten erstellt

## Beispiele

### Neuer Nachbar
Wenn: ein Mitglied Beitreten mit Name "Ann" und E-Mail "ann@example.org" ausführt.
Dann:
- ein Nachbar "Ann" existiert

# Aktion: Werkzeug hinzufügen

Wer: ein Mitglied.

Eingaben:
- die Daten eines Werkzeugs

Wirkung:
- eine Kategorie wird mit Titel "Neu" erstellt, falls noch nicht vorhanden
- ein Werkzeug wird mit den angegebenen Daten erstellt

## Beispiele

### Neues Werkzeug
Wenn: ein Mitglied Werkzeug hinzufügen mit Titel "Bohrer" ausführt.
Dann:
- ein Werkzeug "Bohrer" existiert

# Aktion: Werkzeug ausleihen

Wer: ein Mitglied.

Eingaben:
- ein Werkzeug

Wenn:
- das Werkzeug verfügbar ist, sonst "Das Werkzeug ist nicht verfügbar."

Wirkung:
- eine Ausleihe wird mit Nachbar das ausführende Mitglied, Werkzeug das Werkzeug, Startdatum heute erstellt
- der Status des Werkzeugs wird auf verliehen gesetzt
- bei der Post wird die Operation Nachricht senden mit der E-Mail des Nachbarn angefordert

## Beispiele

### Werkzeug verfügbar
Gegeben:
- ein Werkzeug "Bohrer", das verfügbar ist
Wenn: ein Mitglied Werkzeug ausleihen mit Werkzeug "Bohrer" ausführt.
Dann:
- der Status des Werkzeugs ist verliehen

### Werkzeug verliehen
Gegeben: wie in "Werkzeug verfügbar", und außerdem:
- der Status des Werkzeugs "Bohrer" ist verliehen
Wenn: ein Mitglied Werkzeug ausleihen mit Werkzeug "Bohrer" ausführt.
Dann: abgelehnt mit "Das Werkzeug ist nicht verfügbar."

### Zu viele Ausleihen
Gegeben:
- ein Nachbar "Ann" mit 3 aktiven Ausleihen
Wenn: ein Mitglied Werkzeug ausleihen mit Werkzeug "Bohrer" ausführt.
Dann: abgelehnt mit "Der Nachbar hat zu viele Ausleihen."

# Aktion: Zurückgeben

Wer: ein Mitglied.

Eingaben:
- eine Ausleihe

Wirkung:
- das Rückgabedatum der Ausleihe wird auf heute gesetzt
- der Status des Werkzeugs wird auf verfügbar gesetzt

## Beispiele

### Rückgabe
Wenn: ein Mitglied Zurückgeben mit Ausleihe "Bohrer" ausführt.
Dann:
- der Status des Werkzeugs ist verfügbar

# Reaktion: Ausleihhinweis

Wenn: eine Ausleihe erstellt wird.

Wirkung:
- die Nachricht Quittung wird über Post an den Nachbarn gesendet
- die Erinnerungen der Ausleihe werden um 1 erhöht

# Reaktion: Tägliche Erinnerung

Jeden Tag um 08:00.

Für alle überfälligen Ausleihen:
- die Nachricht Quittung wird über Post an den Nachbarn gesendet

# Abfrage: Meine Ausleihen

Wer: ein Mitglied.
Liste: die Ausleihen des Nachbarn.
Sortiert nach: Startdatum, neueste zuerst.

# Abfrage: Regal

Wer: ein Mitglied.
Liste: die Werkzeuge, ohne garantierte Reihenfolge.

# Nachricht: Quittung

Betreff: Alles bereit
Text: Du hast am {Startdatum} ausgeliehen: {Titel des Werkzeugs}.

# Externes System: Post

Kann:
- Nachricht senden mit einer Adresse. Ergebnisse: gesendet, abgewiesen.

Wenn abgewiesen: die Ausleihe ändert sich nicht.
Wenn keine Antwort kommt: die Ausleihe ändert sich nicht.

# Bildschirm: Startseite

Für: ein Mitglied.
Startbildschirm: ja.

Zeigt:
- das Ergebnis von Meine Ausleihen
- das Ergebnis von Regal

Erlaubt:
- Werkzeug ausleihen, mit Bestätigung "{Titel} ausleihen?", wenn das Werkzeug eine Notiz hat
- Beitreten
- Werkzeug hinzufügen
- zum Bildschirm Rückgabestelle wechseln

# Bildschirm: Rückgabestelle

Für: ein Mitglied.
Über: eine Ausleihe.

Zeigt:
- das Fälligkeitsdatum der Ausleihe

Erlaubt:
- Zurückgeben
- zurück zur Startseite
