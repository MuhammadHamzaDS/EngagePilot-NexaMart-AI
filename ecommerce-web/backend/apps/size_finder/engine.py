from .chart_policy import chart_allowed
from decimal import Decimal, InvalidOperation


FIELDS = {
    "height": 300,
    "chest": 400,
    "waist": 400,
    "hips": 400,
    "shoulder": 150,
}


def normalize_measurements(measurements, unit="cm"):

    if not isinstance(measurements, dict):
        raise ValueError("Measurements must be an object.")

    unit = str(unit).strip().lower()

    if unit not in ("cm", "in"):
        raise ValueError("Use cm or in.")

    unknown = set(measurements) - set(FIELDS)

    if unknown:
        raise ValueError("Unsupported measurement field.")

    normalized = {}

    for field, maximum in FIELDS.items():

        raw = measurements.get(field)

        if raw is None or raw == "":
            continue

        if isinstance(raw, bool):
            raise ValueError(f"Invalid {field} measurement.")

        try:
            value = Decimal(str(raw))
        except (InvalidOperation, ValueError):
            raise ValueError(f"Invalid {field} measurement.")

        if not value.is_finite() or value <= 0 or value > 400:
            raise ValueError(f"Invalid {field} measurement.")

        if unit == "in":
            value *= Decimal("2.54")

        if value < 1 or value > maximum:
            raise ValueError(
                f"{field.title()} must be between 1 and {maximum} cm."
            )

        normalized[field] = value

    return normalized


def measurement_range(chart, field):

    low = getattr(chart, f"{field}_min_cm", None)
    high = getattr(chart, f"{field}_max_cm", None)

    if low is None and high is None:
        return None

    if low is None or high is None:
        raise ValueError("Incomplete measurement range.")

    low = Decimal(str(low))
    high = Decimal(str(high))

    if (
        not low.is_finite()
        or not high.is_finite()
        or low < 1
        or high > FIELDS[field]
        or low > high
    ):
        raise ValueError("Invalid measurement range.")

    return low, high


def evaluate_size(chart, measurements):

    missing = []
    outside = []
    matched = []
    distances = []

    for field in FIELDS:

        limits = measurement_range(chart, field)

        if limits is None:
            continue

        low, high = limits

        if field not in measurements:
            missing.append(field)
            continue

        value = measurements[field]

        if value < low:
            outside.append({
                "field": field,
                "reason": "below_range",
                "minimum_cm": float(low),
                "maximum_cm": float(high),
            })
            continue

        if value > high:
            outside.append({
                "field": field,
                "reason": "above_range",
                "minimum_cm": float(low),
                "maximum_cm": float(high),
            })
            continue

        center = (low + high) / Decimal("2")
        width = (high - low) / Decimal("2")

        distance = (
            abs(value - center) / width
            if width > 0
            else Decimal("0")
        )

        distances.append(distance)
        matched.append(field)

    if outside:
        state = "outside_range"
    elif missing:
        state = "missing_measurements"
    elif matched:
        state = "match"
    else:
        state = "invalid_chart"

    average_distance = (
        sum(distances) / len(distances)
        if distances
        else Decimal("1")
    )

    return {
        "size": chart.size.value,
        "size_id": chart.size_id,
        "display_order": chart.size.display_order,
        "status": state,
        "matched_fields": matched,
        "missing_fields": missing,
        "outside_ranges": outside,
        "center_distance": round(float(average_distance), 4),
    }


def recommend_size(*, charts, measurements, unit="cm"):

    values = normalize_measurements(
        measurements,
        unit,
    )

    result = {
        "recommended_size": None,
        "alternative_sizes": [],
        "required_measurements": [],
        "evaluations": [],
        "method": "Verified body measurement range matching",
        "notice": (
            "Size recommendations are estimates based on "
            "the supplied measurements and product size chart."
        ),
    }

    verified = [
        chart for chart in charts
        if chart_allowed(chart)
        and chart.is_active
        and chart.size.is_active
    ]

    if not verified:
        return {
            **result,
            "status": "chart_unavailable",
            "message": "No verified size chart is available.",
        }

    evaluations = []

    for chart in verified:
        try:
            evaluation = evaluate_size(chart, values)
        except (ValueError, InvalidOperation):
            continue

        if evaluation["status"] != "invalid_chart":
            evaluations.append(evaluation)

    if not evaluations:
        return {
            **result,
            "status": "chart_unavailable",
            "message": "No usable size chart is available.",
        }

    result["evaluations"] = evaluations

    matched = [
        entry for entry in evaluations
        if entry["status"] == "match"
    ]

    if matched:

        matched.sort(
            key=lambda entry: (
                -len(entry["matched_fields"]),
                entry["center_distance"],
                entry["display_order"],
            )
        )

        best = matched[0]

        return {
            **result,
            "status": "recommended",
            "recommended_size": best["size"],
            "alternative_sizes": [
                item["size"]
                for item in matched[1:]
            ],
            "message": (
                f"Size {best['size']} matches your measurements."
            ),
        }

    incomplete = [
        entry for entry in evaluations
        if entry["status"] == "missing_measurements"
    ]

    if incomplete:

        required = sorted({
            field
            for entry in incomplete
            for field in entry["missing_fields"]
        })

        return {
            **result,
            "status": "missing_measurements",
            "required_measurements": required,
            "message": (
                "Please provide the remaining measurements."
            ),
        }

    return {
        **result,
        "status": "outside_chart",
        "message": (
            "Your measurements do not match an available "
            "verified size range."
        ),
    }
