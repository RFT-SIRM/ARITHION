"""Shared multi-module source used by resolver certificate tests and CI."""

MULTI_MODULE_ROOT = "app.main"

MULTI_MODULE_SOURCES = {
    "base.math": (
        "module base.math; "
        "fn twice(x: Rat)->Rat=x+x; "
        "let x: Rat=10;"
    ),
    "bridge.math": (
        "module bridge.math; import base.math; "
        "let closure: Fn(Rat,Rat)=lambda y: Rat => y+x; "
        "let higher: Fn(Rat,Fn(Rat,Rat))="
        "lambda x: Rat => lambda x: Rat => x+x; "
        "let through: Rat=let tmp: Rat=twice(2) in tmp+x; "
        "let final: Rat=through+closure(1);"
    ),
    "app.main": (
        "module app.main; import bridge.math; "
        "run final+higher(1)(2);"
    ),
}
