# Saluti — release `hello-web`

Realizzazione del programma Concept Code [Saluti](../hello/concept.md) 0.2 per il profilo
[Pubblico, in rete](../hello/profiles/public-web.profile.concept.md).

È una pagina statica: il saluto si calcola nel browser e il nome non lascia il dispositivo.

## Avvio

Aprire `site/index.html` con un browser. Non serve installare nulla.

## Pubblicazione

Caricare il contenuto di `site/` (tre file, nessuna compilazione) su un qualunque servizio di
pagine statiche con HTTPS. I percorsi sono relativi: va bene anche una sottocartella.

## Prova

Serve Node.js 20 o successivo, senza pacchetti da installare.

```
node --test
```

`tests/examples.test.js` contiene gli esempi del programma, `tests/other.test.js` le altre
prove. La cartella `.concept/` registra da che cosa è nata la release (vedi `.concept/release.md`).
