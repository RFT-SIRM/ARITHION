# Proof object format v2 — conditional Q equality

Status: SPECIFIED, IMPLEMENTED, and TESTED. The encoder and decoder are implemented in `src/arithion/core/proof_object_v2.py`, separately from the immutable v1 codec. The format binds the conditional calculus specified in `proof-kernel-v0.2.md`.

## 1. Envelope

Canonical UTF-8 JSON with exactly seven top-level fields:

- `format`: `arithion-proof-object`;
- `version`: JSON integer `2`;
- `kernel`: exact identifier `arithion-q-equality/0.2`;
- `context`: the variable table and ordered equality assumptions;
- `statement`: tagged `q-equality` with left and right expression trees;
- `proof`: proof tree using only v0.2 rule tags;
- `sha256`: lowercase SHA-256 of the canonical encoding of the other six fields.

Canonical bytes use sorted object keys, compact separators, UTF-8, no duplicate keys, no floating-point values, and no non-standard JSON constants. The reader rejects valid-but-noncanonical byte representations. The digest covers the context as well as the conclusion and proof.

The digest detects content changes when the expected digest is not also replaced. It is not a signature, does not identify an author, and does not establish that assumptions are true.

## 2. Context

The `context` object has exactly two fields:

- `variables`: an array of unique variable names, sorted in ascending ASCII order. Each name matches `[A-Za-z_][A-Za-z0-9_]{0,127}`.
- `assumptions`: an ordered array of `q-equality` objects. Each object has exactly `tag`, `left`, and `right`, with `tag` equal to `q-equality`.

Expressions in assumptions and in the conclusion share this variable table. Assumption order is significant because the `assume` proof rule refers to a zero-based index in this array. The decoder rejects any variable index outside the table.

## 3. Expression tags

- `q-const`: canonical rational `value`;
- `q-var`: zero-based `index` into `context.variables`;
- `q-add`: `left`, `right`;
- `q-mul`: `left`, `right`;
- `q-neg`: `value`.

A rational value is an object with exactly `tag`, `numerator`, and `denominator`; `tag` is `q`, and numerator and denominator are canonical decimal integer strings. Denominators are positive and fractions are reduced.

## 4. Proof tags

The seven v0.1 tags retain their v1 field shapes:

- `refl`: `expression`;
- `symm`: `proof`;
- `trans`: `first`, `second`;
- `congr-add`: `left`, `right`;
- `congr-mul`: `left`, `right`;
- `congr-neg`: `proof`;
- `normalize`: `left`, `right`, `normal_form`.

Version 2 adds:

- `assume`: `index`, a zero-based index into `context.assumptions`.

The `normalize` rule is accepted only when neither expression contains a `q-var` node and both exact evaluations equal the supplied canonical normal form. A variable-bearing expression may not be normalized by evaluating it under a sample environment.

The kernel derives every proof conclusion from its rule. The decoder then requires structural equality between the derived conclusion and the declared statement. For `trans`, the two middle expressions must be syntactically identical.

## 5. Verification algorithm

1. Enforce the 2 MiB byte limit and decode strict UTF-8.
2. Reject duplicate keys, floats, non-standard constants, unknown fields, unknown tags, and non-canonical byte encoding.
3. Check the exact format, version `2`, and kernel identifier `arithion-q-equality/0.2`.
4. Validate the sorted unique variable table and all variable and assumption indices.
5. Recompute and constant-time compare the SHA-256 digest.
6. Decode only allow-listed expression and proof tags, enforcing depth, combined node-count, variable-count, and integer limits.
7. Run the exact named v0.2 kernel with the supplied context.
8. Require structural equality between the kernel-derived conclusion and the declared statement.
9. Preserve the context in the returned verified result; never discard or hide assumptions.

The v2 reader must not silently accept a v1 object, and the v1 reader must not silently accept v2. Each version accepts only its exact kernel identifier.

## 6. API

- `dumps_proof(context, proof) -> bytes`: validates the in-memory context and proof with the named v0.2 kernel, then emits canonical bytes.
- `loads_proof(data) -> VerifiedProof`: verifies the envelope, digest, context, syntax, named kernel result, and statement match. The result carries the complete context, checked statement, proof tree, kernel identifier, and digest.

## 7. Implementation and API

The primary implementation exposes:

- `dumps_proof(context, proof) -> bytes` — checks the conditional derivation with kernel v0.2, then emits canonical bytes.
- `loads_proof(data) -> VerifiedProof` — verifies the envelope, complete context, digest, syntax, named kernel result, and statement match.
- `VerifiedProof.context` — retains the full variable table and ordered assumptions.
- `VerifiedProof.is_conditional` — is true exactly when the verified context has one or more assumptions.

The test suite `tests/test_proof_object_v2.py` covers canonical round trips, all proof rules, context preservation, digest coverage, v1/v2 separation, malformed contexts and indices, statement mismatch, false normalization, closed-only normalization, duplicate keys, canonical encoding, and resource limits.

## 8. Trust boundary

Version 2 proves only a conditional equality under its displayed assumptions. The proof object does not prove the assumptions, their consistency, or their source. The SHA-256 digest is not authentication. The kernel identifier is a compatibility guard, not cryptographic attestation that a particular executable was run.

Version 2 does not change or extend proof-object v1. The Python v0.2 kernel and its decoder remain in the trusted computing base until separately verified.
