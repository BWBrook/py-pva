from __future__ import annotations


def linear_density_multiplier(ratio: float, alpha: float, theta: float) -> float:
    """Example density multiplier plugin.

    Returns a bounded multiplier in [0, 1] as a simple function of N/K.
    """

    # This form is similar to Beverton-Holt but kept intentionally simple.
    r = max(0.0, float(ratio))
    a = float(alpha)
    t = float(theta)
    return float(1.0 / (1.0 + (a * (r**t))))
