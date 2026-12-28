"""Explore examples of work, not the suitability of people for employment.

Every learner sees the same seven directions in the same authored order.
Evidence describes only their answers to fictional samples. Interest, style
and self-description remain distinct from that evidence and never affect
which directions are shown. The server stores neither profiles nor choices.
"""
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from assessment import BANK_VERSION, AssessmentAnswers, Evidence, collect_evidence
from assessment_catalog import BEHAVIOR_OPTIONS, CAPABILITIES, DUTIES
from catalog import BY_ID, GOALS, STYLE, TOPICS
from engine import Profile

CAREER_VERSION = "career.v1"
SkillId = Literal["diagnosis", "precision", "planning", "handover", "systems"]
Support = Literal["supported", "partial", "review", "missing"]


@dataclass(frozen=True)
class Direction:
    id: str
    title: str
    roles: tuple[str, ...]
    summary: str
    activities: tuple[str, ...]
    skills: tuple[SkillId, ...]
    topics: tuple[str, ...]
    exercises: tuple[str, ...]


# This bounded teaching catalog is not an occupational standard. The domains
# describe examples we can actually practise here, not all role requirements.
# Related tasks intentionally recur where two types of work overlap.
DIRECTIONS = (
    Direction(
        "process-analysis", "Analiza procesów i diagnostyka",
        ("Asystent inżyniera procesu", "Technik utrzymania ruchu"),
        "Praca z zapisami procesu: odnajdowanie odchyleń i przygotowanie hipotez do sprawdzenia.",
        ("Porównywanie czasów etapów z wartościami odniesienia",
         "Wskazywanie, od czego zacząć obserwację procesu",
         "Dokumentowanie obserwacji bez zgadywania przyczyny"),
        ("diagnosis", "systems"), ("robots", "data"), ("line",),
    ),
    Direction(
        "quality-control", "Kontrola jakości i pomiary",
        ("Kontroler jakości", "Technik pomiarów jakościowych"),
        "Praca z wymaganiami, wartościami granicznymi i kartami kontroli.",
        ("Odczytywanie tolerancji i porównywanie pomiarów",
         "Zapisywanie odchyleń z jednostkami i identyfikatorem próbki",
         "Wyodrębnianie zestawów wymagających ponownego sprawdzenia"),
        ("precision", "planning"), ("quality", "data"), ("quality", "bench"),
    ),
    Direction(
        "production-preparation", "Przygotowanie produkcji i montażu",
        ("Pracownik przygotowania produkcji", "Monter podzespołów"),
        "Przygotowanie zestawów materiałów i uporządkowanie stanowiska przed rozpoczęciem zadania.",
        ("Kompletowanie elementów według listy",
         "Porównywanie zapotrzebowania z dostępnymi częściami",
         "Przygotowanie czytelnej karty kontroli zestawu"),
        ("planning", "precision"), ("robots", "quality", "supply"), ("bench", "quality"),
    ),
    Direction(
        "energy-monitoring", "Monitoring energii i OZE",
        ("Analityk danych energetycznych", "Pracownik monitoringu instalacji OZE"),
        "Analizowanie zapisów produkcji i poboru energii zamiast obsługi urządzeń pod napięciem.",
        ("Porównywanie równoczesnych odczytów sekcji PV",
         "Sporządzanie bilansu wykorzystania energii",
         "Wskazywanie nietypowych odczytów i pytań do dalszej analizy"),
        ("systems", "diagnosis", "planning"), ("energy", "data"), ("solar", "ev"),
    ),
    Direction(
        "logistics-operations", "Logistyka i ewidencja zapasów",
        ("Pracownik ewidencji magazynowej", "Asystent logistyki"),
        "Praca z zapisami przyjęć i wydań, stanem oczekiwanym oraz rzeczywistą liczbą części.",
        ("Porównywanie dat i zapisów ruchów magazynowych",
         "Obliczanie rozbieżności stanów",
         "Planowanie ponownego liczenia przed korektą ewidencji"),
        ("planning", "precision"), ("supply", "data"), ("stock",),
    ),
    Direction(
        "technical-documentation", "Dokumentacja i wsparcie techniczne",
        ("Asystent dokumentacji technicznej", "Autor instrukcji technicznych"),
        "Przekształcanie informacji technicznych w zrozumiałe instrukcje i notatki.",
        ("Porządkowanie kroków według przebiegu czynności",
         "Opisywanie obserwowalnych kryteriów zakończenia",
         "Sprawdzanie instrukcji i przekazywanie otwartych spraw"),
        ("handover", "precision", "planning"), ("teaching", "quality", "data"), ("guide", "brief"),
    ),
    Direction(
        "shift-coordination", "Koordynacja pracy i przekazanie zmiany",
        ("Asystent koordynatora produkcji", "Koordynator zmiany"),
        "Porządkowanie otwartych spraw, stanów materiałowych, odpowiedzialności i terminów.",
        ("Zbieranie potwierdzonych i niepotwierdzonych informacji",
         "Przekazywanie zespołowi zadania wraz z terminem",
         "Wskazywanie czynności, które wymagają dalszej weryfikacji"),
        ("handover", "planning", "precision"), ("supply", "teaching"), ("brief", "stock"),
    ),
)


