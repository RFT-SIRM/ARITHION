<h1 align="center">ARITHION</h1>
<p align="center">
  <sub>EXACT MATHEMATICAL COMPUTING / TYPED LANGUAGE / PROOF-CARRYING VERIFICATION</sub>
</p>

<p align="center">
  <a href="spec/core-v0.1.md"><img src="docs/badges/exact-mathematics.svg" width="151" height="31" alt="Exact Q and Q(i) arithmetic and linear algebra"></a>&nbsp;&nbsp;
  <a href="spec/language-v0.1.md"><img src="docs/badges/typed-language.svg" width="151" height="31" alt="Typed source language parser and compiler"></a>&nbsp;&nbsp;
  <a href="spec/proof-kernel-v0.2.md"><img src="docs/badges/proof-kernels.svg" width="151" height="31" alt="Rational equality proof kernels versions 0.1 and 0.2"></a>&nbsp;&nbsp;
  <a href="formalization/Arithion/QEqualityContext.lean"><img src="docs/badges/lean-formalization.svg" width="151" height="31" alt="Selected Lean 4 semantic models"></a>&nbsp;&nbsp;
  <a href="spec/independent-q-proof-verifier-v0.2.md"><img src="docs/badges/independent-verifier.svg" width="151" height="31" alt="Independent Fraction-based proof-object verifier"></a>
</p>

<p align="center">
  <a href="src/arithion/numerics/interval.py"><img src="docs/badges/numerical-semantics.svg" width="151" height="31" alt="Exact intervals and explicit binary floating-point model"></a>&nbsp;&nbsp;
  <a href="spec/mathematical-libraries-v0.1.md"><img src="docs/badges/mathematical-libraries.svg" width="151" height="31" alt="Finite graph, SU2, tensor and simplicial libraries"></a>&nbsp;&nbsp;
  <a href="src/arithion/operators/schur.py"><img src="docs/badges/operator-methods.svg" width="151" height="31" alt="Schur complements, boundary response and recursive gluing"></a>&nbsp;&nbsp;
  <a href=".github/workflows/ci.yml"><img src="docs/badges/core-ci.svg" width="151" height="31" alt="Core CI on Python 3.11, Python 3.13 and Lean 4"></a>&nbsp;&nbsp;
  <a href="LICENSE"><img src="docs/badges/license.svg" width="151" height="31" alt="Apache 2.0 license"></a>
</p>

<h2 align="center">A typed source language and exact mathematical computing core.</h2>

<h2><small>What is implemented</small></h2>

### Exact mathematical core

The Python core provides:

- Exact arithmetic with rational numbers, ℚ, and Gaussian rational numbers, ℚ(i).
- Typed exact scalar division and bounded integer powers over ℚ and ℚ(i), with explicit zero and exponent semantics.
- Finite indices with checked bounds; vectors and matrices whose dimensions are enforced by their types; and linear maps represented by matrices.
- Tensor products that preserve their recursive factor structure, together with Kronecker products and explicit maps for changing factor parentheses, swapping factors, and inserting or removing the distinguished one-dimensional tensor unit.
- Typed expressions that are checked before evaluation, canonical serialization, and exact worked examples.
- Algebraic structures with explicit evidence labels for their laws; passing finite tests is never treated as a proof of a general law.

The field laws for ℚ and ℚ(i) are marked **ASSUMED**: Arithion uses these standard laws as explicit assumptions rather than proving them. Tensor coherence identities are **FINITE_TESTED**: the implementation checks them exactly on finite regression cases, but these checks do not establish the identities for all tensor spaces.

The exact scalar extension adds typed division and bounded integer powers to the core AST. These operations are available through the typed Python core API; the bounded source-language grammar and Lean rational-equality proof kernel do not yet include them. Their exact execution is covered by regression tests, not claimed as a Lean theorem about the Python evaluator.

### Source language and compiler

The bounded source-language implementation supports:

- Module headers and dotted imports.
- Top-level value and function declarations, plus an optional final `run` expression.
- `Rat`, `GaussianRat`, `Bool`, and structural one-argument function types `Fn(domain, codomain)`.
- Exact rational literals, booleans, names, arithmetic, equality, function calls, lambdas, and non-recursive local `let`.
- Lexical scoping, shadowing, direct-import name visibility, deterministic declaration ordering, and cycle rejection.

The compiler accepts an explicit mapping from module paths to source strings; it does not perform filesystem lookup. Only directly imported declarations are visible; transitive re-export is not part of the current language. Declarations are lowered to existing typed core constructors and checked with `infer` before evaluation. Recursive declarations and general recursion are intentionally excluded.

