"""Ocena z próbek pracy oraz dobór obowiązków do dostępności i preferencji."""
from dataclasses import asdict, dataclass
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator

from assessment_catalog import BEHAVIOR_OPTIONS, CAPABILITIES, DUTIES, SAMPLES
from catalog import EXERCISES, SECTORS, STYLE, TOPICS
from engine import Profile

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


class AssessmentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    profile: Profile
    answers: AssessmentAnswers


@dataclass(frozen=True)
class Evidence:
    attempted: int
    correct: int
    behavior: int | None

    @property
    def support(self) -> str:
        if self.attempted == 2 and self.correct == 2:
            return "supported"
        if self.correct:
            return "partial"
        if self.attempted:
            return "review"
        return "missing"


def questionnaire() -> dict:
    """Przed wykonaniem próby API udostępnia tylko pytania i warianty."""
    return {
        "behavior_options": BEHAVIOR_OPTIONS,
        "capabilities": {key: asdict(value) for key, value in CAPABILITIES.items()},
        "samples": {key: value.public() for key, value in SAMPLES.items()},
    }


def collect_evidence(answers: AssessmentAnswers) -> dict[str, Evidence]:
    evidence = {}
    for skill in CAPABILITIES:
        cases = [
            answers.samples[key] == item.answer
            for key, item in SAMPLES.items()
            if item.skill == skill and answers.samples.get(key) is not None
        ]
        evidence[skill] = Evidence(len(cases), sum(cases), answers.behavior.get(skill))
    return evidence


def evaluate_assessment(profile: Profile, answers: AssessmentAnswers) -> dict:
    evidence = collect_evidence(answers)
    skill_rows = [{
        "id": key, "label": CAPABILITIES[key].label,
        "attempted": result.attempted, "correct": result.correct,
        "behavior": result.behavior, "support": result.support,
    } for key, result in evidence.items()]
    skill_rows.sort(key=lambda row: (
        -row["correct"], row["attempted"],
        -(row["behavior"] if row["behavior"] is not None else -1),
    ))

    duties = []
    for exercise in EXERCISES:
        if profile.sector not in ("all", exercise.area):
            continue
        if exercise.minutes > profile.minutes or exercise.onsite and not profile.onsite:
            continue
        title, action, required = DUTIES[exercise.id]
        primary = evidence[required[0]]
        confirmed = [CAPABILITIES[key].label for key in required if evidence[key].support == "supported"]
        pending = [CAPABILITIES[key].label for key in required if evidence[key].support != "supported"]
        style_pairs = [
            (index, value) for index, value in enumerate(profile.style) if value is not None
        ]
        style_match = [
            STYLE[i][1 if exercise.style[i] < 2 else 2]
            for i, value in style_pairs
            if abs(value - exercise.style[i]) <= 1 and exercise.style[i] != 2
        ]
        interests = [TOPICS[key] for key in exercise.topics if key in profile.topics]
        goal_match = profile.goal in exercise.goals
        # Dowody z próbki pracy mają pierwszeństwo. Preferencje rozstrzygają podobne wyniki.
        rank = (
            -int(primary.support == "supported"), -len(confirmed),
            -primary.correct, primary.attempted,
            -len(interests), -int(goal_match), -len(style_match),
            -(primary.behavior if primary.behavior is not None else -1),
            exercise.minutes, exercise.id,
        )
        duties.append((rank, {
            "id": exercise.id, "title": title, "area": SECTORS[exercise.area],
            "action": action, "minutes": exercise.minutes, "onsite": exercise.onsite,
            "confirmed": confirmed, "pending": pending, "primary_supported": primary.support == "supported",
            "interests": interests, "style": style_match, "goal": goal_match,
            "trial": exercise.next_step, "success": exercise.success,
        }))

    review = []
    for key, sample in SAMPLES.items():
        choice = answers.samples.get(key)
        if choice is not None:
            review.append({
                "id": key, "question": sample.question, "choice": sample.choices[choice],
                "correct": choice == sample.answer, "explanation": sample.explanation,
            })

    return {
        "skills": skill_rows,
        "duties": [item for _, item in sorted(duties, key=lambda pair: pair[0])],
        "review": review,
        "attempted": sum(result.attempted for result in evidence.values()),
        "total_samples": len(SAMPLES),
    }
