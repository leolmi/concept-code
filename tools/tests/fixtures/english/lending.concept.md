# Module: Lending

# Concept: Neighbor

Has:
- a Name (text)
- an Email (email address), unique, otherwise "This email is already in use."

Identified by: Name.

# Concept: Category

Has:
- a Title (text), unique

# Concept: Tool

Has:
- a Title (text)
- one or more Categories
- a Status (one of: available, on loan)
- a Note (long text), optional

States: available, on loan.
Initial state: available.

# Concept: Loan

Has:
- a Neighbor
- a Tool
- a Start date (date), assigned by the system
- a Return date (date), optional
- from 0 to 3 Reminders (whole number)

Rules:
- a Loan is active when the Return date is missing
- a Loan is overdue when the Loan is active and the Due date is past
- the Due date of a Loan is the Start date plus 14 days
- a Neighbor cannot have more than 3 active Loans, otherwise "The neighbor has too many loans."
- the Start date cannot change after creation, otherwise "The start date is fixed."

# Actor: Member

Is: a Neighbor.

# Action: Join

Who: anyone.

Requires:
- the data of a Neighbor

Effect:
- a Neighbor is created with the given data

## Examples

### New neighbor
When: a Member performs Join with Name "Ann" and Email "ann@example.org".
Then:
- a Neighbor "Ann" exists

# Action: Add tool

Who: a Member.

Requires:
- the data of a Tool

Effect:
- a Category is created with Title "New", if missing
- a Tool is created with the given data

## Examples

### New tool
When: a Member performs Add tool with Title "Drill".
Then:
- a Tool "Drill" exists

# Action: Borrow

Who: a Member.

Requires:
- a Tool

When:
- the Tool is available, otherwise "The tool is not available."

Effect:
- a Loan is created with Neighbor the Member who performs, Tool the Tool, Start date today
- the Status of the Tool becomes on loan
- the Mail is asked to Send message with the Email of the Neighbor

## Examples

### Tool available
Given:
- a Tool "Drill" that is available
When: a Member performs Borrow with Tool "Drill".
Then:
- the Status of the Tool is on loan

### Tool on loan
Given: as in "Tool available", and also:
- the Status of the Tool "Drill" is on loan
When: a Member performs Borrow with Tool "Drill".
Then: rejected with "The tool is not available."

### Too many loans
Given:
- a Neighbor "Ann" with 3 active Loans
When: a Member performs Borrow with Tool "Drill".
Then: rejected with "The neighbor has too many loans."

# Action: Give back

Who: a Member.

Requires:
- a Loan

Effect:
- the Return date of the Loan becomes today
- the Status of the Tool becomes available

## Examples

### Return
When: a Member performs Give back with Loan "Drill".
Then:
- the Status of the Tool is available

# Reaction: Loan notice

When: a Loan is created.

Effect:
- the message Receipt is sent to the Neighbor, through Mail
- the Reminders of the Loan increase by 1

# Reaction: Daily reminder

Every day at 08:00.

For each overdue Loan:
- the message Receipt is sent to the Neighbor, through Mail

# Query: My loans

Who: a Member.
Lists: the Loans of the Neighbor.
Ordered by: Start date, most recent first.

# Query: Shelf

Who: a Member.
Lists: the Tools, in no guaranteed order.

# Message: Receipt

Subject: Your loan
Text: You borrowed {Title of the Tool} on {Start date}.

# External system: Mail

Can do:
- Send message with an address. Outcomes: sent, refused.

If refused: the Loan does not change.
If there is no response: the Loan does not change.

# Screen: Home

For: a Member.
Initial: yes.

Shows:
- the result of My loans
- the result of Shelf

Allows:
- Borrow, with confirmation "Borrow {Title}?", if the Tool has a Note
- Join
- Add tool
- go to the Screen Return desk

# Screen: Return desk

For: a Member.
About: a Loan.

Shows:
- the Due date of the Loan

Allows:
- Give back
- go back to Home
