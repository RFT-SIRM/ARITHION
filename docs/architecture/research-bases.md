# Research bases and transfer boundaries

**Source snapshot:** the main revisions listed below were read on 21 December 2026. Each link is pinned to the inspected commit so that architectural decisions can be revisited against the same source state.

Arithion is not a merger of the research repositories and does not import their theorem statements as ambient assumptions. The repositories provide independently developed examples, semantic requirements, and lessons about evidence boundaries.

## Selected foundations for the bootstrap

### Non-commutative algebra and exact matrix semantics

[Evgeny-Theorem, inspected at \`847d87934af049717a5c7e8796087f7ef41ae3e1\`](https://github.com/RFT-SIRM/Evgeny-Theorem/tree/847d87934af049717a5c7e8796087f7ef41ae3e1)

This is the primary mathematical source for treating SU(2) matrices, adjoints, ordered products, and non-commuting transport as ordinary first-class algebraic objects. Its Lean formalization and exact fourth-moment theorem are not copied into this repository. Arithion's initial SU(2) example is a smaller exact-arithmetic regression target; it does not claim to re-prove the graph theorem.

### Typed block operators, flattening, and evidence boundaries

[General-Field-Theory, inspected at \`1500a860e8afec3f6b6d4882d1a6f6556fb3a77f\`](https://github.com/RFT-SIRM/General-Field-Theory/tree/1500a860e8afec3f6b6d4882d1a6f6556fb3a77f)

This repository supplies the most relevant architecture test: block operators must retain a precise relationship to their flattened ordinary-matrix representation, including multiplication and trace. It also provides a useful distinction between local Lean-checked steps, imported results, exact computations, and open assembly obligations. Arithion adopts the semantic test pattern and the explicit evidence policy, not its field model or its research-specific theorem assumptions.

## Separate mathematical libraries, not interchangeable theorems

### Recursive spectral and Schur methods

[Phi-Genesis, inspected at \`917d29113462a162c7db4d243580bbecee68a589\`](https://github.com/RFT-SIRM/Phi-Genesis/tree/917d29113462a162c7db4d243580bbecee68a589)

Its three-corner Schur recursion, boundary response, selected spectral root, and limiting arguments motivate later support for exact elimination and spectral analysis. Its signed/signless Laplacian is a different operator family from the SU(2) connection operators. Arithion must encode the operator and scalar-domain assumptions explicitly; graph geometry shared by two models is not a proof that their operators are equivalent.

### Mathematical invariants and phenomenological models

[RFT-Cosmology-Genesis, inspected at \`2c56fd1dc17b2f9da62e8eb46bc3683eecd09f09\`](https://github.com/RFT-SIRM/RFT-Cosmology-Genesis/tree/2c56fd1dc17b2f9da62e8eb46bc3683eecd09f09)

Its mathematical registry distinguishes an exact normalized scalar invariant from a separate phenomenological cosmological coupling. This motivates a strict boundary in Arithion between a theorem about a mathematical object and an interpretation or model that requires additional assumptions.

### Execution and hardware descriptions

[RFT-QPU-Sierpinski, inspected at \`fc4fcfd2710cd5730da653fade454da71a07a28a\`](https://github.com/RFT-SIRM/RFT-QPU-Sierpinski/tree/fc4fcfd2710cd5730da653fade454da71a07a28a)

Its architecture provides an example of a common mathematical substrate feeding distinct geometry and execution mappings. It explicitly separates ideal Hamiltonian calculations from measured device parameters and hardware qualification. This is relevant to a future backend interface, but hardware-specific conventions do not belong in the language core.

### Provenance and source pinning

[Evgeny-s-Theory-of-Everything, inspected at \`db6fcf66a6bc8c951a67d012e54357b19cafc4ae\`](https://github.com/RFT-SIRM/Evgeny-s-Theory-of-Everything/tree/db6fcf66a6bc8c951a67d012e54357b19cafc4ae)

Its evidence snapshot pins source revisions and records which results are Lean-checked, imported, exact external certificates, numerical, or open. Arithion should eventually represent this provenance machine-readably. The current bootstrap adopts the evidence categories in documentation only; it does not yet contain a provenance database.

## Transfer rule

A definition may be reused only after its domain, conventions, hypotheses, and representation have been stated in Arithion's own specification. A theorem may be reused only through a pinned dependency or a new proof of the required bridge. No theorem is transferred merely because two projects use Sierpiński graphs, matrices, or the same notation.
