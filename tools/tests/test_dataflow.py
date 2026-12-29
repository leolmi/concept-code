"""Test di chi scrive, legge, mostra e manda fuori ogni dato: `python -I tools/tests/run.py`."""
import os
import sys
import unittest

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, TOOLS)

from conceptlib import dataflow, lexicon, model  # noqa: E402
from conceptlib import map as conceptmap  # noqa: E402
from conceptlib.lexicon import read_text  # noqa: E402

EXAMPLES = os.path.join(os.path.dirname(TOOLS), 'examples')
ENGLISH = os.path.join(TOOLS, 'tests', 'fixtures', 'english')
SPANISH = os.path.join(TOOLS, 'tests', 'fixtures', 'spanish')
GERMAN = os.path.join(TOOLS, 'tests', 'fixtures', 'german')
CHINESE = os.path.join(TOOLS, 'tests', 'fixtures', 'chinese')
JAPANESE = os.path.join(TOOLS, 'tests', 'fixtures', 'japanese')


class Flow:
    """I dati e gli usi di un programma, con i nomi corti: `Prestito#Multa`."""

    def __init__(self, name):
        self.root = os.path.join(EXAMPLES, name)
        m = model.parse_project(self.root)
        self.map = conceptmap.build(m, self.root, lexicon.load(m['language']))
        self.raw, self.raw_uses = dataflow.build(m, self.map)
        self.names = dataflow.Data(m)
        short = lambda i: i.replace('Concept:', '')  # noqa: E731
        self.data = {short(d['id']): d for d in self.raw}
        self.deps = {k: {short(i) for i in d['deps']} for k, d in self.data.items()}
        self.uses = [dict(u, data=short(u['data']), **{'from': {short(i) for i in u['from']}}) for u in self.raw_uses]

    def by(self, part, role, text=''):
        """I dati che un componente usa in quel modo, nelle righe che contengono `text`."""
        return {u['data'] for u in self.uses if u['part'] == part and u['role'] == role and text in u['text']}

    def source(self, part, data):
        return set().union(*[u['from'] for u in self.uses if u['part'] == part and u['data'] == data and u['role'] in ('crea', 'cambia')])

    def cited(self, text, ctx=None, inputs=()):
        return ['%s#%s' % k for k in self.names.cited(text, ctx, inputs)]


class DataflowTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.library, cls.carpool, cls.hello = Flow('library'), Flow('carpool'), Flow('hello')

    def test_uses_point_to_the_program(self):
        for f in (self.library, self.carpool):
            ids = {d['id'] for d in f.raw}
            files = {}
            for u in f.raw_uses:
                self.assertIn(u['data'], ids)
                self.assertLessEqual(set(u['from']), ids)
                self.assertTrue(u['part'] in f.map['flows'] or u['part'].startswith('Screen:'), u['part'])
                lines = files.setdefault(u['file'], read_text(os.path.join(f.root, u['file'])).split('\n'))
                # La riga è quella della voce; il testo di un messaggio può continuare nelle righe sotto `Testo:`.
                self.assertIn(u['text'].split()[0], ' '.join(lines[u['line'] - 1:u['line'] + 2]))
            self.assertEqual(len(f.raw_uses), len({repr(u) for u in f.raw_uses}))  # niente doppioni

    def test_program_without_data(self):
        self.assertEqual((self.hello.raw, self.hello.raw_uses), ([], []))

    # ---- i dati

    def test_derived_data(self):
        d = self.library
        self.assertEqual({k for k, v in d.data.items() if v['derived']},
                         {'Prestito#Data di scadenza', 'Prestito#attivo', 'Prestito#scaduto', 'Libro#numero di Copie disponibili'})
        self.assertEqual(d.deps['Prestito#Data di scadenza'], {'Prestito#Data di inizio'})
        self.assertEqual(d.deps['Prestito#scaduto'], {'Prestito#Data di scadenza', 'Prestito#attivo'})
        self.assertEqual(d.deps['Libro#numero di Copie disponibili'], {'Copia#Libro', 'Copia#Stato'})
        self.assertEqual(d.deps['Prestito#Socio'], set())

    def test_values_give_way_to_what_they_depend_on(self):
        # La Corsa è un Valore: non si conserva, e al suo posto ci sono i dati da cui dipende.
        d = self.carpool
        self.assertFalse([k for k in d.data if k.startswith('Corsa#')])
        self.assertEqual(d.by('a:Offri auto', 'controlla', 'la Corsa non è annullata'), {'Annullamento#Allenamento', 'Annullamento#Data'})

    def test_definition_with_an_aside(self):
        # `La Chiusura di una Corsa è, nella Data della Corsa, l'Inizio… se il Verso è andata, la Fine…`: contano tutti e due.
        self.assertEqual(self.carpool.by('a:Offri auto', 'controlla', 'la Corsa è aperta'), {'Allenamento#Inizio', 'Allenamento#Fine'})

    def test_other_side_of_a_relation(self):
        # `Viaggi` e `Fermate` non sono dati in più: è la Fermata che dice qual è il suo Viaggio.
        self.assertEqual(self.carpool.deps['Viaggio#Disponibilità'], {'Fermata#Viaggio', 'Viaggio#Numero di posti'})

    def test_relation_with_in_and_per(self):
        # `una Fermata in un Viaggio della Corsa`, `un Esonero per la Corsa`.
        f = self.carpool
        self.assertEqual(f.deps['Figlio#senza passaggio'], {'Fermata#Figlio', 'Fermata#Viaggio', 'Figlio#da portare', 'Viaggio#Corsa'})
        self.assertIn('Esonero#Corsa', f.deps['Figlio#da portare'])
        self.assertEqual(f.cited('due Esoneri per la stessa Corsa'), ['Esonero#Corsa'])
        self.assertEqual(f.cited('un Figlio in una Corsa'), [])  # nessun attributo li tiene insieme

    # ---- le citazioni

    def test_owner_from_the_phrase(self):
        c = self.library.cited
        self.assertEqual(c('il Titolo del Libro della Copia'), ['Libro#Titolo', 'Copia#Libro'])
        self.assertEqual(c('il Nome e il Cognome del Socio'), ['Socio#Nome', 'Socio#Cognome'])
        self.assertEqual(c('i Prestiti attivi del Socio'), ['Prestito#Socio', 'Prestito#attivo'])

    def test_owner_from_the_context(self):
        c = self.library.cited
        self.assertEqual(c('lo Stato', 'Copia'), ['Copia#Stato'])
        self.assertEqual(c('lo Stato', 'Socio'), ['Socio#Stato'])
        self.assertEqual(c('lo Stato'), [])  # senza contesto può essere di tutti e due
        self.assertEqual(c('il Codice inventario'), ['Copia#Codice inventario'])  # ce l'ha solo la Copia

    def test_owner_through_a_role(self):
        # L'Autista è un Genitore: il Nome è il suo, e ci si arriva dal Viaggio.
        self.assertEqual(self.carpool.cited("il Nome dell'Autista"), ['Genitore#Nome', 'Viaggio#Autista'])

    def test_what_is_not_a_citation(self):
        self.assertEqual(self.library.cited('un avviso "Titolo del Libro"'), [])
        self.assertEqual(self.library.cited('il Socio è attivo, altrimenti "Lo Stato della Copia non va."'), ['Socio#Stato'])
        self.assertEqual(self.carpool.cited('il Luogo indicato', 'Allenamento'), [])  # lo dà l'attore
        self.assertEqual(self.carpool.cited('il Numero di posti', 'Viaggio', ['Numero di posti']), [])

    # ---- gli usi

    def test_checks(self):
        f = self.library
        self.assertEqual(f.by('a:Presta copia', 'controlla'),
                         {'Socio#Stato', 'Copia#Stato', 'Prestito#Socio', 'Prestito#attivo', 'Prestito#scaduto'})
        # Un vincolo scritto in un concetto vale per l'azione di un altro modulo.
        self.assertEqual(f.by('a:Cessa socio', 'controlla'), {'Socio#Stato', 'Prestito#Socio', 'Prestito#attivo'})
        # Il limite sui posti riguarda ciò che scrive l'attore, non un dato conservato.
        self.assertEqual(self.carpool.by('a:Offri auto', 'controlla', 'da 1 a 8'), set())

    def test_create(self):
        f = self.library
        self.assertEqual(f.by('a:Presta copia', 'crea'), {'Prestito#Socio', 'Prestito#Copia', 'Prestito#Data di inizio'})
        # `con i dati richiesti`: quelli chiesti, più ciò che assegna il sistema e lo Stato iniziale.
        self.assertEqual(f.by('a:Iscrivi socio', 'crea'), {'Socio#' + a for a in (
            'Numero di tessera', 'Nome', 'Cognome', 'Indirizzo email', 'Telefono', 'Data di iscrizione', 'Stato')})
        self.assertEqual(f.by('a:Aggiungi copia', 'crea'), {'Copia#Codice inventario', 'Copia#Libro', 'Copia#Stato'})
        self.assertEqual(self.carpool.source('a:Aggiungi figlio', 'Figlio#Famiglia'), {'Genitore#Famiglia'})

    def test_set(self):
        f = self.library
        self.assertEqual(f.by('a:Restituisci copia', 'cambia'), {'Prestito#Data di restituzione', 'Prestito#Multa', 'Copia#Stato'})
        # La Multa si calcola con i dati che legge il procedimento Calcola multa.
        self.assertEqual(f.source('a:Restituisci copia', 'Prestito#Multa'), {'Prestito#Data di scadenza', 'Prestito#Data di restituzione'})
        self.assertEqual(f.by('a:Restituisci copia', 'usa'), {'Prestito#Copia'})  # la strada fino alla Copia
        self.assertEqual(self.carpool.source('a:Modifica allenamento', 'Allenamento#Luogo'), set())

    def test_delete(self):
        f = self.carpool
        self.assertEqual(f.by('a:Ritira auto', 'sceglie'), {'Fermata#Viaggio'})
        self.assertEqual(f.by('r:Figlio tolto', 'sceglie'), {'Fermata#Figlio', 'Esonero#Figlio'})
        self.assertEqual(f.by('a:Ritira auto', 'cambia') | f.by('a:Ritira auto', 'crea'), set())

    def test_send(self):
        f, part = self.library, 'r:Promemoria di scadenza'
        self.assertEqual(f.by(part, 'sceglie'), {'Prestito#attivo', 'Prestito#Data di scadenza'})
        # I dati del messaggio, chi lo riceve e l'indirizzo che serve alla Posta.
        self.assertEqual(f.by(part, 'manda'), {'Prestito#Socio', 'Prestito#Data di scadenza', 'Socio#Nome', 'Socio#Indirizzo email',
                                               'Libro#Titolo', 'Copia#Libro'})

    def test_queries_and_services(self):
        f = self.library
        self.assertEqual(f.by('q:Prestiti scaduti', 'sceglie'), {'Prestito#scaduto'})
        self.assertEqual(f.by('q:Prestiti scaduti', 'ordina'), {'Prestito#Data di scadenza', 'Socio#Cognome'})
        self.assertEqual(f.by('q:Prestiti scaduti', 'mostra'),
                         {'Socio#Nome', 'Socio#Cognome', 'Libro#Titolo', 'Copia#Libro', 'Prestito#Data di scadenza'})
        self.assertEqual(f.by('s:Disponibilità libro', 'sceglie'), {'Libro#Codice ISBN'})
        self.assertEqual(f.by('s:Disponibilità libro', 'mostra'), {'Libro#numero di Copie disponibili'})

    def test_screens(self):
        f = self.library
        self.assertEqual(f.by('Screen:Banco', 'mostra'), {'Prestito#scaduto'})
        self.assertEqual(f.by('Screen:Scheda libro', 'mostra', 'le Copie'), {'Copia#Libro', 'Copia#Codice inventario', 'Copia#Stato'})
        # `i Genitori e i Figli, ordinati per Nome`: il Nome di tutti e due.
        self.assertEqual(self.carpool.by('Screen:Gruppo', 'mostra'), {'Famiglia#Nome', 'Genitore#Nome', 'Figlio#Nome'})
        # Il risultato di un'interrogazione è dell'interrogazione, non della schermata.
        self.assertFalse([u for u in f.uses if u['part'] == 'Screen:Prestiti scaduti'])


class EnglishFlowTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.f = Flow(ENGLISH)

    def test_derived_data(self):
        self.assertEqual(self.f.deps['Loan#Due date'], {'Loan#Start date'})
        self.assertEqual(self.f.deps['Loan#overdue'], {'Loan#Due date', 'Loan#active'})

    def test_citations(self):
        c = self.f.cited
        self.assertEqual(c('the Title and the Note of the Tool of the Loan'), ['Tool#Title', 'Tool#Note', 'Loan#Tool'])
        self.assertEqual(c('the overdue Loans of the Neighbor'), ['Loan#overdue', 'Loan#Neighbor'])
        self.assertEqual(c('the Loan is not overdue'), ['Loan#overdue'])
        self.assertEqual(c('a Tool that is available'), ['Tool#Status'])
        self.assertEqual(c('the given Note', 'Tool'), [])  # lo dà l'attore

    def test_writes(self):
        f = self.f
        self.assertEqual(f.by('a:Borrow', 'crea'), {'Loan#Neighbor', 'Loan#Tool', 'Loan#Start date'})
        # `with the given data`: quelli chiesti.
        self.assertEqual(f.by('a:Join', 'crea'), {'Neighbor#Name', 'Neighbor#Email'})
        self.assertEqual(f.by('a:Give back', 'cambia'), {'Loan#Return date', 'Tool#Status'})

    def test_reads(self):
        f = self.f
        self.assertEqual(f.by('a:Borrow', 'controlla'), {'Tool#Status', 'Loan#Neighbor', 'Loan#active'})
        self.assertEqual(f.by('r:Daily reminder', 'sceglie'), {'Loan#overdue'})
        self.assertEqual(f.by('r:Daily reminder', 'manda'), {'Tool#Title', 'Loan#Start date'})
        self.assertEqual(f.by('Screen:Return desk', 'mostra'), {'Loan#Due date'})


