"""Hook dopo ogni scrittura: se il file è un `.concept.md` (o `concept.md`) di un progetto Concept Code, esegue il
controllo e restituisce all'AI gli errori del file appena scritto.

Legge da stdin il JSON dell'evento (`tool_input.file_path`). Non blocca mai la scrittura: gli
errori tornano come contesto, perché l'AI li corregga nel passo successivo. Gli avvisi si
contano soltanto; l'elenco completo lo dà `concept.py check`.

Se nel progetto ci sono già la mappa (`concept-map.html`) o la cartina (`concept-atlas.html`), le rigenera; non le
crea mai.
"""
import importlib
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))

MAX = 20


def project_of(path):
    """La cartella del progetto: la più vicina, risalendo, che contiene `concept.md`."""
    d = os.path.dirname(os.path.abspath(path))
    while True:
        if os.path.isfile(os.path.join(d, 'concept.md')):
            return d
        parent = os.path.dirname(d)
        if parent == d:
            return None
        d = parent


def refresh_map(m, root, lex):
    """Riscrive la mappa e la cartina, se ci sono. Se non ci riesce restano quelle di prima: il controllo conta di più."""
    for name, part in (('concept-map.html', 'map'), ('concept-atlas.html', 'atlas')):
        out = os.path.join(root, name)
        if not os.path.exists(out):
            continue
        try:
            page = importlib.import_module('conceptlib.' + part)
            from conceptlib.lexicon import write_text
            write_text(out, page.as_html(page.build(m, root, lex), root, out))
        except Exception:
            pass


def main():
    try:
        event = json.load(sys.stdin)
    except ValueError:
        return 0
    path = (event.get('tool_input') or {}).get('file_path') or ''
    if not (path.endswith('.concept.md') or os.path.basename(path) == 'concept.md'):
        return 0
    root = project_of(path)
    if not root:
        return 0
    from conceptlib import check, lexicon, model
    m = model.parse_project(root)
    lex = lexicon.load(m['language'])
    found = check.check(m, lex)
    refresh_map(m, root, lex)
    rel = os.path.relpath(os.path.abspath(path), root).replace(os.sep, '/')
    errors = [f for f in found if f['severity'] == 'error' and f['file'] == rel]
    others = [f for f in found if f['severity'] == 'error' and f['file'] != rel]
    warnings = [f for f in found if f['severity'] == 'warning' and f['file'] == rel]
    if not errors:
        return 0
    lines = ['Controllo Concept Code di %s: %d errori in questo file.' % (rel, len(errors))]
    lines += ['%s:%s %s %s' % (f['file'], f['line'], f['code'], f['message']) for f in errors[:MAX]]
    if len(errors) > MAX:
        lines.append('… e altri %d.' % (len(errors) - MAX))
    if warnings or others:
        lines.append('Inoltre: %d avvisi in questo file, %d errori in altri file (vedi `concept.py check`).'
                     % (len(warnings), len(others)))
    out = {'hookSpecificOutput': {'hookEventName': 'PostToolUse', 'additionalContext': '\n'.join(lines)}}
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stdout.write(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    sys.exit(main())
