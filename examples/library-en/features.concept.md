# Module: Features

What the system does and what librarians and members get from it.

Uses: Members, Catalog, Loans.

# Feature: Lending and returning

A member takes a copy home for 30 days, within the loan limit and only when in good
standing. On return the system calculates the fine for the delay; it is paid at the
desk. For every copy one sees whether it is available or who has it.

Consults: Find copy.
Actions: Lend copy, Return copy.

# Feature: Keeping track of due dates

The system reminds the members of the due date three days before, shows each of them their own loans and
shows the librarians the late ones.

Consults: Overdue loans, My loans.
Reactions: Due date reminder.

# Feature: Consulting the catalog

Librarians and members look for a book by title or author and see how many copies are available.

Consults: Catalog.
Services: Book availability.

# Feature: Managing books and copies

The books in the catalog and the life of each of their copies: arrival, repair, withdrawal.

Actions: Add book, Add copy, Send for repair, Return from repair,
Withdraw copy.

# Feature: Managing members

The registrations and the status of each card, which decides who can borrow.

Consults: Member list.
Actions: Register member, Suspend member, Reactivate member, Close membership.

# Task: Lend a copy

For: a Librarian.
Result: the member leaves with the copy and the loan is recorded.
Consults: Member list, Find copy.
Actions: Lend copy.

# Task: Take a copy back

For: a Librarian.
Result: the copy is available again and the member knows whether a fine is due.
Consults: Find copy.
Actions: Return copy.

# Task: Chase those who are late

For: a Librarian.
Result: knows who has not returned what, for how many days, and how to contact them.
Consults: Overdue loans.

# Task: Register a person

For: a Librarian.
Result: the person has a card and can borrow.
Consults: Member list.
Actions: Register member.

# Task: Decide who can use the card

For: a Librarian.
Result: those who must not borrow books cannot do so, and those back in good standing can do it
again.
Consults: Member list.
Actions: Suspend member, Reactivate member, Close membership.

# Task: Make a book available

For: a Librarian.
Result: the book is found in the catalog and its copies can be lent.
Consults: Catalog.
Actions: Add book, Add copy.

# Task: Take care of a damaged copy

For: a Librarian.
Result: the copy is not lent until it is repaired, or it leaves lending for good.
Consults: Catalog.
Actions: Send for repair, Return from repair, Withdraw copy.

# Task: Find a book to read

For: a Member.
Result: knows whether the library has the book and whether a copy is available.
Consults: Catalog.

# Task: Return on time

For: a Member.
Result: knows what to bring back and by when, without having to remember it.
Consults: My loans.
Reactions: Due date reminder.
