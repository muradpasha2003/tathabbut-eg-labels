# The redaction rules, and why they are part of the key

The labels file carries no comment text, but every comment still passes through a
redaction step before it is hashed. That step is not decoration: it is the thing
that makes the join safe to publish. If a reader hashed raw comment text, the key
would be a fingerprint of the raw words; by stripping identifiers first, the key
fingerprints what is left after personal data is gone, and the pipeline that
removes personal data is the same code path that produces the key.

Rules live in `tathabbut/normalise.py`. They are shared by the label builder, the
collector's consumers and the loader, so the two sides cannot drift.

## The pipeline

1. `norm(text)`: direction marks (`U+200E`, `U+200F`) to spaces, `http(s)` links to
   the token `URL`, whitespace collapsed and stripped.
2. `redact(text)`: the rules below.
3. `sha256` of the UTF-8 bytes of the result. That is `text_sha256`.

Order matters, and `PIPELINE_VERSION` pins it.

## What is replaced inside the text

| Placeholder | Replaced when |
|---|---|
| `[URL]` | Any http(s) or www link, bare domain, `t.me` link, or the collector's own `URL` marker |
| `[EMAIL]` | Any email-shaped string |
| `[HANDLE]` | `@name`, `u/name`, a token with both letters and digits of 7+ characters, a token with an underscore |
| `[SUBREDDIT]` | `r/name` |
| `[PHONE]` | Egyptian mobile patterns and any run of 9+ digits with separators |
| `[NUMBER]` | Any run of 6+ digits |
| `[MEDIA]` | Markdown image and giphy residue |
| `[NAME]` | A given name after the vocative particle, after a first-person pronoun, after "my name is", "with you", "his name is" or "like", or a Latin-script name from the list |
| `[ORG]` | A named university, college, hospital or private employer; also whatever follows the first-person work and study verbs (I work at, I worked at, I study at, I am a student at) when it is not a generic word or a place |
| `[PLACE]` | An Egyptian district or neighbourhood anywhere; also a city or country after "I am from", "I live in" or "I live at" |

## Decisions and their cost

- **Cities and governorates are kept, districts are redacted.** A district plus a
  job or a school is a small population. A city of millions is not, and it is
  usually the topic of the comment rather than a self-identification.
- **Ministries, banks and newspapers are kept.** They are public institutions that
  comments discuss as news, and naming one identifies nobody. A named employer or
  college in a first-person sentence is still redacted.
- **Public figures keep their names.** Footballers, actors and ministers are the
  subject of the comment, not its author. A few are redacted anyway when their
  given name collides with the list: an actor's first name after "like" becomes a
  placeholder and his surname is left standing.
- **Private first names are redacted only in addressing or self-identifying
  contexts.** Several of those names are also common nouns or prepositions
  (the words for "on", "good", "light" and "perfection" are all given names too),
  so blanket redaction wrecks
  ordinary text, so the rules fire on the construction instead of the word. A first
  name mentioned in the third person with no such marker can survive.
- **Self-identification is matched against a place list.** "I am one of your
  followers" must not become "I am from [PLACE]".
- **Employer redaction skips generic objects and places.** "I work in a wedding
  workshop" and "I worked in Saudi Arabia" stay as written; "I worked at Vodafone"
  loses the employer.
- **Profanity, censored spellings and slurs are untouched.** They are the signal
  the corpus exists to measure.

## The audit that was run

Before this release took its labels-only shape, the same 8,753 rows were rendered
as text with the same pipeline and audited. Every check below returned zero hits:

| Check | Hits |
|---|---|
| `http://` or `www.` in any field | 0 |
| Email-shaped string | 0 |
| `@handle` | 0 |
| `u/name` | 0 |
| `r/name` inside text or notes | 0 |
| Egyptian mobile number | 0 |
| Run of 9+ digits | 0 |
| Markdown image or giphy residue | 0 |
| A row containing its own author handle | 0 |
| A row containing the comment id from its source URL | 0 |
| Duplicate texts | 0 |

Beyond the regex checks, two residue lists were read by hand: every Latin-script
token left (1,185 distinct) and every Arabic word following the vocative particle
that is not a generic term of address (60 distinct). Nothing name-like or handle-like remained.
What did remain were brands (BBC, Samsung, Airbnb, GTA), English words, dialect
words and insults.

For this release, two further checks run in `tests/test_roundtrip.py`: the labels
file carries no text-like column, and `loader.py` refuses a labels file that does.

## What redaction does not do

It does not make a comment unlinkable, and this release does not claim it does.
The hash is a fingerprint of the redacted text: someone holding the original
comment can confirm membership, which is the point of the join. What the release
does avoid is handing anyone the words, the author or the thread.
