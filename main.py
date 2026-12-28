"""Public, stateless learning API for the Aivadir web app."""
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from api_privacy import PrivacyMiddleware, validation_error
from assessment import AssessmentRequest, evaluate_assessment, questionnaire
from assessment_catalog import DUTIES
from catalog import BY_ID, STYLE, TOPICS, GOALS, SKILLS, SECTORS
from engine import Profile, suggest
from development import DevelopmentReport, IneligibleFocus, evaluate_development
from career_exploration import CareerExplorationReport, explore_careers
from custom_tasks import CustomBoard, CustomMatchRequest, CustomMatchReport, match_custom_tasks
from planner import IsoDay, Journal, summarize
from practice_lab import (EXERCISES, PracticeAnswer, PracticeCatalog, PracticePrompt, PracticeFeedback,
                          practice_catalog, practice_prompt, practice_feedback)

BASE = Path(__file__).resolve().parent
app = FastAPI(
    title="Aivadir",
    version="1.1.0",
    description=("Dobrowolne ćwiczenia i plan własnego rozwoju. Wynik objaśnia odpowiedzi "
                 "na krótkie zadania. To nie jest narzędzie do rekrutacji ani przydzielania ludzi do ról. "
                 "API nie zakłada kont i nie przechowuje przesłanych planów ani odpowiedzi."),
)
app.add_middleware(PrivacyMiddleware)
app.add_exception_handler(RequestValidationError, validation_error)
app.mount("/static", StaticFiles(directory=BASE / "static"), name="static")


class Problem(BaseModel):
    detail: str


class InputIssue(BaseModel):
    loc: list[Literal["body", "query", "path", "header", "cookie", "request"]]
    type: Literal["validation_error"]
    msg: str


class InvalidInput(BaseModel):
    detail: list[InputIssue]


WRITE_ERRORS = {
    413: {"model": Problem, "description": "Treść żądania przekracza 512 KiB."},
    422: {"model": InvalidInput, "description": "Błędne dane. Odpowiedź nie powtarza przesłanych wartości ani nazw pól."},
}


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(BASE / "static/index.html")


@app.get("/api/health", tags=["Status"], summary="Czy API odpowiada?")
def health():
    """Sprawdza tylko dostępność aplikacji, bez danych użytkownika."""
    return {"status": "ok"}


@app.get("/api/catalog", tags=["Ćwiczenia"], summary="Katalog ćwiczeń i dostępnych ustawień")
def catalog():
    return dict(style=STYLE, topics=TOPICS, skills=SKILLS, goals=GOALS, sectors=SECTORS,
                tasks={k: dict(title=i.title, minutes=i.minutes, onsite=i.onsite,
                               next_step=i.next_step, success=i.success,
                               duty=DUTIES[k][0], action=DUTIES[k][1]) for k, i in BY_ID.items()})


@app.get("/api/assessment", tags=["Ćwiczenia"], summary="Pytania i krótkie zadania")
def assessment_questions():
    return questionnaire()


@app.post("/api/assessment", tags=["Ćwiczenia"], summary="Omówienie wykonanych zadań", responses=WRITE_ERRORS)
def assessment_result(request: AssessmentRequest):
    return evaluate_assessment(request.profile, request.answers)


@app.post("/api/development", response_model=DevelopmentReport, tags=["Mój rozwój"],
          summary="Propozycje dobrowolnych zadań i kolejnych kroków", responses=WRITE_ERRORS)
def development(request: AssessmentRequest,
                focus_id: str | None = Query(default=None, min_length=1, max_length=32,
                                             description="Identyfikator wybranego dostępnego zadania")):
    """Opisuje odpowiedzi na próby i proponuje działania, bez klasyfikowania osób."""
    try:
        return evaluate_development(request.profile, request.answers, focus_id=focus_id)
    except IneligibleFocus:
        # Never echo an arbitrary query value, including an unknown task ID.
        raise HTTPException(422, detail=[{"loc": ["query"], "type": "validation_error",
                                         "msg": "Wybrane zadanie nie jest dostępne."}]) from None


