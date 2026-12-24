# Proof object format v1 — Q equality

Status: SPECIFIED and IMPLEMENTED as a portable encoding for the closed rational-equality proof kernel v0.1. This format is separate from core data serialization v1.

## 1. Envelope

Canonical UTF-8 JSON with exactly six fields:

- \`format\`: \`arithion-proof-object\`;
- \`version\`: JSON integer \`1\`;
- \`kernel\`: exact identifier \`arithion-q-equality/0.1\`;
- \`statement\`: tagged \`q-equality\` with left and right expression trees;
- \`proof\`: proof tree using only v0.1 rule tags;
- \`sha256\`: lowercase SHA-256 of the canonical encoding of the body without this field.

Canonical bytes use sorted keys, compact separators, UTF-8, no duplicate keys, no floating-point values, and no non-standard JSON constants. The reader rejects valid-but-noncanonical byte representations. Maximum document size is 2 MiB.

The digest detects accidental or malicious content changes when the expected digest is not also replaced. It is not a signature, does not identify an author, and does not establish truth. The reader always invokes the named proof kernel and compares the derived equality to the declared statement.

## 2. Expression tags

- \`q-const\`: canonical rational \`value\`;
- \`q-add\`: \`left\`, \`right\`;
- \`q-mul\`: \`left\`, \`right\`;
- \`q-neg\`: \`value\`.

Rational numerator and denominator are canonical decimal integer strings. Denominators are positive and fractions reduced. Each integer component is limited to 4096 decimal digits. Implementations must not make this accepted range depend on process-wide runtime integer-string conversion limits.

## 3. Proof tags

- \`refl\`: \`expression\`;
- \`symm\`: \`proof\`;
- \`trans\`: \`first\`, \`second\`;
- \`congr-add\`: \`left\`, \`right\`;
- \`congr-mul\`: \`left\`, \`right\`;
- \`congr-neg\`: \`proof\`;
- \`normalize\`: \`left\`, \`right\`, \`normal_form\`.

The tags map one-to-one to the constructors in proof-kernel v0.1. No variables, hypotheses, theorem imports, axioms, user-defined tags, or executable nodes exist.

## 4. Verification algorithm

1. Enforce the byte limit and decode strict UTF-8.
2. Reject duplicate keys, floats, non-standard constants, unsupported JSON integer conversions, unknown fields, and noncanonical byte encoding. Malformed surrogate escapes that cannot be re-encoded as canonical UTF-8 are rejected as ProofObjectError.
3. Check the format, version, and exact kernel identifier.
4. Recompute and constant-time compare the SHA-256 digest.
5. Decode only allow-listed tags, enforcing depth, node-count, and integer limits.
6. Run the exact named Q-equality kernel.
7. Require structural equality between the kernel-derived judgment and the declared statement.

No input names are imported or executed. The codec does not use pickle.

## 5. API

- \`dumps_proof(proof) -> bytes\`: first checks the in-memory proof, then emits canonical bytes.
- \`loads_proof(data) -> VerifiedProof\`: verifies envelope, digest, syntax, kernel result, and statement match. The result carries the checked statement, proof tree, kernel identifier, and digest.

## 6. Trust boundary

The digest is not authentication. The kernel identifier is a compatibility guard, not cryptographic attestation that a particular executable was run. A verifier must use an implementation whose semantics match the specified kernel version.

The Python kernel remains in the trusted computing base and is not machine-verified. Evidence label: KERNEL-CHECKED (Q-EQUALITY v0.1). The proof-object format does not expand the logic: it certifies no Q(i), matrix, tensor, universal algebraic, or physical claims.

Version 1 is immutable. Incompatible grammar or rule changes require a new format version and kernel identifier.
