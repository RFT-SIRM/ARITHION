# Function core v0.1

**Status:** Implemented in the typed IR, checker, and exact interpreter; CI verified at commit `3c81436d1f123c985b67bd0f82ccf46ca2f1de2c` by run [50912339678](https://github.com/RFT-SIRM/ARITHION/actions/runs/50912339678). The function core is not part of the Lean Q-equality formalization.

## Scope and typing

The pure, first-class, non-recursive fragment consists of `FunctionType(domain, codomain)`, `Lambda(parameter, parameter_type, body)`, and `ApplyFunction(function, argument)`. Functions can be stored by `Let`, passed as arguments, and returned as results. Types match by exact structural equality; there is no subtyping, coercion, polymorphism, dependent typing, effects, mutation, or recursion.

For a typing context `Γ`:

```text
Γ, x : A ⊢ body : B
────────────────────────────────────
Γ ⊢ Lambda(x : A, body) : FunctionType(A, B)
```

```text
Γ ⊢ function : FunctionType(A, B)     Γ ⊢ argument : A
────────────────────────────────────────────────────────
Γ ⊢ ApplyFunction(function, argument) : B
```

A lambda parameter shadows an outer binding only inside its body. The caller's context is copied and not mutated.

## Closures

Evaluating a lambda produces an immutable closure containing its parameter, parameter type, body, inferred function type, and a sorted immutable tuple of typed runtime bindings for exactly the free variables of the body after removing the parameter.

Free-variable equations:

- `FV(x) = {x}`;
- `FV(let x = value in body) = FV(value) ∪ (FV(body) − {x})`;
- `FV(lambda x : A. body) = FV(body) − {x}`;
- all other constructors take the union of their term children.

Capture is lexical, not dynamic. Later shadowing cannot change a captured binding. Nested lambdas can capture enclosing lambda parameters. Runtime type checking validates the closure's declared function type, exact capture set, captured binding values, and body result type.

## Application

Application is call-by-value and left-to-right: evaluate the function expression; require a closure; evaluate the argument; check the argument against the parameter type; extend a fresh environment from the captured snapshot; evaluate the body. The whole term is typechecked before evaluation. The language is pure and has no side effects.

## Equality and recursion

Function extensional equality is undefined; `Equal` rejects function-typed operands, even for syntactically identical lambdas. AST identity is not extensional equality.

Recursion is excluded. `Let` remains non-recursive; there is no recursive let, fixpoint operator, or self-referential closure.

## Serialization

- Type documents without function types remain v1. A document containing `FunctionType` uses type-only v2; v1 rejects the new tag and v2 rejects documents without a function tag.
- Term documents remain v1 without bindings, v2 with `Var`/`Let`, and v3 with `Lambda`/`ApplyFunction`. The v3 decoder accepts prior term tags plus function tags; v1/v2 reject function tags. Version/tag consistency is checked in both directions.
- Closed lambda ASTs are serializable. Free unbound identifiers fail type checking and cannot be serialized.
- Runtime closure values and captured environments are not serializable. The wire format encodes lambda syntax, not a runtime snapshot.
- Proof-object v1, the Q-equality kernel identifier, and the Lean Q-equality judgment are unchanged.

## Regression coverage

Identity and higher-order functions, exact domain/codomain checking, mismatched arguments, non-function applications, parameter shadowing, lexical capture, minimal captures, nested closures, function-valued `Let`, function equality rejection, non-recursive self-reference rejection, type v1/v2 boundaries, term v1/v2/v3 boundaries, closed-lambda round trips, and runtime-closure serialization rejection.
