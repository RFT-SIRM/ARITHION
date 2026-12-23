# Development roadmap

This roadmap tracks implementation milestones, not claims about completed mathematical results.

## M0 — semantic bootstrap

- [x] Separate overview, specification, architecture notes, implementation, examples, and tests.
- [x] Implement exact Q and Q(i).
- [x] Implement finite matrices and block matrices.
- [x] Implement a typed expression core and type-check-before-evaluate semantics.
- [x] Add exact SU(2) and block-flattening examples.
- [x] Add reproducible CI.

## M1 — algebraic and finite-dimensional structures

- [x] Implement compositional semigroup, monoid, group, abelian-group, commutative-monoid, semiring, ring, and field signatures.
- [x] Require explicit law profiles and preserve noncommutative multiplication.
- [x] Add a Boolean semiring without additive inverses.
- [x] Declare Q and Q(i) field laws as ASSUMED.
- [x] Add finite-sample law checkers that do not claim universal proofs.
- [x] Add typed matrix adjoint.
- [x] Add zero-based Fin(n) indices for n > 0.
- [x] Add exact dimension-checked vectors over Q and Q(i).
- [x] Add matrix-backed finite-dimensional linear maps, application, composition, and identities.
- [x] Add typed IR for vector indexing, scalar scaling, map application, and map composition.
- [x] Add factor-preserving finite tensor-vector and tensor-map types.
- [x] Add simple tensor construction and arbitrary tensor-vector coordinate storage.
- [x] Add the left-major Kronecker product consistent with tensor coordinates.
- [x] Add exact tensor-map application, identity, and factorwise composition.
- [x] Add typed tensor IR, exact examples, and Q/Q(i) regression coverage.
- [x] Extend tensor-vector and tensor-map types to recursive binary factor trees.
- [x] Add recursive tensor coordinates, Kronecker maps, identity maps, and factorwise composition.
- [x] Add explicit associator and symmetry maps with inverse operations.
- [x] Add finite exact pentagon and both hexagon coherence checks.
- [x] Add finite symmetry-naturality check and typed structural-map evaluation.
- [x] Add a distinguished tensor-unit object separate from Vector(1,T).
- [x] Add exact canonical unit bases over Q and Q(i).
- [x] Add left and right unitor maps and exact inverses.
- [x] Add finite unitor-naturality and triangle-identity checks.
- [x] Add canonical serialization v1 for supported exact values, types, and typed terms.
- [ ] Add zero-dimensional finite spaces if required by later constructions.

**Acceptance:** tensor factor trees and the distinguished unit object are preserved by types and runtime values; recursive left-major coordinate order is shared by tensor vectors and Kronecker matrices. Associators, symmetries, unitors, their inverses, pentagon, hexagon, naturality, and triangle checks are finite exact regression evidence, not universal formal theorems.

## M2 — source language and elaboration

