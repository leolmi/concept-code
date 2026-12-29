# Module: Members

The registered members and the staff of the library.

# Concept: Member

A person registered with the library, who can borrow books.

Has:
- a Card number (text, format "T-" and a progressive number of at least 5 digits), unique, assigned by the system
- a First name (text of at most 100 characters)
- a Last name (text of at most 100 characters)
- an Email address (email address), unique
- a Phone (phone number), optional
- a Registration date (date), assigned by the system
- a Status

Identified by: First name and Last name.

States: active, suspended, closed.
Initial state: active.
Final states: closed.

Rules:
- The Card number of a new Member is the one after the highest already assigned; the first is "T-00001".
- The Registration date of a new Member is today.

# Actor: Librarian

Staff of the library. Manages catalog, members and loans.

# Actor: Member

Is: a Member not closed.

Sees:
- the Catalog
- only one's own Loans

> Note: a closed Member can no longer use the system; the data stay. For how long
> to keep them is still to be decided.

# Action: Register member

Who: a Librarian.

Requires:
- a First name
- a Last name
- an Email address
- a Phone, optional

When:
- no Member has the same Email address, otherwise "A member with this email address already exists."

Effect:
- a Member is created with the given data and Registration date today

Returns: the Member created.

## Examples

### Registration
Given:
- today is 2026-02-01
- a Member "Anna Bianchi" with Card number "T-00041"
When: a Librarian performs Register member with First name "Mario", Last name "Rossi",
Email address "mario.rossi@example.org".
Then:
- an active Member "Mario Rossi" exists, with Card number "T-00042" and Registration date 2026-02-01

### Email address already in use, written differently
Given:
- a Member "Anna Bianchi" with Email address "anna.bianchi@example.org"
When: a Librarian performs Register member with First name "Anna", Last name "Bianchi",
Email address " Anna.Bianchi@Example.org".
Then: rejected with "A member with this email address already exists."

# Action: Suspend member

Who: a Librarian.

Requires:
- a Member

When:
- the Member is active, otherwise "The member is not active."

Effect:
- the Status of the Member becomes suspended

## Examples

### Suspension
Given: an active Member "Mario Rossi".
When: a Librarian performs Suspend member with Member "Mario Rossi".
Then: the Status of the Member "Mario Rossi" is suspended.

### Member already suspended
Given: a suspended Member "Mario Rossi".
When: a Librarian performs Suspend member with Member "Mario Rossi".
Then: rejected with "The member is not active."

# Action: Reactivate member

Who: a Librarian.

Requires:
- a Member

When:
- the Member is suspended, otherwise "The member is not suspended."

Effect:
- the Status of the Member becomes active

## Examples

### Reactivation
Given: a suspended Member "Mario Rossi".
When: a Librarian performs Reactivate member with Member "Mario Rossi".
Then: the Status of the Member "Mario Rossi" is active.

### Closed member
Given: a closed Member "Mario Rossi".
When: a Librarian performs Reactivate member with Member "Mario Rossi".
Then: rejected with "The member is not suspended."

# Action: Close membership

Who: a Librarian.

Requires:
- a Member

When:
- the Member is not closed, otherwise "The membership is already closed."

Effect:
- the Status of the Member becomes closed

> Note: the membership of a member with open loans cannot be closed. The rule is in the module
> Loans, which knows the loans; it applies to this action too (see Loans, Rules).

## Examples

### Closing
Given: a suspended Member "Mario Rossi".
When: a Librarian performs Close membership with Member "Mario Rossi".
Then: the Status of the Member "Mario Rossi" is closed.

### Membership already closed
Given: a closed Member "Mario Rossi".
When: a Librarian performs Close membership with Member "Mario Rossi".
Then: rejected with "The membership is already closed."

# Query: Member list

Who: a Librarian.

Receives: a search text, optional.

Lists: the Members whose Last name or Card number contains the search text;
all the Members if the search text is missing.
Ordered by: Last name, alphabetical; then First name, alphabetical.
For each:
- the First name and the Last name
- the Card number
- the Status
