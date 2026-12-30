# Il sito

Una pagina per lingua, con un Atlas vero da esplorare: <https://leolmi.github.io/concept-code/>.

| File | Che cosa contiene |
|---|---|
| `texts/<lingua>.json` | le scritte; ogni lingua ha le stesse voci |
| `page.html` | la pagina; colori, icone e segno li prende da Atlas (`tools/conceptlib/map.html`) |
| `build.py` | costruisce il sito in `tmp/site`, con gli Atlas degli esempi: `python -I site/build.py` |
| `shots.py` | rifà le immagini in `assets/` e `docs/assets/atlas.png`: `python -I site/shots.py` |

Per vederlo: `python -m http.server --directory tmp/site`, poi <http://localhost:8000>.

A ogni push su `main` che tocca il sito, gli esempi o gli strumenti, `.github/workflows/site.yml` lo costruisce e lo pubblica. Le immagini
invece si rifanno a mano, quando cambia l'aspetto di Atlas o della home: serve Chrome o Edge. I prodotti che si vedono sono inventati.
