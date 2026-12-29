# Module: Loans

Loans, returns, fines and reminders.

Uses: Members, Catalog, External systems.

Rules:
- If the system is down at 08:00, the reaction Due date reminder runs as soon as the
  system restarts, if the day is still the same; otherwise, for that day, the reaction does not run.

# Concept: Loan

Records that a Member has taken a Copy home.

Has:
- a Member
- a Copy
- a Start date (date)
- a Return date (date), optional
- a Fine (amount), optional

Rules:
- The Due date of a Loan is the Start date plus 30 days.
- A Loan is active when the Return date is missing.
- A Loan is overdue when active and with the Due date before today.
- A Member cannot have more than 5 active Loans,
  otherwise "The member has reached the loan limit."
- A closed Member cannot have active Loans,
  otherwise "The member still has loans to return."

Properties:
- A Copy is never in two active Loans.
- A Copy is on loan if and only if an active Loan of that Copy exists.

## Examples

### The membership of a member with open loans cannot be closed
The rule on closed members also applies to the action Close membership of the module Members.

Given:
- an active Member "Mario Rossi" with an active Loan
When: a Librarian performs Close membership with Member "Mario Rossi".
Then: rejected with "The member still has loans to return."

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

Returns: the Loan created.

## Examples

### Normal loan
Given:
- today is 2026-03-10
- an active Member "Mario Rossi", without Loans
- an available Copy "C-001" of the Book "The Name of the Rose"
When: a Librarian performs Lend copy with Member "Mario Rossi" and Copy "C-001".
Then:
- a Loan of "Mario Rossi" for "C-001" exists with Due date 2026-04-09
- the Status of the Copy "C-001" is on loan

### Limit reached
Given:
- an active Member "Anna Bianchi" with 5 active Loans that are not overdue
- an available Copy "C-002"
When: a Librarian performs Lend copy with Member "Anna Bianchi" and Copy "C-002".
Then: rejected with "The member has reached the loan limit."

### Several reasons for rejection: the first one counts
Given:
- a suspended Member "Luca Verdi"
- a Copy "C-003" under repair
When: a Librarian performs Lend copy with Member "Luca Verdi" and Copy "C-003".
Then: rejected with "The member's card is not active."

### Member with an overdue loan
Given:
- today is 2026-04-12
- an active Member "Mario Rossi" with an active Loan with Start date 2026-03-10
- an available Copy "C-002"
When: a Librarian performs Lend copy with Member "Mario Rossi" and Copy "C-002".
Then: rejected with "The member has overdue loans to return."

### Copy not available
Given:
- an active Member "Mario Rossi", without Loans
- a Copy "C-003" under repair
When: a Librarian performs Lend copy with Member "Mario Rossi" and Copy "C-003".
Then: rejected with "The copy is not available."

# Action: Return copy

Who: a Librarian.

Requires:
- a Loan

When:
- the Loan is active, otherwise "The loan has already been closed."

Effect:
- the Return date of the Loan becomes today
- the Fine of the Loan becomes the result of Calculate fine for the Loan
- the Status of the Copy of the Loan becomes available

Returns: the Fine of the Loan.

## Examples

### Late return
Given:
- an active Loan of "Mario Rossi" for "C-001" with Start date 2026-03-10
- today is 2026-04-12
When: a Librarian performs Return copy with the Loan of "Mario Rossi" for "C-001".
Then:
- the Fine of the Loan is €1.50
- the Status of the Copy "C-001" is available

### Return on time
Given:
- an active Loan of "Mario Rossi" for "C-001" with Start date 2026-03-10
- today is 2026-04-09
When: a Librarian performs Return copy with the Loan of "Mario Rossi" for "C-001".
Then:
- the Fine of the Loan is €0.00
- the Loan is not active

### Loan already closed
Given:
- a Loan of "Mario Rossi" for "C-001" with Return date 2026-04-01
When: a Librarian performs Return copy with the Loan of "Mario Rossi" for "C-001".
Then: rejected with "The loan has already been closed."

# Procedure: Calculate fine

Receives: a Loan.
Returns: an amount.

Steps:
1. Let Delay be the number of days from the Due date to the Return date of the Loan.
2. If Delay is at most 0, return €0.00.
3. Return the lesser of Delay × €0.50 and €20.00.

## Examples

### Fines
| Days late | Fine   |
|----------:|-------:|
| -5        | €0.00  |
| 0         | €0.00  |
| 1         | €0.50  |
| 39        | €19.50 |
| 40        | €20.00 |
| 100       | €20.00 |

# Reaction: Due date reminder

Every day at 08:00.

For each active Loan with Due date 3 days from today:
- the message Due date notice is sent to the Member of the Loan, through Mail

## Examples

### Reminder only for loans due in 3 days
Given:
- today is 2026-04-06
- an active Loan of "Mario Rossi" for "C-001" with Start date 2026-03-10
- an active Loan of "Anna Bianchi" for "C-002" with Start date 2026-03-12
When: the time is 08:00.
Then:
- the message Due date notice is sent to "Mario Rossi", with Due date 2026-04-09
- nothing is sent to "Anna Bianchi"

### System down at 08:00
Given:
- today is 2026-04-06
- an active Loan of "Mario Rossi" for "C-001" with Start date 2026-03-10
- at 08:00 the system is down
When: the system restarts at 10:30.
Then: the message Due date notice is sent to "Mario Rossi", with Due date 2026-04-09.

### System down for the whole day
Given:
- an active Loan of "Mario Rossi" for "C-001" with Start date 2026-03-10
- on 2026-04-06 the system is down for the whole day
When: the system restarts on 2026-04-07 at 10:30.
Then: nothing is sent to "Mario Rossi".

# Query: Find copy

Who: a Librarian.

Receives: a search text.

Lists: the Copies not withdrawn whose Inventory code, or the Title of the Book, contains the search text.
Ordered by: Inventory code.
For each:
- the Inventory code
- the Title of the Book
- the Status
- the First name and the Last name of the Member and the Due date of the active Loan of the Copy, if any

## Examples

### Who has the copy
Given:
- a Copy "C-001" of the Book "The Name of the Rose"
- an available Copy "C-002" of the Book "The Name of the Rose"
- a withdrawn Copy "C-003" of the Book "The Name of the Rose"
- an available Copy "C-004" of the Book "If This Is a Man"
- an active Loan of "Mario Rossi" for "C-001" with Start date 2026-03-10
When: a Librarian performs Find copy with search text "rose".
Then: the result is

| Inventory code | Title                | Status    | Member      | Due date   |
|----------------|----------------------|-----------|-------------|------------|
| C-001          | The Name of the Rose | on loan   | Mario Rossi | 2026-04-09 |
| C-002          | The Name of the Rose | available |             |            |

# Message: Due date notice

Subject: "Your loan is due on {Due date}"
Text:
"Hi {First name of the Member}, please remember to return «{Title of the Book of the Copy}»
by {Due date}."

# Query: Overdue loans

Who: a Librarian.

Lists: the overdue Loans.
Ordered by: Due date, oldest first; then Last name of the Member, alphabetical.
For each:
- the First name and the Last name of the Member
- the Title of the Book of the Copy
- the Due date
- the days late

# Query: My loans

Who: a Member.

Lists: the active Loans of the Member who performs the query.
Ordered by: Due date, oldest first.
For each:
- the Title of the Book of the Copy
- the Due date
- "overdue" if the Loan is overdue
