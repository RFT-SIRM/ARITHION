# Canonical Serialization v1 and Term Bindings v2

**Status:** Version 1 data-interchange specification plus the additive term-only version 2 extension in §7. The original v1 types, values, and closed-term wire representations remain immutable. This format is not a proof certificate and does not establish a trusted verification boundary.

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

## 7. Additive term-binding extension (term documents only)

The v1 grammar above remains immutable. Type and value documents continue to use version 1. Binding-free terms continue to be written as v1 documents.

A term document containing `Var` or `Let` uses the same `arithion-core` envelope with integer `version: 2` and `kind: "term"`. Version 2 adds exactly these tags:

| Tag | Fields | Meaning |
|---|---|---|
| var | name | Lexical variable lookup |
| let | name, value, body | Non-recursive local binding |

Identifiers are case-sensitive ASCII strings matching `[A-Za-z_][A-Za-z0-9_]{0,127}`. The v1 decoder rejects both tags; v2 accepts existing v1 term constructors and these two tags. Type and value decoders remain v1-only.

A let binding is non-recursive. Its value is checked and evaluated in the outer environment; its name is available only in the body, where it may shadow an outer binding. A variable must resolve in the current type/runtime environment.

`dumps_term` emits v2 only when the tree contains `Var` or `Let`; otherwise it preserves v1 bytes. It serializes closed terms only. Free variables are rejected instead of being serialized without their context. A v2 envelope without a binding node is noncanonical and is rejected. The proof-object v1 format is unchanged.

## 8. Function type and term extensions

The v1 type and term tag sets above remain immutable. Function support uses two additive versions:

- Type v2 adds exactly `function(domain, codomain)`. Function types are structural and may be nested in domain/codomain. Type v1 rejects this tag; type v2 documents must contain a function-type tag.
- Term v3 adds exactly `lambda(parameter, parameter_type, body)` and `apply-function(function, argument)`. It accepts existing v1/v2 term tags plus the function tags. Term v1/v2 reject function tags; term v3 documents must contain a function node.

Canonical term versions: v1 for terms without binding/function nodes; v2 for terms with `Var`/`Let` and no function nodes; v3 when `Lambda`/`ApplyFunction` occurs. Readers check the version against the decoded tags. Lambda parameter types use the function-aware type grammar in term v3.

Runtime closure values and captured environments are not serializable. `dumps_value` rejects function-typed runtime values. Closed lambda terms can be serialized; free identifiers are rejected by type checking. Proof-object v1 remains independent and unchanged.

## 9. Compatibility policy

Version 1 is immutable once released. Incompatible changes require a new format version; they must not reinterpret existing tags. New optional data cannot be added silently to v1 because unknown fields are rejected. Implementations must document the exact supported tag set.

This format preserves typed mathematical data. It is not a theorem statement, proof object, proof certificate, or trusted checker input. A future proof system must define and independently validate its own proof-object semantics.
