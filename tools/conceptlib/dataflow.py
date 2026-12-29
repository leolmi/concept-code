"""Chi scrive, legge, mostra e manda fuori ogni singolo dato di un programma Concept Code.

Un dato è un attributo di un concetto, oppure un valore calcolato da una regola (`Data di scadenza`,
`scaduto`). Le citazioni si riconoscono dalle forme del linguaggio (`Titolo del Libro della Copia`,
`il Prestito è scaduto`); ciò che non si riconosce resta un collegamento al concetto intero.
"""
import re

from .map import _items
from .model import BL, F, NL, _re, after, alt, condition_name, coordinated, effect_parts, head_of, know, loose, named, rejection, stem_of, adapt, without_names, words


class Forms:
    """Le forme delle citazioni, con le parole del lessico in uso: qui c'è solo la loro struttura."""

    def __init__(self):
        g = lambda *ids: alt([w for i in ids for w in words('Grammar', i)])  # noqa: E731
        art, same = r'(?:(?:%s|%s)\s*)?' % (F['def'], F['indef']), g('same')
        self.prep = r'%s\s*(?:%s\s*)?' % (F['ofArt'], F['indef'])
        # `der Titel und der Name`: l'articolo dopo una congiunzione non è un genitivo.
        # Dove il proprietario precede il dato (`工具的名称`), ciò che sta fra i due.
        self.owned = F['owned']
        self.of = self.owned or _re(r'(?:\s+(?!%s)[a-zà-ÿ]+){0,3}?\s+%s' % (g('join'), self.prep))
        self.join = _re(r'(?:\s*,\s*|\s+(?=%s\s))(?:%s\s*)?%s' % (g('join'), g('join'), art))
        self.with_ = _re(r'\s+%s\s*%s' % (F['with'], art))
        self.has = _re(r'\s.*%s%s[^,;:]*' % (BL, g('has', 'with')))
        # `wenn ein Nachbar 3 Ausleihen hat`, `ein Nachbar, der 3 Ausleihen hat`: il verbo sta dopo tutti e due.
        self.has_last = _re(r'[^,;:]*?%s%s' % (BL, after(words('Grammar', 'has'))))
        # Dove il verbo sta in fondo, il soggetto si stacca con una virgola: `隣人は、3件の貸出を持つ`, `貸出は、まだ有効`.
        apart = r'|\s*%s\s*,' % F['link'] if F['last'] else ''
        self.near = _re(r'(?:,\s+%s\s%s)?(?:(?!%s%s)[^,;:])*' % (g('aside'), apart, BL, g('join')))
        self.has_one = _re(r'%s%s\s+%s\s*$' % (BL, g('has'), F['indef']))
        # `una Fermata in un Viaggio`, `due Esoneri per la stessa Corsa`: vale solo fra due concetti che un attributo tiene insieme.
        self.in_ = _re(r'\s+(?:%s|%s)\s*%s(?:%s\s+)?' % (g('in'), after(words('Grammar', 'in')), art, same))
        self.same = _re(r'\s+%s\s+.*%s%s\s+' % (g('has'), BL, same))
        self.given_after = _re(r'\s+' + g('given'))
        self.given_before = _re(r'%s%s\s+$' % (BL, g('given')))
        self.new = adapt(r'(?:%s\s+)?' % F['new'])
        copula = F['link']
        self.is_ = adapt(r'\s%s(?:\s|,)' % copula)
        self.between = adapt(r'(?:\s+%s[A-ZÀ-Ý]\w+)*(?:,?\s+(?:%s|%s))*%s\s+' % (self.prep, g('aside'), copula, ',?' if F['last'] else ''))
        # `con Nome …, Cognome … e Data …`: i valori di ciò che si crea.
        self.values = adapt(r',\s*|\s%s\s(?=[A-ZÀ-Ý])' % coordinated())
        self.data = adapt(BL + alt(words('Input', 'data')))
        self.data_of = adapt(F['ofAfter'] + r'\s*') + self.data if self.owned else adapt(self.data + r'\s+' + F['ofArt'])
        self.result = adapt(BL + '(?:%s|%s)' % (alt(words('Screen', 'result')), after(words('Screen', 'result'))))


    def given(self, text):
        """I valori di ciò che si crea: dopo `con`, o prima di `… として`."""
        rest = re.split(adapt(r'\s%s\s' % F['with']), text, maxsplit=1)[1:]
        return rest[0] if rest else next(iter(re.findall(r'^[^,]*,\s*(.*?)\s*%s$' % F['withAfter'], text)), '')


