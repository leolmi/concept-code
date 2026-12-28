"""Prove non derivate da esempi (contate a parte): regole che nessun esempio copre, e il servizio locale."""

import json
import os
import sys
import threading
import unittest
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import serve  # noqa: E402
from greetings import Refused, greet  # noqa: E402


class NameLength(unittest.TestCase):
    """Richiede: un Nome (testo di al più 50 caratteri). Proposta di esempio per il programma."""

    def test_50_caratteri(self):
        self.assertEqual(greet("a" * 50), "Ciao, %s!" % ("a" * 50))

    def test_51_caratteri(self):
        with self.assertRaises(Refused) as r:
            greet("a" * 51)
        self.assertEqual(r.exception.message, "Scrivi il tuo nome, al più 50 caratteri.")


class NameOnOneLine(unittest.TestCase):
    """Un testo sta su una riga (linguaggio §3); a capo all'inizio e alla fine sono spazi intorno."""

    def test_a_capo_nel_nome(self):
        for name in ("Anna\nBianchi", "Anna\r\nBianchi", "Anna\rBianchi"):
            with self.subTest(name), self.assertRaises(Refused) as r:
                greet(name)
            self.assertEqual(r.exception.message, "Scrivi il tuo nome, al più 50 caratteri.")
        self.assertEqual(greet("Anna\n"), "Ciao, Anna!")


class LocalService(unittest.TestCase):
    """Base: avvia il servizio locale. Non contiene prove."""

    @classmethod
    def setUpClass(cls):
        cls.server = serve(0)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.url = "http://127.0.0.1:%d" % cls.server.server_address[1]

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def post(self, body):
        req = urllib.request.Request(self.url + "/saluta", json.dumps(body).encode(),
                                     {"Content-Type": "application/json"})
        with urllib.request.urlopen(req) as r:
            return json.loads(r.read().decode("utf-8"))


class Service(LocalService):
    """Screen:Benvenuto e Action:Saluta attraverso il servizio locale."""

    def test_pagina(self):
        with urllib.request.urlopen(self.url + "/") as r:
            self.assertIn("<h1>Benvenuto</h1>", r.read().decode("utf-8"))

    def test_saluta(self):
        self.assertEqual(self.post({"nome": "Anna"}), {"risultato": "Ciao, Anna!"})

    def test_nome_mancante(self):
        self.assertEqual(self.post({}), {"rifiutata": "Scrivi il tuo nome, al più 50 caratteri."})


class HostileText(LocalService):
    """Testi ostili (linguaggio §6.1): un testo è sempre un dato, mai un'istruzione."""

    TEXTS = [
        "<script>alert(1)</script>",
        "<img src=x onerror=alert(1)>",
        '"><b>Anna</b>',
        "&lt;b&gt;Anna&amp;",
        "'; alert(1); //",
        "{Nome} {} {0.__class__}",
        "%s %(nome)s",
        '\\", "rifiutata": "x',
    ]

    def test_testi_ostili_dal_servizio(self):
        for text in self.TEXTS:
            with self.subTest(text):
                self.assertEqual(self.post({"nome": text}), {"risultato": "Ciao, %s!" % text})

    def test_testi_ostili_risposta_non_e_una_pagina(self):
        req = urllib.request.Request(self.url + "/saluta", json.dumps({"nome": self.TEXTS[0]}).encode())
        with urllib.request.urlopen(req) as r:
            self.assertEqual(r.headers.get_content_type(), "application/json")

    def test_testi_ostili_la_pagina_scrive_solo_testo(self):
        # Controllo sul codice della pagina: il comportamento nel browser è nella prova dal vivo.
        with urllib.request.urlopen(self.url + "/") as r:
            page = r.read().decode("utf-8")
        self.assertIn("risultato.textContent = out.risultato", page)
        self.assertNotRegex(page, r"innerHTML|outerHTML|insertAdjacentHTML|document\.write|eval\(")


if __name__ == "__main__":
    unittest.main()
