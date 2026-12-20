"""The manifest describes the file, and the file stays labels-only.

manifest.json is what other people cite when they use this dataset, and README and DATASHEET
repeat its numbers. Nothing recomputed them, so the first time someone regenerates the CSV without
regenerating the manifest, the published description and the file disagree and nobody is told.

The second check is the promise the whole release rests on: no comment text is redistributed. Every
column but the hash is a closed vocabulary, so a cell with a space in it is a copied comment, and
that is cheap to catch.

Run: python3 -m unittest discover -s tests -v
"""

import collections
import csv
import json
import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CSV_PATH = os.path.join(ROOT, "labels", "tathabbut-eg-v1.labels.csv")
MANIFEST = os.path.join(ROOT, "labels", "manifest.json")

HASH = re.compile(r"^[0-9a-f]{64}$")
MONTH = re.compile(r"^\d{4}-\d{2}$")
LABELS = {"abuse", "normal", "spam"}
COUNTED = ("label", "platform", "dialect", "community", "note_tag")


def rows():
    with open(CSV_PATH, encoding="utf-8") as f:
        return list(csv.DictReader(f))


class Manifest(unittest.TestCase):
    def setUp(self):
        with open(MANIFEST, encoding="utf-8") as f:
            self.manifest = json.load(f)
        self.rows = rows()

    def test_row_count(self):
        self.assertEqual(len(self.rows), self.manifest["rows"])

    def test_keys_are_unique_hashes(self):
        keys = [r["text_sha256"] for r in self.rows]
        self.assertEqual(len(set(keys)), len(keys), "duplicate keys in the labels file")
        self.assertEqual(len(keys), self.manifest["unique_keys"])
        self.assertEqual(self.manifest["duplicate_keys"], len(keys) - len(set(keys)))

    def test_columns_are_the_ones_it_claims(self):
        self.assertEqual(list(self.rows[0].keys()), self.manifest["columns"])

    def test_counts_match_the_file(self):
        for column in COUNTED:
            got = collections.Counter(r[column] for r in self.rows)
            want = {k: v for k, v in self.manifest[column + "_counts"].items() if v}
            self.assertEqual(dict(got), want, "%s counts disagree with manifest.json" % column)

    def test_labels_only(self):
        for r in self.rows:
            self.assertRegex(r["text_sha256"], HASH, "a key is not a sha256 hex digest")
            self.assertIn(r["label"], LABELS, "unexpected label %r" % r["label"])
            if r["posted_month"]:   # README: YYYY-MM where the platform gave a date, otherwise empty
                self.assertRegex(r["posted_month"], MONTH,
                                 "posted_month %r is not YYYY-MM" % r["posted_month"])
            for column, value in r.items():
                if column == "text_sha256":
                    continue
                self.assertNotIn(" ", value, "%s holds a value with a space in it, which is how "
                                            "comment text would arrive: %r" % (column, value[:40]))


if __name__ == "__main__":
    unittest.main()