class Data:
    def __init__(self, m):
        know(m)
        self.f = f = Forms()
        self.prog = [e for e in m['elements'] if e['area'] == 'program']
        self.unnamed = without_names(m['elements'])
        self.by_id = {e['id']: e for e in m['elements']}
        self.owners = {e['name']: e for e in self.prog if e['class'] in ('Concept', 'Value')}
        self.data, self.alias, self.hidden = {}, {}, {}
        self.state = {}  # concetto con stati -> attributo che tiene lo stato
        self.conditions = []  # (soggetto, termine, dato)
        for n, e in self.owners.items():
            for a in e.get('attributes', []):
                back = self._concept(a['name'])
                if a.get('cardinality', '').endswith('*') and back and any(
                        self._concept(b['name']) == n for b in self.owners[back].get('attributes', [])):
                    self.alias[(n, back)] = (back, n)  # `Copie` del Libro è l'altro verso di `Libro` della Copia
                    continue
                text = next((i['text'] for i in _items(e, 'attributes') if i['line'] == a['line']), '')
                self._add(n, a['name'], text, e, a['line'], system=bool(a.get('assignedBySystem')), type=a.get('type', ''))
            if e.get('states'):
                # L'attributo che tiene lo stato è quello che elenca gli stati, comunque si chiami.
                named = [a['name'] for a in e.get('attributes', [])
                         if a.get('valueType') == 'choice' and all(s in a.get('type', '') for s in e['states'])]
                self.state[n] = next((a for a in named + words('State', 'attribute') if (n, a) in self.data), None)
                if (n, self.state[n]) in self.data:
                    self.conditions += [(n, s, (n, self.state[n])) for s in e['states']]
        todo = []
        for t in m['terms']:
            for d in t['definedBy']:
                e = self.by_id.get(d['owner'], {})
                src = next((i['text'] for i in _items(e, 'rules') if i['line'] == d['line']), None)
                if not d.get('derived') or not src:
                    continue
                if f.owned:
                    name = loose(t['text']).search(src)
                    owner = self._names(src[:name.start()]) if name else []
                    head = owner and f.owned.fullmatch(src[owner[-1][1]:name.start()])
                    subject = owner[-1][2] if head else None
                    body = re.split(f.is_, src[name.end():], maxsplit=1) if name else []
                else:
                    head = re.match(adapt(r'.*?%s\s+%s%s' % (loose(t['text']).pattern, f.prep, f.new)), src)
                    subject = self._starts(src[head.end():]) if head else None
                    body = re.split(f.is_, src, maxsplit=1)
                if not head and e['name'] in self.owners:
                    subject = e['name']
                if subject and len(body) > 1 and (subject, t['text']) not in self.data:
                    self._add(subject, t['text'], src, e, d['line'], derived=True)
                    todo.append(((subject, t['text']), body[1]))
        for e in self.prog:
            for r in e.get('rules', []):
                if r.get('kind') == 'NamedCondition':
                    term = condition_name(r['term'])
                    subject = self._concept(r['subject'])
                    if subject:
                        self._add(subject, term, r['text'], e, r['line'], derived=True)
                        self.conditions.append((subject, term, (subject, term)))
                        todo.append(((subject, term), subject + ' ' + r['condition']))
        names = {a for n, a in self.data if not any(c[2] == (n, a) and c[1] == a for c in self.conditions)}
        self.names = sorted(names | set(self.owners), key=lambda x: (-len(x), x))
        for key, body in todo:
            self.data[key]['deps'] = sorted(set(self.cited(body, key[0])) - {key})

    def _concept(self, word):
        return next((n for n in self.owners if loose(n).fullmatch(word)), None)

    def _starts(self, text):
        """Il concetto con cui comincia il testo: il nome più lungo."""
        return max((n for n in self.owners if loose(n).match(text)), key=len, default=None)

    def _names(self, text):
        """I concetti citati, ognuno la prima volta: `(inizio, fine, nome)`, in ordine."""
        return sorted((h.start(), h.end(), n) for n in self.owners for h in [loose(n).search(text)] if h)

    def first(self, text):
        """Il concetto di cui il testo parla."""
        hit = head_of(text, self._names(text))
        return hit and hit[2]

    def _add(self, owner, name, text, e, line, derived=False, **more):
        self.data.setdefault((owner, name), dict({'text': text, 'file': e['file'], 'line': line, 'derived': derived,
                                                  'deps': [], 'stored': self.owners[owner]['class'] == 'Concept'}, **more))

    def _relation(self, x, y):
        """`Copia del Prestito`, `Prestiti del Socio`: l'attributo che tiene insieme i due."""
        for a, b in ((y, x), (x, y)):
            if (a, b) in self.alias:
                return self.alias[(a, b)]
            if (a, b) in self.data:
                return a, b
        return None

    def cited(self, text, ctx=None, inputs=()):
        """I dati citati, nell'ordine. `ctx`: il concetto di cui si parla; `inputs`: i nomi chiesti all'attore."""
        f = self.f
        text = re.sub(r'"[^"]*"', lambda q: '"' + ' ' * (len(q.group()) - 2) + '"', rejection(text)[0] or text)
        text = self.unnamed(text)
        hits, taken = [], []
        for n in self.names:
            for h in () if stem_of(n) not in text else loose(n).finditer(text):
                if not any(a < h.end() and h.start() < b for a, b in taken):
                    taken.append(h.span())
                    hits.append((h.start(), h.end(), n))
        hits.sort()
        out = []

        def has(owner, a):
            return owner and (owner, a) in self.data
        for i, (start, end, n) in enumerate(hits):
            gap = text[end:hits[i + 1][0]] if i + 1 < len(hits) else ''
            after = hits[i + 1][2] if i + 1 < len(hits) else None
            before = text[hits[i - 1][1]:start] if i else ''
            if n in self.owners:
                if after in self.owners and (f.of.fullmatch(gap) or f.in_.fullmatch(gap) or f.has.fullmatch(gap)
                                             or f.near.fullmatch(gap) and f.has_last.match(text, hits[i + 1][1])):
                    out.append((start, self._relation(n, after)))
                elif after and (after, n) in self.data and f.of.fullmatch(gap):
                    out.append((start, (after, n)))
                if ctx and f.has_one.search(before):
                    out.append((start, self._relation(n, ctx)))
                continue
            # `il Nome e il Cognome del Socio`: il proprietario è quello in fondo all'elenco; o quello in testa, se precede.
            j, way = i, -1 if f.owned else 1
            between = lambda a, b: text[hits[min(a, b)][1]:hits[max(a, b)][0]]  # noqa: E731
            while 0 <= j + way < len(hits) and hits[j + way][2] not in self.owners and f.join.fullmatch(between(j, j + way)):
                j += way
            owner = hits[j + way][2] if 0 <= j + way < len(hits) and f.of.fullmatch(between(j, j + way)) else None
            if f.given_after.match(text, end) or f.given_before.search(text[:start]):
                continue  # il valore dato dall'attore
            if owner and not has(owner, n):
                # `Nome dell'Autista`: l'Autista è un Genitore.
                owner = next((self._concept(v.get('type') or '-') for (o, a), v in self.data.items() if a == owner), None)
            if not has(owner, n):
                if n in inputs and not f.same.fullmatch(before):
                    continue
                chain = []
                if i and not f.owned and f.with_.fullmatch(before):
                    # `un Annullamento dell'Allenamento della Corsa con Data`: conta il primo della catena che ce l'ha.
                    p = i - 1
                    while p and f.of.fullmatch(text[hits[p - 1][1]:hits[p][0]]):
                        p -= 1
                    chain = [h[2] for h in hits[p:i]]
                near = chain + [h[2] for h in hits[:i][::-1]] + [ctx] + [h[2] for h in hits[i + 1:]]
                owner = next((o for o in near if has(o, n)), None)
                if not owner:
                    every = [o for o, a in self.data if a == n]
                    owner = every[0] if len(every) == 1 else None
            if owner:
                out.append((start, (owner, n)))
                for p in range(1, i):
                    # `i Genitori e i Figli, ordinati per Nome`: il Nome di tutti e due.
                    if hits[p][2] == owner and has(hits[p - 1][2], n) and f.join.fullmatch(text[hits[p - 1][1]:hits[p][0]]):
                        out.append((start, (hits[p - 1][2], n)))
        for subject, term, key in self.conditions:
            if stem_of(term) not in text:
                continue
            who, what = loose(subject).pattern, '(%s)' % loose(term).pattern
            # `il Prestito è scaduto`, oppure `an overdue Loan`. Dove il proprietario precede, anche `工具的状态是可借`.
            its = '(?:%s%s)?' % (F['ofAfter'], loose(key[1]).pattern) if f.owned and key[1] != term else ''
            found = re.search(who + its + f.between + what, text) or re.search(
                what + ('(?:%s)?' % F['ofAfter'] if f.owned else '') + adapt(r'\s+') + who, text)
            if not found and len({c[2] for c in self.conditions if c[1] == term}) == 1 and loose(subject).search(text):
                found = loose(term).search(text)
            if found:
                at = found.start(1) if found.lastindex else found.start()
                if not any(a <= at < b for a, b in taken):
                    out.append((at, key))
        return list(dict.fromkeys(k for _, k in sorted((x for x in out if x[1]), key=lambda x: x[0])))

    def visible(self, keys):
        """I dati di un Valore non stanno in nessuna informazione: al loro posto quelli da cui dipendono."""
        out, todo, seen = [], list(keys), set()
        while todo:
            k = todo.pop(0)
            if k in seen:
                continue
            seen.add(k)
            if self.data[k]['stored']:
                out.append(k)
            else:
                todo = self.data[k]['deps'] + todo
        return list(dict.fromkeys(out))


