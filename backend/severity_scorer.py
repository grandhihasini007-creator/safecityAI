"""
severity_scorer.py
Converts detection signals into severity level + confidence score.
"""


def score_severity(frames_stopped: int, vehicles_nearby: int) -> tuple:
    """
    Parameters
    ----------
    frames_stopped  : consecutive frames the vehicle was stationary
    vehicles_nearby : total vehicles in frame at detection time

    Returns
    -------
    (severity: str, confidence: float 0-1)
    """
    stop_score    = min(frames_stopped / 25, 10)      # 0-10
    vehicle_score = min(vehicles_nearby * 1.5, 10)    # 0-10
    raw           = (stop_score * 0.6) + (vehicle_score * 0.4)

    if raw >= 7:
        severity   = "HIGH"
        confidence = min(0.70 + (raw - 7) * 0.05, 0.98)
    elif raw >= 4:
        severity   = "MEDIUM"
        confidence = 0.50 + (raw - 4) * 0.06
    else:
        severity   = "LOW"
        confidence = 0.30 + raw * 0.05

    return severity, round(confidence, 2)


def severity_label(severity: str) -> str:
    return {
        "HIGH":   "HIGH — Immediate response needed",
        "MEDIUM": "MEDIUM — Response recommended",
        "LOW":    "LOW — Monitor situation",
    }.get(severity, "UNKNOWN")
