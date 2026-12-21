# Canonical Serialization v1

**Status:** Version 1 data-interchange specification. This format is not a proof certificate and does not establish a trusted verification boundary.

## 1. Envelope and canonical bytes

Every document is a UTF-8 JSON object with exactly four top-level fields:

- format: the literal string arithion-core;
- version: the JSON integer 1;
- kind: one of type, value, or term;
- payload: the kind-specific tagged object.

Canonical byte encoding uses UTF-8, lexicographically sorted object keys, compact separators (",", ":"), ensure_ascii=False, and no NaN/Infinity values. Decoders reject noncanonical byte sequences, duplicate keys, floats, unknown required fields, unknown tags, and unsupported versions. Documents are limited to 8 MiB.

All integer components inside payloads are canonical decimal strings with at most 4096 decimal digits. The accepted grammar is 0, a nonzero positive decimal without leading zeroes, or a negative nonzero decimal without leading zeroes. Booleans are never integers. Implementations must parse and format these components independently of process-wide runtime integer-string conversion limits.

## 2. Exact scalars

A rational has this tagged representation:

    {"tag":"q","numerator":"1","denominator":"3"}

The numerator and denominator are reduced, the denominator is positive, and zero is represented only as 0/1.

A Gaussian rational has this representation:

    {"tag":"qi","real":{"tag":"q","numerator":"1","denominator":"2"},"imag":{"tag":"q","numerator":"-3","denominator":"7"}}

No floating-point representation is used. Decoding reconstructs Fraction and GaussianRational values and rejects noncanonical rational pairs.

## 3. Core type tags

| Tag | Payload fields | Meaning |
|---|---|---|
| bool | — | Boolean |
| rat | — | Exact Q |
| gaussian-rat | — | Exact Q(i) |
| finite-index | size | Fin(n) |
| vector | size, element | Finite vector type |
| matrix | rows, cols, element | Matrix type |
| linear-map | domain, codomain | Linear-map type |
| tensor-unit | element | Distinguished tensor unit |
| tensor-vector | left, right | Recursive tensor-factor tree |
| tensor-space-map | domain, codomain | Structural tensor map |
| tensor-linear-map | left, right | Recursive tensor of linear maps |

Dimension fields are decimal strings. The tensor tree is represented recursively; it is not flattened to a product dimension. In particular, tensor-unit and vector(size="1") are distinct tags.

## 4. Runtime value tags

Typed values are stored with both their type and their payload. Supported runtime payloads are exact scalars, booleans, finite indices, vectors, matrices, linear maps, tensor-unit values, recursively shaped tensor vectors, structural tensor maps, and recursively factored tensor linear maps.

Matrices include explicit row and column counts and row-major data. Vectors include their dimension. Tensor vectors include both factor shapes and their flat coordinates. Structural maps include domain shape, codomain shape, and an explicit permutation. Linear maps carry a matrix whose row/column shape is checked against the declared codomain/domain. Recursive tensor maps are encoded factor by factor.

The decoder checks payload dimensions, scalar carriers, recursive factor trees, and permutation bijectivity. It constructs only known runtime classes.

## 5. Typed term tags

Version 1 supports the currently implemented closed core term constructors:

| Tag | Fields |
|---|---|
| const | type, value |
| add, mul, equal | left, right |
| trace, adjoint | matrix |
| conjugate | value |
| vector-index | vector, index |
| apply-linear-map | linear_map, vector |
| compose-linear-maps | outer, inner |
| scale-vector, scale-tensor-vector | vector, scalar |
| tensor-product-vectors, tensor-product-maps | left, right |
| apply-tensor-map | tensor_map, vector |
| compose-tensor-maps | outer, inner |
| apply-tensor-space-map | structural_map, vector |
| compose-tensor-space-maps | outer, inner |

Every constructor has a stable explicit tag. Python class names are not part of the wire protocol. Encoding calls the current type checker; decoding reconstructs only allow-listed nodes and calls the same checker before returning a term. Unsupported nodes are rejected.

## 6. API and failure policy

The public API is:

- dumps_type(type_) -> bytes and loads_type(data) -> Type;
- dumps_value(value, type_) -> bytes and loads_value(data) -> (value, Type);
- dumps_term(term) -> bytes and loads_term(data) -> Term.

Malformed or unsupported input raises SerializationError. The decoder does not import modules, resolve arbitrary names, execute payloads, use pickle, or silently coerce scalar domains. Type-check failures prevent term decoding.

## 7. Compatibility policy

Version 1 is immutable once released. Incompatible changes require a new format version; they must not reinterpret existing tags. New optional data cannot be added silently to v1 because unknown fields are rejected. Implementations must document the exact supported tag set.

This format preserves typed mathematical data. It is not a theorem statement, proof object, proof certificate, or trusted checker input. A future proof system must define and independently validate its own proof-object semantics.
