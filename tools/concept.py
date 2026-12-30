"""Strumenti del nucleo Concept Code: `python -I tools/concept.py --help` dice i comandi, nella lingua di chi li usa."""
import json
import os
import sys
import webbrowser

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from conceptlib import check, diff, home, index, lexicon, live, mappage, mcp, model, settings  # noqa: E402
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


# Come si scrive ogni comando, e il messaggio (`messages.command` nel lessico) che lo spiega.
COMMANDS = [
    ('home [<folder>]', 'home'),
    ('parse <project> [--out <file>]', 'parse'),
    ('check <project> [--json] [--out <file>]', 'check'),
    ('index <project> [--md] [--out <file>]', 'index'),
    ('atlas <project> [--out <file>]', 'atlas'),
    ('atlas <project> --open', 'atlasOpen'),
    ('atlas --at <file>:<line>', 'atlasAt'),
    ('atlas <project> --from <rev> [--open]', 'atlasFrom'),
    ('diff <old> <new> [--md] [--out <file>]', 'diff'),
    ('diff <project> --from <rev> [--to <rev>] [--md]', 'diffFrom'),
    ('mcp [<folder>]', 'mcp'),
    ('lexicon', 'lexicon'),
]


def _tell(lex, key, **values):
    return lexicon.say(lex, 'command', key, **values)


def _help(lex, cmd=None):
    """Tutti i comandi, o le forme di uno solo."""
    rows = [(c, k) for c, k in COMMANDS if cmd in (None, c.split()[0])]
    out = [_tell(lex, 'usage')] + ['  python -I tools/concept.py %-48s %s' % (c, _tell(lex, k)) for c, k in rows]
    return '\n'.join(out if cmd else [_tell(lex, 'about'), ''] + out + ['', _tell(lex, 'standard')])


def _usage(cmd):
    print(_help(lexicon.spoken(), cmd))
    return 2


def _spot(at):
    """`<file>:<riga>` → progetto, file nel progetto, riga. Senza riga vale la prima."""
    path, _, line = at.rpartition(':')
    if not path or not line.isdecimal():
        path, line = at, '1'
    root = model.project_of(path)
    if not root:
        raise ValueError(_tell(lexicon.spoken(), 'notInProject', x=path))
    rel = os.path.relpath(os.path.abspath(path), root).replace(os.sep, '/')
    known = {os.path.normcase(f): f for f, _ in model.find_files(root)}
    if os.path.normcase(rel) not in known:
        raise ValueError(_tell(model.voice(root), 'notInProgram', x=rel))
    return root, known[os.path.normcase(rel)], max(1, int(line))


