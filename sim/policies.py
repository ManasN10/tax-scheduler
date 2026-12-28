"""The three policies in the study. Queue order comes from the same code the live app uses."""

from dataclasses import dataclass

from app.models import QueuePolicy


@dataclass(frozen=True)
class StudyPolicy:
    key: str
    name: str
    order: QueuePolicy
    overbook: bool


POLICIES = (
    StudyPolicy("first_come", "First come, first served", QueuePolicy.FIRST_COME, False),
    StudyPolicy("cert_aware", "Certification-aware", QueuePolicy.CERT_AWARE, False),
    StudyPolicy(
        "cert_aware_overbook", "Certification-aware, plus overbooking", QueuePolicy.CERT_AWARE, True
    ),
)
