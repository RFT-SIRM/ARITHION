"""Deterministic multi-module source covering the complete serialized AST grammar."""

AST_CORRESPONDENCE_ROOT = "app.main"

AST_CORRESPONDENCE_SOURCES = {
    "arith.base": (
        "module arith.base; "
        "let x: Rat=13/7; "
        "let fraction: Rat=-5/3; "
        "let flag: Bool=true; "
        "fn scale(x: Rat)->Rat=x*2;"
    ),
    "extra.gauss": (
        "module extra.gauss; "
        "fn gaussianIdentity(z: GaussianRat)->GaussianRat=z;"
    ),
    "app.main": (
        "module app.main; "
        "import extra.gauss; import arith.base; "
        "let negative: Rat=-5/3; "
        "let truth: Bool=false; "
        "let sum: Rat=(lambda x: Rat => x+x)(negative)+scale(2); "
        "let product: Rat=let x: Rat=negative*x in x*scale(3); "
        "let importedValue: Rat=x; "
        "let comparison: Bool=truth==flag; "
        "let predicate: Fn(Bool,Bool)=lambda flag: Bool => flag==true; "
        "let higher: Fn(Rat,Fn(Bool,Rat))="
        "lambda x: Rat => lambda condition: Bool => "
        "let y: Rat=x in y+fraction; "
        "fn functionShadow(x: Rat)->Rat="
        "(lambda x: Rat => x+fraction)(x); "
        "run higher(1)(true);"
    ),
    # Reachability is part of the compiler/exporter contract.
    "unused.lib": "module unused.lib; let shouldNotAppear: Rat=0;",
}
