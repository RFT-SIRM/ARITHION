"""Parse two source modules without resolving imports or executing expressions."""

from arithion.language import FunctionDeclaration, ValueDeclaration, parse_module

library = parse_module(
    "module math.rational; fn twice(x: Rat) -> Rat = x+x;",
    "math/rational.ar",
)
application = parse_module(
    "module app.main; import math.rational; "
    "let answer: Rat = twice(21); run answer;",
    "app/main.ar",
)

assert library.name == "math.rational"
assert isinstance(library.declarations[0], FunctionDeclaration)
assert application.imports[0].module_name == "math.rational"
assert isinstance(application.declarations[0], ValueDeclaration)
assert application.run_expression is not None

print("Parsed two modules, one import, two declarations, and one run expression.")
