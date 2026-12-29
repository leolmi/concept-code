"""Strumenti del nucleo Concept Code.

Uso:
  python -I tools/concept.py parse <progetto> [--out <file>]   modello dell'ontologia in JSON
  python -I tools/concept.py check <progetto> [--json]          errori, avvisi e formato (ERR, WRN, INT, FMT)
  python -I tools/concept.py index <progetto> [--md]            indice: elementi, termini, usi (JSON o Markdown)
  python -I tools/concept.py atlas <progetto> [--out <file>]      il programma da esplorare nel browser (concept-atlas.html)
  python -I tools/concept.py atlas <progetto> --open              ... accesa: apre i file con il programma predefinito
  python -I tools/concept.py diff <vecchio> <nuovo> [--md]       diff semantico fra due cartelle
                                                           (o modelli salvati con `parse --out`)
  python -I tools/concept.py diff <progetto> --from <rev> [--to <rev>] [--md]   ... fra revisioni git
  python -I tools/concept.py mcp [<cartella>]                   server MCP: gli stessi strumenti per un'AI
  python -I tools/concept.py lexicon                            controlla che ogni lingua copra l'ontologia

Solo libreria standard; risultati deterministici.
"""
import json
import os
import sys
import webbrowser

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from conceptlib import check, diff, index, lexicon, live, mappage, mcp, model  # noqa: E402
from conceptlib.lexicon import read_text, write_text  # noqa: E402


def _emit(text, out):
    if out:
        write_text(out, text)
    else:
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stdout.write(text)


def _side(path, ref):
    """Una versione del programma: una cartella, una revisione git, o un modello salvato (`parse --out`)."""
    if ref is None and path.endswith('.json') and os.path.isfile(path):
        return None, path
    return diff.at(path, ref)


def _model(root):
    if os.path.isfile(root):
        return json.loads(read_text(root))
    return model.parse_project(root)


def main(argv):
    if not argv or argv[0] in ('-h', '--help'):
        print(__doc__)
        return 0
    cmd, args = argv[0], argv[1:]
    out = None
    if '--out' in args:
        k = args.index('--out')
        out = args[k + 1]
        del args[k:k + 2]
    if cmd == 'lexicon':
        bad = 0
        for language, code in lexicon.LANGUAGES.items():
            found = lexicon.problems(code)
            bad += len(found)
            print('%s (%s): %s' % (language, os.path.relpath(lexicon.path_for(code)), 'completo' if not found else '%d problemi' % len(found)))
            for x in found:
                print('  ' + x)
        return 1 if bad else 0
    if cmd == 'parse':
        if len(args) != 1:
            print('uso: concept.py parse <progetto>')
            return 2
        m = model.parse_project(args[0])
        _emit(json.dumps(m, ensure_ascii=False, indent=1) + '\n', out)
        return 0
    if cmd == 'check':
        if len(args) < 1:
            print('uso: concept.py check <progetto> [--json] [--out <file>]')
            return 2
        m = model.parse_project(args[0])
        found = check.check(m, lexicon.load(m['language']))
        if '--json' in args:
            _emit(json.dumps(found, ensure_ascii=False, indent=1) + '\n', out)
        else:
            _emit(check.as_text(found), out)
        return 1 if any(f['severity'] == 'error' for f in found) else 0
    if cmd == 'index':
        if len(args) < 1:
            print('uso: concept.py index <progetto> [--md] [--out <file>]')
            return 2
        m = model.parse_project(args[0])
        lex = lexicon.load(m['language'])
        ix = index.build(m, os.path.abspath(args[0]), lex)
        if '--md' in args:
            _emit(index.as_markdown(ix, lex), out)
        else:
            _emit(json.dumps(ix, ensure_ascii=False, indent=1) + '\n', out)
        return 0
    if cmd in ('atlas', 'map'):  # `map`: il nome di prima
        lit = '--open' in args
        args = [a for a in args if a != '--open']
        if len(args) != 1:
            print('uso: concept.py atlas <progetto> [--out <file>] | concept.py atlas <progetto> --open')
            return 2
        if lit:
            server, url = live.server(args[0])
            print('Atlas acceso: %s\nCtrl+C per spegnerla' % url, flush=True)
            live.announce(args[0], url)
            webbrowser.open(url)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass
            finally:
                live.withdraw(args[0], url)
                server.server_close()
            return 0
        m = model.parse_project(args[0])
        out = out or os.path.join(args[0], 'concept-atlas.html')
        data = mappage.build(m, args[0], lexicon.load(m['language']))
        write_text(out, mappage.as_html(data))
        if m['lexicon'] != 'it':
            print('Attenzione: Atlas riconosce i dati solo nelle frasi italiane: qui fili e dati possono mancare.')
        print('scritto %s: %d elementi, %d dati, %d esempi, %d punti da rivedere'
              % (out, len(data['nodes']), len(data['data']), len(data['examples']), len(data['gaps'])))
        return 0
    if cmd == 'mcp':
        if len(args) > 1:
            print('uso: concept.py mcp [<cartella>]')
            return 2
        mcp.serve(args[0] if args else os.environ.get('CLAUDE_PROJECT_DIR') or os.getcwd())
        return 0
    if cmd == 'diff':
        md = '--md' in args
        args = [a for a in args if a != '--md']
        refs = {}
        for flag in ('--from', '--to'):
            if flag in args:
                k = args.index(flag)
                refs[flag] = args[k + 1]
                del args[k:k + 2]
        if '--from' in refs and len(args) == 1:
            sides = [(args[0], refs['--from']), (args[0], refs.get('--to'))]
        elif not refs and len(args) == 2:
            sides = [(args[0], None), (args[1], None)]
        else:
            print('uso: concept.py diff <vecchio> <nuovo> [--md] (cartelle o modelli .json) | concept.py diff <progetto> --from <rev> [--to <rev>] [--md]')
            return 2
        old_tmp, old_root = _side(*sides[0])
        new_tmp, new_root = _side(*sides[1])
        try:
            old_m = _model(old_root)
            new_m = _model(new_root)
            lex = lexicon.load(new_m['language'])
            d = diff.compare(old_m, new_m, old_root, new_root, lex)
        finally:
            for t in (old_tmp, new_tmp):
                if t:
                    t.cleanup()
        _emit(diff.as_markdown(d, lex) if md else json.dumps(d, ensure_ascii=False, indent=1) + '\n', out)
        return 0
    print('comando sconosciuto:', cmd)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
