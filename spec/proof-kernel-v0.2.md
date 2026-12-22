# Proof kernel v0.2 — conditional rational equality

Status: specified and formalized as a Lean semantic model with a soundness theorem. The Python v0.2 checker, proof-object v2 codec, and independent v2 verifier are not yet implemented.

Version 0.2 is a separate extension of the closed Q-equality kernel. It does not change the accepted language, checker, kernel identifier, or proof-object format of v0.1.

## 1. Judgment and scope

Let (V) be an ordered table of distinct variable names and let (Gamma) be an ordered list of rational equalities. Expressions use the variables in (V) by zero-based index.

The judgment is:

[
V;Gamma dash a=b.
]

Its meaning is conditional: for every assignment of a rational value to each variable in (V), if every equality in (Gamma) holds under that assignment, then (a=b) also holds.

Every expression in the assumptions and conclusion must use only variable indices in the range of (V). The variable table is canonical: names are non-empty ASCII identifiers matching `[A-Za-z_][A-Za-z0-9_]{0,127}`, unique, and sorted in ascending ASCII order. The table is an explicit symbol table; it does not introduce binders or source-language scope.

Expressions:

- `q(n,d)`: canonical rational constant, with integer (n,d), (d>0), and (gcd(|n|,d)=1);
- `var(i)`: variable at zero-based index (i) in (V);
- `add(a,b)`;
- `mul(a,b)`;
- `neg(a)`.

The syntax preserves operand order. No commutativity, associativity, distributivity, cancellation, or field law is a primitive rewrite rule.

There are no binders, quantifier nodes, recursive definitions, user-defined functions, theorem imports, external evaluator calls, or arbitrary axiom nodes.

## 2. Proof rules

The v0.2 calculus retains the seven v0.1 constructors and adds one context rule.

- `refl(a)`: conclude (a=a).
- `symm(p)): from (a=b), conclude (b=a).
- `trans(p,q)`: from (a=b) and (b=c), conclude (a=c). The middle expressions must be syntactically identical.
- `congr-add(p,q)`: from (a=b) and (c=d), conclude (a+c=b+d).
- `congr-mul(p,q)`: from (a=b) and (c=d), conclude (a c=b d).
- `congr-neg(p)`: from (a=b), conclude (-a=-b).
- `normalize(a,b,r)`: conclude (a=b) only when both expressions are closed (contain no `var` node), exact rational evaluation gives the same value for both, and the supplied canonical rational (r) is exactly that value.
- `assume(i)`: conclude the equality stored at zero-based assumption index (i) in (Gamma).

There are no other proof constructors. In particular, an assumption is not accepted merely because it appears in the conclusion: the index must refer to an exact entry in the context. A malformed or out-of-range index is rejected.

The normalizer remains closed-expression-only. It must not assign arbitrary values to variables and treat the resulting sample as a proof of a universally valid equality.

## 3. Denotational semantics and soundness

An environment is an assignment (ho : V 	o mathbb{Q}). Expression evaluation is the exact interpretation of constants, indexed variables, addition, multiplication, and negation in (mathbb{Q}).

The context is satisfied when:

[
operatorname{Sat}(V,Gamma,ho)
quadLongleftrightarrowquad
orall (u=v)inGamma, llbracket urbracket_ho=llbracket vrbracket_ho.
]

The required soundness theorem is:

[
V;Gammadash a=b
quadLongrightarrowquad
orallho, 
operatorname{Sat}(V,Gamma,ho)
Rightarrow
llbracket arbracket_ho=llbracket brbracket_ho.
]

The Lean model is defined in `formalization/Arithion/QEqualityContext.lean`; its theorem `Arithion.QEqualityContext.sound` proves this implication for every derivation in the model. The normalization rule is sound because it is restricted to closed expressions, whose denotation is independent of the environment.

**Assumptions are not proved by this kernel.** A non-empty context makes the result conditional on those premises. The kernel does not decide whether a context is consistent or satisfiable. An inconsistent context therefore makes the semantic implication vacuously true; a caller must not present such a result as an unconditional mathematical theorem. Version 0.2 contains no assumption-discharge rule.

The Lean theorem formalizes the mathematical calculus. It does not, by itself, prove that a Python implementation, JSON decoder, or wire-format parser implements this specification.

## 4. Resource and input discipline

The v0.2 implementation must enforce all of the following before accepting a proof:

- at most 4,096 variable names;
- at most 128 ASCII characters per variable name;
- maximum expression/proof depth 96;
- a combined node budget of 20,000 across the context, statement, and proof;
- at most 4,096 decimal digits per rational numerator or denominator;
- maximum canonical proof document size 2 MiB.

Variable and assumption indices must be exact non-negative integers, not Booleans or floating-point values. Rational integers use canonical decimal text. Unknown expression nodes, proof rules, fields, duplicate JSON keys, non-canonical encodings, and malformed values are rejected. The checker must not deserialize arbitrary objects, import names, execute input, or use pickle.

## 5. Versioning and evidence

- The v0.1 kernel and proof-object v1 remain immutable.
- The v0.2 kernel identifier is exactly `arithion-q-equality/0.2`.
- Proof-object v2 is a separate wire format and must bind the complete variable table, ordered assumptions, conclusion, proof tree, and kernel identifier.
- A v0.2 result with a non-empty context is **CONDITIONALLY-KERNEL-CHECKED (Q-EQUALITY v0.2)** only after the designated Python checker accepts it. The context must always be displayed with the result. An empty context may be reported as KERNEL-CHECKED (Q-EQUALITY v0.2).
- The Lean soundness theorem is a formal proof about the stated calculus; it does not upgrade the Python implementation or its decoder to formally verified code.

No Q(i), matrices, tensors, abstract algebraic structures, SU(2), physical claims, quantifiers, or general-purpose theorem proving are certified by this extension.
