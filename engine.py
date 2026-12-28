"""Porządkowanie ćwiczeń dla osoby korzystającej z aplikacji."""
from typing import Annotated
from pydantic import Field, model_validator
from bounded_record import BoundedRecord
from catalog import SKILLS, TOPICS, GOALS, SECTORS, STYLE, EXERCISES

Level = Annotated[int, Field(ge=0, le=3)]
Preference = Annotated[int, Field(ge=0, le=4)]


class Profile(BoundedRecord):
    skills: dict[str, Level | None]
    topics: list[str] = Field(max_length=len(TOPICS))
    goal: str
    sector: str
    style: list[Preference | None] = Field(min_length=3, max_length=3)
    minutes: int = Field(ge=1, le=480)
    onsite: bool

    @model_validator(mode="before")
    @classmethod
    def bounded_skills(cls, value):
        if isinstance(value, dict):
            skills = value.get("skills")
            if isinstance(skills, dict) and len(skills) > len(SKILLS):
                raise ValueError("Niepoprawna liczba obszarów umiejętności.")
        return value

    @model_validator(mode="after")
    def check_fields(self):
        if set(self.skills) != set(SKILLS):
            raise ValueError("Niepoprawne pola umiejętności")
        if not set(self.topics) <= TOPICS.keys() or len(set(self.topics)) != len(self.topics):
            raise ValueError("Niepoprawne zainteresowania")
        if self.goal not in GOALS or self.sector not in SECTORS:
            raise ValueError("Nieznany cel lub obszar")
        return self


def evaluate(p, e):
    """Wagi dotyczą wyłącznie kolejności ćwiczeń, nie oceny ludzi."""
    overlap = [TOPICS[k] for k in e.topics if k in p.topics]
    goal_match = p.goal in e.goals
    evidence, strengths, practice, unknown = [], [], [], []
    for key, target in e.needs.items():
        level = p.skills[key]
        if level is None:
            unknown.append(SKILLS[key])
            continue
        evidence.append(min(1, level / target))
        if level >= target:
            strengths.append(SKILLS[key])
        else:
            practice.append(dict(name=SKILLS[key], level=level, target=target))
    dimensions = [(i, abs(value - e.style[i])) for i, value in enumerate(p.style) if value is not None]
    factors = []
    if evidence:
        factors.append((4, sum(evidence) / len(evidence)))
    if p.topics:
        factors.append((3, len(overlap) / len(e.topics)))
    if p.goal != "explore":
        factors.append((2, int(goal_match)))
    if dimensions:
        factors.append((1, 1 - sum(d for _, d in dimensions) / (4 * len(dimensions))))
    weight = sum(w for w, _ in factors)
    relevance = sum(w * value for w, value in factors) / weight if weight else 0
    return relevance, dict(id=e.id, title=e.title, area=SECTORS[e.area], brief=e.brief,
        minutes=e.minutes, onsite=e.onsite, interests=overlap, goal=goal_match,
        strengths=strengths, practice=practice, unknown=unknown,
        style=[STYLE[i][1 if e.style[i] < 2 else 2] for i, d in dimensions if d <= 1 and e.style[i] != 2],
        contrast=[STYLE[i][1 if e.style[i] < 2 else 2] for i, d in dimensions if d >= 3],
        needs={SKILLS[k]: v for k, v in e.needs.items()},
        task=e.task, rows=e.rows, question=e.question, choices=e.choices,
        next_step=e.next_step, success=e.success)


def suggest(p: Profile):
    candidates = []
    excluded = {"time": 0, "site": 0}
    for item in EXERCISES:
        if p.sector not in ("all", item.area):
            continue
        if item.minutes > p.minutes:
            excluded["time"] += 1
        elif item.onsite and not p.onsite:
            excluded["site"] += 1
        else:
            candidates.append(evaluate(p, item))
    candidates.sort(key=lambda pair: (-pair[0], pair[1]["minutes"], pair[1]["id"]))
    return {"items": [item for _, item in candidates], "excluded": excluded}