The production lexer/parser, namespace builder, certificate exporter, compiler, and evaluator are executable Python components. Their arbitrary-input refinement to the Lean models is not proved. The Lean reference parser has general successful-input suffix and module-EOF results for its bounded grammar; resolver and source/core semantics are formalized on the decoded Lean model. Generated differential and runtime tests provide finite evidence for the Python implementation.

The lexical boundary is now specified explicitly: v0.1 uses the fixed Python 3.13
`str.isspace()` code-point set, LF-only comment termination and line counting,
and code-point-based offsets/columns. `Arithion.SourceLexing` is a separate Lean
reference tokenizer. CI generates token streams from the Python lexer and
compares token kinds, text, offsets, and source positions with the Lean model,
including every whitespace code point. This is cross-implementation regression
evidence for the fixture corpus, not a proof of Python parser refinement for arbitrary
input.

The `Arithion.SourceParsing` module provides a Lean reference parser
for the bounded v0.1 module, expression, and type grammars. It retains source
module paths, import/declaration order, identifier spellings, and source spans
without assigning resolver IDs. CI compares complete module/expression/type
AST projections and diagnostics against fixtures generated from the production
Python parser, including duplicate-declaration previous spans. This is finite
cross-implementation evidence; arbitrary-input Python parser refinement remains
open. The Lean resolver model proves local/direct-import visibility, uniqueness,
and declaration origin; Python namespace construction is checked against an
independent AST oracle on eight generated module graphs, not universally proved.

### Resolver-order certificate v2

The Python exporter emits a deterministic v2 certificate that records:

- Stable global and lexical-binder identifiers. Global IDs follow lexicographic `(module path, declaration spelling)` order and occupy the initial contiguous range; binder IDs follow in `(module path, declaration spelling, structural binder path)` order.
- Source spellings for variable occurrences and binder declarations.
- Structural binder paths.
- Direct imports, declaration dependencies, and deterministic declaration order.

The bounded Lean JSON decoder checks canonical encoding and fields, identifier and binder-table consistency, module and dependency ordering, source spelling-to-ID agreement, direct-import visibility, and namespace ambiguity. It also requires each module's `external_names` sequence to equal the canonical projection of global IDs from its direct imports: imports are traversed in canonical module order and declarations within each imported module are sorted by source spelling. Transitive imports are not re-exported.

The Lean model proves soundness and completeness of nearest-lexical-binder resolution and the abstract nearest-binder-or-unique-global resolver. It also proves that every accepted global name-table entry has a real module-declaration origin, every decoded module declaration has exactly one global ID (`validNameTable_globalEntry_unique`), and visible namespace candidates are exactly the local/direct-import declarations carrying the queried spelling (`visibleGlobalEntries_hasDeclarationOrigin`, `moduleDeclaration_hasVisibleGlobalEntry`). For lexical binders, `validNameTable_binderKeyCorrespondence` proves exact two-way coverage between binder name-table keys and structural binder sites extracted from decoded declarations, and proves that no two entries claim the same `(module, declaration, structural path)`. The multi-module Python regression compares the actual parsed-AST binder collector with the emitted binder table, including exact source spellings. These results connect the decoded module/declaration model to name resolution; arbitrary parser-to-AST correctness and Python-to-Lean correspondence for all source inputs remain open.

The v2 decoder can also return `ResolvedVariableOccurrence` evidence for every validated variable use. Each record preserves its module, declaration, structural expression path, source spelling, numeric ID, lexical environment, and visible global candidate IDs, with a Lean proof that the nearest-binder/unique-global resolver returns exactly that ID. `ValidatedVariableOccurrences` additionally carries an equality proof that the ordered `(module, declaration, path, ID)` keys collected from JSON exactly match the variable nodes projected from decoded `SourceExpr` trees. The original `decodeResolverOrderDocument` API remains unchanged; `decodeResolverOrderDocumentWithEvidence` exposes this stronger result, while `decodeResolverOrderDocumentWithOccurrences` remains a list-returning convenience API. The Lean CI fixture runner exercises this equality evidence for both fixed and generated multi-module certificates.

These are theorems about the decoded certificate model. They do **not** prove that the Python parser or exporter constructed that table faithfully from the original source text.

