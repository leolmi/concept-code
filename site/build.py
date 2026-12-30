"""Il sito di Concept Code: una pagina per lingua e, in ognuna, un Atlas vero da esplorare.

    python -I site/build.py [<cartella>]      (se manca: tmp/site)

Prende le scritte da `texts/<lingua>.json`, la pagina da `page.html`, le schermate da `assets/` (le fa `shots.py`) e i programmi da
`examples/`. Colori, icone e segno sono quelli di Atlas (tools/conceptlib/map.html). Solo libreria standard.
"""
import html
import json
import os
import re
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'tools'))
from conceptlib import lexicon, mappage, model, settings  # noqa: E402
from conceptlib.lexicon import read_text, write_text  # noqa: E402

ADDRESS = 'https://leolmi.github.io/concept-code/'  # i motori di ricerca vogliono indirizzi interi
ORDER = ['en', 'it', 'es', 'de', 'zh', 'ja']
HTML_LANG = {'zh': 'zh-Hans'}
# La biblioteca esiste in inglese e in italiano: le altre lingue mostrano quella inglese, con Atlas nella loro lingua.
LIBRARY = {'it': 'library'}
HELLO = {'it': 'hello'}
LIMIT = 16  # l'esempio «Limite raggiunto», nell'ordine del programma
RULE = 3  # la regola del limite, fra quelle di Prestito


def atlas(project, code):
    """La pagina di Atlas di un esempio, con le scritte nella lingua `code`; e i suoi dati."""
    settings.change({'language': code})
    root = os.path.join(ROOT, 'examples', project)
    m = model.parse_project(root)
    data = mappage.build(m, root, settings.voice(lexicon.load(m['language'])))
    return mappage.as_html(data), data


def views(data):
    """Gli indirizzi, dentro Atlas, delle domande della pagina. Si ricavano dai dati: i nomi cambiano con la lingua."""
    limit = data['examples'][LIMIT]
    stop = limit['runs'][0]['rejected']
    loan, rule = next((i, e['rules'][RULE]) for i, e in data['elements'].items() if len(e['rules']) > RULE and stop in e['rules'][RULE]['term'])
    return {'all': '', 'limit': 'solo:ex:%d:0' % LIMIT, 'down': 'valle:' + limit['part'], 'change': 'solo:cambia:%s@%d' % (loan, rule['line'])}


def source(code):
    """L'azione del programma di prova, com'è scritta nel file, fino al primo esempio."""
    text = read_text(os.path.join(ROOT, 'examples', HELLO.get(code, 'hello-' + code), 'greetings.concept.md'))
    part = re.split(r'(?m)^(?=# )', text)[3]
    return re.split(r'(?m)^(?=### )', part)[0].rstrip() + '\n\n' + re.split(r'(?m)^(?=### )', part)[1].strip()


def paint(text):
    """Il testo del programma, con titoli, etichette e testi fra virgolette riconoscibili."""
    out = []
    for line in html.escape(text, quote=False).split('\n'):
        if line.startswith('#'):
            out.append('<b>%s</b>' % line)
            continue
        line = re.sub(r'("[^"]*"|“[^”]*”|「[^」]*」)', r'<q>\1</q>', line)
        out.append(re.sub(r'^([^\s:：<-][^:：<]{0,24}[:：])', r'<i>\1</i>', line))
    return '\n'.join(out)


def main(out):
    shutil.rmtree(out, ignore_errors=True)
    shutil.copytree(os.path.join(HERE, 'assets'), os.path.join(out, 'assets'))
    look = read_text(mappage.TEMPLATE)
    fixed = {'ICONS': re.search(r'<svg style="display:none">.*?</symbol></svg>', look, re.S).group(0),
             'MARK': re.search(r'<link rel="icon".*?</svg>">', look, re.S).group(0),
             'COLORS': re.search(r':root\{color-scheme:light;.*?\}\n', look, re.S).group(0)}
    page, texts = read_text(os.path.join(HERE, 'page.html')), {c: json.loads(read_text(os.path.join(HERE, 'texts', c + '.json'))) for c in ORDER}
    for c in ORDER:
        if set(texts[c]) != set(texts['en']):
            raise SystemExit('texts/%s.json: %s' % (c, sorted(set(texts[c]) ^ set(texts['en']))))
    sources = {c: paint(source(c)) for c in ORDER}
    for c in ORDER:
        folder = os.path.join(out, c)
        os.makedirs(folder)
        big, data = atlas(LIBRARY.get(c, 'library-en'), c)
        write_text(os.path.join(folder, 'atlas.html'), big)
        write_text(os.path.join(folder, 'hello.html'), atlas(HELLO.get(c, 'hello-' + c), c)[0])
        words = dict(texts[c], **fixed)
        words.update(LIBRARY=LIBRARY.get(c, 'library-en'), lang=HTML_LANG.get(c, c), code=c, VIEWS=mappage.safe(views(data)),
                     SOURCES=''.join('<pre lang="%s" data-source="%s"%s>%s</pre>' % (HTML_LANG.get(x, x), x, '' if x == c else ' hidden', t) for x, t in sources.items()),
                     TABS=''.join('<button data-tongue="%s" aria-pressed="%s" lang="%s">%s</button>' % (x, str(x == c).lower(), HTML_LANG.get(x, x), settings.NAMES[x]) for x in ORDER),
                     LANGUAGES=''.join('<option value="%s"%s>%s</option>' % (x, ' selected' if x == c else '', settings.NAMES[x]) for x in ORDER),
                     ALTERNATES=''.join('<link rel="alternate" hreflang="%s" href="%s%s/">' % (HTML_LANG.get(x, x), ADDRESS, x) for x in ORDER))
        write_text(os.path.join(folder, 'index.html'), mappage.fill(page, words))
    links = ''.join('<li><a href="%s/index.html" lang="%s">%s</a></li>' % (c, HTML_LANG.get(c, c), settings.NAMES[c]) for c in ORDER)
    # La porta d'ingresso: la lingua scelta l'ultima volta, o quella del browser.
    write_text(os.path.join(out, 'index.html'), '''<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Concept Code</title>
<script>let c;try{c=localStorage.getItem('concept-site-language')}catch{}
const all=%s;if(!all.includes(c))c=navigator.languages.map(l=>l.slice(0,2).toLowerCase()).find(l=>all.includes(l))??'en'
location.replace(c+'/index.html')</script>
<style>body{font:18px/1.8 "Segoe UI",system-ui,sans-serif;margin:15vh auto;width:max-content}</style></head>
<body><h1>Concept Code</h1><ul>%s</ul></body></html>
''' % (json.dumps(ORDER), links))
    print(os.path.join(out, 'index.html'))


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as mine:  # le impostazioni di chi costruisce il sito non c'entrano
        os.environ['CONCEPT_CODE_HOME'] = mine
        main(os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(ROOT, 'tmp', 'site'))
