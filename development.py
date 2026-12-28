"""Explainable suggestions for voluntary learning within an individual's profile.

This layer describes the submitted fictional practice answers. It makes no
personality, hiring, suitability or real-world competence determination.
Existing assessment and practice results are not recalculated or mutated.
"""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from assessment import BANK_VERSION, AssessmentAnswers, Evidence, collect_evidence
from assessment_catalog import CAPABILITIES, DUTIES, SAMPLES
from catalog import BY_ID, EXERCISES, GOALS, SECTORS, SKILLS, STYLE, TOPICS, Exercise
from engine import Profile

DEVELOPMENT_VERSION = "development.v1"
Category = Literal["strength", "develop", "explore"]


class IneligibleFocus(ValueError):
    """The selected task is not among the current eligible options."""


DIRECTIONS = {
    "diagnosis": "Analiza procesów",
    "precision": "Kontrola jakości",
    "planning": "Koordynacja operacyjna",
    "handover": "Dokumentacja i komunikacja techniczna",
    "systems": "Myślenie systemowe",
}
CATEGORY_LABELS = {
    "strength": "Oprzyj rozwój na wyniku prób",
    "develop": "Rozwiń ten obszar",
    "explore": "Poznaj nieznany obszar",
}
# Independent actions and evidence of completion for stages 1 and 3. Stage 2
# uses the existing exercise's practical deliverable and success criterion.
# All steps use fictional cases; they do not operate real equipment.
# Three steps may be done in separate sessions, not necessarily in one sitting.
_STAGE_DETAILS = {
    "line": (
        "Porównaj każdy z trzech czasów cyklu w zadaniu z normą i zaznacz największe odchylenie.",
        "Tabela trzech odchyleń w sekundach i wskazana pozycja; bez wnioskowania o przyczynie z samej różnicy.",
        "Zmień dwa czasy w swojej fikcyjnej tabeli i ponownie wybierz etap do obserwacji.",
        "Druga tabela, poprawnie policzone różnice, jedna hipoteza oraz informacja potrzebna do jej sprawdzenia.",
    ),
    "quality": (
        "Zapisz dolną i górną granicę tolerancji z zadania. Porównaj z nimi trzy podane próbki.",
        "Obie granice oraz status każdej próbki z uwzględnieniem wartości granicznych.",
        "Przygotuj drugą fikcyjną partię: jedna wartość poniżej granicy, jedna na granicy i jedna powyżej.",
        "Trzy poprawnie oznaczone przypadki, obliczona odchyłka obu przekroczeń i wpis do karty kontroli.",
    ),
    "bench": (
        "Przelicz z listy części zapotrzebowanie dwóch makiet i porównaj je z dostępną liczbą.",
        "Lista braków z liczbą sztuk dla każdej pozycji.",
        "W symulacji zmień liczbę zestawów i stan dwóch części. Zaktualizuj listę kompletacji.",
        "Nowe zapotrzebowanie i braki policzone dla wszystkich pozycji; osoba korzystająca z listy może je zweryfikować.",
    ),
    "solar": (
        "Porównaj równoczesne odczyty obu sekcji PV. Zapisz różnice mocy dla każdej godziny.",
        "Tabela różnic w kW z godziną największej różnicy.",
        "Zmień jeden fikcyjny odczyt i sprawdź, czy zmieniła się godzina największej różnicy.",
        "Zaktualizowany wykres i krótka notatka oddzielająca obserwację od dwóch możliwych wyjaśnień.",
    ),
    "ev": (
        "Dla każdej godziny odejmij pobór budynku od produkcji PV i policz niedobór dla auta.",
        "Trzy bilanse z jednostkami oraz wskazany wariant wymagający najmniej energii z sieci.",
        "W jednym fikcyjnym przedziale zwiększ pobór budynku i przelicz plan.",
        "Nowe zestawienie z energią z PV i z sieci; obie wartości są nieujemne i pokrywają łączne zapotrzebowanie.",
    ),
    "stock": (
        "Policz oczekiwany stan zapasów po przyjęciu i wydaniu oraz porównaj ze spisem.",
        "Liczba oczekiwana, liczba ze spisu i rozbieżność ze znakiem.",
        "Dodaj do fikcyjnego arkusza jeden ruch magazynowy i zrób powtórne obliczenia.",
        "Zaktualizowany stan dla wszystkich zmienionych pozycji i wskazanie tych wymagających ponownego liczenia.",
    ),
    "brief": (
        "Wypisz z fikcyjnego dziennika zadania zamknięte i otwarte. Oddziel ustalenia od hipotez.",
        "Dwie listy oraz osoba odpowiedzialna i termin każdej otwartej sprawy, o ile są znane.",
        "Zmień status jednej sprawy w dzienniku i przeprowadź drugą krótką odprawę w symulacji.",
        "Odbiorca może odtworzyć nowy stan, kolejny krok, odpowiedzialność i termin bez zgadywania.",
    ),
    "guide": (
        "Wypisz trzy kroki z tabeli zadania i zaznacz, gdzie pojawia się potwierdzenie zapisu.",
        "Trzy uporządkowane kroki z obserwowalnym potwierdzeniem zakończenia.",
        "Zmień fikcyjny stan końcowy (np. brak numeru wpisu) i uzupełnij instrukcję o obsługę wyjątku.",
        "Instrukcja zawiera przypadek zwykły, przypadek wyjątku i sposób sprawdzenia wyniku obu.",
    ),
}


class PublicModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class DevelopmentSuggestion(PublicModel):
    id: str
    title: str
    direction: str
    area: str
    minutes: int = Field(ge=1)
    onsite: bool
    category: Category
    category_label: str
    reason: str
    skill_id: str
    skill_label: str
    correct: int = Field(ge=0)
    attempted: int = Field(ge=0)
    total: int = Field(ge=0)
    action: str
    success: str
    preferences: list[str]
    evidence_note: str


class DevelopmentStage(PublicModel):
    number: int = Field(ge=1, le=3)
    title: str
    task_id: str
    action: str
    success: str


class DevelopmentReport(PublicModel):
    method_version: Literal["development.v1"]
    bank_version: str
    attempted: int = Field(ge=0)
    total_samples: int = Field(ge=0)
    coverage: float = Field(ge=0, le=1)
    note: str
    suggestions: list[DevelopmentSuggestion]
    path: list[DevelopmentStage] = Field(max_length=3)
    focus_id: str | None


def _category(result: Evidence) -> Category:
    if result.support == "supported":
        return "strength"
    return "develop" if result.attempted else "explore"


def _evidence_note(key: str, keys: tuple[str, ...], evidence: dict[str, Evidence]) -> str:
    label = CAPABILITIES[key].label
    primary = evidence[key]

    def numbers(row: Evidence) -> str:
        if not row.attempted:
            return f"wykonane próby: 0 z {row.total}"
        return (f"trafne odpowiedzi: {row.correct} z {row.attempted}; "
                f"wykonane próby: {row.attempted} z {row.total}")

    if not primary.attempted:
        advice = "Możesz poznać ten obszar. Brak odpowiedzi nie jest wynikiem."
    elif primary.correct == primary.attempted:
        advice = ("Pozostałe próby nie były oceniane." if primary.attempted < primary.total
                  else "Sprawdź tę metodę w nowym przykładzie.")
    elif primary.correct:
        advice = "Wróć do błędnych odpowiedzi i porównaj je z danymi w zadaniu."
    else:
        advice = "Przejdź ponownie przez jeden z wykonanych przykładów."

    base = f"{label} ({numbers(primary)}). {advice}"
    other = [f"{CAPABILITIES[k].label} ({numbers(evidence[k])})" for k in keys[1:]]
    if other:
        base += " Dodatkowo: " + "; ".join(other) + "."
    return base


def _preferences(profile: Profile, task: Exercise) -> tuple[list[str], tuple[int, int, int]]:
    interests = [TOPICS[key] for key in task.topics if key in profile.topics]
    goal = profile.goal != "explore" and profile.goal in task.goals
    style = [
        STYLE[i][1 if task.style[i] < 2 else 2]
        for i, value in enumerate(profile.style)
        if value is not None and task.style[i] != 2 and abs(value - task.style[i]) <= 1
    ]
    preferences = []
    if interests:
        preferences.append("Wybrane zainteresowania: " + ", ".join(interests))
    if goal:
        preferences.append("Wybrany cel: " + GOALS[profile.goal])
    if style:
        preferences.append("Zadeklarowana forma pracy: " + ", ".join(style))
    return preferences, (len(interests), int(goal), len(style))


def _exploration_declarations(profile: Profile, task: Exercise, primary_key: str,
                              evidence: Evidence) -> tuple[list[str], tuple[int, float]]:
    """Only explicit self-description, only for options with an unknown primary.

    Independence may break ties among unexplored tasks. These levels are not
    verified by the system and never become observations or strengths.
    """
    independent = [
        SKILLS[key] for key in task.needs if profile.skills[key] in (2, 3)
    ]
    needs_help = [
        SKILLS[key] for key in task.needs if profile.skills[key] in (0, 1)
    ]
    declarations = []
    if independent:
        declarations.append("Samoopis (nie wynik próby) — deklarowana samodzielność: " + ", ".join(independent))
    if needs_help:
        declarations.append("Samoopis (nie wynik próby) — zadania z pomocą lub na początku nauki: " + ", ".join(needs_help))
    if evidence.behavior is not None:
        label = CAPABILITIES[primary_key].label
        if evidence.behavior >= 2:
            declarations.append(f"Samoopis (nie wynik próby) — deklarowana samodzielność: {label}")
        else:
            declarations.append(f"Samoopis (nie wynik próby) — deklarowana potrzeba wsparcia: {label}")
    return declarations, (int(evidence.behavior in (2, 3)), len(independent) / len(task.needs))


