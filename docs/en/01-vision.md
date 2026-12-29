# Vision and principles

> Translated from the [Italian original](../01-vision.md), which remains the reference.

## The idea

Today software exists as **code**: a text written for a machine, in a language tied to a
technology (Java, TypeScript, COBOL, SQL…). The meaning of the software (what it does, for whom,
by which rules) is buried inside technical choices that have nothing to do with that meaning:
frameworks, databases, protocols, libraries.

Concept Code turns the relationship around:

- the **Concept Code program** is the software's source of truth and expresses only its meaning;
- the **realization** (the executable code) is a derived product, which the AI generates by
  choosing the technology best suited to the intended use;
- changing technology does not touch the Concept Code program: the realization is regenerated.

Concept Code is therefore **the total abstraction of software**: it is independent of the technology
stack, just as an algorithm described in a book is independent of the language it will be
implemented in.

## What Concept Code is not

- **It is not free natural language.** Natural language is ambiguous by nature. Concept Code is a
  *controlled natural language*: it looks like Italian (or English), but it has a defined
  vocabulary, a fixed structure and rules that remove ambiguity.
- **It is not a prompt.** A prompt asks the AI to "invent" the software; a Concept Code program
  *defines* it. Where the program is silent, the AI does not improvise: it reports the gap or
  applies a declared convention.
- **It is not documentation.** Documentation describes the software and ages; the Concept Code
  program *is* the software, and the realization is verified against it.
- **It is not low-code.** There are no graphical components tied to a platform: there is text,
  portable anywhere, versioned with git, readable without tools.

## The two directions

1. **Writing (Concept Code → software).** You write the Concept Code program and declare the
   realization profile (where and how it will be used); the AI produces the realization and
   verifies it.
2. **Extraction (software → Concept Code).** Existing software, written in any language, is
   translated into Concept Code. From then on it can be regenerated on any stack: modernization,
   migration and porting become a regeneration.

## Principles

### P1 — Readable by a human who is not a programmer
Someone who knows the domain (an analyst, a process owner, a customer) must be able to read a
Concept Code program and say "yes, that's how it works" or "no, this is wrong".
No obscure symbols, no mandatory technical jargon.

### P2 — Only one meaning
Every normative sentence of a Concept Code program has **one and only one** interpretation.
If a sentence allows two, it is an error in the program, not a choice for the AI.

### P3 — Independent of technology
Databases, languages, frameworks, protocols, internal formats and architectures do not appear in a
Concept Code program. Only domain concepts, rules, behaviors and interactions do. Standards come
in only when they are **observable requirements** (e.g. "exports in CSV format", "the tax code is
valid according to the rules of the Italian Revenue Agency"), never as an implementation choice.

### P4 — The what in the program, the how in the profile
Everything that depends on the context of use (number of users, platforms, installation, costs,
customer constraints) belongs to the **realization profile**, separate from the program.
The same program with different profiles produces different, equivalent realizations.

### P5 — No silent ambiguity
The AI never fills a gap in the program silently. Every decision the program does not determine
is either put to the author, or taken according to a **declared convention** and recorded visibly.

### P6 — Verifiable
A Concept Code program contains its own **examples** and its own **properties**. They are what
gives meaning to the sentence "the realization does exactly what the program says": any
realization, on any stack, must pass them.

### P7 — Complete for observable behavior
The Concept Code program must be enough to reproduce the behavior of the software as seen by those
who use it (people and other systems). What cannot be observed from outside does not belong in the
program.

### P8 — Composable
Concept Code programs are divided into modules, reused and extended, just like code.

### P9 — Plain text
A Concept Code program is UTF-8 text, readable with any editor, manageable with git, comparable
with a diff. No binary format, no mandatory tool to read it.

## Who writes Concept Code

- **Analysts and domain experts** write and read concepts, rules and examples.
- **Developers** refine the program, write the profiles, verify the realizations and take care of
  the difficult parts (procedures, integrations).
- **The AI** helps with writing (it proposes, and reports gaps and contradictions), interprets,
  realizes, verifies, and extracts Concept Code from existing software.

The goal is for analyst and developer to work **on the same text**.
