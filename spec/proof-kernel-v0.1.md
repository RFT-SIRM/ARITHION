# Proof kernel v0.1 — closed rational equality

Status: SPECIFIED and IMPLEMENTED as a small Python reference checker. This is not a machine-checked proof of the checker's own soundness and does not certify general algebraic or tensor identities.

## 1. Scope

The kernel accepts only closed expressions over the rational field Q and proof objects establishing equality between such expressions. There are no variables, binders, hypotheses, quantifiers, rewrite databases, imported axioms, user-defined functions, or external evaluator calls in v0.1.

Expressions:
- \`q(n,d)\`: canonical rational constant, with integers n,d, d > 0, gcd(|n|,d)=1;
- \`add(a,b)\`;
- \`mul(a,b)\`;
- \`neg(a)\`.

The syntax preserves operand order. No commutativity, associativity, distributivity, cancellation, or field law is a primitive rewrite rule. Rational normalization is an exact computation over integer pairs.

## 2. Judgments and rules

The only judgment is \`⊢ a = b\`, where both expressions are closed Q expressions.

Primitive proof constructors:

- \`refl(a)\`: from a well-formed expression a, conclude a = a.
- \`symm(p)\`: from a = b, conclude b = a.
- \`trans(p,q)\`: from a = b and b = c, conclude a = c. The middle expressions must be syntactically identical.
- \`congr-add(p,q)\`: from a = b and c = d, conclude a+c = b+d.
- \`congr-mul(p,q)\`: from a = b and c = d, conclude a*c = b*d.
- \`congr-neg(p)\`: from a = b, conclude -a = -b.
- \`normalize(a,b,r)\`: a checked exact-computation certificate. The checker independently evaluates both closed expressions with integer rational arithmetic, requires equal results, and requires that the supplied canonical rational r is exactly that result.

There are no other proof constructors. In particular, a claimed equality is never accepted merely because it is supplied as data.

## 3. Soundness boundary

The intended metatheoretic argument is by induction on the proof object:
- reflexivity, symmetry and transitivity preserve equality;
- addition, multiplication and negation preserve equality over Q;
- normalize is sound because the checker evaluates both expressions exactly in the specified rational semantics and compares canonical numerator/denominator pairs.

This document states the argument; it is not itself a machine-checked proof of implementation correctness. The Python checker remains part of the trusted computing base. Its arithmetic semantics rely on Python's integer operations and the correctness of gcd. The checker does not call Arithion's expression evaluator, typed IR checker, serializer, matrix code, or law registry.

## 4. Resource and input discipline

The implementation imposes explicit maximum expression/proof depth, a total node budget, and a maximum decimal digit count for rational components. The integer-size check compares against the exact integer bound 10^4096; it does not convert untrusted integers to decimal text. It accepts only exact known node classes. Unknown subclasses and malformed objects are rejected. It does not deserialize arbitrary objects, import names, execute input, or use pickle.

The v0.1 API accepts in-memory proof objects only. A canonical external proof-object wire format is deliberately deferred until the judgment and rule set have stabilized.

## 5. Evidence vocabulary

A proof accepted by this implementation may be described as KERNEL-CHECKED (Q-EQUALITY v0.1), with the checker version and theorem statement recorded by the caller. It must not be called FORMALLY-PROVED in a stronger foundational sense: the checker is implemented in Python and has not itself been verified in a smaller proof kernel.

The finite tensor coherence examples remain FINITE_TESTED. The field-law profiles remain ASSUMED. Neither can be promoted by this rational kernel, whose language contains no vectors, matrices, tensors, variables, or abstract algebraic structures.

## 6. Explicit non-goals

No Q(i), SU(2), matrices, tensor spaces, induction, dependent types, variables, hypotheses, theorem imports, tactics, proof search, optimizer certificates, or machine-code validation. Extend the kernel only after a separate specification, soundness argument, negative tests, and independent implementation review.
