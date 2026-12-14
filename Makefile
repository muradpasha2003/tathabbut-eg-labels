.PHONY: test collect load

test:
	python3 tests/test_roundtrip.py

collect:
	python3 collect.py all --pages 4

load:
	python3 loader.py --raw raw --out labelled.jsonl
