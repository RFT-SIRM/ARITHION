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
    "deep.base": (
        "module deep.base; "
        "let deepValue: Rat=17;"
    ),
    "extra.gauss": (
        "module extra.gauss; import deep.base; "
        "let inherited: Rat=deepValue; "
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
        "let inheritedValue: Rat=inherited; "
        "let comparison: Bool=truth==flag; "
        "let predicate: Fn(Bool,Bool)=lambda flag: Bool => flag==true; "
        "let associativity: Rat=1+2+3; "
        "let precedence: Rat=1+2*3; "
        "let grouping: Rat=(1+2)*3; "
        "let repeatedCalls: Rat=scale(scale(1)); "
        "let nestedShadow: Rat=(lambda x: Rat => (lambda x: Rat => x+fraction)(x))(x); "
        "let letShadow: Rat=let x: Rat=x in let x: Rat=x+1 in x*x; "
        "let lambdaInLet: Rat=let y: Rat=(lambda x: Rat => x+fraction)(x) in y; "
        "let equalityChain: Bool=(flag==true)==(false==truth); "
        "let higher: Fn(Rat,Fn(Bool,Rat))="
        "lambda x: Rat => lambda condition: Bool => "
        "let y: Rat=x in y+fraction; "
        "fn functionShadow(x: Rat)->Rat="
        "(lambda x: Rat => x+fraction)(x); "
        "run (lambda result: Rat => let final: Rat=result+2 in final)(higher(1)(true));"
    ),
    # Reachability is part of the compiler/exporter contract.
    "unused.lib": "module unused.lib; let shouldNotAppear: Rat=0;",
}
