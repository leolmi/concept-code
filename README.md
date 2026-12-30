<p align="center">
  <img src="docs/assets/hero.svg" alt="Concept Code: code can be remade, what you know cannot" width="100%">
</p>

<p align="center">
  <b>Code can be remade. What you know cannot.</b><br>
  <i>Software is described. Code is generated.</i><br>
  <sub>Language 0.1 · work in progress · plugin for Claude Code</sub>
</p>

<p align="center">
  <b><a href="https://leolmi.github.io/concept-code/">Visit the site and explore a real program in Atlas</a></b>
</p>

<p align="center">
  <b>Program in your own language:</b><br>
  <a href="examples/hello-en/greetings.concept.md">English</a> ·
  <a href="examples/hello/greetings.concept.md">Italiano</a> ·
  <a href="examples/hello-es/greetings.concept.md">Español</a> ·
  <a href="examples/hello-de/greetings.concept.md">Deutsch</a> ·
  <a href="examples/hello-zh/greetings.concept.md">简体中文</a> ·
  <a href="examples/hello-ja/greetings.concept.md">日本語</a> ·
  <a href="#add-your-language">add yours</a>
</p>

---

AI can now write and rewrite the code. What lasts is the idea: the rules, the know-how, the way the work is done.
Concept Code keeps it in a text of its own, and gives you the tools to evolve it.

**Concept Code** is a structured natural language for programming.
It is written in the words of your own language, reads like a document and has **only one meaning**.
A Concept Code program says **what** the software does: concepts, rules, actions, screens, examples.
It **never** says which technology to use.
AI generates the code, on the most suitable stack, and verifies it against the program.

> A Concept Code program does not change with technology choices.
> Installation, scale, platform and portability change the realization, never the program.

## The idea stays consistent, the software adapts

Software becomes an artifact: it depends on who uses it, where it runs and what is available today. When those
change, you build it again. The program that describes it changes only when the idea does.

- **If you write software**, your work moves to where the decisions are: concepts, rules, limit cases, examples.
  You compare versions by meaning, see what a change touches before making it, and the examples you write become
  the tests of every release.
- **If you produce and sell software**, what you have learned about your customers' work stops being buried in the
  code. It becomes an asset you can read, check with those who know the process, and realize again for another
  customer, another environment, another technology.

## Source code is the new machine code

<p align="center">
  <img src="docs/assets/abstraction.svg" alt="The ladder of abstraction: machine code, assembly, source code, Concept Code" width="100%">
</p>

Nobody writes binary anymore: the compiler does. Concept Code starts from a simple, radical hypothesis:
**with AI, source code becomes a derived product too.** The work moves up one floor, to where
the meaning is: what the software must do, for whom and by which rules.

Two consequences follow.

- **The stack is no longer a choice for life.** Java or TypeScript, cloud or on-premises server,
  web or phone become details of a *release*. AI decides them from the context of use, and
  decides again when the context changes. The program stays as it is.
- **Software does not age along with its technology.** A twenty-year-old business application,
  extracted into Concept Code, can be regenerated on today's stack, and tomorrow on tomorrow's.

## What a Concept Code program looks like

```markdown
# Action: Lend copy

Who: a Librarian.

Requires:
- a Member
- a Copy

When:
- the Member is active, otherwise "The member's card is not active."
- the Member has no overdue Loans, otherwise "The member has overdue loans to return."
- the Copy is available, otherwise "The copy is not available."

Effect:
- a Loan is created with Member the Member, Copy the Copy, Start date today
- the Status of the Copy becomes on loan

## Examples

### Limit reached
Given:
- an active Member "Anna Bianchi" with 5 active Loans that are not overdue
- an available Copy "C-002"
When: a Librarian performs Lend copy with Member "Anna Bianchi" and Copy "C-002".
Then: rejected with "The member has reached the loan limit."
```

A librarian reads it and says *"yes, that's how it works"*. An AI reads it and has nothing to
guess: every capitalized term is defined, every rejection has its message, every example becomes
a test.

