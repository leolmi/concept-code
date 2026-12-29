# Module: Catalog

The books and their physical copies.

Uses: Members.

# Concept: Book

A title in the catalog, no matter how many physical copies of it exist.

Has:
- an ISBN (standard book code), unique
- a Title (text of at most 300 characters)
- one or more Authors (text)
- a Publication year (whole number), optional
- a Genre (one of: novel, essay, poetry, children, other)
- zero or more Copies

Identified by: Title.

Rules:
- Two ISBNs that differ only in hyphens or spaces are the same ISBN.
- A 10-digit ISBN and the corresponding 13-digit one are the same ISBN.
- The number of available Copies of a Book is the number of Copies of the Book with Status available.

# Concept: Copy (plural: Copies)

A physical exemplar of a Book, with its label on the spine.

Has:
- an Inventory code (text, format "C-" and a progressive number of at least 3 digits), unique, assigned by the system
- a Book
- a Status

Identified by: Inventory code.

States: available, on loan, under repair, withdrawn.
Initial state: available.
Final states: withdrawn.

Rules:
- The Inventory code of a new Copy is the one after the highest already assigned; the first is "C-001".

# Action: Add book

Who: a Librarian.

Requires:
- an ISBN
- a Title
- one or more Authors
- a Publication year, optional
- a Genre

When:
- no Book has the same ISBN, otherwise "The book is already in the catalog."

Effect:
- a Book is created with the given data

Returns: the Book created.

## Examples

### New book
Given: no Book.
When: a Librarian performs Add book with ISBN "9788845200014",
Title "The Name of the Rose", Authors "Umberto Eco", Publication year 1980, Genre novel.
Then: a Book "The Name of the Rose" exists without Copies.

### Book already in the catalog
Given: a Book "The Name of the Rose" with ISBN "9788845200014".
When: a Librarian performs Add book with ISBN "9788845200014",
Title "The Name of the Rose (new edition)", Authors "Umberto Eco", Genre novel.
Then: rejected with "The book is already in the catalog."

### Same code, written differently
Given: a Book "The Name of the Rose" with ISBN "9788845200014".
When: a Librarian performs Add book with ISBN "<ISBN>",
Title "The Name of the Rose", Authors "Umberto Eco", Genre novel.

| ISBN              | Then                                                |
|-------------------|-----------------------------------------------------|
| 978-88-452-0001-4 | rejected with "The book is already in the catalog." |
| 88-452-0001-9     | rejected with "The book is already in the catalog." |

# Action: Add copy

Who: a Librarian.

Requires:
- a Book

Effect:
- a Copy is created with Book the Book

Returns: the Copy created.

## Examples

### New copy
Given:
- a Book "The Name of the Rose" with a Copy "C-041"
When: a Librarian performs Add copy with Book "The Name of the Rose".
Then: an available Copy "C-042" of the Book "The Name of the Rose" exists.

# Action: Send for repair

Who: a Librarian.

Requires:
- a Copy

When:
- the Copy is available, otherwise "Only an available copy can be sent for repair."

Effect:
- the Status of the Copy becomes under repair

## Examples

### Repair
Given: an available Copy "C-001".
When: a Librarian performs Send for repair with Copy "C-001".
Then: the Status of the Copy "C-001" is under repair.

### Repair of a copy on loan
Given: a Copy "C-001" on loan.
When: a Librarian performs Send for repair with Copy "C-001".
Then: rejected with "Only an available copy can be sent for repair."

# Action: Return from repair

Who: a Librarian.

Requires:
- a Copy

When:
- the Copy is under repair, otherwise "The copy is not under repair."

Effect:
- the Status of the Copy becomes available

## Examples

### Back from repair
Given: a Copy "C-001" under repair.
When: a Librarian performs Return from repair with Copy "C-001".
Then: the Status of the Copy "C-001" is available.

### Copy not under repair
Given: an available Copy "C-001".
When: a Librarian performs Return from repair with Copy "C-001".
Then: rejected with "The copy is not under repair."

# Action: Withdraw copy

Who: a Librarian.

Requires:
- a Copy

When:
- the Copy is not on loan, otherwise "A copy on loan cannot be withdrawn."
- the Copy is not withdrawn, otherwise "The copy is already withdrawn."

Effect:
- the Status of the Copy becomes withdrawn

## Examples

### Withdrawal from repair
Given: a Copy "C-001" under repair.
When: a Librarian performs Withdraw copy with Copy "C-001".
Then: the Status of the Copy "C-001" is withdrawn.

### Withdrawal of a copy on loan
Given: a Copy "C-001" on loan.
When: a Librarian performs Withdraw copy with Copy "C-001".
Then: rejected with "A copy on loan cannot be withdrawn."

### Withdrawal of a copy already withdrawn
Given: a withdrawn Copy "C-001".
When: a Librarian performs Withdraw copy with Copy "C-001".
Then: rejected with "The copy is already withdrawn."

# Query: Catalog

Who: a Librarian, a Member.

Receives: a search text, optional.

Lists: the Books whose Title or one of the Authors contains the search text;
all the Books if the search text is missing.
Ordered by: Title, alphabetical.
For each:
- the Title
- the Authors
- the number of available Copies

## Examples

### Search by author
Given:
- a Book "The Name of the Rose" by "Umberto Eco" with 2 available Copies
- a Book "Foucault's Pendulum" by "Umberto Eco" with 1 Copy on loan
- a Book "If This Is a Man" by "Primo Levi" with 1 available Copy
When: a Member performs Catalog with search text "eco".
Then: the result is

| Title                | Authors     | Available copies |
|----------------------|-------------|-----------------:|
| Foucault's Pendulum  | Umberto Eco | 0                |
| The Name of the Rose | Umberto Eco | 2                |

# Exposed service: Book availability

For: authorized external systems (for example the city portal).
Receives: an ISBN.
Responds: the number of available Copies of the Book; "unknown" if the Book does not exist.

## Examples

### Known book
Given: a Book with ISBN "9788845200014" with 2 available Copies and 1 Copy on loan.
When: Book availability is requested with ISBN "9788845200014".
Then: the response is 2.

### Unknown book
Given: no Book with ISBN "9788804000013".
When: Book availability is requested with ISBN "9788804000013".
Then: the response is "unknown".
