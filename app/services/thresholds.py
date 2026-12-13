from collections.abc import Mapping

PROFILE_ADJUSTMENTS = {"balanced": 0.0, "sensitive": -0.15, "selective": 0.10}


def thresholds_for_profile(thresholds: Mapping[str, float], profile: str) -> dict[str, float]:
    """Apply a per-request sensitivity profile to model confidence cutoffs."""
    if profile not in PROFILE_ADJUSTMENTS:
        raise ValueError(f"Unsupported sensitivity profile: {profile}")
    adjustment = PROFILE_ADJUSTMENTS[profile]
    return {category: round(min(0.99, max(0.05, value + adjustment)), 2)
            for category, value in thresholds.items()}


def threshold_for(entity_type: str, thresholds: Mapping[str, float]) -> float:
    """Return the category-specific risk threshold; unknown labels use a conservative default."""
    return thresholds.get(entity_type.upper(), 0.85)