def key_id(k):
    return 'Concept:%s#%s' % k


def build(m, d):
    """`d`: i dati di `concept atlas`. Restituisce i dati e gli usi: chi, quale dato, come, dove è scritto."""
    D = Data(m)
    uses = []

    def use(part, keys, role, text, element, line, source=()):
        for k in D.visible(keys):
            u = {'part': part, 'data': key_id(k), 'role': role, 'text': text, 'file': D.by_id[element]['file'], 'line': line,
                 'from': [key_id(x) for x in D.visible(source) if x != k]}
            if u not in uses:
                uses.append(u)

    procedures = {e['name']: e for e in D.prog if e['class'] == 'Procedure'}
    messages = [e for e in D.prog if e['class'] == 'Message']
    systems = [e for e in D.prog if e['class'] == 'ExternalSystem']
    first = D.first

    def called(text, seen=()):
        """I dati che leggono i procedimenti citati."""
        out = []
        for n, p in procedures.items():
            if n in text and n not in seen:
                ctx = next((first(i['text']) for i in _items(p, 'receives')), None)
                for it in _items(p, 'steps'):
                    out += D.cited(it['text'], ctx) + called(it['text'], seen + (n,))
        return out

    def effects(part, e, ctx, inputs, asked):
        for x in e.get('effects', []):
            text, kind = x['text'], x.get('kind')
            before, after = effect_parts(text)
            tell = lambda keys, role, src=(): use(part, keys, role, text, e['id'], x['line'], src)  # noqa: E731
            if kind == 'Set':
                goal, *way = (D.cited(before, ctx) or [None])[::-1 if D.f.owned else 1]
                src = D.cited(after, ctx, inputs) + called(after)
                src = [k for k in src if k != goal or k[1] not in inputs]
                tell(src, 'calcola')
                tell(way, 'usa')
                if goal:
                    tell([goal], 'cambia', src)
            elif kind == 'Create':
                made = first(after)
                tell(D.cited(before, ctx, inputs), 'sceglie')
                if D.owners.get(made, {}).get('class') != 'Concept':
                    continue
                mine = sorted((a for o, a in D.data if o == made and not D.data[(o, a)]['derived']), key=len, reverse=True)
                given = {}
                for part_text in re.split(D.f.values, D.f.given(after)):
                    name = next((a for a in mine if re.match(adapt(re.escape(a) + NL), part_text)), None)
                    if name:
                        given[name] = D.cited(part_text[len(name):], ctx, inputs) + called(part_text)
                    elif re.search(D.f.data, part_text):
                        whole = any(re.search(D.f.data_of, t) for t in asked)
                        for a in mine:
                            info = D.data[(made, a)]
                            if (whole and not info['system'] and a != D.state.get(made)) or any(loose(a).search(t) for t in asked):
                                given.setdefault(a, [])
                for a in mine:
                    if a in given:
                        tell(given[a], 'calcola')
                        tell([(made, a)], 'crea', given[a])
                    elif D.data[(made, a)]['system'] or a == D.state.get(made):
                        tell([(made, a)], 'crea')
            elif kind == 'Delete':
                tell(D.cited(text, ctx, inputs), 'sceglie')
            elif kind == 'Send':
                tell(D.cited(text, ctx), 'manda')
                to = first(after) or first(text)
                for s in systems:
                    if not re.search(named(s['name']), text):
                        continue
                    # `Invia messaggio a un indirizzo email`: serve l'attributo di quel tipo del destinatario.
                    for block in s.get('clauses', {}).values():
                        for c in block:
                            for it in c.get('items', []):
                                for (o, a), info in D.data.items():
                                    if o == to and info.get('type') and info['type'] in it['text']:
                                        use(part, [(o, a)], 'manda', it['text'], s['id'], it['line'])
                for msg in messages:
                    if re.search(named(msg['name']), text):
                        for p in ('subject', 'text'):
                            for it in _items(msg, p):
                                for hole in re.findall(r'\{([^}]*)\}', it['text']):
                                    use(part, D.cited(hole, ctx), 'manda', '{%s}' % hole, msg['id'], it['line'])

    for e in D.prog:
        if e['class'] == 'Action':
            part, a = 'a:' + e['name'], d['actions'][e['name']]
            asked = [i['text'] for i in a['inputs']]
            inputs = [n for o, n in D.data if any(loose(n).search(t) for t in asked)]
            ctx = first(asked[0]) if asked else None
            for c in a['checks'] + a['inherited']:
                own = D.by_id[c['element']]
                if c in a['inputs'] or any(x['line'] == c['line'] and not x.get('unique') for x in own.get('attributes', [])):
                    continue  # controlla ciò che l'attore scrive, non un dato conservato
                use(part, D.cited(c['text'], ctx if own is e else own['name'], inputs if own is e else ()), 'controlla',
                    c['text'], c['element'], c['line'])
            effects(part, e, ctx, inputs, asked)
            for it in _items(e, 'returns'):
                use(part, D.cited(it['text'], ctx), 'mostra', it['text'], e['id'], it['line'])
        elif e['class'] in ('Query', 'ExposedService'):
            part = ('q:' if e['class'] == 'Query' else 's:') + e['name']
            ctx = next((first(i['text']) for p in ('lists', 'responds') for i in _items(e, p)), None)
            for p, role in (('receives', 'sceglie'), ('lists', 'sceglie'), ('orderedBy', 'ordina'), ('forEach', 'mostra'),
                            ('responds', 'mostra')):
                for it in _items(e, p):
                    use(part, D.cited(it['text'], ctx), role, it['text'], e['id'], it['line'])
        elif e['class'] == 'Reaction':
            part, each = 'r:' + e['name'], e.get('forEachOf') or ''
            trigger = next((i['text'] for i in _items(e, 'trigger')), '')
            ctx = first(each) or first(trigger)
            if each:
                use(part, D.cited(each, ctx), 'sceglie', each, e['id'], e['clauses']['forEach'][0]['line'])
            effects(part, e, ctx, (), [])
        elif e['class'] == 'Screen':
            for it in _items(e, 'shows'):
                if not re.search(D.f.result, it['text']):
                    use(e['id'], D.cited(it['text'], e.get('about')), 'mostra', it['text'], e['id'], it['line'])
    data = [{'id': key_id(k), 'concept': 'Concept:' + k[0], 'name': k[1], 'text': v['text'], 'file': v['file'], 'line': v['line'],
             'derived': v['derived'], 'type': v.get('type', ''), 'deps': [key_id(x) for x in D.visible(v['deps']) if x != k]}
            for k, v in D.data.items() if v['stored']]
    return data, uses
