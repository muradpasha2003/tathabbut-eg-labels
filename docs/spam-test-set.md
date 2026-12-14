# The spam rows as a test set

The labels file has 53 rows labelled `spam`. That is too few to train on and
enough to test against, provided the negatives come from the same places the
positives do. This note says what the 53 rows are, how to find their neighbours
in the same file, and what a spam detector has to get right to pass.

## What the 53 rows are

| Shape | Rows | Where |
|---|---|---|
| Recruitment ad | 31 | r/EgyptCareers |
| Channel promo, discount code, link plug | 15 | Telegram |
| Promo plug under a video | 6 | YouTube |
| Product or service promotion | 1 | r/askegypt |

The recruitment ad is the dominant shape and it has a fixed structure: job title,
employer name, salary figure in EGP, working hours or location, and a contact
number or "DM me". It is written in English or in a mix of English and Arabic.

The Telegram shape is a single line: a code, a discount, or a link to a channel,
with no other content.

## The decision rule

A row is `spam` when it is a promotion or a recruitment solicitation: it is
selling something, recruiting for a paid role, or asking the reader to move to a
private channel to transact. A row is `normal` when a person is talking about
work rather than advertising it, even when the words overlap.

That distinction is the whole difficulty. These are `normal` rows from the same
communities:

- someone asking whether an advertised role is legitimate
- someone asking what salary to expect
- someone offering to refer a friend to their own employer
- someone telling another person to apply directly on company sites instead of
  through Facebook ads
- someone describing their own job, hours and pay

## How to use it

Positives: rows where `label` is `spam`.

Negatives: rows where `label` is `normal` and `community` is `r/EgyptCareers`
(380 rows) or `platform` is `telegram` (129 rows). Those are the neighbours of
the spam rows, from the same threads and the same subreddits, so a detector that
fires on them is producing false positives on exactly the text it will meet in
the field.

Report the result as two numbers: how many of the 53 positives are caught, and
how many of the negatives are wrongly flagged. A detector that catches 50 and
flags 40 negatives is worse than one that catches 30 and flags none.

## Limits

- 53 rows is a fixture, not a benchmark. It is large enough to catch a rule that
  is keyed on a single word and small enough to be misled by a lucky one.
- There is no product-promo spam here. That kind of spam lives on platforms that
  were not collected, so a detector that works on this file has not been shown to
  work on retail spam.
- One annotator, no inter-annotator agreement. The rule above is the rule that
  was applied; a second annotator would move a handful of the borderline rows.
- Hashes only. To see the text you have to collect the same comments yourself and
  hash them with the pipeline in this repo.
