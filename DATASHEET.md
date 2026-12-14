# Datasheet: Egyptian Arabic abuse labels (v1)

Following the "Datasheets for Datasets" structure (Gebru et al., 2021). Version 1,
14 December 2026.

## Motivation

**Why the dataset exists.** Tathabbut is a browser extension that flags abusive
comments on Egyptian Arabic pages. Its rules were written by hand and tested
against examples the author had in mind, which is how a detector ends up catching
the insults you thought of and missing the ones people actually write. This corpus
exists to measure a detector against real comments in the dialect people really
use, including the ordinary comments that sit next to the abuse, because a corpus
that is mostly insults measures recall and nothing else.

**Who built it and who funded it.** Built by Mohamed Elfeky as part of the
Tathabbut project, with no external funding. Labels were produced by an AI
assistant working under his direction (see "Who labelled").

**What it is not for.** Not for training a general-purpose moderation model, not
for profiling or identifying anyone, not for research on individuals.

## Composition

Each instance is one public comment or reply, in Egyptian Arabic or Arabizi,
identified by a hash of its text, with a label, a dialect tag and coarse metadata.
The comment text itself is not part of this dataset: a reader obtains it from the
platform and joins on the hash.

| | count | share |
|---|---|---|
| Rows | 8,815 | |
| `abuse` | 1,896 | 21.5% |
| `normal` | 6,866 | 77.9% |
| `spam` | 53 | 0.6% |

| Platform | rows | abuse share |
|---|---|---|
| Reddit | 7,499 | 23.9% |
| YouTube | 1,172 | 9.0% |
| Telegram | 144 | 0.0% |

| Dialect tag | rows |
|---|---|
| `egyptian` | 8,389 |
| `other_dialect` | 200 |
| `formal` | 135 |
| `mixed` | 78 |
| `arabizi` | 13 |

Communities: r/Egypt 5,108, r/askegypt 1,556, r/EgyptCareers 428, r/CAIRO 313,
r/arabs 73, r/alexandria 21, plus 1,316 rows from YouTube and Telegram that carry no
subreddit.
no subreddit.

Reddit rows come from about 1,350 distinct threads. YouTube rows come from 60 videos.
Telegram rows are one comment per channel from 152 public channels.

Text length of the underlying comments: minimum 8 characters, median 62, 90th
percentile 257, maximum 600.

**Does it contain all possible instances?** No. It is a sample of what was
reachable in one collection window, not a census of Egyptian Arabic abuse. The
abuse share is an artefact of where the sample was taken and must not be read as a
prevalence estimate.

**Is it homogeneous?** Mostly. Roughly 95% is Egyptian dialect. 200 rows are other
Arabic dialects (Levantine, Gulf, Iraqi) that came with the sources; they are
tagged so they can be excluded.

**Why is the Arabizi slice so small?** Arabizi is the normal register in private
chat and rare in public comment threads. A strict screen over 25,952 collected
comments (Latin script mixed with digits, two or more Franco function words, bots
and links excluded) returned 4 rows, all already in this file. Collecting more of
the same sources does not grow the class, and private messages cannot join a
hash-keyed release because nobody else can fetch them to hash.

**Recommended splits.** Split by thread, not by row. Rows from the same thread
share topic, participants and tone, so a row-level split leaks and inflates
scores. Thread ids are not published, so use `text_sha256` blocks, or split the
rows you collected by the thread id you hold yourself.

## Collection process

**Sources.** Public Reddit comments, YouTube comments and Telegram channel
comments. Facebook was deliberately not collected: it is against Facebook's terms
and puts the collector's own account at risk, and the other sources cover the same
ground.

**How.** Reddit comments were pulled from a public Reddit archive (Arctic Shift)
with per-subreddit cursor paging, newest first. YouTube comments were pulled from
the public watch-page comment endpoint. Telegram comments were read from the public
`t.me/s/<channel>` preview pages. No accounts were used to collect anything, no
private or login-only content was touched, and no subreddit was polled faster than
its throttle allowed.

**Seed choice.** Subreddits were chosen for where arguments happen in Egyptian
Arabic: r/Egypt (politics, football, daily life), r/askegypt, r/alexandria,
r/CAIRO, r/EgyptCareers (work and pay disputes), r/arabs. YouTube seeds were
Egyptian channels in news, football and tech, where comment sections run hostile.
Telegram seeds were public Egyptian news and commentary channels. The full seed
list is in `sources.py`.

**Sampling.** Within a thread, hostile and ordinary comments were both kept, so
precision can be measured on real neighbours of abuse. Later passes sampled threads
not yet in the corpus to keep the ordinary class from drying up. This is a
convenience sample weighted toward argumentative threads, not a random sample of
the platform.

**Collection window.** 13 to 14 December 2026, with a second pass the same evening
that targeted the two thin classes.

**Time span of the content.** 7,578 rows carry a date from the platform: 7,562 of
them are from 2026, the rest are scattered between 2021 and 2025. Only month-level
dates survive in the labels, and only for Reddit rows; YouTube and Telegram rows
have no date because those platforms gave none that could be parsed.

## Preprocessing, cleaning, labelling

**Cleaning.** URLs were removed at collection time and replaced with a marker.
Exact duplicate texts were dropped. Automatic moderator and bot notices were
dropped (17 rows): they are templated text with a username in the greeting, not
human language. Rows that fell under two words after redaction were dropped (156
rows), because a fragment like a bare ordinal answer cannot be labelled on its own.

