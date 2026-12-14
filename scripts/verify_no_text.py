#!/usr/bin/env python3
"""Fail if any comment text from the working corpus appears in this repository.

The release is labels and hashes only. This check exists because documentation,
examples and test fixtures get written by hand next to a corpus of real comments,
and it is easy to paste one in without noticing. Run it before every push:

    python3 scripts/verify_no_text.py --corpus /path/to/tathabbut_corpus.csv

It takes every span of N consecutive words from every corpus row and reports any
file in the working tree that contains one. N defaults to 8, which is long enough
that a hit is a copied comment rather than a coincidence.
"""
import argparse, csv, os, re, subprocess, sys

WORD = re.compile(r"[\w\u0600-\u06FF]+")


def shingles(text, n):
    words = WORD.findall(text)
    if len(words) < n:
        return set()
    return {" ".join(words[i:i + n]) for i in range(len(words) - n + 1)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", default=os.environ.get("CORPUS_CSV", ""),
                    help="labelled corpus CSV with a text column")
    ap.add_argument("--ngram", type=int, default=8)
    ap.add_argument("--allow", action="append", default=[],
                    help="file to skip, repeatable")
    a = ap.parse_args()
    if not a.corpus or not os.path.exists(a.corpus):
        sys.exit("need --corpus pointing at the working corpus CSV")

    corpus = list(csv.DictReader(open(a.corpus, encoding="utf-8-sig")))
    wanted = set()
    for row in corpus:
        wanted |= shingles(row.get("text", ""), a.ngram)
    print("corpus rows: %d, %d-word spans: %d" % (len(corpus), a.ngram, len(wanted)))

    files = subprocess.check_output(["git", "ls-files"], text=True).split()
    files = [f for f in files if f not in a.allow]
    hits = 0
    for f in files:
        try:
            text = open(f, encoding="utf-8").read()
        except (UnicodeDecodeError, OSError):
            continue
        for s in shingles(text, a.ngram):
            if s in wanted:
                print("LEAK %s: %r" % (f, s[:120]))
                hits += 1
    print("files scanned: %d, leaks: %d" % (len(files), hits))
    sys.exit(1 if hits else 0)


if __name__ == "__main__":
    main()