- [x] Specify case-sensitive identifiers, lexical scope, non-recursive `let`, shadowing, and unresolved-name errors.
- [x] Add `Var`/`Let` with explicit typing/runtime environments; preserve term v1 and add strict term-only v2.
- [x] Add structural first-class function types, lambda abstractions, and call-by-value application.
- [x] Implement immutable lexical closures that capture exactly free variables excluding the parameter.
- [x] Reject function extensional equality; exclude recursive bindings and general recursion.
- [x] Add type-only v2 and term-only v3 serialization; preserve v1/v2 and reject runtime closure serialization.
- [x] Specify source grammar, types, imports, source spans, diagnostics, and parser resource limits.
- [x] Add immutable source AST and bounded parser, including AST-depth bounds for long operator chains.
- [x] Pin the source-lexer whitespace set and LF/comment/span conventions; implement a bounded Lean reference tokenizer and compare Python-generated token kinds, values, offsets, and line/column spans in CI. This remains fixture-based conformance evidence, not a universal Python parser-refinement theorem.
- [x] Add a Lean pre-resolution expression/type parser for the bounded grammar and compare complete AST/type JSON projections and malformed-input diagnostics against production Python parser fixtures. This remains finite cross-implementation evidence.
- [x] Extend the Lean parser to complete v0.1 modules: dotted module paths, ordered imports, value/function declarations, optional final `run`, module/declaration spans, and duplicate-declaration previous spans; compare complete module ASTs and diagnostics against production Python `parse_module` fixtures. This remains finite cross-implementation evidence.
- [x] Resolve explicit source mappings deterministically; reject missing, duplicate, ambiguous, shadowing, and cyclic imports.
- [x] Topologically order declarations and reject recursive dependencies.
- [x] Lower only to existing typed core IR constructors.
- [x] Check each declaration and the final program with `infer` before evaluation.
- [x] Formalize the resolved expression fragment with separate source/core syntax and prove expression typing preservation under an explicit context-agreement premise.
- [x] Prove typing preservation for a dependency-ordered declaration list lowered to nested non-recursive lets.
- [x] Formalize the dependency-ordered declaration contract and derive the prefix-typed declaration list from free-name dependencies and initializer typing.
- [x] Add Lean resolver-order certificate checking and soundness results, deterministic Python v1 export, specification, and regressions.
- [x] Implement a bounded Lean JSON-to-certificate decoder, canonical module-order and name-table checks, and CI fixtures from both a fixed one-module document and a generated multi-module Python export.
- [x] Expand adversarial decoder coverage to 25 Lean rejection cases across single- and multi-module documents, including malformed tags and rationals, invalid IDs and binder paths, import visibility, dependency edges, module order, declaration metadata, and source-name/ID mismatches.
- [x] Version resolver-order certificates to carry source spellings for variable uses and lexical binders; check nearest-binder/global-ID agreement and reject ambiguous or shadowed namespaces in Lean.
- [x] Formalize nearest lexical-binder and unique visible-global resolution as a Lean relation; prove soundness/completeness and make the v2 decoder require the supplied numeric ID to satisfy that relation.
- [x] Characterize the executable visible-global filter by a membership equivalence and prove the global-kind, exact-spelling, and current/direct-import projections for every returned entry.
- [x] Prove that accepted global-key uniqueness and unambiguous namespace invariants imply at most one visible global candidate for a source spelling in the decoded Lean model.
- [x] Expose the Lean-checked external-name sequence as the canonical ordered global-ID projection of direct imports; test multiple direct imports and exclusion of transitive exports in Python.
- [x] Prove that every accepted Lean name table assigns the initial contiguous ID range to globals sorted by `(module path, declaration spelling)` and the remaining contiguous range to binders sorted by `(module path, declaration spelling, structural path)`; test the exporter on the multi-module fixture.
- [x] Prove that every accepted global name-table entry has a real module-declaration origin and every decoded module declaration has exactly one global ID in the Lean model.
- [x] Prove that visible global candidates are exactly the local/direct-import declarations carrying the queried spelling; exercise the Python namespace builder on the multi-module graph.
- [x] Prove that accepted binder name-table keys correspond exactly in both directions to structural binder sites extracted from decoded declarations, that binder site keys are unique, and that the Python parser-AST binder collector matches exported path/spelling records on a multi-module fixture.
- [x] Make the Lean v2 decoder expose proof-carrying records for every validated variable occurrence, retaining module/declaration/path, source spelling, numeric ID, lexical environment, visible global IDs, and a resolver proof.
- [x] Require the ordered `(module, declaration, path, ID)` keys collected from JSON to equal the independent projection of variable nodes from decoded `SourceExpr` trees, and expose the equality as Lean evidence.
- [x] Independently derive the v2 certificate projection from parsed `ModuleAst` values and compare every serialized declaration, type, expression node, binder path/spelling, name ID, namespace, module order, and dependency edge against a deterministic four-module corpus covering the bounded AST grammar, a transitive import chain, precedence/associativity, nested calls, and repeated-name shadowing; assert direct-import-only visibility and send the generated fixture through the Lean decoder.
- [x] Add a proof-carrying Lean typed-decoder entry point for resolver v2: infer expression types, check declaration annotations in certified dependency order with validated direct-import type contexts, return occurrence and typing evidence, and preserve the resolver-only APIs.
- [x] Add a separately versioned source-program certificate v1 carrying the root `run` expression, canonical run-local binder IDs, exact variable-occurrence correspondence, and a Lean-checked root result type without changing resolver v2.
- [x] Flatten all reachable module declarations in the Lean-checked canonical order; derive a complete prefix-typing proof from the empty context and retain a `CoreHasType` proof for the full nested-let program plus root `run`.
- [x] Define big-step source/core evaluation for `Rat`, Gaussian rationals, `Bool`, lexical variables, arithmetic, equality, closures, application, and non-recursive `let`; prove that structural lowering simulates every source evaluation and preserves the result value relation.
- [x] Prove successful-input exact-suffix invariants for the bounded Lean identifier, keyword, symbol, type, expression, declaration, import-list, and module-path parsers; prove that every successful complete module parse leaves exactly the single lexer-produced EOF token. Differentially compare the production Python lexer/parser with the Lean model using 10 lexer, 23 expression, 9 type, and 26 complete-module cases, including ASTs, source spans, and malformed-input diagnostics. These are universal invariants of the Lean reference model plus finite Python conformance evidence, not a universal proof of Python refinement.
- [x] Prove the Lean resolver's local/direct-import visibility, uniqueness, declaration-origin, canonical-ID, and external-name projection properties; compare the Python namespace builder against an independently traversed AST oracle on eight generated module graphs (one through eight imported libraries), checking direct-import-only visibility, deterministic IDs, and source-order independence. Each generated certificate passes the Lean resolver and typed decoders. The production Python comparison is generated finite evidence, not a universal theorem about arbitrary Python source text.
- [x] Prove the big-step source/core evaluation correspondence for the Lean model and prove that pruning closure environments to free variables preserves environment correspondence and every body lookup (including application after the parameter binding is prepended). Validate the production Python compiler/evaluator on eight generated multi-module programs and two additional cases that return closures: one capturing an imported global and one capturing a shadowing local `let`. All ten source-program certificates pass the Lean typed decoder with root-context and flattened whole-program typing evidence. Python execution remains covered by generated conformance tests rather than a universal formal refinement proof.