**Redaction.** Every comment goes through `tathabbut/normalise.py` before hashing:
direction marks, links, handles, mentions, emails, phone numbers, inline subreddit
references, media links, named employers and colleges, districts and the first
names of people being addressed or self-identified are replaced with placeholders.
Cities, ministries, banks, newspapers and the names of public figures are kept.
Rules and checks: `docs/anonymisation.md`. Redaction is part of the key, so a
reader must run it too, which the loader does.

**Who labelled.** Labels were assigned by an AI assistant (Claude, via the Instinct
agent platform) reading every row and applying the definitions below, under
Mohamed Elfeky's direction and spot review. This is a single annotator with no
inter-annotator agreement study. Expect label noise, especially at the
`normal`/`abuse` boundary where a comment is hostile in tone but has no target, and
in rows whose meaning depends on a parent comment that is not in the corpus.

**Label definitions.**

- `abuse`: hostile at a person or a group. Insults, slurs, dehumanising
  comparisons, threats, mockery aimed at someone identifiable, including a named
  public figure or a group defined by nationality, religion, politics or gender.
- `spam`: promotion or recruitment. Selling, referral offers, "message me to buy",
  contact details dropped to close a sale.
- `normal`: everything else, including coarse language with no personal target,
  self-directed insults, product and team criticism, sarcasm, news, religious text
  and questions.

**Note tags.** 2,566 rows carry an annotator note; each is mapped to one tag in a
closed vocabulary (`directed_at_person` 729, `directed_at_group` 362, `vulgar` 230,
`dialect` 123, `criticism` 89, `news` 60, `dismissive` 56, `no_target` 60,
`sarcasm` 40, `religious` 33, `self_directed` 27, `humour` 19, `promo` 18,
`borderline` 9, `fragment` 8, `quoted` 3, `other` 700). The free-text notes are not
published because they quote words from the comment; the tag says why a row was
hard without the quoted word.

**Known label classes that matter for a detector** (from building this set):

- Smear as fact: an insult dressed as a statement about a group.
- Political-label slurs: a family of nouns built by gluing a political label to a
  suffix meaning "one of them" (committee-man, dollar-man, media-man, dog-man,
  Islamist-man, Brotherhood-man), plus a mocking nickname for the president. No
  profanity list contains these.
- Censored profanity: the same swear with letters in the middle replaced by dollar
  signs, carets, asterisks, dots or doubled letters. A word list misses all of it,
  and a normaliser that strips punctuation without rejoining the word misses it too.
- Sarcastic titles built from respectful words: "the greatest drummer", "His
  Excellency the boss", "the creature". The same words appear sincerely in the
  normal class.
- The main false-positive trap: intensifier and self-directed vulgarity, and
  ordinary complaints where a vulgar word describes a thing rather than a person
  ("the transport is crap").

## Uses

**Intended.** Evaluating a rule-based or model-based abuse detector for Egyptian
Arabic: precision and recall at the row level, per class, and error analysis on the
hard negatives. Fine for training a classifier as well, with the caveat that it is
single-annotator and small.

**Should not be used for.** Identifying or profiling comment authors; estimating how
common abuse is on any platform; any decision about a real person; as a source of
slurs for generation.

**Risks.** The data itself is labels and hashes, but the comments behind the labels
are real and contain slurs, threats and dehumanising language. Reading them is
unpleasant and may be distressing. Any model trained on them will reproduce those
patterns in its errors.

## Distribution

Distributed as a CSV of labels and a manifest in a public repository, plus the
collector and loader. Labels, tags, pipeline and documentation are licensed CC BY
4.0. No comment text is distributed, so no licence over comment text is granted or
needed from this project. See the licence section of `README.md`.

## Maintenance

Maintained by Mohamed Elfeky. Version 1 is the first release. Label rows are
removed on request (see `README.md`). The sources are not re-polled, so later
deletions and edits on the platform are not reflected. Anyone extending the corpus
should keep the same label definitions, add rows rather than relabel existing ones
silently, and bump `PIPELINE_VERSION` if a redaction rule changes, because that
invalidates every key.

## Ethics and privacy

**Consent.** None was obtained. The comments were public when collected. Reddit's
own terms and common research practice on public social media do not require consent
for this kind of observational use, but that does not make it consented data, and
the people who wrote these comments did not agree to be in a dataset.

**What this shape protects.** The published file carries no comment text, no
author, no source URL, no thread id and no exact timestamp. A row is a hash and a
label. Nobody reading this repository can read what anyone said, or work out who
said it, from the file alone.

**Residual risk, stated plainly.**

- A hash is a fingerprint. Anyone holding a candidate comment, including a
  journalist, a moderator or the author, can confirm whether it is in this corpus by
  hashing it. That is inherent to a join key: an unsalted hash is required for
  reproduction, and salting it would be the same as publishing the salt.
- Because `platform`, `community`, `posted_month` and `label` are published, someone
  who pulls a thread can label every comment in it. That is the intended use, and it
  means the labels are not secret from anyone willing to fetch the same public data.
- The collector is a working scraper for public pages. It is published so the corpus
  can be rebuilt, and it can be pointed at other sources. Anyone using it takes on
  the responsibility for staying inside each platform's terms and rate limits.
- Text that has been deleted or edited at the source since collection cannot be
  fetched again. Its label row stays in the file, unmatched, until it is removed on
  request.

**Why publish anyway.** The alternative is that every team building an Egyptian
Arabic moderation tool trains on examples it invented, and misses what people
actually write. This shape gives those teams the labels without handing them a
corpus of other people's words.

**Sensitive content warning for anyone rebuilding.** The comments behind these
labels include slurs, threats, sexual vulgarity, sectarian and political hostility,
and hostility toward women and minorities.