def _path(task_id: str) -> list[DevelopmentStage]:
    task = BY_ID[task_id]
    prepare, prepare_check, transfer, transfer_check = _STAGE_DETAILS[task_id]
    return [
        DevelopmentStage(number=1, title="Poznaj metodę", task_id=task_id, action=prepare, success=prepare_check),
        DevelopmentStage(number=2, title="Wykonaj zadanie praktyczne", task_id=task_id,
                         action=task.next_step, success=task.success),
        DevelopmentStage(number=3, title="Zastosuj w nowym przykładzie", task_id=task_id,
                         action=transfer, success=transfer_check),
    ]


def evaluate_development(profile: Profile, answers: AssessmentAnswers, focus_id: str | None = None) -> dict:
    """Return options for one learner; never make a decision about that person.

    Full results from the small bank support a 'strength' learning direction;
    incomplete or unsuccessful practice encourages development; absent results
    remain exploratory. Individual self-report is never treated as evidence.
    Explicit declarations can break ties only among exploratory suggestions.
    The learner may select any currently available task for a concrete path.
    """
    evidence = collect_evidence(answers)
    attempted = sum(row.attempted for row in evidence.values())
    ranked = []
    for task in EXERCISES:
        if profile.sector not in ("all", task.area) or task.minutes > profile.minutes or (task.onsite and not profile.onsite):
            continue
        title, _, required = DUTIES[task.id]
        primary_key = required[0]
        primary = evidence[primary_key]
        category = _category(primary)
        basis = _evidence_note(primary_key, required, evidence)
        preferences, pref_counts = _preferences(profile, task)
        declaration_counts = (0, 0.0)
        if category == "explore":
            declarations, declaration_counts = _exploration_declarations(profile, task, primary_key, primary)
            preferences.extend(declarations)
        # Sort learning options, never people. No weighted personality or
        # readiness score. Within equally supported options use preferences.
        rank = (
            {"strength": 0, "develop": 1, "explore": 2}[category],
            -(primary.correct / primary.total if primary.total else 0),
            -sum(evidence[k].support == "supported" for k in required) / len(required),
            *(-value for value in pref_counts),
            *(-value for value in declaration_counts),
            task.minutes, task.id,
        )
        ranked.append((rank, DevelopmentSuggestion(
            id=task.id, title=title, direction=DIRECTIONS[primary_key],
            area=SECTORS[task.area], minutes=task.minutes, onsite=task.onsite,
            category=category, category_label=CATEGORY_LABELS[category],
            reason=basis, evidence_note=basis, skill_id=primary_key,
            skill_label=CAPABILITIES[primary_key].label,
            correct=primary.correct, attempted=primary.attempted, total=primary.total,
            action=task.next_step, success=task.success, preferences=preferences,
        )))
    suggestions = [suggestion for _, suggestion in sorted(ranked, key=lambda pair: pair[0])]
    if focus_id is not None:
        if not isinstance(focus_id, str) or not any(item.id == focus_id for item in suggestions):
            raise IneligibleFocus("Wybrana ścieżka nie jest dostępna przy obecnych filtrach.")
        focus = focus_id
    else:
        focus = suggestions[0].id if suggestions else None
    if not suggestions:
        note = "Żadne z obecnych zadań nie mieści się w wybranym obszarze, dostępnym czasie i trybie. Możesz zmienić filtry."
    elif not attempted:
        note = "Nie ma odpowiedzi na próby. To propozycje eksploracji według wybranych preferencji i dostępności, nie ocena predyspozycji."
    else:
        note = ("Kolejność zadań korzysta z wyników krótkich prób; przy podobnych podstawach liczą się Twoje preferencje. "
                "Samoopis nie jest dowodem.")
    note += (" Samoopis może pomóc wybrać obszar do eksploracji, lecz nie potwierdza wyników. "
             "Ścieżka jest propozycją trzech oddzielnych kroków; wybór należy do Ciebie. "
             "Krótkie fikcyjne próby nie mierzą osobowości ani przydatności do pracy.")
    return DevelopmentReport(
        method_version=DEVELOPMENT_VERSION, bank_version=BANK_VERSION, attempted=attempted,
        total_samples=len(SAMPLES), coverage=attempted / len(SAMPLES) if SAMPLES else 0.0,
        note=note, suggestions=suggestions, path=_path(focus) if focus else [], focus_id=focus,
    ).model_dump()
