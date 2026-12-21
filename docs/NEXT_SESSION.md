# Arithion — continuation handoff

Start every session by reading the live default branch, this file, and the latest Actions run. Continue on the default branch for sequential work; create a separate branch only for genuinely parallel work or a reviewable change that cannot be kept isolated otherwise.

## Canonical repository state

- Repository: `RFT-SIRM/ARITHION`.
- Default branch: `Основной`.
- Verified implementation checkpoint: `7aeff4ab28f5ea02f79b36360862201860702aca`.
- Successful implementation CI: `50888759550` on the default branch; 194 tests, source/example compilation, and all seven exact examples passed.
- The same implementation SHA also passed feature-branch CI `50888192630`.
- No open pull requests were present at the consolidation checkpoint.
- Historical research branch refs point to earlier commits in the same linear history; none contains divergent work. The default branch was fast-forwarded to the verified implementation checkpoint without squashing or rewriting commits.

## Implemented mathematical core

Exact Q and Q(i); finite indices; vectors, matrices, block matrices and matrix-backed linear maps; typed core terms; recursive tensor factor trees and tensor maps; associator, symmetry, distinguished tensor unit and unitors.

Tensor coherence checks are FINITE_TESTED, not universal formal proofs. Q and Q(i) field-law profiles remain ASSUMED. The exact arithmetic and typed runtime are executable reference implementations, not a completed programming language or production compiler.

## Serialization

- Canonical core-data serialization v1 is specified in `spec/serialization-v1.md`.
- Canonical proof-object v1 is separately specified in `spec/proof-object-v1.md`.
- Both preserve canonical rational decimal strings; core serialization and proof-object serialization remain different formats.
- Integer components are bounded to 4096 decimal digits.
- Parsing and formatting are implemented in bounded decimal chunks so accepted values do not depend on CPython's process-wide integer-string conversion setting.
- SHA-256 in proof objects detects content changes but is not a signature and does not establish truth.

## Q-equality proof checking

The designated kernel v0.1 accepts only closed rational equalities and seven constructors: reflexivity, symmetry, transitivity, additive congruence, multiplicative congruence, negation congruence, and exact normalization.

The primary checker uses integer-pair arithmetic. The independent audit verifier imports neither the primary kernel nor its proof-object codec; it uses a separate parser, tuple syntax, and `fractions.Fraction`. Both are bounded by depth, node, byte and integer limits.

The conformance suite checks all seven constructors, a deterministic corpus of 160 rational expressions, equality of reconstructed syntax trees, and a shared negative corpus. This is differential implementation evidence, not machine verification of either Python program.

The Python kernel remains in the trusted computing base. Its accepted judgments may be labelled only KERNEL-CHECKED (Q-EQUALITY v0.1). No Q(i), matrix, tensor, universal algebraic, or physical theorem is certified by this kernel.

## Verification discipline

- Inspect the live branch, commit graph, and latest CI before changing code.
- Test the smallest relevant surface locally where a working checkout is available; report local execution only when it actually ran.
- Run one CI for one coherent implementation commit. Read test count, compile step, and every example result before moving on.
- Do not create follow-up commits while a CI run is unresolved.
- Keep evidence labels explicit. Passing finite tests is not FORMALLY-PROVED.
- Do not modify upstream research repositories as part of Arithion work.

## Next milestone: formalize the Q-equality kernel

Do not widen the Python proof language. Formalize the closed rational expression semantics and the seven proof constructors in Lean 4, then prove that each accepted constructor preserves equality in the rational semantics. Start with the exact scope of `spec/proof-kernel-v0.1.md`; do not import unrelated theorems or silently enlarge the logic.

The adjacent formal projects use Lean `v4.33.1`; check the current toolchain and available dependencies before adding a Lean project to this repository. The first deliverable should be a small compiling formal core plus proved soundness lemmas, with a pinned toolchain and a single CI job. Only after that should the Python checker be cross-checked against the formal semantics.
