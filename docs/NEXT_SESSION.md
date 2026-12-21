# Arithion — continuation handoff

This file is the operational continuity record. Read it before changing code. Always fetch the actual latest branch head first; never reset to the base revision below.

## Repository and current milestone

- Repository: RFT-SIRM/ARITHION.
- Default branch: Основной.
- The current milestone is built on base commit 2b10645de95170dca2c971acac3d53255560209d.
- That base had a successful GitHub Actions run with 26 remotely executed unit tests.
- Existing foundation: exact Q and Q(i), finite matrices and block matrices, typed expression core, algebraic law profiles, semirings/rings/fields, and typed matrix adjoints.

## Implemented in this milestone

1. FiniteIndexType(n) and FiniteIndex(i,n) represent zero-based Fin(n), with n positive.
2. VectorType(n,T) and immutable exact Vector values represent positive-dimensional vectors over Q or Q(i).
3. LinearMapType(domain,codomain) and matrix-backed LinearMap represent finite-dimensional maps. A map Vector(m,T) -> Vector(n,T) has an n-by-m matrix.
4. Vector operations include componentwise addition/subtraction, scalar scaling, finite indexing, exact map application, composition, and identity maps.
5. Typed IR nodes include VectorIndex, ScaleVector, ApplyLinearMap, and ComposeLinearMaps. Evaluation always runs infer first.
6. Runtime and static checks reject dimension, index-cardinality, and scalar-field mismatches.
7. Regression tests cover Q and Q(i), rectangular maps, composition order, identities, linearity on finite samples, malformed constants, and invalid typed terms.
8. examples/linear_maps.py is included in make check and GitHub Actions.
9. README, core specification, architecture notes, trust boundary, roadmap, and this handoff are updated.

## Critical conventions

- Fin(n) is zero-based: index i is valid exactly when 0 <= i < n.
- Vector and matrix dimensions are positive in this milestone. Zero-dimensional objects are not represented.
- Matrix rows are codomain coordinates and columns are domain-basis images.
- outer.compose(inner) means outer ∘ inner; the matrix is outer.matrix @ inner.matrix.
- Linear maps preserve the scalar field; no Q/Q(i) coercion is allowed.

## Evidence boundary

The implementation is executable exact code. Unit tests establish finite regression cases only; they do not prove universal vector-space or linear-map axioms. Q and Q(i) retain their existing ASSUMED law profiles. There is no proof kernel or certificate checker. Never label these tests FORMALLY-PROVED.

The current expression checker supports only the built-in exact scalar types. The vector and matrix representations require positive dimensions. The implementation is intentionally not presented as a general dependent type system or a full source language.

## Immediate next task: tensor products

Implement tensor products for finite-dimensional vectors and linear maps. Inspect the latest types, terms, checker, evaluator, vector, linear-map, and matrix modules before editing.

Design constraints:
- Preserve both tensor factors in a dedicated type/descriptor. Do not erase V ⊗ W to an unlabelled vector of dimension dim(V)*dim(W).
- Specify one basis order first. Use left-major lexicographic order: pair (i,j) maps to i*dim(W)+j.
- Ensure vector tensor ordering and matrix Kronecker-product ordering agree exactly.
- For A:V->V' and B:W->W', type A⊗B as V⊗W -> V'⊗W' and implement its matrix by the Kronecker product.
- Test dimensions, basis vectors, exact entries, identity compatibility, and (A⊗B)(v⊗w)=Av⊗Bw on finite exact examples.
- Mark all results as finite executable checks, not universal theorem proofs.

Do not start a parser, compiler backend, proof kernel, or unrelated research-repository changes in that milestone. Do not modify Evgeny-Theorem, Phi-Genesis, General-Field-Theory, or cosmology repositories as part of Arithion work. Continue on the established branch; do not open an additional PR by default. Run one CI workflow for the final commit and inspect it before starting another.

## First actions next session

1. Read this file, README.md, spec/core-v0.1.md, docs/architecture/overview.md, and docs/roadmap.md.
2. Fetch the real current Основной HEAD and inspect all relevant sources; do not assume this handoff SHA is still current.
3. Confirm the tensor type representation and basis ordering before implementing code.
4. Add tests and an exact example; update the spec and roadmap; run make check.
5. Publish one coherent commit, wait for one CI run, inspect its logs, and update this handoff with the new commit and CI run identifiers.

The next session should continue from repository state and this file, not ask the user to reconstruct the design or repeat project context.
