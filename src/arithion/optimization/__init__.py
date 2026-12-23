"""Conservative semantics-preserving optimization for exact core terms."""

from arithion.optimization.constant_folding import (
    OptimizationResult,
    RewriteCertificate,
    optimize_constants,
    verify_optimization,
    verify_rewrite_certificate,
)

__all__ = [
    "OptimizationResult",
    "RewriteCertificate",
    "optimize_constants",
    "verify_optimization",
    "verify_rewrite_certificate",
]