def _atlas(args, out):
    flags = {'--at': None, '--from': None}
    for flag in flags:
        if flag in args:
            k = args.index(flag)
            if k + 1 >= len(args):
                return _usage('atlas')
            flags[flag] = args[k + 1]
            del args[k:k + 2]
    at, since = flags['--at'], flags['--from']
    lit = '--open' in args or at is not None
    args = [a for a in args if a != '--open']
    if len(args) != (0 if at is not None else 1) or lit and out:
        return _usage('atlas')
    try:
        root, file, line = _spot(at) if at is not None else (args[0], None, None)
        if at is not None and since is None:
            url, moved = live.show(root, file, line)
            if url:
                if not moved:  # accesa, ma nessuna pagina aperta
                    webbrowser.open(live.spot(url, file, line))
                print('Atlas: %s:%d' % (file, line))
                return 0
        if since is not None or not lit:
            m = model.parse_project(root)
            data = mappage.build(m, root, settings.voice(lexicon.load(m['language'])), since)
    except (ValueError, RuntimeError) as e:
        print(e)
        return 2
    if lit:
        server, url = live.server(root, since=since)
        print(_tell(model.voice(root), 'atlasOn', x=url), flush=True)
        live.announce(root, url)
        webbrowser.open(live.spot(url, file, line) if file else url + '#cambiato' if since is not None else url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            live.withdraw(root, url)
            server.server_close()
        return 0
    out = out or os.path.join(root, 'concept-atlas.html')
    write_text(out, mappage.as_html(data))
    lex = lexicon.load(m['language'])
    done = _tell(lex, 'written', x=out, nodes=len(data['nodes']), data=len(data['data']), examples=len(data['examples']), gaps=len(data['gaps']))
    print(done if since is None else done + ', ' + _tell(lex, 'changesFrom', ref=since, n=len(data['changes'])))
    return 0


def _home(args):
    alone = '--alone' in args  # accesa dal server MCP, che apre lui la pagina: nessuno preme Ctrl+C, si spegne da sola
    args = [a for a in args if a != '--alone']
    if len(args) > 1:
        return _usage('home')
    if args:
        try:
            settings.change({'addFolder': os.path.abspath(args[0])})
        except settings.Refused as e:
            print(e.tell(settings.voice()))
            return 2
    url = home.running()
    if url:
        if not alone:
            webbrowser.open(url)
        print(_tell(settings.voice(), 'homeOn', x=url))
        return 0
    server, url, stop = home.server()
    print(_tell(settings.voice(), 'homeOn', x=url) + '\n' + _tell(settings.voice(), 'homeOff'), flush=True)
    home.announce(url)
    if not alone:
        webbrowser.open(url)
    try:
        home.serve(server, alone)
    except KeyboardInterrupt:
        pass
    finally:
        home.withdraw(url)
        stop()
        server.server_close()
    return 0


def main(argv):
    if not argv or argv[0] in ('-h', '--help'):
        print(_help(lexicon.spoken()))
        return 0
    cmd, args = argv[0], argv[1:]
    out = None
    if '--out' in args:
        k = args.index('--out')
        out = args[k + 1]
        del args[k:k + 2]
    if cmd == 'lexicon':
        bad, lex = 0, lexicon.spoken()
        for language, code in lexicon.LANGUAGES.items():
            found = lexicon.problems(code, lex=lex)
            bad += len(found)
            print('%s (%s): %s' % (language, os.path.relpath(lexicon.path_for(code)), _tell(lex, 'problems', n=len(found)) if found else _tell(lex, 'complete')))
            for x in found:
                print('  ' + x)
        return 1 if bad else 0
    if cmd == 'parse':
        if len(args) != 1:
            return _usage('parse')
        m = model.parse_project(args[0])
        _emit(json.dumps(m, ensure_ascii=False, indent=1) + '\n', out)
        return 0
    if cmd == 'check':
        if len(args) < 1:
            return _usage('check')
        m = model.parse_project(args[0])
        found = check.check(m, lexicon.load(m['language']))
        if '--json' in args:
            _emit(json.dumps(found, ensure_ascii=False, indent=1) + '\n', out)
        else:
            _emit(check.as_text(found, lexicon.load(m['language'])), out)
        return 1 if any(f['severity'] == 'error' for f in found) else 0
    if cmd == 'index':
        if len(args) < 1:
            return _usage('index')
        m = model.parse_project(args[0])
        lex = lexicon.load(m['language'])
        ix = index.build(m, os.path.abspath(args[0]), lex)
        if '--md' in args:
            _emit(index.as_markdown(ix, lex), out)
        else:
            _emit(json.dumps(ix, ensure_ascii=False, indent=1) + '\n', out)
        return 0
    if cmd == 'home':
        return _home(args)
    if cmd in ('atlas', 'map'):  # `map`: il nome di prima
        return _atlas(args, out)
    if cmd == 'mcp':
        if len(args) > 1:
            return _usage('mcp')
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
            return _usage('diff')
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
    print(_tell(lexicon.spoken(), 'unknown', x=cmd))
    return 2


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')  # i nomi e i messaggi possono essere in qualunque lingua
    sys.exit(main(sys.argv[1:]))
