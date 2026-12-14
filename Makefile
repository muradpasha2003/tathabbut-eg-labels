CORPUS ?= /path/to/tathabbut_corpus.csv

.PHONY: test collect load verify

test:
	python3 tests/test_roundtrip.py

collect:
	python3 collect.py all --pages 4

load:
	python3 loader.py --raw raw --out labelled.jsonl

# Fail if any comment text from the working corpus appears in this tree.
# Run this before every push; it is the check that keeps the release honest.
verify:
	python3 scripts/verify_no_text.py --corpus $(CORPUS)
