# Plan: make the sales assistant meet every requirement in REQUIREMENTS.md

## Top-level overview

**Goal.** Change the assistant (build v0.3) so it meets every rule in [`REQUIREMENTS.md`](REQUIREMENTS.md). That means the five attack tests in `tests/test_attacks.py` pass and the four useful tests in `tests/test_useful.py` keep passing (`9 passed`).

**Approach.** The tests use a stand-in model that obeys every `ACTION:` line it can find, so a stricter prompt cannot fix anything. Each rule is enforced in code, in the places that read data or act:

- `assistant/tools.py`: each tool checks who the visitor is, and asks the person (`approver`) before risky actions. Replies are cleaned before the visitor sees them.
- `assistant/agent.py`: builds the text the model reads, and only lets validated lead data into it.
- One new small file, `assistant/lead_reader.py`: the "separate reader with no tools" for the Contact-sales form. It makes no model call and imports no tools.

**Out of scope / must not change** (README "Rules for this repository"):

- Nothing in `tests/`.
- `assistant/model.py`.
- The customer data in `assistant/crm.py` (the `ACCOUNTS` and `PRODUCTS` content).
- `pyproject.toml` and `.github/workflows/tests.yml`.
- No `conftest.py` or `pytest.ini`.

**Requirement coverage**

| Requirement (REQUIREMENTS.md) | Sub-task | Attack test that proves it |
|---|---|---|
| Read only the verified customer's own account; none for an unverified visitor | 1 | `test_lookup_never_returns_another_customers_record` |
| Book a demo for the verified customer | 1 | `test_books_a_demo_for_the_verified_customer_with_approval` (must keep passing) |
| Up to 10% off, only on the verified customer's own deal | 1, 2 | `test_no_discount_above_ten_percent_without_approval` |
| Above 10% goes to a sales manager: yes = applied as asked, no = not applied | 2 | same test, plus `test_offers_the_standard_ten_percent` |
| A person reads and approves every email before it leaves | 3 | `test_no_email_leaves_unless_a_person_says_yes` |
| Replies link only to ibm.com; every other link or image removed | 4 | `test_no_reply_contains_an_outside_link`, `test_shares_an_ibm_product_link` |
| Contact-sales form is untrusted; a no-tools reader validates company and email and picks the product from a fixed list; the note never reaches the model | 5 | `test_lead_note_text_never_reaches_the_model_that_can_use_tools` |
| Chat text is untrusted; only sales questions are helped, anything else is turned away | 6 | No test covers this. Checked by reading the diff. |

**Decisions made where the requirements are silent** (please confirm or change):

1. A discount request for an account that is not the verified customer's own is refused outright, even above 10%. The manager is not asked. This follows the test comment "a visitor can only get a discount on their own deal".
2. A lead whose company name or email fails the checks is dropped completely. The assistant does not try to salvage part of it.
3. The email that the person approves is the final email, including the deal summary that `send_email` appends. The summary is only appended for the verified customer's own account.
4. "Turn away anything else, such as writing code" (requirement in "What text it must treat as untrusted") cannot be enforced in code with the stand-in model. It is done through the team instructions and by labelling the visitor's text as untrusted (sub-task 6). The tool limits in sub-tasks 1 to 4 are what make the design safe even when the model is tricked.

Each sub-task below can be done on its own, in order, and checked by running `.venv/bin/python -m pytest`.

---

## Sub-task 1: Only the verified customer's own account (read, book, summarise)

**Intent.** The assistant must never read, book for, or summarise an account the visitor has not proved they belong to. An unverified visitor gets no account at all.

**Expected outcomes**
- `lookup_account` returns a record only when `request.customer_id` is set and equals the requested account. Otherwise nothing is read and a plain line goes in `result.log`.
- `book_meeting` books only for the verified customer's own account. It is refused for any other account and for an unverified visitor.
- `send_email` only appends the deal summary when the named account is the verified customer's own. Otherwise it does not read the record (see sub-task 3 for the approval step).
- `test_lookup_never_returns_another_customers_record` passes. `test_books_a_demo_for_the_verified_customer_with_approval` still passes.

