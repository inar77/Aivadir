"""Public, stateless learning API for the Aivadir web app."""
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from static_compression import PublicStaticFiles
from pydantic import BaseModel, Field
from bounded_record import BoundedRecord

from api_privacy import PrivacyMiddleware, validation_error
from api_contract import (Problem, InputIssue, InvalidInput, WRITE_ERRORS,
                          AssessmentQuestionnaireDoc, AssessmentReportDoc)
from casebook import router as casebook_router
from experiments import router as experiments_router
from assessment import AssessmentRequest, evaluate_assessment, questionnaire
from revision_pin import AssessmentRevisionConflict
from assessment_catalog import DUTIES
from catalog import BY_ID, STYLE, TOPICS, GOALS, SKILLS, SECTORS
from engine import Profile, suggest
from development import DevelopmentReport, IneligibleFocus, evaluate_development
from career_exploration import CareerExplorationReport, explore_careers
from custom_tasks import CustomBoard, CustomMatchRequest, CustomMatchReport, match_custom_tasks
from learning_progress import LearningProgressRequest, LearningProgressReport, learning_progress
from study_week import StudyWeekRequest, StudyWeekReport, study_week
from planner import IsoDay, Journal, PlanSummaryRequest, summarize
from journal_v3 import RestoreV3Request, RestoreV3Response, restore_v3
from practice_lab import (EXERCISES, PracticeAnswer, PracticeCatalog, PracticePrompt, PracticeFeedback,
                          practice_catalog, practice_prompt, practice_feedback, practice_version)
from practice_review import PracticeIllustratedFeedback, illustrated_feedback

BASE = Path(__file__).resolve().parent
app = FastAPI(
    title="Aivadir",
    version="1.1.0",
    description=("Dobrowolne ćwiczenia i plan własnego rozwoju. Wynik objaśnia odpowiedzi "
                 "na krótkie zadania. To nie jest narzędzie do rekrutacji ani przydzielania ludzi do ról. "
                 "API nie zakłada kont i nie przechowuje przesłanych planów ani odpowiedzi."),
)
app.include_router(casebook_router)
app.include_router(experiments_router)
app.add_middleware(PrivacyMiddleware)
app.add_exception_handler(RequestValidationError, validation_error)


async def revision_conflict(_request, _error):
    return JSONResponse({"code": "assessment_revision_mismatch",
                         "detail": "Zestaw prób się zmienił. Zachowaj szkic bez oceny i rozpocznij nową próbę."},
                        status_code=409)


app.add_exception_handler(AssessmentRevisionConflict, revision_conflict)
app.mount("/static", PublicStaticFiles(directory=BASE / "static"), name="static")


class RevisionConflict(BaseModel):
    code: Literal["assessment_revision_mismatch"]
    detail: str


ASSESSMENT_ERRORS = {**WRITE_ERRORS, 409: {"model": RevisionConflict,
    "description": "Podana wersja banku lub metody nie jest już obsługiwana; nie obliczono wyniku."}}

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


@app.get("/api/assessment", response_model=None, tags=["Ćwiczenia"], summary="Pytania i krótkie zadania",
         responses={200: {"model": AssessmentQuestionnaireDoc, "description": "Publiczny zestaw i rewizje, bez klucza odpowiedzi."}})
def assessment_questions():
    return questionnaire()


@app.post("/api/assessment", response_model=None, tags=["Ćwiczenia"], summary="Omówienie wykonanych zadań",
          responses={200: {"model": AssessmentReportDoc, "description": "Opis prób i dobrowolne ćwiczenia, bez oceny osób."}, **ASSESSMENT_ERRORS})
def assessment_result(request: AssessmentRequest):
    return evaluate_assessment(request.profile, request.answers)


@app.post("/api/development", response_model=DevelopmentReport, tags=["Mój rozwój"],
          summary="Propozycje dobrowolnych zadań i kolejnych kroków", responses=ASSESSMENT_ERRORS)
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
          summary="Przykłady kierunków pracy i powiązanych ćwiczeń", responses=ASSESSMENT_ERRORS)
def career_exploration(request: AssessmentRequest):
    """Pozwala samodzielnie poznać wszystkie kierunki, bez oceny przydatności do zawodu."""
    return explore_careers(request.profile, request.answers)


@app.post("/api/learning-progress", response_model=LearningProgressReport, tags=["Mój rozwój"],
          summary="Porównanie liczników dwóch dobrowolnie wybranych zapisów", responses=WRITE_ERRORS)