**Completion boundary:** M2 is complete as a source-language implementation and Lean reference-model milestone. The Lean theorems quantify over the stated bounded parser/model inputs. Production Python lexer, parser, namespace builder, compiler, and evaluator are checked by deterministic and generated differential/runtime tests; these fixtures do not constitute a universal formal verification of arbitrary Python execution and the production Python implementation remains in the trusted computing base.

## M3 — proof objects and checker

- [x] Specify the closed rational equality judgment and primitive proof rules (proof kernel v0.1).
- [x] Implement an independent checker for the closed rational equality fragment.
- [x] Add exact normalization certificates, adversarial tests, and resource limits.
- [x] Add a separate canonical proof-object v1 format bound to the exact Q-equality kernel identifier.
- [x] Add an independent Fraction-based audit verifier and cross-implementation conformance tests.
- [x] Bound intermediate arithmetic and make decimal wire conversion independent of the process-wide integer-string limit.
- [x] Formalize the closed Q-equality semantics and seven proof constructors in Lean 4; prove soundness of the formal derivation relation.
- [x] Specify and test the finite correspondence cases for Python rational-pair arithmetic and the four expression constructors against an independent Fraction oracle; this is regression evidence, not formal refinement.
- [x] Prove in Lean that the canonical-pair addition, cross-cancelled multiplication, negation, and recursive expression mapping preserve rational denotation.
- [x] Complete an independent review of the checker's arithmetic and proof-object parser boundary, including shared node-budget rejection in both v0.1 verifiers.
- [x] Record the v0.1 source revision and checker provenance in a public, content-addressed GitHub record linked to successful CI; the record is explicitly unsigned.
- [x] Specify a separate conditional Q-equality calculus with indexed variables, explicit equality assumptions, and a closed-only normalization rule; preserve v0.1 unchanged.
- [x] Formalize the conditional denotational semantics in Lean and prove soundness for every rational assignment satisfying the supplied assumptions.
- [x] Implement the separately versioned v0.2 Python checker with canonical variable tables, exact context assumptions, bounded arithmetic, and strict proof-rule validation.
- [x] Implement the separate canonical proof-object v2 encoder/decoder; bind variables, ordered assumptions, statement, proof, and kernel identifier into the digest while preserving v1 unchanged.
- [x] Implement an independent Fraction-based v2 verifier and differential tests for generated contexts, closed arithmetic expressions, all proof rules, and adversarial inputs.
- [x] Add an end-to-end v2 example that checks the same conditional proof with both v0.2 verifiers and include it in CI.

