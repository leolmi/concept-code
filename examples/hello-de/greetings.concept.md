# Modul: Grüße

Der Gruß für alle, die ihren Namen schreiben.

# Akteur: Besucher

Alle, die das Programm öffnen.

# Aktion: Begrüßen

Wer: ein Besucher.

Eingaben:
- ein Name (Text mit höchstens 50 Zeichen), sonst "Schreib deinen Namen, höchstens 50 Zeichen."

Ergebnis: der Text "Hallo, {Name}!".

## Beispiele

### Begrüßung
Wenn: ein Besucher Begrüßen mit Name "Anna" ausführt.
Dann: liefert "Hallo, Anna!".

### Name leer oder nur aus Leerzeichen
Wenn: ein Besucher Begrüßen mit Name <Name> ausführt.

| Name | Dann |
|---|---|
| "" | abgelehnt mit "Schreib deinen Namen, höchstens 50 Zeichen." |
| "   " | abgelehnt mit "Schreib deinen Namen, höchstens 50 Zeichen." |

### Leerzeichen um den Namen
Wenn: ein Besucher Begrüßen mit Name "  Anna " ausführt.
Dann: liefert "Hallo, Anna!".
