"""Reusable grading calculations for assessments."""
from decimal import Decimal, InvalidOperation
from ..models import GradeBand, GradingScale


def grade_percentage(score, maximum_score, grading_scale):
    """Return percentage and matching grade band, or raise a clear ValueError."""
    try:
        score = Decimal(str(score))
        maximum_score = Decimal(str(maximum_score))
    except (InvalidOperation, TypeError):
        raise ValueError("Score and maximum score must be valid numbers.")

    if maximum_score <= 0:
        raise ValueError("Maximum score must be greater than zero.")
    if score < 0 or score > maximum_score:
        raise ValueError("Score must be between zero and the assessment maximum.")

    percentage = (score / maximum_score) * Decimal("100")
    scale = grading_scale
    if isinstance(grading_scale, int):
        scale = GradingScale.objects.get(pk=grading_scale)

    band = GradeBand.objects.filter(
        grading_scale=scale,
        minimum_score__lte=percentage,
        maximum_score__gte=percentage,
    ).first()
    return {
        "percentage": percentage.quantize(Decimal("0.01")),
        "grade": band.label if band else None,
        "description": band.description if band else None,
        "grading_scale": scale.name,
    }