**Acceptance:** v0.1 remains immutable and independently usable. V0.2 is implemented as a separate checker, codec, and independent verifier. A non-empty assumption context yields only CONDITIONALLY-KERNEL-CHECKED (Q-EQUALITY v0.2); all assumptions remain visible and are not proved, consistency-checked, or discharged by the kernel. Only an accepted proof with an empty context may receive KERNEL-CHECKED (Q-EQUALITY v0.2). The Lean theorem proves soundness of the abstract calculus, not refinement of Python code. The Python implementations remain in the trusted computing base. The v0.2 Lean theorem dependencies are reported by AxiomAudit as `[propext, Classical.choice, Quot.sound]`. The proof-object digest is an integrity check, not a signature. No abstract field, matrix, tensor, SU(2), or physical theorem is certified by this milestone.

## M4 — exact and approximate execution

- [x] Add closed rational intervals with exact endpoint arithmetic, including sign-correct multiplication and division guarded against intervals containing zero.
- [x] Define finite binary formats by precision and exponent range, with nearest-ties-to-even and directed rounding, gradual underflow, and explicit overflow behavior.
- [x] Keep interval and binary floating-point interpretations separate from the exact typed-term grammar and serialization.
- [x] Add bottom-up constant folding for closed Q and Q(i) scalar expressions only; leave matrices, tensors, and approximate values unchanged.
- [x] Attach path-based rewrite certificates and provide a verifier that replays every exact fold, checks its result type, and rejects forged results.
- [x] Benchmark exact rational, exact interval, and approximate binary-floating workloads independently, without timing thresholds.

**Acceptance:** interval endpoints and their operations are exact rational computations. Every binary operation uses one explicit format and rounding mode; the finite model's subnormal, overflow, and excluded-value behavior is specified. Exact constant folding is restricted to the supported scalar fragment and its ordered local certificates replay to the exact optimized term. Benchmarks report separate workloads and are not used as proof or as CI performance gates.

## M5 — mathematical libraries and backends

- [x] Implement finite undirected simple graphs with canonical vertex order, adjacency, paths, components, induced subgraphs, boundaries, and exact graph Laplacians.
- [x] Implement finite abstract simplicial complexes from maximal faces, oriented boundary matrices, chain application/composition, f-vectors, Euler characteristic, and exact checks of the finite identity ∂² = 0.
- [x] Implement finite groups with exhaustive closure, associativity, identity, and inverse validation; include cyclic groups and symmetric groups with an explicit composition convention.
- [x] Implement exact SU(2) elements over Q(i), finite graph gauge connections, inverse reverse links, ordered path holonomy, and vertex-gauge covariance checks.
- [x] Implement non-uniform block operators and exact flattening/composition.
- [x] Implement exact Q/Q(i) matrix inversion, Schur complements, graph-local operators, and finite boundary response with explicit singular-block rejection.
- [x] Implement recursive additive operator-patch gluing with explicit interface identification and boundary reduction.
- [x] Keep all M5 computation on CPU; defer GPU and distributed backends pending a measured semantic and performance case.

**Acceptance:** each library has its own specification section, tests, and reproducible example. Finite exact checks are not presented as universal Lean proofs. Schur elimination is performed only after an exact inverse check of the eliminated block. The gluing convention explicitly adds local operator contributions on identified interface degrees of freedom. Research-specific theorems remain in their source repositories until a pinned import or a new proof is established.