@app.post("/api/career-exploration", response_model=CareerExplorationReport, tags=["Mój rozwój"],
          summary="Przykłady kierunków pracy i powiązanych ćwiczeń", responses=WRITE_ERRORS)
def career_exploration(request: AssessmentRequest):
    """Pozwala samodzielnie poznać wszystkie kierunki, bez oceny przydatności do zawodu."""
    return explore_careers(request.profile, request.answers)


@app.post("/api/custom/match", response_model=CustomMatchReport, tags=["Moje zadania"],
          summary="Porównanie własnych zadań z wynikami prób i warunkami nauki", responses=WRITE_ERRORS)
def custom_match(request: CustomMatchRequest):
    """Zwraca wyjaśnienia do zadań użytkownika; nie zapisuje danych i nie przydziela ról."""
    return match_custom_tasks(request)


@app.post("/api/custom/restore", response_model=CustomBoard, tags=["Moje zadania"],
          summary="Sprawdzenie kopii własnych zadań bez zapisywania", responses=WRITE_ERRORS)
def custom_restore(board: CustomBoard) -> CustomBoard:
    """Waliduje jawnie przesłaną kopię zadań, bez kont, profilu lub historii w kopii."""
    return board


@app.post("/api/suggest", tags=["Ćwiczenia"], summary="Propozycje ćwiczeń", responses=WRITE_ERRORS)
def suggestions(profile: Profile):
    return suggest(profile)


@app.post("/api/plan/summary", tags=["Mój plan"], summary="Podsumowanie planu na dany dzień", responses=WRITE_ERRORS)
def plan_summary(journal: Journal, today: IsoDay):
    return summarize(journal, today)


@app.post("/api/plan/restore", response_model_exclude_unset=True, tags=["Mój plan"],
          summary="Sprawdzenie kopii planu bez jej zapisywania", responses=WRITE_ERRORS)
def restore_plan(journal: Journal) -> Journal:
    return journal


class Answer(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    choice: int = Field(ge=0, le=2)


@app.post("/api/tasks/{key}/check", tags=["Ćwiczenia"], summary="Sprawdzenie odpowiedzi na ćwiczenie", responses=WRITE_ERRORS)
def check(key: str, answer: Answer):
    item = BY_ID.get(key)
    if not item:
        raise HTTPException(404, "Brak takiego zadania")
    return dict(correct=answer.choice == item.answer, explanation=item.why)


PRACTICE_ERRORS = {
    404: {"model": Problem, "description": "Nieznane ćwiczenie."},
    422: WRITE_ERRORS[422],
}


@app.get("/api/practice", response_model=PracticeCatalog, tags=["Laboratorium"],
         summary="Katalog samodzielnych, dobrowolnych ćwiczeń")
def practice_list():
    return practice_catalog()


@app.get("/api/practice/{id}", response_model=PracticePrompt, tags=["Laboratorium"],
         summary="Dane wybranego wariantu ćwiczenia", responses=PRACTICE_ERRORS)
def practice_detail(id: str, variant: int = Query(default=0, ge=0, le=2)):
    if id not in EXERCISES:
        raise HTTPException(404, "Brak takiego ćwiczenia.")
    return practice_prompt(id, variant)


@app.post("/api/practice/{id}/check", response_model=PracticeFeedback, tags=["Laboratorium"],
          summary="Wyjaśnienie odpowiedzi bez zapisywania wyniku", responses={**WRITE_ERRORS, **PRACTICE_ERRORS})
def practice_check(id: str, answer: PracticeAnswer):
    if id not in EXERCISES:
        raise HTTPException(404, "Brak takiego ćwiczenia.")
    return practice_feedback(id, answer)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=3000, access_log=False)
