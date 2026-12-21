# Arithion — continuation handoff

This file is the operational continuity record. Read it before changing code. Always fetch the actual latest branch head first; never reset the branch to a revision recorded in this file.

## Repository and milestone

- Repository: RFT-SIRM/ARITHION.
- Default branch: Основной.
- The last completed baseline before recursive tensor work was commit 2893a04dc96f72c005afa77463d4ce42a836fe77.
- That baseline had a successful GitHub Actions run with 84 tests and all exact examples passing.
- Existing foundation: exact Q and Q(i), finite indices, vectors, matrix-backed linear maps, typed expression core, algebraic law profiles, semirings/rings/fields, matrix adjoints, and two-factor tensor products.

## Implemented recursive tensor milestone

This milestone extends, rather than replaces, the earlier two-factor tensor layer:

1. TensorVectorType and TensorLinearMapType now preserve recursive binary factor trees.
2. TensorShape and TensorVector runtime values preserve nested parenthesization while using recursive left-major coordinate order.
3. TensorLinearMap supports recursive tensor factors, Kronecker matrices, factorwise composition, and recursive identity maps.
4. TensorSpaceMap represents exact structural basis permutations between tensor trees.
5. The canonical associator maps (V tensor W) tensor X to V tensor (W tensor X). Under the selected leaf order its coordinate permutation is the identity, but its source and target type trees remain distinct.
6. The symmetry map V tensor W -> W tensor V uses the exact index permutation (i,j) -> (j,i).
7. Structural maps have exact inverses and permutation matrices.
8. Typed IR now supports applying and composing structural tensor maps.
9. The test suite preserves all 28 two-factor tensor tests and adds 18 recursive/coherence tests.
10. A standalone tensor-coherence example checks recursive values, associator, swap, pentagon, both hexagons, and swap naturality.
11. The specification, trust boundary, roadmap, architecture, README, Makefile, CI, and this handoff are updated.

## Fixed conventions

- Fin(n) is zero-based: 0 <= i < n.
- Matrix rows are codomain coordinates; columns are domain-basis images.
- Every tensor type and runtime value preserves its exact binary factor tree.
- At a node with left factor dimension m and right factor dimension n, pair (i,j) maps to i*n+j.
- Recursive left-major ordering is lexicographic in the leaf indices.
- The associator changes the tree from ((V tensor W) tensor X) to (V tensor (W tensor X)) but has identity coordinates under this convention.
- Swap exchanges the two factors and permutes coordinate (i,j) to (j,i).
- Tensor-map composition is factorwise and requires exact agreement of factor-tree endpoints.
- All leaves use one exact scalar field, Q or Q(i). All dimensions remain positive.

## Evidence boundary

The Python interpreter and regression suite perform exact finite computations. The pentagon, both hexagons, swap naturality, and inverse laws are classified as FINITE_TESTED only. They are not formal proofs of universal coherence laws or a universal tensor-product property. Q and Q(i) retain ASSUMED field-law profiles. There is no trusted proof kernel or certificate checker. Do not label these tests FORMALLY-PROVED.

## Immediate next task: tensor unit and unitors

Add an explicit one-dimensional tensor unit and left/right unitor isomorphisms. Preserve the distinction between a one-dimensional vector space and the tensor unit object in the type system.

Design constraints:

- Introduce a dedicated tensor-unit type/object; do not identify every one-dimensional vector space with the tensor unit.
- Define left and right unitor maps lambda_V : I tensor V -> V and rho_V : V tensor I -> V.
- Specify the unit's basis and coordinate map explicitly.
- Check unitor inverses and naturality for finite maps.
- Check the triangle identity relating associator, left unitor, and right unitor.
- Extend the pentagon/hexagon regression suite so it is clear which coherence laws are covered and which remain open.
- Keep all checks exact and mark them FINITE_TESTED, not formal proofs.
- Update the spec and handoff with precise implementation boundaries.

Do not start a parser, native compiler, GPU backend, or proof kernel in this milestone. Do not modify Evgeny-Theorem, Phi-Genesis, General-Field-Theory, or cosmology repositories as part of Arithion work. Continue on the established branch; do not open a PR by default. Run one CI workflow for a final commit and inspect its logs before starting another.

## First actions next session

1. Read this file, README.md, spec/core-v0.1.md, docs/architecture/overview.md, docs/architecture/trust-boundary.md, and docs/roadmap.md.
2. Fetch the actual latest Основной HEAD and inspect the source, tests, example, and CI.
3. Confirm that all 28 pre-existing two-factor tensor tests remain present alongside the recursive tests.
4. Inspect TensorShape, TensorVector, TensorLinearMap, TensorSpaceMap, recursive type matching, and structural-map IR.
5. Add the tensor unit and unitor maps with exact finite examples and regression tests.
6. Update documentation, run make check, publish one coherent commit, inspect one CI run, and record its commit/run identifiers here.

The next session should continue from repository state and this file, not ask the user to reconstruct the design or repeat project context.
