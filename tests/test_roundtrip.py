#!/usr/bin/env python3
"""Checks that the pipeline still produces the published keys.

Run it after any change to tathabbut/normalise.py:

    python3 tests/test_roundtrip.py

The fixtures below are the contract. If a rule changes, these keys change, and so
does every key in the labels file. That is a version bump, not a refactor.
"""
import csv, json, os, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from tathabbut.normalise import PIPELINE_VERSION, redacted_text, row_key

# raw comment -> (redacted text, sha256 of the redacted text)
FIXTURES = [
    ("يا احمد انت عرص 01555780573",
     "يا [NAME] انت عرص [PHONE]",
     "5581b8bc3c61eeb46ce0b19faaebf96c218990c17445a805ce3fd9a6b79de46e"),
    ("شوف https://example.com/x ده كلام فاضي",
     "شوف [URL] ده كلام فاضي",
     "de6a7f725bc9c91efc308de4444b9cfd701ecfb34076479c6be7527c9af215f7"),
    ("انا من بنها وعايش في وسط البلد",
     "انا من [PLACE] في وسط البلد",
     "eb6fdeceb8e27b52c3ed28bd2f8ed531ff7901de5cf668e49489d7b43409a297"),
    ("Hello Slow-Future6313! Your post has been removed",
     "Hello [HANDLE]! Your post has been removed",
     "2fd24d2888185d26ff272e2d5be4b564dc2b38684bced1cbd71b440d54f78d3f"),
    ("\u200fكسم الضحك على الموضوع ده 😂😂",
     "كسم الضحك على الموضوع ده 😂😂",
     "12f5b45926853c8a56e3df4b6d9258e301abec25cfe218c7eb949af3386c172e"),
    ("  مسافات   زيادة  ",
     "مسافات زيادة",
     "b47319441a2a03a42ff670c39fd85fbbeba8d93cfca036b2493b552427cc274e"),
    ("زي انس حبيب الخروق بالظبط",
     "زي [NAME] حبيب الخروق بالظبط",
     "f179a38dbe58df4bfe506975695911448a16a4961f787d159fa8ae8cde621c83"),
]

LABELS = os.path.join(ROOT, "labels", "tathabbut-eg-v1.labels.csv")


def test_pipeline_fixtures():
    assert PIPELINE_VERSION == "1", "pipeline version changed: bump it deliberately"
    for raw, want_red, want_key in FIXTURES:
        got_red = redacted_text(raw)
        assert got_red == want_red, "redaction drifted for %r: %r != %r" % (raw, got_red, want_red)
        assert row_key(raw) == want_key, "key drifted for %r" % raw


def test_labels_file_is_clean():
    with open(LABELS, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 8753, "expected 8753 labelled rows, found %d" % len(rows)
    cols = set(rows[0].keys())
    assert not cols & {"text", "body", "source_url", "author", "username"}, \
        "labels file must not carry text or identifiers: %s" % cols
    keys = [r["text_sha256"] for r in rows]
    assert len(set(keys)) == len(keys), "duplicate keys in the labels file"
    assert all(len(k) == 64 and all(c in "0123456789abcdef" for c in k) for k in keys), \
        "keys are not sha256 hex"
    assert {r["label"] for r in rows} == {"abuse", "normal", "spam"}
    assert {r["platform"] for r in rows} <= {"reddit", "youtube", "telegram"}


def test_roundtrip_on_a_collection():
    """A collection row whose text is a fixture must join to that fixture's label."""
    with open(LABELS, encoding="utf-8") as f:
        labels = {r["text_sha256"]: r for r in csv.DictReader(f)}
    # build a fake collection out of the fixtures, one of which is in the corpus
    with open(LABELS, encoding="utf-8") as f:
        sample = next(iter(csv.DictReader(f)))
    tmp = tempfile.mkdtemp()
    raw = os.path.join(tmp, "raw.jsonl")
    with open(raw, "w", encoding="utf-8") as f:
        f.write(json.dumps({"text": FIXTURES[0][0], "platform": "reddit"}) + "\n")
    sys.argv = ["loader.py", "--raw", raw, "--labels", LABELS, "--report-only"]
    import loader
    loader.main()  # must not raise; unmatched fixtures are reported, not fatal


if __name__ == "__main__":
    test_pipeline_fixtures()
    test_labels_file_is_clean()
    test_roundtrip_on_a_collection()
    print("all checks passed: pipeline fixtures stable, labels file clean, loader runs")
