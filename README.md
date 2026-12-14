# Egyptian Arabic abuse labels (v1)

Labels for 8,815 Egyptian Arabic comments and replies, keyed by a hash of the
comment text. No comment text is redistributed here. You fetch the public
comments yourself with the collector in this repo, run them through the same
pipeline, and the labels attach.

Download: [v1.0.0](https://github.com/muradpasha2003/tathabbut-eg-labels/releases/tag/v1.0.0) (labels CSV, manifest, licence, usage notes).

Built to test **Tathabbut**, a browser extension that flags abusive comments on
Egyptian Arabic pages. The labels are for measuring a detector: how many real
insults it misses, and how many ordinary comments it wrongly flags.

| | |
|---|---|
| Labelled rows | 8,815 |
| Labels | abuse 1,896 (21.5%), normal 6,866 (77.9%), spam 53 (0.6%) |
| Platforms | Reddit 7,499, YouTube 1,172, Telegram 144 |
| Dialect | Egyptian 8,389, other Arabic dialect 200, formal 135, mixed 78, Arabizi 13 |
| Collected | 13 to 14 December 2026 |
| Pipeline version | 1 |

Most rows come from threads where people were arguing, and ordinary comments
from the same threads were kept alongside the hostile ones, so precision can be
measured on real neighbours of abuse instead of on a separate polite pile.

## How it works

A row key is `sha256(redact(norm(text)))` of the comment exactly as the source
returns it. `norm` and `redact` live in `tathabbut/normalise.py` and are the only
implementation; the label builder, the collector's consumers and the loader all
use them.

```
comment text from the platform
        |
        v  norm()     direction marks to spaces, links to the token URL, whitespace collapsed
        v  redact()   handles, links, phones, names, employers, districts replaced by placeholders
        v  sha256     the key in labels/tathabbut-eg-v1.labels.csv
```

Redaction runs before hashing on purpose. A reader who fetches a comment holds the
raw text, and would otherwise be hashing something different from us. Stripping
identifiers first means the key is computable by anyone holding the comment, and
it also means the pipeline that removes personal data is the same code path that
produces the join key, so it cannot quietly drift.

## Use it

```sh
python3 collect.py reddit --pages 6 --subs Egypt,askegypt     # writes raw/reddit.jsonl
python3 loader.py --raw raw --out labelled.jsonl             # joins the labels
```

Before publishing anything here, run `make verify CORPUS=/path/to/corpus.csv`. It
takes every eight-word span from every comment in the working corpus and fails if
one appears in any file, which is how the release stays free of comment text while
the docs and tests sit next to a corpus of real comments.

`loader.py` prints how much matched. In a fresh pull of 600 r/Egypt comments
taken on 14 December 2026, 431 matched (71.8%). The rest are comments the corpus
never contained: posted outside the collection windows, filtered out at
collection time for having too little Arabic, or dropped as bot notices and
fragments. See `docs/reproduction.md` for what to expect and why.

Loading in Python:

```python
import csv, json
from tathabbut.normalise import row_key

labels = {r["text_sha256"]: r for r in csv.DictReader(open("labels/tathabbut-eg-v1.labels.csv"))}
comment = "..."                      # however you obtained it
lab = labels.get(row_key(comment))   # None if this version does not know the comment
```

If you already have your own corpus of Egyptian Arabic comments, skip the
collector: run `row_key` over your text and join the same way.

## Files

| Path | What it is |
|---|---|
| `labels/tathabbut-eg-v1.labels.csv` | the labels: one row per key, no text, no URL, no handle |
| `labels/manifest.json` | counts, key definition, pipeline version |
| `collect.py` | fetches public comments from the sources the corpus was built from |
| `loader.py` | hashes a collection and joins it to the labels |
| `sources.py` | the subreddits, video ids and channels used |
| `tathabbut/normalise.py` | the pipeline: `norm`, `redact`, `row_key` |
| `tests/test_roundtrip.py` | fixture keys, labels file integrity, loader smoke test |
| `scripts/verify_no_text.py` | fails if any comment text from the working corpus appears in the tree |
| `DATASHEET.md` | how it was collected and labelled, what it can and cannot support |
| `docs/reproduction.md` | how to rebuild, and why your row set will differ |
| `docs/anonymisation.md` | the redaction rules and the checks run on them |

## Columns in the labels file

| Column | Values |
|---|---|
| `text_sha256` | 64 hex characters, the join key |
| `label` | `abuse`, `spam`, `normal` |
| `dialect` | `egyptian`, `arabizi`, `formal`, `mixed`, `other_dialect` |
| `platform` | `reddit`, `youtube`, `telegram` |
| `community` | the subreddit for Reddit rows, empty for other platforms |
| `topic` | coarse topic of the thread or channel, from the collection seeds |
| `posted_month` | `YYYY-MM` where the platform gave a date, otherwise empty |
| `note_tag` | one tag saying why a row was hard, empty when the annotator had nothing to add |

`note_tag` is a closed vocabulary: `borderline`, `directed_at_person`,
`directed_at_group`, `self_directed`, `quoted`, `sarcasm`, `humour`, `religious`,
`news`, `criticism`, `promo`, `dialect`, `fragment`, `dismissive`, `vulgar`,
`no_target`, `other`. It is derived from the annotator's free-text notes, which
are not published because they quote words from the comment.

## Label definitions

**abuse**: hostile at a person or a group. Insults, slurs, dehumanising
comparisons, threats, mockery aimed at someone identifiable, including a named
public figure or a group defined by nationality, religion, politics or gender.

**spam**: promotion or recruitment. Selling, referral offers, "message me to buy",
contact details dropped to close a sale.

**normal**: everything else, including a lot of coarse language. A vulgar
intensifier used to mean "that's hilarious", an insult aimed at yourself, product
and team criticism, sarcasm, news, religious text, questions. These are the hard
negatives: a word list that fires on them is wrong.

## What this release does and does not expose

Published: a hash per comment, its label, dialect, platform, subreddit, month and a
note tag. That is it.

Not published: the comment text, the author, the source URL, the thread id, the
YouTube or Telegram channel name, the exact timestamp.

What remains possible: someone who already holds a candidate comment can confirm
whether it is in this corpus by hashing it. Someone who pulls a thread can label
every comment in that thread. Neither reveals an author, and neither is possible
for a comment you do not already have. An unsalted hash is required for the join
to work at all; salting it would be the same as publishing the salt.

## Licence and platform terms

This project publishes no comment text, which changes the position from a text
release and is worth saying plainly.

- Reddit's User Agreement (section 5, "Your Content") has users keep ownership and
  grant Reddit a sublicensable licence to distribute what they post. That licence
  runs to Reddit. It does not run to us or to a reader.
- Reddit's Public Content Policy says non-commercial uses such as "learning and
  community" are contemplated, that commercial use should go through Reddit, and
  that third parties have no right to misuse public content just because it is
  public.
- Reddit's Data API Terms (section 2.4) grant a licence to copy and display user
  content only to run an app for that app's users, forbid other uses without the
  rightsholder's permission, and require deleting stored content when access ends.
  This corpus was not collected through the API.
- Reddit's Researcher Program terms say "Do not redistribute data".

Those terms are about redistributing comment text. This repo redistributes none:
it ships a list of hashes and labels, plus code that reads public pages. A reader
who runs the collector obtains the comments from the platform themselves, under
the platform's terms and their own responsibility, and never receives them from
us. That is why the earlier objection to a text release does not apply here. It is
not a claim that scraping is licensed: the collector reads public pages the same
way a browser does, and anyone using it should keep to each platform's terms, stay
within their rate limits, and not republish what they fetch.

What this project does license: the labels, the note tags, the pipeline, the
collector and the documentation, under CC BY 4.0. If your use is commercial, check
the platform terms for the fetching you do, and cite this dataset.

Not affiliated with, endorsed by or sponsored by Reddit, YouTube or Telegram.
Platform names are used descriptively.

## Removal requests

The comment text is not here, so there is nothing of yours on the page. If you
want the label row for your comment gone, open an issue titled `removal request`
with the comment text. It is hashed with the same pipeline, matched against
`text_sha256`, and that row is deleted from the next version, which is then
republished.

No mapping from rows to sources exists: the labels file has never held a URL, a
handle or a thread id, and the build that produced it kept none. That is why a
removal request has to carry the text itself, and why removing a row removes every
trace of it here.

Rows are removed on request only. The sources are not re-polled, so deletions and
edits on the platform are not reflected automatically.

## Citing

```
Elfeky, M. (2026). Egyptian Arabic abuse labels (v1) [Data set].
Built for the Tathabbut browser extension.
```

## Known gaps

- Spam is thin: 53 rows, and most of them are recruitment ads rather than product
  promotion. A keyword screen tuned on Arabic promo words misses the English
  recruiter template entirely, which is the case worth testing against. Use the
  rows as a test set, not as training data: `docs/spam-test-set.md` gives the
  decision rule, the shapes, and the neighbour rows to measure false positives on.
- The spam class is exhausted in these sources. A structural screen for the
  recruitment template (job title or salary language plus a money figure) over
  25,952 collected comments returned 7 rows, 5 of which were already labelled.
- Arabizi is 13 rows. It is common in private chat and rare in public threads: a
  strict screen over 25,952 collected comments found 4 candidates, and all 4 were
  already in this file. Do not expect this class to grow by collecting more of the
  same sources; the latest YouTube attempt returned HTTP 429 on all 44 videos
  tried.
- YouTube collection stopped early: the comment endpoint returned HTTP 403 and
  then 429, so the 1,169 YouTube rows are what came through before that.
- One annotator, no inter-annotator agreement. See `DATASHEET.md`.
- 200 rows are other Arabic dialects that came with the sources, tagged
  `other_dialect`; do not count them as Egyptian.