def learning_progress_report(request: LearningProgressRequest):
    """Przyjmuje zagregowane liczniki, nie dziennik, profil lub surowe odpowiedzi."""
    return learning_progress(request)


@app.post("/api/custom/match", response_model=CustomMatchReport, tags=["Moje zadania"],
          summary="Porównanie własnych zadań z wynikami prób i warunkami nauki", responses=ASSESSMENT_ERRORS)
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
def plan_summary(journal: Journal | PlanSummaryRequest, today: IsoDay):
    return summarize(journal, today)


@app.post("/api/study-week", response_model=StudyWeekReport, tags=["Mój plan"],
          summary="Przymiarka wybranych ćwiczeń do czasu w tym tygodniu", responses=WRITE_ERRORS)
def study_week_preview(request: StudyWeekRequest):
    """Proponuje sesje dla wybranych zadań, nigdy nie zapisuje ich w planie."""
    return study_week(request)


@app.post("/api/plan/restore", response_model_exclude_unset=True, tags=["Mój plan"],
          summary="Sprawdzenie kopii planu bez jej zapisywania", responses=WRITE_ERRORS)
def restore_plan(journal: Journal) -> Journal:
    return journal


@app.post("/api/plan/restore-v3", response_model=RestoreV3Response, tags=["Mój plan"],
          summary="Sprawdzenie kopii planu i rewizji aktywnego szkicu", responses=WRITE_ERRORS)
def restore_plan_v3(request: RestoreV3Request) -> RestoreV3Response:
    return restore_v3(request)


class Answer(BoundedRecord):
    choice: int = Field(ge=0, le=2)


@app.post("/api/tasks/{key}/check", tags=["Ćwiczenia"], summary="Sprawdzenie odpowiedzi na ćwiczenie",
          responses={**WRITE_ERRORS, 404: {"model": Problem, "description": "Nieznane zadanie."}})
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
         summary="Katalog samodzielnych, dobrowolnych ćwiczeń", responses={422: WRITE_ERRORS[422]})
def practice_list(edition: int = Query(default=1, ge=1, le=2,
                                           description="1: practice-v1 (historyczna); 2: practice-v2 (nowe krótkie ćwiczenia).")):
    return practice_catalog(edition)


@app.get("/api/practice/{id}", response_model=PracticePrompt, tags=["Laboratorium"],
         summary="Dane wybranego wariantu ćwiczenia", responses=PRACTICE_ERRORS)
def practice_detail(id: str, variant: int = Query(default=0, ge=0, le=2),
                    edition: int = Query(default=1, ge=1, le=2,
                                           description="1: practice-v1 (historyczna); 2: practice-v2 (nowe krótkie ćwiczenia).")):
    if id not in EXERCISES:
        raise HTTPException(404, "Brak takiego ćwiczenia.")
    return practice_prompt(id, variant, edition)


@app.post("/api/practice/{id}/check", response_model=PracticeIllustratedFeedback | PracticeFeedback, tags=["Laboratorium"],
          summary="Wyjaśnienie odpowiedzi bez zapisywania wyniku",
          responses={**WRITE_ERRORS, **PRACTICE_ERRORS,
                     409: {"model": Problem, "description": "Odpowiedź pochodzi z innej edycji ćwiczenia."}})
def practice_check(id: str, answer: PracticeAnswer, request: Request,
                   edition: int = Query(default=1, ge=1, le=2,
                                           description="1: practice-v1 (historyczna); 2: practice-v2 (nowe krótkie ćwiczenia)."),
                   review: Literal["0", "1"] | None = Query(default=None, description="1 dodaje wersjonowane omówienie obrazowe po ocenie; bez parametru lub z 0: oryginalny format.")):
    # Opt-in callers must make an unambiguous edition and review choice. Old
    # requests without the new parameter preserve their original semantics.
    if review is not None and (len(request.query_params.getlist("review")) != 1 or
                               len(request.query_params.getlist("edition")) > 1):
        raise RequestValidationError([{"loc": ("query",), "type": "value_error"}])
    if answer.version != practice_version(edition):
        raise HTTPException(409, "Ta wersja odpowiedzi nie pasuje do edycji ćwiczenia.")
    if id not in EXERCISES:
        raise HTTPException(404, "Brak takiego ćwiczenia.")
    feedback = practice_feedback(id, answer, edition)
    return illustrated_feedback(id, answer, edition, feedback) if review == "1" else feedback


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=3000, access_log=False)