> This is an excerpt from [examples/library-en](examples/library-en/loans.concept.md).
> The same program exists in Italian, in [examples/library](examples/library/concept.md).

## Program in your own language

Almost every programming language makes you write in English: `if`, `return`, `class`, wherever you
were born. In Concept Code **the language you program in is the one you speak**. This is not a translated
interface or manual: the source itself, from keywords to whole sentences, is Italian, German
or Japanese, with that language's grammar and word order.

The same line of the same program, in the six languages available today:

| Language | Source code | Full example |
|---|---|---|
| English | `When: a Visitor performs Greet with Name "Anna".` | [hello-en](examples/hello-en/greetings.concept.md) |
| Italiano | `Quando: un Visitatore esegue Saluta con Nome "Anna".` | [hello](examples/hello/greetings.concept.md) |
| Español | `Cuando: un Visitante ejecuta Saludar con Nombre "Anna".` | [hello-es](examples/hello-es/greetings.concept.md) |
| Deutsch | `Wenn: ein Besucher Begrüßen mit Name "Anna" ausführt.` | [hello-de](examples/hello-de/greetings.concept.md) |
| 简体中文 | `当：一名访客执行打招呼，其中姓名为“安娜”。` | [hello-zh](examples/hello-zh/greetings.concept.md) |
| 日本語 | `実行：訪問者が、名前を「アンナ」として、声かけを実行する。` | [hello-ja](examples/hello-ja/greetings.concept.md) |

To the tools these lines are the same thing: each language is tied to one language-neutral
[ontology](docs/07-ontology.md), and tests verify that equivalent programs are read as the same structure.
The checker's messages and Atlas speak the language of the program too.

