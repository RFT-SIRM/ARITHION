# Arithion — continuation handoff

This file is the operational continuity record. Read it before changing code. Always fetch the actual latest branch head first; never reset the branch to a revision recorded in this file.

## Repository and milestone

- Repository: RFT-SIRM/ARITHION.
- Default branch: Основной.
- Current foundation before the tensor milestone: commit e08cef79c5eddd6c9d204698bd3a6efc12e294e0.
- The foundation had a successful GitHub Actions run with 56 remotely executed unit tests.
- Existing foundation: exact Q and Q(i), finite indices, vectors, matrix-backed linear maps, typed expression core, algebraic law profiles, semirings/rings/fields, and typed matrix adjoints.

## Implemented tensor milestone

The current change set adds:

1. Factor-preserving TensorVectorType(V,W), where V and W are retained separately.
2. Factor-preserving TensorLinearMapType(A,B), with typed domain V tensor W and codomain V' tensor W'.
3. Runtime TensorVector and TensorLinearMap values.
4. Matrix.kronecker using one documented left-major row and column basis order.
5. Simple tensor construction, arbitrary tensor-vector coordinates, factor indexing, addition, and scalar scaling.
6. Tensor-map construction, exact application to simple or arbitrary tensor vectors, identity maps, and factorwise composition.
7. Typed IR nodes TensorProductVectors, TensorProductMaps, ApplyTensorMap, ComposeTensorMaps, and ScaleTensorVector.
8. Type-check-before-evaluate rules checking both factors, dimensions, scalar fields, and map domains/codomains.
9. Exact examples and regression tests over Q and Q(i), including Kronecker entries, the simple-tensor identity, identity maps, composition, and invalid factor swaps.
10. README, core semantics specification, architecture, trust-boundary, roadmap, CI, Makefile, and this handoff updated.

## Fixed conventions

- Fin(n) is zero-based: index i is valid exactly when 0 <= i < n.
- Matrix rows are codomain coordinates and columns are domain-basis images.
- Tensor basis is left-major lexicographic: (i,j) maps to i*dim(W)+j.
- Kronecker entries are (A tensor B)[(i,k),(j,l)] = A[i,j]*B[k,l].
- The same ordering is used by TensorVector coordinates and Matrix.kronecker.
- Tensor-map composition is factorwise and ordered: (A tensor B) o (C tensor D) = (A o C) tensor (B o D).
- Supported tensor factors are two ordinary VectorType spaces over the same exact scalar field Q or Q(i). Nested tensor factor trees are not implemented in this milestone.
- All finite dimensions are positive; zero-dimensional spaces are deferred.

## Evidence boundary

All calculations use exact Q or Q(i), but tests establish finite regression cases only. They do not prove universal tensor-product identities or a general monoidal-category coherence theorem. Q and Q(i) retain ASSUMED field-law profiles. There is no trusted proof kernel or certificate checker. Do not label tests FORMALLY-PROVED.

## Immediate next task: tensor coherence and nested factors

Extend the type representation from exactly two ordinary factors to recursive tensor factor trees. Do this before adding unrelated language or compiler features.

Design constraints:

- Preserve tree structure in the type. Do not flatten a nested tensor type to only its total dimension.
- Keep a documented left-associated canonical representation for source-level tensor syntax, but represent associator maps explicitly rather than pretending the two parenthesizations are definitionally identical.
- Implement and test the canonical associator (V tensor W) tensor X -> V tensor (W tensor X), whose coordinate permutation follows the existing left-major convention.
- Implement the symmetry/swap map V tensor W -> W tensor V with the exact index permutation (i,j) -> (j,i).
- Check the inverse laws for associator and swap on finite basis vectors and arbitrary exact coordinate vectors.
- Verify the pentagon and hexagon coherence diagrams as finite matrix equalities for small dimensions; classify them as finite executable checks, not formal proofs.
- Keep scalar fields and dimensions checked at each leaf of the tensor type tree.
- Only after these foundations, consider tensor products of more than two maps and corresponding typed IR nodes.

Do not claim tensor universality or category-theoretic coherence is formally proved by unit tests. Do not start a parser, native compiler, GPU backend, or proof kernel in this milestone. Do not modify Evgeny-Theorem, Phi-Genesis, General-Field-Theory, or cosmology repositories as part of Arithion work. Continue on the established branch; do not open another PR by default. Run one CI workflow for a final commit and inspect its logs before starting another.

## First actions next session

1. Read this file, README.md, spec/core-v0.1.md, docs/architecture/overview.md, docs/architecture/trust-boundary.md, and docs/roadmap.md.
2. Fetch the real latest Основной HEAD and inspect the actual files; the commit SHA recorded above may no longer be current.
3. Inspect TensorVectorType, TensorLinearMapType, TensorVector, TensorLinearMap, Matrix.kronecker, checker, evaluator, tests, and tensor example.
4. Design the recursive type tree and associator/swap conventions before implementation.
5. Add exact tests and an example, update specification and roadmap, run make check, then publish one coherent commit.
6. Record that commit and its CI run in this file after remote CI succeeds.

The next session should continue from repository state and this file, not ask the user to reconstruct the design or repeat project context.
