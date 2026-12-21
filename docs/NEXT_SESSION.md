# Arithion — continuation handoff

Read this file before changing code. Always fetch the actual latest branch head first; do not assume the commit noted here is still current.

## Verified baseline before the tensor-unit extension

- Repository: RFT-SIRM/ARITHION.
- Default branch: Основной.
- Last verified commit before this extension: 2c0bf32cb15996bb8209b522218b75527b05992c.
- That baseline had a successful GitHub Actions run with 102 unit tests and all exact examples passing.
- Recursive tensor factor trees, Kronecker maps, associator/symmetry, pentagon, both hexagons, and symmetry naturality were already implemented.

## Tensor-unit extension in this change set

The extension adds:

1. TensorUnitType(T), a distinguished one-dimensional object over Q or Q(i), separate from VectorType(1,T).
2. TensorUnitShape and TensorUnitValue(1) runtime representations.
3. Exact checks that the unit basis value is precisely one in the selected scalar field.
4. Tensor-vector construction and recursive shape matching that retain the unit factor.
5. Explicit left and right unitors, I tensor V -> V and V tensor I -> V.
6. Exact inverse maps for both unitors.
7. Typed factories for the unit object and both unitor maps, and typed structural-map application.
8. Regression tests for Q and Q(i) unit values, distinction from an arbitrary one-dimensional vector space, both unitor actions and inverses, naturality, the unitors on the unit object itself, and the triangle identity.
9. A standalone exact example run by Makefile and CI.
10. Specification, README, architecture, trust-boundary, roadmap, and this handoff updated.

## Fixed mathematical conventions

- The unit object has one distinguished basis element 1.
- The unit object is a dedicated type, not inferred from dimension one.
- The left unitor is lambda_V : I tensor V -> V.
- The right unitor is rho_V : V tensor I -> V.
- Under the recursive left-major ordering and the unit's zero basis index, both maps have identity coordinate arrays; source and target types remain different.
- Naturality checks are lambda_W o (id_I tensor f) = f o lambda_V and rho_W o (f tensor id_I) = f o rho_V.
- The triangle check is (rho_A tensor id_B) = (id_A tensor lambda_B) o alpha_(A,I,B).
- All values remain exact over Q or Q(i). Positive finite dimensions are still required.

## Evidence boundary

All runtime calculations and regression checks are finite exact computations. Unitor inverse/naturality and triangle checks are classified as FINITE_TESTED, not universal formal proofs. The pentagon, both hexagons, and symmetry naturality also remain finite checks. Q and Q(i) retain ASSUMED field-law profiles. No trusted proof kernel or certificate checker exists yet. Do not label these results FORMALLY-PROVED.

## Immediate next task: canonical serialization

Stabilize a canonical, versioned serialization format for exact scalar values and typed core terms before adding more syntax or backends.

Design constraints:

- Encode Q as a reduced numerator/positive denominator pair.
- Encode Q(i) as two canonical rational pairs.
- Encode types recursively, preserving tensor tree structure and distinguishing TensorUnitType from VectorType(1,T).
- Encode matrix dimensions, row order, vector dimensions, and structural-map endpoints explicitly.
- Encode term constructors with stable tags and version numbers; do not serialize Python class names as the only discriminator.
- Reject floats, noncanonical fractions, unknown tags, malformed shapes, and inconsistent tensor trees.
- Add round-trip and rejection tests with deterministic byte-for-byte fixtures.
- Do not claim that serialization is a proof certificate. A future trusted checker must independently validate proof objects.
- Update this handoff and the specification with the accepted format and compatibility policy.

Do not start a parser, native compiler, GPU backend, or proof kernel in this milestone. Do not modify Evgeny-Theorem, Phi-Genesis, General-Field-Theory, or cosmology repositories as part of Arithion work. Continue on the established branch; do not open a PR by default. Run one CI workflow for the implementation commit and inspect its logs.

The next session should continue from repository state and this file, not ask the user to reconstruct the design or repeat project context.
