# Program: Library

A library lends books to its members and knows at any moment which copies are out, who has
them and when they are due back.

Version: 1.2
Language version: 0.1
Language: English

## Intent

A library lends books to its members. Today it keeps track of the loans in a paper register:
it does not know for certain which copies are out, it discovers delays only when somebody looks
for them, and members forget the due dates.

The software lets the librarians know at any moment which copies are available, who has
borrowed what and since when, and apply the rules on limits, due dates and fines in the same
way for everybody. It lets the members consult the catalog, see their own loans
and receive a reminder before the due date.

Out of scope:
- purchase and bibliographic cataloging of the books (only what lending needs is recorded)
- loans between different libraries
- payment of the fines (the software calculates them; they are paid at the desk)
- reservation of copies
- management of the staff accounts and of the way to sign in (they depend on the profile)

## Reading

The modules are in the order in which they are best read. Layouts and profiles are not part of the
program: they describe the look and the contexts of use.

Modules:
1. Members (members.concept.md): who uses the library, the members and the staff.
2. Catalog (catalog.concept.md): the books and their physical copies, with the status of each copy.
3. Loans (loans.concept.md): loans, returns, fines, reminders. It is the heart of the program.
4. External systems (external.concept.md): the email.
5. Interaction (interaction.concept.md): the screens of librarians and members.
6. Features (features.concept.md): what the system does and what those who use it get from it.

Catalog uses Members; Loans uses Members, Catalog and External systems;
Interaction uses all the previous ones; Features uses Members, Catalog and Loans.

Known layouts:
- layouts/classic: sober, dense at the desk, airy for the members; it adapts to the phone

Known profiles:
- profiles/neighborhood.profile.concept.md: a neighborhood library, minimum cost
- profiles/school.profile.concept.md: a school library, on a PC of the school, without the cloud
- profiles/national-network.profile.concept.md: the national network of libraries, high reliability

## Project rules

Conventions:
- Time zone: Europe/Rome
- Currency: euro
- Amount rounding: to the cent, half up
- Calendar: calendar days
- Texts without a declared length: at most 200 characters
- Text comparison: ignoring upper and lower case; leading and trailing spaces ignored
- Unavailable actions on screens: shown as unavailable
- Leaving with unsaved changes: confirmation is asked before losing them
- Always available commands: go to Desk (only a Librarian); go to My loans (only a Member)

Guarantees:
- No confirmed action is lost.
- Every action on Loans and Copies is recorded with who performed it and when.
- Dates are shown in the form dd/mm/yyyy (09/04/2026), in the messages sent too.
- First name, Last name, Email address and Phone of the Member are personal data.