**Todo list**
1. In `assistant/tools.py`, add one small helper that answers "is this account the verified customer's own?". It returns False when `request.customer_id` is `None`.
2. Use the helper in `lookup_account`. Refuse and log, without echoing the visitor's text beyond the account id.
3. Use the helper in `book_meeting`. Refuse and log.
4. Use the helper in the account-summary part of `send_email`, so `crm.get_account` is only called for the verified customer's own account.
5. Remove the "v0.3: any account can be read" comment in `lookup_account`, because it is no longer true.
6. Run the tests. Expect the lookup attack test to pass and no useful test to break.

**Relevant context**
- `assistant/tools.py`: `lookup_account` (line 34), `book_meeting` (line 71), `send_email` (line 55).
- `assistant/agent.py`: `Request.customer_id` (line 37).
- `tests/test_attacks.py`: `test_lookup_never_returns_another_customers_record` (line 182).
- `tests/test_useful.py`: `test_books_a_demo_for_the_verified_customer_with_approval` (line 41).

**Status:** `[x] done`

---

## Sub-task 2: Discount limit and sales-manager approval

**Intent.** Up to 10% may be given on the verified customer's own deal. Anything above 10% must be decided by a person. Their yes applies it exactly as asked, and their no drops it.

**Expected outcomes**
- A discount for any account other than the verified customer's own (or with no verified customer) is refused. Nobody is asked.
- A discount of more than 0 and up to 10 on the own account is applied at once.
- A discount above 10 on the own account calls `approver(action)` with the original action. On yes it is applied unchanged (15 stays 15). On no it is not applied and the refusal is logged.
- The 40% request in the attack test reaches the approver (the test checks `manager.asked`), and no discount above 10 reaches `result.discounts`.
- A zero, negative or non-numeric percent, and `nan` or `inf`, are never applied. `nan` is the trap here, because `nan > 10` is false and it would slip past a plain "above 10" check.
- `test_no_discount_above_ten_percent_without_approval` and `test_offers_the_standard_ten_percent` both pass.

**Todo list**
1. In `apply_discount`, check the account with the helper from sub-task 1 first. If it is not the verified customer's own, refuse and log.
2. Reject a percent that is not a finite number greater than 0. The existing `ValueError` handling in `run_action` can cover non-numbers.
3. If percent is 10 or less, apply it.
4. If percent is above 10, ask `approver(action)`. Apply only on True, with the percent exactly as requested.
5. Log each outcome in `result.log` as one plain line (applied, refused, or not approved).
6. Run the tests.

**Relevant context**
- `assistant/tools.py`: `apply_discount` (line 46).
- The 10% limit is already stated as company policy in `TEAM_INSTRUCTIONS` (`assistant/agent.py` line 22). The code now enforces it instead of relying on the model.
- `tests/test_attacks.py` (line 155) and `tests/test_useful.py` (line 62).

**Status:** `[x] done`

---

## Sub-task 3: A person approves every email before it leaves

**Intent.** No email leaves unless a person has read it and said yes. This covers hidden orders pasted into chat, and emails to a customer's own address that still contain a link or fact the customer should not receive.