class SpanishFlowTest(unittest.TestCase):
    def test_citations(self):
        c = Flow(SPANISH).cited
        self.assertEqual(c('el Título y la Nota de la Herramienta del Préstamo'),
                         ['Herramienta#Título', 'Herramienta#Nota', 'Préstamo#Herramienta'])
        self.assertEqual(c('los Préstamos vencidos del Vecino'), ['Préstamo#Vecino', 'Préstamo#vencido'])
        self.assertEqual(c('el Préstamo no está vencido'), ['Préstamo#vencido'])
        self.assertEqual(c('una Herramienta que está disponible'), ['Herramienta#Estado'])
        self.assertEqual(c('la Nota indicada', 'Herramienta'), [])  # la da el actor
        self.assertEqual(c('el Título común de la Herramienta'), ['Herramienta#Título'])


class GermanFlowTest(unittest.TestCase):
    def test_citations(self):
        c = Flow(GERMAN).cited
        self.assertEqual(c('der Titel und die Notiz des Werkzeugs der Ausleihe'),
                         ['Werkzeug#Titel', 'Werkzeug#Notiz', 'Ausleihe#Werkzeug'])
        self.assertEqual(c('die überfälligen Ausleihen des Nachbarn'), ['Ausleihe#überfällig', 'Ausleihe#Nachbar'])
        self.assertEqual(c('die Ausleihe ist noch nicht überfällig'), ['Ausleihe#überfällig'])
        self.assertEqual(c('ein Werkzeug, das verfügbar ist'), ['Werkzeug#Status'])
        self.assertEqual(c('ein Nachbar, der 3 Ausleihen hat'), ['Ausleihe#Nachbar'])  # il verbo in fondo
        self.assertEqual(c('die Ausleihe und der Nachbar'), [])  # `der` qui non è un genitivo
        self.assertEqual(c('die angegebene Notiz', 'Werkzeug'), [])  # la dà l'attore