class _Record(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class CareerSkillEvidence(_Record):
    id: SkillId
    label: str
    primary: bool
    attempted: int = Field(ge=0)
    correct: int = Field(ge=0)
    total: int = Field(ge=0)
    support: Support


class CareerExercise(_Record):
    id: str
    title: str
    eligible: bool
    blockers: list[str] = Field(max_length=3)
    minutes: int = Field(ge=1)
    onsite: bool
    action: str
    success: str


class CareerPath(_Record):
    id: str
    title: str
    roles: list[str]
    summary: str
    activities: list[str]
    skills: list[CareerSkillEvidence]
    evidence_note: str
    interests: list[str]
    preferences: list[str]
    exercises: list[CareerExercise]
    next_step: str


class CareerExplorationReport(_Record):
    version: Literal["career.v1"]
    bank_version: str
    note: str
    paths: list[CareerPath]


def _exercise(profile: Profile, id: str) -> CareerExercise:
    task = BY_ID[id]
    blockers = []
    if profile.sector not in ("all", task.area):
        blockers.append("Inny obszar pracy")
    if task.minutes > profile.minutes:
        blockers.append("Za mało dostępnego czasu")
    if task.onsite and not profile.onsite:
        blockers.append("Wymaga pracy na miejscu")
    return CareerExercise(
        id=task.id, title=DUTIES[task.id][0], eligible=not blockers, blockers=blockers,
        minutes=task.minutes, onsite=task.onsite, action=task.next_step, success=task.success,
    )


def _skill_rows(direction: Direction, evidence: dict[str, Evidence]) -> list[CareerSkillEvidence]:
    return [
        CareerSkillEvidence(
            id=key, label=CAPABILITIES[key].label, primary=index == 0,
            attempted=evidence[key].attempted, correct=evidence[key].correct,
            total=evidence[key].total, support=evidence[key].support,
        )
        for index, key in enumerate(direction.skills)
    ]


def _evidence_note(rows: list[CareerSkillEvidence]) -> str:
    if not any(row.attempted for row in rows):
        return "Brak odpowiedzi w powiązanych obszarach. Nie oznacza braku umiejętności; tę ścieżkę nadal możesz poznawać."
    if all(row.support == "supported" for row in rows):
        return ("W każdym z powiązanych obszarów wszystkie dostępne próby rozwiązano poprawnie. "
                "Są to wyniki tych konkretnych ćwiczeń, nie potwierdzenie kompetencji zawodowych.")
    return ("Są wyniki w powiązanych obszarach. Czytaj je osobno: próby niewykonane nie są błędami. "
            "Trafne odpowiedzi nie potwierdzają przydatności do zawodu.")


def _preferences(profile: Profile, direction: Direction, evidence: dict[str, Evidence]) -> list[str]:
    # Only explicit and bounded declarations. Neither these preferences nor
    # their number constitutes a quality, capability or eligibility judgement.
    preferences = []
    if profile.goal != "explore":
        preferences.append("Twój zadeklarowany cel: " + GOALS[profile.goal])
    for index, value in enumerate(profile.style):
        if value is not None:
            question, left, right = STYLE[index]
            selected = "Obie formy" if value == 2 else left if value < 2 else right
            preferences.append(f"Deklarowany sposób pracy: {question} {selected}")
    for key in direction.skills:
        value = evidence[key].behavior
        if value is not None:
            preferences.append(f"Samoopis (nie wynik próby) — {CAPABILITIES[key].label}: {BEHAVIOR_OPTIONS[value]}")
    return preferences


def _next_step(exercises: list[CareerExercise]) -> str:
    first = next((exercise for exercise in exercises if exercise.eligible), None)
    if first is None:
        return ("Możesz poznać opis tej pracy; obecnie żadne z ćwiczeń nie mieści się w wybranych warunkach. "
                "Zmieniaj ustawienia tylko wtedy, gdy rzeczywiście odpowiadają Twojej dostępności.")
    return f"Jeśli chcesz poznać ten rodzaj pracy, możesz zacząć od zadania „{first.title}” i porównać swój rezultat z kryterium."


def explore_careers(profile: Profile, answers: AssessmentAnswers) -> dict:
    """Expose work examples, not predicted occupational suitability.

    No branch of the algorithm may remove, rank or endorse a career direction
    on the basis of results, identity, self-description or availability.
    Only individual *exercises* carry availability blockers from user settings.
    """
    evidence = collect_evidence(answers)
    paths = []
    for direction in DIRECTIONS:
        rows = _skill_rows(direction, evidence)
        exercises = [_exercise(profile, id) for id in direction.exercises]
        paths.append(CareerPath(
            id=direction.id, title=direction.title, roles=list(direction.roles),
            summary=direction.summary, activities=list(direction.activities), skills=rows,
            evidence_note=_evidence_note(rows),
            interests=[TOPICS[topic] for topic in direction.topics if topic in profile.topics],
            preferences=_preferences(profile, direction, evidence),
            exercises=exercises, next_step=_next_step(exercises),
        ))
    return CareerExplorationReport(
        version=CAREER_VERSION, bank_version=BANK_VERSION, paths=paths,
        note=("To przykładowe rodzaje pracy, a nie rekomendacja zatrudnienia ani test osobowości. "
              "Każdy widzi te same kierunki w tej samej kolejności. Powiązane obszary opisują dostępne ćwiczenia, "
              "nie pełne wymagania stanowisk. Samoopis i zainteresowania nie są dowodem umiejętności. "
              "Możesz wybrać dowolny kierunek, niezależnie od odpowiedzi. Ograniczenia czasu, obszaru pracy "
              "i trybu dotyczą wyłącznie wykonalności ćwiczeń, nie wyboru zawodu."),
    ).model_dump()
