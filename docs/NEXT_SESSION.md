# Arithion — continuation handoff

This file is the operational continuity record. Read it before changing code. Always fetch the actual latest branch head first; never reset the branch to a revision recorded in this file.

## Verified repository state

- Repository: RFT-SIRM/ARITHION.
- Default branch: Основной.
- Latest verified implementation commit: 79df80494102d5b72e973e21ddbaaf20ccf4ddae.
- GitHub Actions run: 50871410373 — SUCCESS.
- The verified run executed 102 unit tests; all passed. Compilation and all exact examples passed.
- The preceding green baseline was 2893a04dc96f72c005afa77463d4ce42a836fe77, with 84 tests.

## Implemented foundation

- Exact scalar domains Q and Q(i), with explicit law-evidence boundaries.
- Finite positive-dimensional indices, vectors, matrices, and matrix-backed linear maps.
- Typed expression IR with type-check-before-evaluate semantics.
- Algebraic signatures and explicit assumed law profiles.
- Recursive binary tensor factor trees preserved by types and runtime values.
- Recursive Kronecker matrices, tensor-map application, composition, and identity maps.
- Structural tensor-space maps for associator and symmetry/swap.
- Typed IR for applying and composing structural tensor maps.
- Exact example and regression coverage for tensor coherence.

## Recursive tensor conventions

- Every tensor type and runtime value preserves its exact binary factor tree.
- At a node with left factor dimension m and right factor dimension n, pair (i,j) maps to i*n+j.
- Recursive left-major ordering is lexicographic in the leaf indices.
- TensorShape(left,right) records each node and its factor dimensions/shapes.
- The canonical associator maps ((V tensor W) tensor X) to (V tensor (W tensor X)). Its coordinate permutation is identity under the recursive left-major ordering; its source and target trees remain different types.
- Swap exchanges the factors and maps coordinate (i,j) to (j,i).
- Tensor-map composition is factorwise and requires exact agreement of factor-tree endpoints.
- All leaves use one exact scalar field, Q or Q(i). All dimensions remain positive.

## Latest verified tests

The 102-test CI run included the old 28 two-factor tensor tests plus 18 new recursive/coherence tests. The exact tensor coherence example reported:

- associator and inverse: PASS
- swap and inverse: PASS
- pentagon: FINITE CHECK PASS
- first hexagon: FINITE CHECK PASS
- second hexagon: FINITE CHECK PASS
- swap naturality: FINITE CHECK PASS

The CI log also confirms package installation, Python compilation, and all five exact examples succeeded.

## Evidence boundary

All results above are finite exact computations and regression tests. The pentagon, both hexagons, swap naturality, and inverse laws are FINITE_TESTED only. They are not formal proofs of universal coherence laws, a universal tensor-product property, or a general symmetric-monoidal-category theorem. Q and Q(i) retain ASSUMED field-law profiles. There is no trusted proof kernel or certificate checker. Do not label these tests FORMALLY-PROVED.

## Immediate next task: tensor unit and unitors

Add a dedicated one-dimensional tensor unit and left/right unitor isomorphisms. Preserve the distinction between an arbitrary one-dimensional vector space and the tensor unit object.

Design constraints:

- Introduce a dedicated tensor-unit type/object; do not identify every one-dimensional vector space with the tensor unit.
- Define left and right unitors lambda_V : I tensor V -> V and rho_V : V tensor I -> V.
- Specify the unit's basis and coordinate map explicitly.
- Check unitor inverses and naturality for finite maps.
- Check the triangle identity relating the associator, left unitor, and right unitor.
- Extend the existing pentagon/hexagon suite so covered laws and remaining open laws are explicit.
- Keep all checks exact and classify them as FINITE_TESTED, not formal proofs.
- Update the specification and handoff with precise implementation boundaries.

Do not start a parser, native compiler, GPU backend, or proof kernel in this milestone. Do not modify Evgeny-Theorem, Phi-Genesis, General-Field-Theory, or cosmology repositories as part of Arithion work. Continue on the established branch; do not open a PR by default. Run one CI workflow for a final commit and inspect its logs before starting another.

## First actions next session

1. Read this file, README.md, spec/core-v0.1.md, docs/architecture/overview.md, docs/architecture/trust-boundary.md, and docs/roadmap.md.
2. Fetch the actual latest Основной HEAD and inspect source, tests, examples, and CI; do not assume the commit recorded here is still current.
3. Inspect TensorShape, TensorVector, TensorLinearMap, TensorSpaceMap, recursive type matching, and structural-map IR.
4. Design a distinct tensor-unit type and explicit unitor maps before implementation.
5. Add exact tests for unitors, inverses, naturality, and the triangle identity.
6. Update the specification, roadmap, README, and this handoff; run make check, publish one coherent commit, inspect one CI run, and record its exact identifiers.

The next session should continue from repository state and this file, not ask the user to reconstruct the design or repeat project context.
