# Lean source/core evaluation semantics

## Scope

`Arithion.SourceCoreEvaluation` defines big-step evaluation for the resolved
expression fragment already formalized by `SourcePreservation`:

- exact rational values;
- Gaussian-rational values represented as pairs of rationals;
- Boolean values;
- variables with first-binding lexical shadowing;
- rational and Gaussian addition/multiplication;
- equality over rationals, Gaussian rationals, and Booleans;
- lambda closures with lexical environments;
- call-by-value application;
- non-recursive `let`.

Function values are compared structurally by parameter, translated domain,
lowered body, and related captured environment. Function extensional equality
is not introduced. A source local-`let` type annotation does not affect its
runtime behavior and is erased by the existing lowering.

## Main result

`lower_preserves_evaluation` states that for related source and core
environments, every derivation

```lean
SourceEvaluates sourceEnvironment expression sourceValue
```

has a corresponding core result and a value correspondence:

```lean
CoreEvaluates coreEnvironment (lower expression) coreValue
ValueCorrespondence sourceValue coreValue
```

The proof follows the source evaluation derivation. Variable lookup is
preserved by the environment-correspondence lemma. Lambda creation preserves
the closure relation. Application extends related environments with related
arguments before simulating the body. `let` does the same after evaluating its
initializer in the outer environment. Arithmetic and equality cases preserve
their exact Rat, GaussianRat, and Bool results.

The theorems are included in AxiomAudit. On the verified Lean 4.33.1 CI build,
`EnvironmentCorrespondence.lookup` depends on `[propext]`, and
`lower_preserves_evaluation` depends on
`[propext, Classical.choice, Quot.sound]`. The CI output also contains an
existing non-fatal linter warning in `ResolverCertificate.lean`; the new
module builds without Lean errors or `sorry` declarations.

## Trust boundary

This proves evaluation simulation between the two explicit Lean inductive
semantics. The source and core closures in this model retain corresponding
whole lexical environments, a simple semantic representation that preserves
lookup behavior. The Python evaluator captures only free variables in runtime
closures. No theorem here yet relates Python values, Python closure-capture
sets, `core.evaluate`, the source compiler's emitted Python IR, or observable
Python program results. Nor does it prove universal parser or namespace-builder
refinement.

The result is therefore a Lean source-to-core operational-semantics theorem,
not a proof that the executable Python implementation is formally verified.
