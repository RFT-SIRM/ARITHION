.PHONY: test examples check

test:
	python -m unittest discover -s tests -v

examples:
	python examples/su2_exact.py
	python examples/block_flattening.py

check:
	python -m compileall -q src examples tests
	$(MAKE) test
	$(MAKE) examples