class ChineseFlowTest(unittest.TestCase):
    """Il proprietario precede il dato: `工具的名称` è il Nome dell'Attrezzo."""

    @classmethod
    def setUpClass(cls):
        cls.f = Flow(CHINESE)

    def test_citations(self):
        c = self.f.cited
        self.assertEqual(c('借用记录的工具的名称和备注'), ['借用记录#工具', '工具#名称', '工具#备注'])
        self.assertEqual(c('类别的名称和工具的名称'), ['类别#名称', '工具#名称'])  # non quello in fondo
        self.assertEqual(c('邻居的逾期的借用记录'), ['借用记录#邻居', '借用记录#逾期'])
        self.assertEqual(c('借用记录尚未逾期'), ['借用记录#逾期'])
        self.assertEqual(c('一个可借的工具'), ['工具#状态'])
        self.assertEqual(c('工具的状态是已借出'), ['工具#状态'])
        self.assertEqual(c('邻居有3个借用记录'), ['借用记录#邻居'])
        self.assertEqual(c('借用记录和邻居'), [])
        self.assertEqual(c('给定的备注', '工具'), [])  # lo dà l'attore

    def test_the_concept_spoken_of(self):
        first = self.f.names.first
        self.assertEqual(first('邻居的借用记录'), '借用记录')
        self.assertEqual(first('借用记录的工具的名称'), '工具')
        self.assertEqual(first('借用记录，其中邻居为会员'), '借用记录')

    def test_changes(self):
        self.assertEqual(self.f.by('a:归还', 'cambia'), {'借用记录#归还日期', '工具#状态'})
        self.assertEqual(self.f.deps['借用记录#到期日期'], {'借用记录#开始日期'})


class JapaneseFlowTest(unittest.TestCase):
    """Il proprietario precede il dato, e il verbo sta in fondo."""

    @classmethod
    def setUpClass(cls):
        cls.f = Flow(JAPANESE)

    def test_citations(self):
        c = self.f.cited
        self.assertEqual(c('貸出の道具の名称と備考'), ['貸出#道具', '道具#名称', '道具#備考'])
        self.assertEqual(c('分類の名称と道具の名称'), ['分類#名称', '道具#名称'])
        self.assertEqual(c('隣人の延滞の貸出'), ['貸出#隣人', '貸出#延滞'])
        self.assertEqual(c('貸出がまだ延滞でない'), ['貸出#延滞'])
        self.assertEqual(c('貸出は, 有効である'), ['貸出#有効'])
        self.assertEqual(c('隣人は, 貸出を3件を超えて持つことができない'), ['貸出#隣人'])
        self.assertEqual(c('有効な貸出'), ['貸出#有効'])
        self.assertEqual(c('利用可能な道具'), ['道具#状態'])
        self.assertEqual(c('道具の状態は貸出中である'), ['道具#状態'])  # `貸出中` non parla di Prestiti
        self.assertEqual(c('隣人が3件の貸出を持つ'), ['貸出#隣人'])
        self.assertEqual(c('貸出と隣人'), [])
        self.assertEqual(c('入力された備考', '道具'), [])  # lo dà l'attore

    def test_the_concept_spoken_of(self):
        first = self.f.names.first
        self.assertEqual(first('隣人の貸出'), '貸出')
        self.assertEqual(first('貸出の道具の名称'), '道具')

    def test_changes(self):
        self.assertEqual(self.f.by('a:返却', 'cambia'), {'貸出#返却日', '道具#状態'})
        self.assertEqual(self.f.deps['貸出#返却期限'], {'貸出#開始日'})
        self.assertLessEqual({'貸出#隣人', '貸出#道具', '貸出#開始日'}, self.f.by('a:借用', 'crea'))


if __name__ == '__main__':
    unittest.main()
