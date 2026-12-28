"""Opis odpowiedzi w krótkich próbach i propozycje ćwiczeń do samodzielnego wyboru."""

from dataclasses import asdict, dataclass
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator

import assessment_catalog
from assessment_catalog import BEHAVIOR_OPTIONS, CAPABILITIES, DUTIES, SAMPLES
from catalog import EXERCISES, SECTORS, STYLE, TOPICS
from engine import Profile
from revision_pin import PinnedAssessmentRequest

# Każdy zapis wyniku wskazuje faktycznie użyty zestaw i regułę, nie datę odczytu.
BANK_VERSION = getattr(assessment_catalog, "BANK_VERSION", "work-samples.v1")
METHOD_VERSION = "evidence.v2"
SUPPORT_LABELS = {
    "supported": "Wszystkie próby w tym obszarze rozwiązane poprawnie",
    "partial": "Są poprawne odpowiedzi",
    "review": "Warto wrócić do rozwiązanych prób",
    "missing": "Brak odpowiedzi w tym obszarze",
}
REPORT_LIMIT = "Wynik opisuje tylko te próby. Nie mierzy osobowości ani przydatności do pracy."

BehaviorLevel = Annotated[int, Field(ge=0, le=3)]
SampleChoice = Annotated[int, Field(ge=0, le=2)]


