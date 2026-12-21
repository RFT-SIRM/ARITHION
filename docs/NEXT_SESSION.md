# Arithion — continuation handoff

Read this file before changing code. Always fetch the actual branch head first; never assume the revision recorded here is still current.

## Verified repository state

- Repository: `RFT-SIRM/ARITHION`.
- Default branch: `Основной`.
- Verified HEAD: `605aa1df304f2c9880c3f6842505915ee5845aa4`.
- Successful GitHub Actions run for that exact SHA: `50877918004`.
- Run conclusion: `success`; all seven substantive job steps passed.
- Unit tests: 119 passed.
- `compileall`: passed for `src`, `examples`, and `tests`.
- All six exact examples passed: SU(2), block flattening, linear maps, tensor products, tensor coherence, and tensor unit.
- The immediately preceding implementation commit `ea677b3073a97cbaa8ba21fa1b3134e33b22e48c` failed only in the final example because `GaussianRational` was referenced without import. Commit `605aa1df304f2c9880c3f6842505915ee5845aa4` adds that import; the full workflow then passed. No mathematical definition or test was weakened to obtain the green result.

## Implemented foundation

- Exact scalar domains `Q` and `Q(i)`, with explicit law-evidence boundaries.
- Algebraic signatures and explicit assumed law profiles for structures such as semigroups, monoids, groups, semirings, rings, and fields.
- Positive finite indices, finite vectors, matrices, block matrices, and matrix-backed linear maps.
- Typed expression IR with type-check-before-evaluate semantics.
- Recursive binary tensor-factor trees preserved in types and runtime values.
- Recursive Kronecker matrices, tensor-map application, composition, and identity maps.
- Structural tensor-space maps for associator and symmetry/swap, with typed IR application and composition.
- A distinguished tensor-unit object, separate from an arbitrary one-dimensional vector space, with left/right unitor maps and inverses.
- Exact finite checks of pentagon, both hexagons, symmetry naturality, unitor naturality, and the triangle identity.
- Reproducible mathematical examples and regression tests.

## Fixed mathematical conventions

### Exact scalar domains

- Rational values are represented exactly; floating-point values are not silently coerced into `Q`.
- Gaussian rationals are represented as a pair of rational components in `Q(i)`.
- The current field-law profiles for `Q` and `Q(i)` are `ASSUMED`; finite calculations do not prove the field axioms.

### Finite-dimensional linear algebra

- Vector and matrix dimensions are explicit and checked.
- Linear-map composition is outer-after-inner: `(A o B)(v) = A(B(v))`; matrix representation is `[A][B]`.
- Matrix adjoint conjugates and transposes, and reverses product order.

### Recursive tensor spaces

- Every tensor type and runtime value preserves its exact binary factor tree.
- At a node with left factor dimension `m` and right factor dimension `n`, pair `(i,j)` maps to `i*n+j`.
- Recursive left-major ordering is lexicographic in the leaf indices.
- `TensorShape(left,right)` records each node and its factor dimensions/shapes.
- The canonical associator maps `((V tensor W) tensor X)` to `(V tensor (W tensor X))`. Its coordinate permutation is identity under recursive left-major ordering; source and target trees remain distinct.
- Swap exchanges factors and maps coordinate `(i,j)` to `(j,i)`.
- Tensor-map composition is factorwise and requires exact agreement of factor-tree endpoints.
- All factors in one tensor expression use the same exact scalar domain.

### Tensor unit

- The unit object is a dedicated `TensorUnitType(T)` with a distinguished basis element equal to the exact scalar one.
- It is not interchangeable with `VectorType(1,T)`.
- The left unitor is `lambda_V : I tensor V -> V`.
- The right unitor is `rho_V : V tensor I -> V`.
- Under recursive left-major ordering and the unit's sole basis index zero, both maps have identity coordinate arrays; their source and target types remain different.
- Naturality checks are `lambda_W o (id_I tensor f) = f o lambda_V` and `rho_W o (f tensor id_I) = f o rho_V`.
- The triangle check is `(rho_A tensor id_B) = (id_A tensor lambda_B) o alpha_(A,I,B)`.

## Evidence boundary

- Unit tests and examples establish regression behavior for finite exact values.
- Pentagon, hexagons, symmetry naturality, unitor inverses/naturality, and the triangle identity are `FINITE_TESTED`, not universal formal proofs.
- `Q` and `Q(i)` retain `ASSUMED` field-law profiles.
- There is no trusted proof kernel or independent certificate checker yet.
- Do not label any of these results `FORMALLY-PROVED`.
- Serialization (the next milestone) must not be described as a proof certificate.

## Immediate next task: canonical serialization v1

Implement a small, strict, versioned serialization format for exact scalar values, core types, and supported typed terms. It must preserve mathematical meaning, not merely Python object layout.

### Design constraints

1. Use a documented format identifier and explicit version, e.g. a top-level object with `format = "arithion-core"` and `version = 1`.
2. Encode rationals as reduced integer numerator and positive integer denominator. Reject booleans masquerading as integers, zero/negative denominators, and non-reduced encodings on decode.
3. Encode `Q(i)` as two canonical rational components. Never encode through JSON floating-point numbers or implementation-specific `repr`.
4. Encode types recursively with stable tags. Preserve the entire tensor tree and distinguish the tensor unit from `VectorType(1,T)`.
5. Encode vectors and matrices with explicit dimensions and row-major entries; validate payload length and rectangularity.
6. Encode linear maps with explicit domain/codomain types and a matrix whose shape agrees with both.
7. Encode structural tensor maps with explicit source tree, target tree, and permutation; validate bijectivity, dimension equality, and endpoints.
8. Encode supported IR constructors with explicit stable tags and recursively encoded children. Do not use Python class names as the serialized discriminator.
9. Reject unknown tags, unknown required fields, malformed shapes, unsupported scalar domains, floats, booleans in integer fields, inconsistent tensor trees, and terms that fail the existing type checker.
10. Define deterministic canonical bytes (UTF-8 JSON with sorted keys and fixed compact separators is acceptable if documented). Add byte-for-byte fixtures, round-trip tests, and negative tests.
11. Keep the supported v1 subset explicit. If a term constructor is not implemented in the codec, reject it clearly rather than falling back to pickle or generic object serialization.
12. Keep decoding side-effect-free. Never import or execute code named by serialized input.
13. Serialization is data interchange, not a proof certificate or a trusted verification boundary.

### Scope controls

- Do not start a parser, native compiler, GPU backend, or proof kernel in this milestone.
- Do not change `Evgeny-Theorem`, `Phi-Genesis`, `General-Field-Theory`, or cosmology repositories.
- Continue on the established branch; do not open a PR by default.
- Before implementation, inspect the current exact IR constructors, checker, scalar domains, tensor types, specification, and CI.
- Implement the codec as a distinct module with no implicit coercions. Add tests before broadening the supported term set.
- Run local tests and examples before committing. Then run one GitHub Actions workflow, inspect job summaries and logs, and record its exact run ID and SHA.
- Update this handoff after the milestone only with facts confirmed by the final CI.

The next session should continue from repository state and this file, not ask the user to reconstruct the design or repeat project context.
