.PHONY: test examples check benchmarks

test:
	python -m unittest discover -s tests -v

examples:
	python examples/su2_exact.py
	python examples/block_flattening.py
	python examples/linear_maps.py
	python examples/tensor_products.py
	python examples/tensor_coherence.py
	python examples/tensor_unit.py
	python examples/proof_object.py
	python examples/source_parser.py
	python examples/module_execution.py
	python examples/m5_foundations.py

check:
	python -m compileall -q src examples tests
	$(MAKE) test
	$(MAKE) examples

benchmarks:
	python benchmarks/arithmetic_models.py