A separate, independent Python regression parses a deterministic multi-module source fixture into `ModuleAst` values and constructs the expected certificate projection without calling the exporter's expression or binder helpers. It checks reachable module order, direct-import namespaces, canonical global and binder IDs, binder paths and spellings, all serialized declaration/type/expression records, and dependency edges. The fixture covers all seven bounded expression node classes (`NumberExpr`, `BooleanExpr`, `NameExpr`, `BinaryExpr`, `CallExpr`, `LambdaExpr`, and `LocalLetExpr`) and all four source type forms. CI also sends the generated certificate through the Lean decoder, which checks the JSON-to-`SourceExpr` path/ID theorem.

The expanded corpus exercises a four-module transitive import graph: `app.main` imports `extra.gauss` and `arith.base`, while `extra.gauss` imports `deep.base`. It verifies that `deepValue` is visible in `extra.gauss` but is not re-exported into `app.main`; `inherited`, declared by `extra.gauss`, is visible in the root. Additional AST-shape assertions cover left-associative addition, multiplication precedence, parenthesized grouping, nested calls, nested lambda/local-let shadowing, lambda-in-let, and boolean equality nesting. Repeated `x` binders at distinct lambda and local-let structural paths must receive distinct canonical IDs.

The v2 resolver APIs remain backward-compatible. The stricter Lean entry point
`decodeTypedResolverOrderDocumentWithEvidence` checks every decoded module's
ordered declaration initializers against their declared source types. Each
initializer is checked in a context containing exactly the already validated
direct-import globals and preceding local declarations. Successful checks
carry `SourceHasType` derivations. The returned `TypedDecodedDocument`
contains both the base decoder's exact variable-occurrence path/ID evidence
and the `ValidatedModuleTyping` proof for every module. The fixture runner
checks all three canonical fixtures and includes a negative type-mismatch
case that the resolver-only decoder accepts but the typed decoder rejects.
This certifies declaration typing in the decoded Lean model only: v2 omits
the root `run` expression, and Python parser/compiler refinement remains
unproved.

A separate source-program certificate v1 now embeds the unchanged resolver-v2
document together with the root `run` expression, its run-local binder table,
and its inferred result type. The Lean decoder validates run-variable
resolution, exact binder and occurrence paths/IDs, and root-run typing in the
root module's direct-import-plus-local-declaration context. The decoder
also derives typing for all reachable declarations flattened in canonical
module/dependency order, then retains a `CoreHasType` proof for the complete
nested-let lowering of those declarations and the root run from an empty
context. This is model-level typing preservation, not semantic equivalence
with the Python runtime term. It does not prove that the Python lexer/parser or
exporter constructed the certificate from arbitrary source text.

The resolver-only v2 certificate continues to omit the root `run` expression;
the v1 envelope supplies the separate proof-carrying program boundary. The
independent Python AST oracle remains finite regression evidence, not a
universal proof of parser refinement.

### Lean source/core operational semantics

The Lean model defines big-step evaluation for the resolved source and lowered
core fragments: exact `Rat`, Gaussian-rational pairs, `Bool`, lexical variables,
addition, multiplication, equality, lambdas, call-by-value application, and
non-recursive `let`. `Arithion.SourceCoreEvaluation.lower_preserves_evaluation`
proves source-to-core evaluation simulation.

The closure model also proves that filtering corresponding environments to a
lambda's free-variable capture set preserves environment correspondence and
lookup results, including lookup after the parameter binding is prepended.
This closes the Lean-model gap between whole-environment closures and
free-variable capture. Python runtime checks cover eight generated multi-module
programs and two returned-closure cases (an imported global and a shadowed local
binding). These are finite implementation tests, not a universal refinement
proof for the Python compiler or evaluator.

See [resolver-order certificate v2](spec/resolver-order-certificate-v2.md).

### M2 source language and elaboration — complete

M2 is merged. The completed Lean reference-model results include successful-input
suffix preservation for the bounded identifier, keyword, symbol, type, expression,
declaration, import-list, and module-path parsers, plus exact EOF-suffix behavior
for complete modules. The resolver model proves local/direct-import visibility,
visible-name uniqueness, canonical identity, and declaration origin. The source/core
big-step simulation includes the free-variable closure-capture correspondence
lemmas described above.

