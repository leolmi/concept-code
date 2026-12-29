# Module: External systems

The systems the library works with, described by what they can do.
Which concrete system provides them is said by each profile (`Bindings:`).

# External system: Mail

Can do:
- Send message to an email address, with a subject and a text.
  Outcomes: sent, undeliverable.

If there is no response: the sending is retried; the message is not lost.
If undeliverable: the outcome is recorded; the sending is not retried.