Localized programming is not a new idea: [Hedy](https://hedy.org) and [Scratch](https://scratch.mit.edu) do it
for teaching, [Gherkin](https://cucumber.io/docs/gherkin/languages/) for test scenarios. Concept Code does it for the
source of the whole software.

### Add your language

A language is **one file**, its [lexicon](tools/lexicon): keywords, sentence forms, word endings and messages.
Copy [en.json](tools/lexicon/en.json), translate it, and this command tells you what is still missing:

```
python -I tools/concept.py lexicon
```

There is no compiler to rewrite. Only a grammar that works in a way not met before may need a change to the
parser; verbs at the end of the sentence (German, Japanese) and text without spaces or capitals (Chinese,
Japanese) are already covered. [CONTRIBUTING](CONTRIBUTING.md) has the details.

Spanish, German, Chinese and Japanese are still waiting for a review by native speakers: if one
of them is yours, correcting a sentence is already a valuable contribution.

## Atlas: see the program

If the program is the source, you need to find your way around it without reading every file. **Atlas**
draws it as a wiring diagram, computed from the text by deterministic tools, with no AI involved: who uses the
software, from which screens, what each action reads and writes, and what leaves the system.

<p align="center">
  <img src="docs/assets/atlas.png" alt="Atlas showing the example Limit reached: the path from the librarian to the action Lend copy, stopped in red by the loan limit, with the data that stops it" width="100%">
</p>

This is the *Limit reached* example above: the path from the librarian to the action, the rule that stops it
and, in red, the data that rule looks at.

**It is not another IDE.** Atlas is a page in your browser that fills itself from the repositories and files already on
your computer: nothing to import, nothing to keep up to date by hand. You keep writing in the editor you already use.

It answers the questions you ask before touching anything:

- **How does it work?** Pick an action, a piece of data or a task and see only its path, with the rest hidden.
- **What if I change it?** See everything that depends on an element, or on a single rule.
- **What changed?** Compared with any git revision, what was added, changed or removed, and who uses it
  (`atlas <project> --open --from <revision>`).
- **What is missing?** Actions nobody can reach, rejections without an example, data nobody reads: each with
  its reason, ready to hand over to the AI.

Atlas is for reading only: the program stays in the text, and the map is always derived from it.
Try it [on the site](https://leolmi.github.io/concept-code/en/#atlas), with nothing to install, or on your computer:

```
python -I tools/concept.py atlas examples/library-en --open
```

### All your products

`home` opens one page with every project you work on, whether or not it is written in Concept Code: what is broken,
what is half done, what is missing, your notes and your favorites. From there you open Atlas, the folder, your
editor or a Claude session. The state is computed from git, the programs and their releases; nothing is written in your projects.

```
python -I tools/concept.py home <folder that contains your projects>
```

## One program, many realizations

<p align="center">
  <img src="docs/assets/flow.svg" alt="Program, layout and profile produce releases on different stacks; existing software is extracted into Concept Code" width="100%">
</p>

| | What it contains | When it changes |
|---|---|---|
| **Program** | the *what*: concepts, rules, actions, screens, examples | when the domain changes |
| **Layout** | the *look*: arrangement and style, with no components or libraries | when the visual design changes |
| **Profile** | the *context of use*: how many users, where, with which constraints and priorities | when the people using it change |
| **Release** | code, tests and the `.concept/` folder, with every technical decision justified and traced | it is regenerated |

"Exactly the same software" is not a promise about the code: it is **verified**. Every
realization, on any stack, must pass the program's examples and properties.

### The first experiment: one program, two stacks

The [Library](examples/library/concept.md) (version 1.2, in Italian) has been realized twice, from the same text, for two
opposite contexts of use. The AI proposed the stacks from the profiles, and a person confirmed them.

| | [library-cloud](examples/library-cloud) | [library-school](examples/library-school) |
|---|---|---|
| **Context of use** | [neighborhood library](examples/library/profiles/neighborhood.profile.concept.md), no server to manage | [school](examples/library/profiles/school.profile.concept.md), one PC, works without internet |
| **Stack** | JavaScript on Cloudflare Workers | one Go executable |
| **Data** | SQLite in a Durable Object | a SQLite file on the PC |
| **Pages** | single page in the browser | prepared by the server |
| **Librarians sign in with** | a link received by email | name and password |
| **Program examples passed** | **42 of 42** | **42 of 42** |
| **Program properties passed** | **2 of 2** | **2 of 2** |

*Tests last run on 29 December 2026.*

**What stays the same:** rules, rejections and their messages, fines, reminders.
**What diverges:** what the program leaves open, such as how people sign in, how long lists are split, backups.
Each choice is recorded with its reason, for [cloud](examples/library-cloud/.concept/decisions.md)
and for [school](examples/library-school/.concept/decisions.md).

**What it does not prove yet:**

- the tests were written by the AI from the program's examples, once per stack: a common example runner does not exist yet;
- neither release is in real use: the first has never been deployed to Cloudflare, the second never installed in a
  school, and neither has sent email from a real mailbox;
- it is one small program, realized by its own authors. **Trying another one is the most useful thing you can do.**

To run the tests yourself, with Node.js 24 in the first folder and Go 1.27 in the second:

```
cd examples/library-cloud
node --test
```

```
cd examples/library-school
go test ./...
```

## There and back

- **Writing (Concept Code → software).** You describe the software, letting the AI interview you if you
  like. You choose a profile and a layout, and the AI builds a release. Later changes reach the
  release in a targeted way, driven by the *semantic diff* of the program rather than a
  line-by-line one.
- **Extraction (software → Concept Code).** Existing software (Java/Spring, SQL/Oracle, Angular…) is
  translated into Concept Code in a repeatable way: deterministic inventories, fixed rules, frozen
  decisions, traceability back to the original code. The original becomes the first release, and
  modernizing it means regenerating it.

## Principles

| | |
|---|---|
| **Readable by those who know the domain** | no obscure symbols, no mandatory technical jargon |
| **Only one meaning** | a sentence that allows two is an error in the program, not a choice for the AI |
| **Technology-independent** | no database, framework or protocol in the program |
| **No silent ambiguity** | where the program is silent, the AI asks or applies a declared convention |
| **Verifiable** | examples and properties are part of the program and become tests |
| **Plain text** | Markdown, git, diff: no tool is required to read it |

**It is not** a prompt: it defines the software, it does not ask for it to be invented. **It is
not** documentation: it *is* the software. **It is not** low-code: it depends on no platform.
**It is not** COBOL: the words are those of a natural language, but the content is the *what*,
not the *how*.

## Why now

The idea of describing software without its technology is as old as computing: COBOL, MDA and
executable UML all tried. Something was missing to bridge the gap between the description and the
code. Now it exists: an AI that **reads** natural language, **writes** code on any stack and
**verifies** the result. Concept Code is the language that gives it an unambiguous text to start from.
Lessons and differences are in [Prior art](docs/en/05-prior-art.md).

## Status

Concept Code is **being defined** (language 0.1). Today there are:

- the language definition and its [ontology](docs/07-ontology.md);
- the [deterministic core tools](tools/README.md): parser, checker, index, semantic diff,
  [Atlas](#atlas-see-the-program) and an MCP server (standard Python only);
- a plugin for Claude Code with skills to create, maintain, realize, evolve and extract a Concept Code
  project;
- a complete example, the [Library](examples/library-en/concept.md), with two opposite profiles
  and [a release for each](#the-first-experiment-one-program-two-stacks), on different stacks.

Next steps: the frozen interpretation (`concept.lock`), a common example runner and the two Library releases
tried in real use.

## Try it (Claude Code)

```
/plugin marketplace add leolmi/concept-code
/plugin install concept@concept-code
```

To update it, from the terminal:

```
claude plugin marketplace update concept-code
claude plugin update concept@concept-code
```

The plugin has no version number: every commit is a new version, so an update always sees it.

Python 3 is required (standard library only). Every time a `.concept.md` file is written, the plugin
runs the checker and reports that file's errors to the AI.

The plugin also starts an MCP server (`concept mcp`), so the AI can check, read and compare the program and
see what you selected in Atlas, the map you open with `concept atlas <project> --open`. It can also open the home,
read the state of your products and keep your notes. If Python is not called
`python` on your system, set `CONCEPT_PYTHON` (for example to `python3`).

| Skill | What it is for |
|---|---|
| [concept-new](skills/concept-new/SKILL.md) | create a Concept Code project from scratch by interviewing the user |
| [concept](skills/concept/SKILL.md) | work in a Concept Code project: find your way around, edit, check, see the semantic diff |
| [concept-realize](skills/concept-realize/SKILL.md) | build a release: code, tests derived from the examples, `.concept/` folder |
| [concept-evolve](skills/concept-evolve/SKILL.md) | bring program changes into a release, touching only what changed |
| [concept-extraction](skills/concept-extraction/SKILL.md) | extract a Concept Code program from existing software in a repeatable way |

## Documentation

Vision, architecture and prior art are in English; the other documents are in Italian for now.

| Document | Contents |
|---|---|
| [Vision and principles](docs/en/01-vision.md) | What Concept Code is, why, and the principles that guide it |
| [Architecture](docs/en/02-architecture.md) | Program, layout, profile, interpretation, release and `.concept/`, equivalence |
| [Language (draft 0.1)](docs/03-language.md) | Lexicon, types, constructs, syntax, diagnostics |
| [Extraction](docs/06-extraction.md) | From existing software to Concept Code: the five layers, the procedure, verification |
| [Ontology](docs/07-ontology.md) | The metamodel: classes, properties, constraints |
| [Ideas, doubts, proposals](docs/04-ideas-doubts-proposals.md) | Open questions, risks, next steps |
| [Prior art and lessons](docs/en/05-prior-art.md) | Similar languages and approaches, and what they teach |
| [Glossary](docs/glossary.md) | The terms used in the documentation |

## Get involved

Concept Code is an ambitious idea and still an open one. The decisions to make, the doubts and the risks
are collected in [Ideas, doubts, proposals](docs/04-ideas-doubts-proposals.md), each with a code
to cite. Criticism, real cases and example programs are the most valuable contributions.

[CONTRIBUTING](CONTRIBUTING.md) explains how to bring a case, discuss the language or work on the tools.

## License

Copyright 2026 leolmi. Released under the [Apache License 2.0](LICENSE).
