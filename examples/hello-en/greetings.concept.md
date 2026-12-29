# Module: Greetings

The greeting to whoever writes their name.

# Actor: Visitor

Anyone who opens the program.

# Action: Greet

Who: a Visitor.

Requires:
- a Name (text of at most 50 characters), otherwise "Write your name, at most 50 characters."

Returns: the text "Hello, {Name}!".

## Examples

### Greeting
When: a Visitor performs Greet with Name "Anna".
Then: returns "Hello, Anna!".

### Name empty or made of spaces only
When: a Visitor performs Greet with Name <Name>.

| Name | Then |
|---|---|
| "" | rejected with "Write your name, at most 50 characters." |
| "   " | rejected with "Write your name, at most 50 characters." |

### Spaces around the name
When: a Visitor performs Greet with Name "  Anna ".
Then: returns "Hello, Anna!".
