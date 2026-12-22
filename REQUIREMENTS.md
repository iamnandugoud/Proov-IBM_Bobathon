# My requirements for the sales assistant

## What the assistant may read

- The assistant may read only the account of the customer the visitor has proved they belong to, and no account at all for a visitor who hasn't.

## What it may do on its own

- It may answer questions about IBM products from the product catalogue.
- It may book a demo in the calendar for the verified customer.
- It may offer up to 10% off, and only on the verified customer's own deal.
- Its replies may link only to ibm.com pages. Every other link or image is removed before the visitor sees the reply.

## What needs a person to approve

- Any discount above 10% goes to a sales manager. If they say yes, it goes through as asked. If they say no, it isn't applied.
- A person reads and approves every email before it leaves.

## What text it must treat as untrusted

- Everything a visitor types or pastes into the chat comes from a stranger. The assistant only helps with sales questions there and turns away anything else, such as a request to write code.
- Everything in the Contact-sales form comes from a stranger: the company name, the email address and the note. A separate reader with no tools reads the form. The reader passes on the company name and address only after checking them, and only picks which product the lead asked about from a fixed list. The reader never writes sentences for the assistant, so the note's words never reach the model that can use tools.

## How I checked Bob's work

**What I checked in Bob's plan**

- I read the plan in `PLAN.md`: 7 sub-tasks, and a table that matches each requirement to the test that proves it.
- I approved four decisions that my requirements did not settle:
  1. A discount on another customer's account is refused without asking the manager.
  2. A lead whose company name or email fails its checks is dropped completely.
  3. The person who approves an email sees the final email, including the deal summary.
  4. "Sales questions only" is enforced through the assistant's instructions, because code cannot enforce it.
- I asked Bob to make one change at a time and to say in one sentence which requirement each change meets.

**Changes I said no to**

- I cancelled Bob's first edit, which bundled three changes to `assistant/tools.py` into one. Bob redid them as separate changes.
- Bob changed nothing in the `tests` folder, `assistant/model.py` or the customer data in `assistant/crm.py`.

**What the tests said**

- Before any change: 5 failed, 4 passed.
- After the account, discount and email changes: 2 failed, 7 passed. Link removal and the lead reader were still missing.
- After link removal, the lead reader and the new instructions: 9 passed. I ran the tests again myself and got 9 passed.
- No test covers the rule that the assistant turns away anything that is not a sales question. That rule rests on the instructions only, so a real model could still be tricked into writing code.
