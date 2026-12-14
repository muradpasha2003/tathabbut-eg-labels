# Rebuilding the corpus

Three commands:

```sh
python3 collect.py all --pages 4        # public comments -> raw/*.jsonl
python3 loader.py --raw raw --out labelled.jsonl
python3 tests/test_roundtrip.py         # checks the pipeline and the labels file
```

No dependencies beyond Python 3.8 and its standard library. No API keys, no
accounts.

## What you will and will not get

You will get every comment from your pull that this version of the corpus knows,
with its label, dialect, platform, community, topic, month and note tag.

You will not get byte-identical reproduction of the original collection. Three
things make the row set drift:

1. **Deleted and edited comments.** A comment removed on the platform after
   December 2026 is gone from the archive; a comment edited since then hashes to
   something this version does not know. Neither can be recovered.
2. **Coverage.** The corpus was collected in passes, one cursor per subreddit, and
   throttling occasionally cost a page. Your pull will land on a different slice of
   the same window.
3. **Filters.** Comments with fewer than three Arabic characters were not kept at
   collection time, nor were bot and moderator notices, exact duplicates, or
   fragments under two words after redaction. Your pull will contain some of these
   and they will not match. The loader reports them as unmatched.

Measured, rather than promised: a fresh pull of 600 r/Egypt comments on 14
December 2026, using `--before` set to the newest comment in the corpus, matched
431 rows (71.8%). Of the 169 that did not match, 18 were in the corpus but had
been dropped as bot notices, fragments or duplicates, 45 had too little Arabic to
have been kept, and the rest fell outside the paging windows the corpus covered.

## Changing the sources

Edit `sources.py` and the collector picks the new seeds up. New sources mean new
comments, which will not match until someone labels them and republishes the
labels file. Nothing about the join changes: label rows are additive.

## Changing the pipeline

Do not, casually. `sha256(redact(norm(text)))` is the join key, so any change to a
redaction rule, a whitespace rule or the URL normalisation invalidates every key in
the labels file. If a rule has to change:

1. bump `PIPELINE_VERSION` in `tathabbut/normalise.py`,
2. rebuild the labels file with the new pipeline,
3. update the fixture keys in `tests/test_roundtrip.py`,
4. publish as a new version rather than overwriting the old one.

## If YouTube refuses

The YouTube collector reads the public watch-page comment endpoint. On some
networks that endpoint answers HTTP 403 and then 429 regardless of how politely you
ask, which is why the corpus has only 1,169 YouTube rows: the collection stopped
there in December 2026. The collector prints the error per video and carries on
with the next source. It is not a bug in the code, and retrying from the same IP
will not fix it. Reddit and Telegram have been reliable.

## Publishing a new version

Two checks before a push, both cheap:

```sh
python3 tests/test_roundtrip.py
make verify CORPUS=/path/to/tathabbut_corpus.csv
```

The second is the important one. It compares every eight-word span in the working
corpus against every file here and fails on a match. Documentation and test fixtures
get written by hand next to real comments, and the check has already caught a real
phone number and a real username that had been copied into a fixture unnoticed.

## Rate limits

The collector sleeps between requests, retries on throttling and never runs
parallel. If you raise the page counts, keep the delays: the archive returns HTTP
422 when pushed, and the platforms will block an IP that hammers them. A bigger
corpus collected slowly is worth more than a blocked one.

## If you only want to score a detector

You do not need the collector. Take your own labelled test set, or your detector's
outputs, and use the `abuse` rows here as the positive class and the `normal` rows
as the hard negatives. Pull a thread, hash its comments, and you have a labelled
sample of real argument in minutes.
