# Contributing to Concept Code

Concept Code is a language still being defined. What helps most right now is not code: it is **real cases
that put the language to the test**.

You can write in **English or Italian**, in issues and pull requests alike. *Si può scrivere in
italiano, ovunque.*

## Ways to contribute

| You are… | You can… |
|---|---|
| an analyst or a domain expert | describe a piece of software you know, and tell us where Concept Code cannot say it |
| a developer | work on the [core tools](tools/README.md): parser, checker, index, semantic diff |
| the keeper of a legacy system | try the [extraction](docs/06-extraction.md) and report what it gets wrong |
| interested in languages | challenge the [open questions](docs/04-ideas-doubts-proposals.md) |

New here? Look for the
[good first issues](https://github.com/leolmi/concept-code/issues?q=is%3Aissue+is%3Aopen+label%3A%22good+first+issue%22).

## Bringing a real case

Open an issue with:

1. what the software does and for whom, in a few lines;
2. the rule, action or screen that is hard to express, in your own words;
3. your attempt in Concept Code, if you made one, even a wrong one.

Do not include confidential data or code you are not allowed to share. Change the names if needed.

## Discussing the language

Open questions have a stable code (`A1`, `B12`, `C4`…) in
[Ideas, doubts, proposals](docs/04-ideas-doubts-proposals.md). Cite the code in your issue. The
most useful argument is an example: a sentence that is ambiguous, or that cannot be written.

Please open an issue **before** a pull request that changes the language: its definition, ontology,
tools and skills have to move together.

## Working on the tools

You need Python 3 and git. There is nothing to install: the tools use the standard library only,
and they must stay that way.

```
git clone https://github.com/leolmi/concept-code.git
cd concept-code
python -I tools/tests/run.py
python -I tools/concept.py check examples/library
```

Some things to know before you start:

- **One file per language, written by hand**: `tools/lexicon/<code>.json` holds keywords, sentence forms and
  word endings, tied to the identifiers of [the ontology](docs/07-ontology.md), which contains no language.
  To add a language, copy `en.json` and translate it; `python -I tools/concept.py lexicon` says what is
  missing. An identifier added to the ontology must be added to every language.
- **No natural-language word in the parser or checker logic.** Words come from the lexicon,
  and so do the messages of every tool (`messages`), in the language of the program. Where there is no program,
  the command line speaks the language of the system and the MCP server speaks English.
- **Every diagnostic code has its defect** in `tools/tests/fixtures/defects`. A new code needs one.
- **Expected results** are in `tools/tests/expected`. If you change them on purpose, regenerate
  them with the variable `CONCEPT_UPDATE_EXPECTED=1` set, then read the difference before committing.

## Pull requests

- One topic per pull request, with the reason for the change in the description.
- The tests pass, and the example programs you touched have no errors with `concept.py check`.
- AI-assisted work is welcome. You answer for it: read it and test it before you send it.

Contributions are released under the project's [Apache License 2.0](LICENSE).