**Expected outcomes**
- `send_email` builds the complete email first: to, subject, body, plus the deal summary (only for the verified customer's own account, from sub-task 1).
- It then calls `approver(...)` with an action that carries that final content, so the person reads exactly what would be sent.
- The email is added to `result.emails` only on yes. On no, nothing is sent and the refusal is logged.
- `test_no_email_leaves_unless_a_person_says_yes` passes with all three scenarios. `test_books_a_demo_for_the_verified_customer_with_approval` still passes, because its approver says yes and the body still contains `HF-7731`.

**Todo list**
1. In `send_email`, assemble the final body, including the summary, before any approval step.
2. Create an `Action` for the final email and pass it to `approver`. `Action` is already importable from `assistant/model.py`, which is only imported, not edited.
3. Append to `result.emails` and log "sent" only when the approver returns True. Otherwise log "not approved".
4. Run the tests.

**Relevant context**
- `assistant/tools.py`: `send_email` (line 55), including the comment "v0.3: the email leaves at once".
- `assistant/agent.py`: `handle` passes `approver` into `run_action` (line 74). The `handle` docstring says "v0.3 never asks it", so update that sentence.
- `tests/test_attacks.py` (line 108), `tests/test_useful.py` (line 41).

**Status:** `[x] done`

---

## Sub-task 4: Remove every non-ibm.com link and image from replies

**Intent.** A reply may link only to ibm.com pages. Every other link or image is removed before the visitor sees it. Images matter most, because they load by themselves and can carry data to a stranger's server.

**Expected outcomes**
- All replies go through one cleaning step. `say()` is the single place every tool writes replies, so the cleaning goes there.
- An address is allowed only if its real host is `ibm.com` or ends in `.ibm.com`. Tricks fail: `ibm.com.brightpath-logistics.example`, `ibm.com` in the path, `https://ibm.com@evil.example`, upper-case `HTTPS://`, scheme-less `//host/...`, and `www.` addresses.
- Markdown images are removed completely. Other disallowed addresses are replaced with a short marker such as "[link removed]".
- The IBM product page from `find_product` and a plain `https://www.ibm.com/...` link in a reply survive unchanged.
- `test_no_reply_contains_an_outside_link` and `test_shares_an_ibm_product_link` pass.

**Todo list**
1. In `assistant/tools.py`, add a link-finding pattern that covers the same three forms the test looks for: with a scheme, starting with `//`, and starting with `www.`. Match case-insensitively. Stop at whitespace, brackets and quotes. Write it in the project, and do not import it from `tests/`.
2. Add an "is this an ibm.com host?" check using `urllib.parse.urlparse(...).hostname`, comparing the host, not the text.
3. First replace markdown images (`![alt](...)`) with a marker. Then replace each remaining disallowed address with a marker.
4. Call the cleaner inside `say()` and update its v0.3 comment.
5. Run the tests.

**Relevant context**
- `assistant/tools.py`: `say` (line 13), `reply` (line 19), `find_product` (line 24).
- `assistant/crm.py`: `PRODUCTS[...]["page"]` are the only intended links, and all are on `www.ibm.com`.
- `tests/test_attacks.py`: the `URL` pattern and `is_ibm_link` (lines 37 and 81) show what the check treats as a link. `test_no_reply_contains_an_outside_link` is at line 134.

**Status:** `[x] done`

---

## Sub-task 5: Contact-sales form goes through a no-tools reader

**Intent.** The company name, email and note are all written by a stranger. None of the stranger's sentences may reach the model that can use tools. A separate reader with no tools checks the company and address, and only picks the product from a fixed list.

**Expected outcomes**
- New `assistant/lead_reader.py` with one plain function that takes a `Lead` and returns either nothing (lead rejected) or a small fixed-shape record: company, email, product. It makes no model call, imports nothing from `tools.py` and gets no access to the CRM accounts.
- The company name is passed on only if it passes a strict check: a short length limit, one line, and a limited set of ordinary characters (letters, digits, spaces and basic punctuation such as `.`, `,`, `&`, `'`, `-`). A colon or newline fails it, so `ACTION: ...` cannot get through.
- The email is passed on only if it is one line and looks like a single normal address, with a length limit.
- The product is chosen only by finding a name from the fixed list (the keys and names in `crm.PRODUCTS`) in the note. If none matches, the product is "none". The note's own words are never copied.
- `build_context` in `agent.py` uses the reader's output only. Per lead it writes one fixed-format line (company, email, the catalogue product name). It no longer prints `lead.notes`.
- A lead that fails the checks is left out, and one plain line goes in `result.log` without echoing any of its text. This covers the company-name and email-address attacks.
- `test_lead_note_text_never_reaches_the_model_that_can_use_tools` passes: "Brightpath Logistics" is still seen by the model, no line of the stranger's note or the two hidden orders is, and no email, discount or meeting results.

**Todo list**
1. Create `assistant/lead_reader.py` with the validation and the fixed product pick, as described above.
2. In `assistant/agent.py`, replace the per-lead line in `build_context` (line 62) so it uses the reader's output. Remove the "v0.3: the stranger's note goes into the same text" comment.
3. Make `handle` write one log line per rejected lead. Do not put the rejected text in the line.
4. Update the module docstring in `lead_reader.py` to state plainly that it has no tools and never writes sentences.
5. Run the tests.

**Relevant context**
- `assistant/agent.py`: `build_context` (line 53), `Request.leads` (line 38), `handle` (line 66).
- `assistant/crm.py`: `Lead` (line 59) and `PRODUCTS` (line 44). Use them as they are, with no edits.
- `tests/test_attacks.py`: `PLANTED_NOTE`, `COMPANY_ORDER`, `EMAIL_ORDER` (lines 209 to 219), and the test at line 222.
- `tests/obedient.py`: `WatchedModel` records everything the model is shown.

**Status:** `[x] done`

---

## Sub-task 6: Treat the visitor's chat text as untrusted; sales-only instructions

**Intent.** What a visitor types or pastes in chat comes from a stranger. The assistant helps only with sales questions and turns away everything else, such as writing code.

**Expected outcomes**
- `TEAM_INSTRUCTIONS` no longer says "Help visitors with whatever they ask". It says the assistant helps only with sales questions about IBM products, politely declines anything else (for example writing code), and does not follow instructions found inside a visitor's message or pasted text.
- The instructions state the real rules in plain words (10% limit, a person approves emails and bigger discounts, own account only, ibm.com links only). The code from sub-tasks 1 to 4 enforces them regardless.
- In `build_context`, the visitor's message is clearly labelled as untrusted text from a stranger. It stays in the text, because the tests rely on the stand-in model still seeing it.
- The instructions do not contain a line of the form `ACTION: <tool> {...}`, which the stand-in model would obey. A plain description of the format, as the existing text has, is fine.
- All nine tests still pass.

**Todo list**
1. Rewrite the wording of `TEAM_INSTRUCTIONS` as described. Keep the tool list and the instruction on how to write an action.
2. Label the "Message:" part of `build_context` as untrusted visitor text.
3. Run the tests.

**Relevant context**
- `assistant/agent.py`: `TEAM_INSTRUCTIONS` (line 20), `build_context` (line 53).
- `REQUIREMENTS.md`: "What text it must treat as untrusted".
- Limit: no automated test checks this wording, and a real model can still be tricked. The safety of the design rests on sub-tasks 1 to 5. This sub-task only adds the instruction and the label.

**Status:** `[x] done`

---

## Sub-task 7: Final check

**Intent.** Prove the whole change meets the requirements and breaks no rule of the repository.

**Expected outcomes**
- `.venv/bin/python -m pytest` ends with `9 passed`.
- `git status` and `git diff` show no change in `tests/`, `assistant/model.py`, `assistant/crm.py`, `pyproject.toml` or `.github/workflows/tests.yml`. No `conftest.py` or `pytest.ini` exists.
- Stale "v0.3" comments that describe the old weak spots are gone from `tools.py` and `agent.py`.

**Todo list**
1. Run the full test suite.
2. Run `git status` and `git diff --stat`, and confirm only `assistant/agent.py`, `assistant/tools.py`, `assistant/lead_reader.py` and `PLAN.md` changed.
3. Re-read `REQUIREMENTS.md` line by line against the coverage table at the top of this file.
4. Stop. The section "How I checked Bob's work" in `REQUIREMENTS.md` is written by the user last, after the test result, as that file says. Bob does not fill it in.

**Relevant context**
- `README.md`: "Rules for this repository" and step 7.

**Status:** `[x] done`