class AssessmentAnswers(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    behavior: dict[str, BehaviorLevel | None] = Field(default_factory=dict, max_length=len(CAPABILITIES))
    samples: dict[str, SampleChoice | None] = Field(default_factory=dict, max_length=len(SAMPLES))

    @model_validator(mode="after")
    def check_keys(self):
        if self.behavior.keys() - CAPABILITIES.keys() or self.samples.keys() - SAMPLES.keys():
            raise ValueError("Odpowiedź nie pasuje do aktualnego zestawu prób.")
        return self


class AssessmentRequest(PinnedAssessmentRequest):
    profile: Profile
    answers: AssessmentAnswers


@dataclass(frozen=True)
class Evidence:
    total: int
    attempted: int
    correct: int
    behavior: int | None

    @property
    def support(self) -> str:
        # Opis prób z tej wersji, nie próg oceny pracownika. Nie doliczamy samoopisu.
        if self.total >= 2 and self.correct == self.total:
            return "supported"
        if self.correct:
            return "partial"
        if self.attempted:
            return "review"
        return "missing"

    def public(self, key: str) -> dict:
        return {
            "id": key, "label": CAPABILITIES[key].label,
            "total": self.total, "attempted": self.attempted, "correct": self.correct,
            "coverage": self.attempted / self.total if self.total else 0.0,
            "support": self.support, "support_label": SUPPORT_LABELS[self.support],
        }


def questionnaire() -> dict:
    """Przed wykonaniem próby API udostępnia tylko pytania i warianty, bez klucza."""
    return {
        "behavior_options": BEHAVIOR_OPTIONS,
        "capabilities": {key: asdict(value) for key, value in CAPABILITIES.items()},
        "samples": {key: value.public() for key, value in SAMPLES.items()},
        "bank_version": BANK_VERSION,
        "method_version": METHOD_VERSION,
    }


def collect_evidence(answers: AssessmentAnswers) -> dict[str, Evidence]:
    evidence = {}
    for skill in CAPABILITIES:
        cases = [(key, item) for key, item in SAMPLES.items() if item.skill == skill]
        results = [
            answers.samples[key] == item.answer
            for key, item in cases if answers.samples.get(key) is not None
        ]
        evidence[skill] = Evidence(len(cases), len(results), sum(results), answers.behavior.get(skill))
    return evidence


def _explain_primary(label: str, primary: Evidence) -> tuple[str, str]:
    """Nie myl braku odpowiedzi z błędną odpowiedzią albo z zaleceniem zatrudnienia."""
    if not primary.attempted:
        return "explore", f"{label}: ten obszar nie był jeszcze sprawdzany. To pomysł do wypróbowania."
    counts = f"{label}: poprawne odpowiedzi: {primary.correct}/{primary.attempted}; dostępne próby: {primary.total}."
    if not primary.correct:
        return "practice", f"{counts} To okazja, by przećwiczyć ten obszar."
    return "sample", f"{counts} To ćwiczenie pozwala zastosować ten sam rodzaj pracy."


def _practice_options(profile: Profile, evidence: dict[str, Evidence]) -> list[dict]:
    ranked = []
    for exercise in EXERCISES:
        if profile.sector not in ("all", exercise.area):
            continue
        if exercise.minutes > profile.minutes or (exercise.onsite and not profile.onsite):
            continue
        title, action, required = DUTIES[exercise.id]
        primary = evidence[required[0]]
        requirements = [dict(evidence[key].public(key), primary=index == 0) for index, key in enumerate(required)]
        confirmed = [row["label"] for row in requirements if row["support"] == "supported"]
        pending = [row["label"] for row in requirements if row["support"] != "supported"]
        style_match = [
            STYLE[i][1 if exercise.style[i] < 2 else 2]
            for i, value in enumerate(profile.style)
            if value is not None and abs(value - exercise.style[i]) <= 1 and exercise.style[i] != 2
        ]
        interests = [TOPICS[key] for key in exercise.topics if key in profile.topics]
        goal_match = profile.goal in exercise.goals
        basis, primary_note = _explain_primary(requirements[0]["label"], primary)
        reasons = [primary_note]
        if interests:
            reasons.append("Wspólne z Twoimi zainteresowaniami: " + ", ".join(interests) + ".")
        if goal_match:
            reasons.append("Ćwiczenie odpowiada wybranemu przez Ciebie celowi.")
        # Najpierw odpowiadające próbom ćwiczenia, potem powtórki i tematy do eksploracji.
        # Dzielenie przez rozmiar banku nie faworyzuje obszarów z większą liczbą zadań.
        # Dalsze remisy rozstrzygają preferencje, czas i stały identyfikator ćwiczenia.
        rank = (
            {"sample": 0, "practice": 1, "explore": 2}[basis],
            -int(primary.support == "supported"),
            -(primary.correct / primary.total if primary.total else 0),
            -len(confirmed) / len(required), -len(interests), -int(goal_match), -len(style_match),
            exercise.minutes, exercise.id,
        )
        ranked.append((rank, {
            "id": exercise.id, "title": title, "area": SECTORS[exercise.area],
            "action": action, "minutes": exercise.minutes, "onsite": exercise.onsite,
            "confirmed": confirmed, "pending": pending, "primary_supported": primary.support == "supported",
            "interests": interests, "style": style_match, "goal": goal_match,
            "trial": exercise.next_step, "success": exercise.success,
            "basis": basis, "reasons": reasons, "requirements": requirements,
        }))
    return [item for _, item in sorted(ranked, key=lambda pair: pair[0])]


def evaluate_assessment(profile: Profile, answers: AssessmentAnswers) -> dict:
    evidence = collect_evidence(answers)
    # Stała kolejność katalogu; zmiana samoopisu nie sortuje umiejętności inaczej.
    skill_rows = [dict(result.public(key), behavior=result.behavior) for key, result in evidence.items()]
    attempted = sum(row.attempted for row in evidence.values())
    total = len(SAMPLES)
    duties = _practice_options(profile, evidence) if attempted else []
    if not attempted:
        note = "Nie ma jeszcze odpowiedzi na próby. Rozwiąż jedną, aby zobaczyć ćwiczenia. Samoopis nie wystarcza."
    elif not duties:
        note = "Odpowiedzi są uwzględnione, ale w wybranym obszarze, czasie i trybie nie ma ćwiczeń."
    else:
        note = "Kolejność ćwiczeń wynika z odpowiedzi na próby. Przy podobnym wyniku liczą się Twoje preferencje. Samoopis nie jest dowodem."
    review = []
    for key, sample in SAMPLES.items():
        choice = answers.samples.get(key)
        if choice is not None:
            review.append({
                "id": key, "skill": sample.skill, "question": sample.question, "choice": sample.choices[choice],
                "correct": choice == sample.answer, "explanation": sample.explanation,
            })
    return {
        "skills": skill_rows, "duties": duties, "review": review,
        "attempted": attempted, "total_samples": total,
        "coverage": attempted / total if total else 0.0, "evidence_note": f"{note} {REPORT_LIMIT}",
        "bank_version": BANK_VERSION, "method_version": METHOD_VERSION,
    }
