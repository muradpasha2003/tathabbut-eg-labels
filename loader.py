#!/usr/bin/env python3
"""Join a collection to the published labels file.

The labels file carries no text: only a sha256 of each comment after the pipeline
in tathabbut/normalise.py has run. This script fetches nothing. It takes whatever
collect.py (or your own collector) produced, runs each comment through the same
pipeline, and attaches the label.

  python3 collect.py reddit --pages 6 --subs Egypt
  python3 loader.py --raw raw --out labelled.jsonl

What you end up with is the labelled dataset: your text, our labels. Rows the
labels file does not know about are reported and, by default, kept unlabelled;
pass --require-labels to drop them.
"""
import argparse, csv, glob, json, os, sys, collections

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tathabbut.normalise import PIPELINE_VERSION, redacted_text, row_key

LABEL_COLS = ["text_sha256", "label", "dialect", "platform", "community", "topic",
              "posted_month", "note_tag"]
FORBIDDEN = {"text", "body", "comment", "source_url", "author", "username", "handle"}


def load_labels(path):
    with open(path, encoding="utf-8") as f:
        reader = csv.DictReader(f)
        cols = reader.fieldnames or []
        bad = FORBIDDEN.intersection({c.lower() for c in cols})
        if bad:
            raise SystemExit("refusing to use %s: it has text-like columns %s; "
                             "the labels file must carry no comment text" % (path, sorted(bad)))
        missing = [c for c in LABEL_COLS if c not in cols]
        if missing:
            raise SystemExit("labels file is missing columns: %s" % missing)
        return {r["text_sha256"]: r for r in reader}


def raw_rows(paths):
    files = []
    for p in paths:
        if os.path.isdir(p):
            files.extend(sorted(glob.glob(os.path.join(p, "*.jsonl"))))
        else:
            files.append(p)
    for f in files:
        with open(f, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    yield json.loads(line)
                except json.JSONDecodeError:
                    continue


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--raw", nargs="+", default=["raw"],
                    help="JSONL file or directory produced by collect.py")
    ap.add_argument("--labels", default="labels/tathabbut-eg-v1.labels.csv")
    ap.add_argument("--out", default=None, help="write labelled rows here (jsonl or csv)")
    ap.add_argument("--require-labels", action="store_true",
                    help="drop collected rows that have no label")
    ap.add_argument("--report-only", action="store_true", help="print the join report only")
    a = ap.parse_args()

    labels = load_labels(a.labels)
    print("labels: %d keys, pipeline version %s" % (len(labels), PIPELINE_VERSION))

    matched, unmatched, written = 0, 0, 0
    label_counts = collections.Counter()
    per_platform = collections.Counter()
    out_fh = None
    writer = None
    if a.out and not a.report_only:
        if a.out.endswith(".csv"):
            out_fh = open(a.out, "w", encoding="utf-8", newline="")
            writer = csv.DictWriter(out_fh, fieldnames=["row_id", "text", "label", "dialect",
                                                        "platform", "community", "topic",
                                                        "posted_month", "note_tag",
                                                        "item_id", "source_url", "author"])
            writer.writeheader()
        else:
            out_fh = open(a.out, "w", encoding="utf-8")

    for row in raw_rows(a.raw):
        text = row.get("text") or ""
        if not text.strip():
            continue
        key = row_key(text)
        lab = labels.get(key)
        if lab is None:
            unmatched += 1
            if a.require_labels or a.report_only:
                continue
            lab = {c: "" for c in LABEL_COLS}
        else:
            matched += 1
            label_counts[lab["label"]] += 1
            per_platform[lab["platform"]] += 1
        written += 1
        if writer is not None:
            writer.writerow({
                "row_id": key[:16],
                "text": redacted_text(text),
                "label": lab["label"],
                "dialect": lab["dialect"],
                "platform": lab["platform"] or row.get("platform", ""),
                "community": lab["community"],
                "topic": lab["topic"],
                "posted_month": lab["posted_month"],
                "note_tag": lab["note_tag"],
                "item_id": row.get("item_id", ""),
                "source_url": row.get("source_url", ""),
                "author": row.get("author", ""),
            })
        elif out_fh is not None:
            rec = dict(row)
            rec["text"] = redacted_text(text)
            rec["text_sha256"] = key
            rec["label"] = lab["label"]
            rec["dialect"] = lab["dialect"]
            rec["community"] = lab["community"]
            rec["topic"] = lab["topic"]
            rec["posted_month"] = lab["posted_month"]
            rec["note_tag"] = lab["note_tag"]
            out_fh.write(json.dumps(rec, ensure_ascii=False) + "\n")

    if out_fh:
        out_fh.close()

    total = matched + unmatched
    print("collected rows: %d" % total)
    print("matched to a label: %d (%.1f%%)" % (matched, 100.0 * matched / total if total else 0))
    print("no label in this version: %d" % unmatched)
    if label_counts:
        print("labels: %s" % dict(label_counts.most_common()))
    if per_platform:
        print("platforms: %s" % dict(per_platform.most_common()))
    if written and not a.report_only:
        print("wrote %d rows to %s" % (written, a.out))
    if unmatched and not a.require_labels:
        print("unmatched rows are in the output with empty labels; they are usually "
              "comments posted after this version of the corpus was labelled, or "
              "comments whose text was edited or deleted at the source.")


if __name__ == "__main__":
    main()
