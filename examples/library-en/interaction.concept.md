# Module: Interaction

The screens through which librarians and members use the system. The actions and the queries
are defined in the other modules; here is where the user finds them. How they look is said by
the layouts (`layouts/`).

Uses: Members, Catalog, Loans.

# Screen: Desk

The screen where the work of the librarian starts.

For: a Librarian.
Initial: yes.

Shows:
- the number of overdue Loans, with the warning "Overdue loans" if greater than 0

Allows:
- go to Member list
- go to Catalog
- go to Return desk
- go to Overdue loans

# Screen: Member list

For: a Librarian.

Shows:
- the result of the query Member list

Allows:
- search, that is perform Member list with a search text
- Register member, then go to Member page of the Member created
- go to Member page, for each Member

# Screen: Member page

For: a Librarian.
About: a Member.

Shows:
- First name, Last name, Card number, Status, Email address, Phone of the Member
- the active Loans of the Member, ordered by Due date
- a warning "Overdue loans" if the Member has at least one overdue Loan
- the result of the query Find copy
- the result of Return copy

Allows:
- search, that is perform Find copy with a search text
- Lend copy, with the Member already chosen, for each Copy of the result of Find copy
- Return copy, for each active Loan
- Suspend member, Reactivate member, Close membership

# Screen: Return desk

From the copy in hand one gets back to who borrowed it.

For: a Librarian.

Shows:
- the result of the query Find copy
- the result of Return copy

Allows:
- search, that is perform Find copy with a search text
- Return copy, for the active Loan of each Copy
- go to Member page of the Member of the active Loan of each Copy

# Screen: Catalog

For: a Librarian, a Member.

Shows:
- the result of the query Catalog

Allows:
- search, that is perform Catalog with a search text
- go to Book page, for each Book (only a Librarian)
- Add book, then go to Book page of the Book created (only a Librarian)

# Screen: Book page

For: a Librarian.
About: a Book.

Shows:
- Title, Authors, Publication year, Genre, ISBN of the Book
- the Copies of the Book, ordered by Inventory code; for each one Inventory code and Status

Allows:
- Add copy, with the Book already chosen
- Send for repair, Return from repair, Withdraw copy, for each Copy

# Screen: Overdue loans

For: a Librarian.

Shows:
- the result of the query Overdue loans

Allows:
- go to Member page of the Member of each Loan

# Screen: My loans

For: a Member.
Initial: yes.

Shows:
- the result of the query My loans

Allows:
- go to Catalog