The production implementation is checked with finite generated evidence: 10 lexer
cases, 23 expression cases, 9 type cases, 26 complete-module cases, eight generated
namespace graphs, and ten generated source-program certificates. The source-program
set includes two programs returning closures. On the post-merge revision, CI run
[#329](https://github.com/RFT-SIRM/ARITHION/actions/runs/51147633329) passed: 328
Python tests, compilation, nine exact examples, a 15-job Lean build, all generated
Lean certificate fixtures, and AxiomAudit.

**Verification boundary:** these results establish the stated Lean model theorems
and finite Python differential/runtime checks. They do not establish universal
refinement of arbitrary Python source parsing, namespace construction, compilation,
or evaluation. The Python implementation remains in the trusted computing base.

### Rational equality proof kernels and formalization

Arithion maintains two separate, versioned proof-checking fragments. The closed Q-equality kernel v0.1 and proof-object v1 remain unchanged and accept only closed rational expressions.

Kernel v0.2 adds indexed rational variables and an explicit, ordered list of equality assumptions. Its `assume(i)` rule uses only an exact entry from that context. Reflexivity, symmetry, transitivity, additive and multiplicative congruence, negation congruence, and exact normalization remain available. Normalization is restricted to closed expressions; evaluating a variable under a sample assignment is not a proof.

The v0.2 primary checker is implemented separately in `arithion.core.proof_kernel_v2`. Canonical proof-object v2 binds the variable table, ordered assumptions, statement, proof tree, and kernel identifier in its SHA-256 digest. The independent verifier in `arithion.core.independent_proof_verifier_v2` parses that format separately and evaluates rational expressions with the standard-library `Fraction` type; it imports neither the primary v0.2 checker nor its codec.

An accepted object with a non-empty assumption context is **CONDITIONALLY-KERNEL-CHECKED (Q-EQUALITY v0.2)**. Its complete context remains part of the result and must accompany every reported conclusion. The kernel does not prove assumptions, check their consistency, or discharge them. Only a proof with an empty context may be reported as **KERNEL-CHECKED (Q-EQUALITY v0.2)**. The digest detects changes to encoded content; it is not a signature or proof that assumptions are true.

The Lean model in `Arithion.QEqualityContext` proves soundness of the abstract v0.2 derivation calculus for every rational assignment satisfying the supplied assumptions. It does not formally verify the Python checker, JSON codec, or independent verifier. AxiomAudit reports `[propext, Classical.choice, Quot.sound]` for the three v0.2 theorems. The Python checker, codec, and independent verifier remain in the executable trusted computing base.

Specifications: [proof kernel v0.1](spec/proof-kernel-v0.1.md), [proof kernel v0.2](spec/proof-kernel-v0.2.md), [proof object v1](spec/proof-object-v1.md), [proof object v2](spec/proof-object-v2.md), and [independent v0.2 verifier](spec/independent-q-proof-verifier-v0.2.md). The v0.1 Python kernel, codec, and verifier are unchanged.

## Numerical semantics and optimization (M4)

Arithion keeps approximate arithmetic separate from its exact typed core.

- **Rational intervals.** The numerical layer provides closed intervals with exact rational endpoints. Addition, subtraction, multiplication, reciprocal, and division compute exact enclosing intervals. Division is rejected whenever the denominator interval contains zero. Python floats are not accepted as endpoints.
- **Binary floating-point model.** A binary format is defined by its significand precision and minimum/maximum normal exponents. A separate context fixes one rounding mode: nearest with ties to even, toward zero, toward positive infinity, or toward negative infinity. The model supports subnormal values and gradual underflow. It is finite-only: overflow raises an exception, and NaN, infinities, and signed zero are outside its scope. Arithmetic rounds each exact rational operation once into the selected format; it does not use or silently coerce to Python float.
- **Certified exact constant folding.** The optimizer folds only closed rational or Gaussian-rational additions and multiplications. Each local rewrite carries a path-based certificate. The verifier replays the rewrite sequence, checks the exact resulting value and type, and rejects a forged certificate. It does not reassociate expressions or rewrite matrices, tensors, or approximate values.
- **Separate benchmarks.** The benchmark harness times exact rational arithmetic, exact rational-interval arithmetic, and approximate binary floating-point arithmetic as separate workloads. Timing results are observational only; CI imposes no performance threshold and benchmark timing is not mathematical evidence.

The interval and binary floating-point modules are standalone numerical interpretations. They do not extend the v0.1 typed-term grammar or its serialization format. The binary model is an explicit finite format, not a claim of full IEEE 754 conformance.

## Mathematical libraries and operator backends (M5)

The finite mathematical libraries build on the exact scalar and matrix core:

- **Graphs and simplicial complexes:** deterministic finite simple graphs, exact graph Laplacians, finite abstract simplicial complexes, oriented integer boundary matrices, f-vectors, Euler characteristic, and exact finite checks of the chain identity.
- **Groups and gauge connections:** exhaustively validated finite groups, cyclic and symmetric groups, exact SU(2) matrices over Gaussian rationals, graph link variables, ordered path holonomy, and gauge-covariance checks.
- **Operators and reduction:** non-uniform block operators, exact Q/Q(i) inversion, Schur complements, graph-local operators, and finite boundary-response matrices.
- **Recursive gluing:** operator patches are assembled by adding their contributions on explicitly identified interface degrees of freedom; internal interface vertices are then eliminated by an exact Schur complement.

These are CPU implementations on finite in-memory structures. Their tests are exact finite evidence, not universal Lean proofs or continuum physical results. GPU and distributed backends remain deferred until a reproducible workload establishes a semantic and performance case.

## Getting started

Python 3.11 or newer is required; CI checks the minimum supported version (3.11) and Python 3.13. The package has no third-party runtime dependencies.

```sh
python -m pip install --editable .
make check
```

`make check` compiles the Python source, runs the unit-test suite, and executes the eleven exact examples, including a conditional proof-object v2 round trip checked by both v0.2 verifiers. It does not run the Lean build.

The Lean toolchain is pinned in `lean-toolchain` (Lean 4.33.1):

```sh
lake build Arithion
```

To regenerate the multi-module resolver fixture, run the Lean decoder fixture runner, and print the axiom audit as CI does:

```sh
PYTHONPATH=src python tests/generate_resolver_order_fixture.py /tmp/resolver_order_multi_v2.json
lake env lean --run formalization/Arithion/ResolverCertificateFixture.lean tests/fixtures/resolver_order_v2.json /tmp/resolver_order_multi_v2.json
lake env lean formalization/Arithion/AxiomAudit.lean
```

## Evidence and trust labels

Arithion distinguishes the following evidence classes:

| Label | Meaning |
|---|---|
| **ASSUMED** | A law or premise is explicitly supplied; it has not been derived by the system. |
| **FINITE_TESTED** | Exact finite regression checks passed for the tested cases; no universal theorem is implied. |
| **KERNEL-CHECKED** | A proof object with an empty assumption context was accepted by its explicitly named checker and versioned fragment. |
| **CONDITIONALLY-KERNEL-CHECKED** | A proof object was accepted under its explicitly preserved, non-empty assumption context; the assumptions themselves are not established by the checker. |
| **OPEN** | A proof obligation or implementation-refinement bridge remains unproved. |

Do not infer a universal algebraic, tensor, physical, or source-language theorem from a finite test or from successful Python compilation. In particular, source-text fidelity of the Python frontend, a proof that the exporter constructs the Lean-checked environment, and source-to-core denotational preservation remain **OPEN**.

## Repository map

- `src/arithion/` — executable core, source parser/compiler, proof checker, and resolver-certificate exporter.
- `formalization/` — Lean 4 semantic models, preservation theorems, resolver-certificate decoder, fixture runner, and axiom audit.
- `spec/` — versioned language, serialization, proof-kernel, and certificate specifications.
- `examples/` — exact mathematical and source-language examples.
- `tests/` — unit tests, adversarial cases, and certificate fixtures.
- `docs/` — architecture, trust boundaries, research provenance, roadmap, and continuation handoff.

See [the development roadmap](docs/roadmap.md), [the trust boundary](docs/architecture/trust-boundary.md), and [the continuation handoff](docs/NEXT_SESSION.md) for current scope and remaining obligations.


## Authorship, citation, and license

**Evgeny Zaprudnov**  
*Research author and creator of ARITHION · RFT-SIRM Research*

- **ORCID:** [0009-0007-8052-390X](https://orcid.org/0009-0007-8052-390X)
- **Software citation:** [CITATION.cff](CITATION.cff)
- **Versioned archival record (v0.2.1):** [doi:10.5281/zenodo.25558139](https://doi.org/10.5281/zenodo.25558139)
- **Zenodo concept record:** [doi:10.5281/zenodo.25544014](https://doi.org/10.5281/zenodo.25544014)
- **License:** [Apache License, Version 2.0](LICENSE)

For formal citation, use the version-specific Zenodo DOI when referring to a particular release. The concept DOI resolves to the project's record across versions. Machine-readable author and software metadata are maintained in `CITATION.cff` and `.zenodo.json`.

Unless an individual file states otherwise, the ARITHION source code and accompanying project documentation are licensed under the Apache License, Version 2.0. See [LICENSE](LICENSE) for the complete terms and [NOTICE](NOTICE) for copyright attribution.
