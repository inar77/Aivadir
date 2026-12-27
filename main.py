"""API bez kont i bez trwałego przechowywania profili."""
from datetime import date
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from assessment import AssessmentRequest, evaluate_assessment, questionnaire
from assessment_catalog import DUTIES
from catalog import BY_ID, STYLE, TOPICS, GOALS, SKILLS, SECTORS
from engine import Profile, suggest
from planner import IsoDay, Journal, summarize

BASE = Path(__file__).resolve().parent
app = FastAPI(title="Kierunek", version="1.0")
app.mount("/static", StaticFiles(directory=BASE / "static"), name="static")


@app.middleware("http")
async def privacy(request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    if request.url.path == "/":
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; style-src 'self' 'unsafe-inline'; object-src 'none'; base-uri 'none'")
    return response


@app.get("/")
def home():
    return FileResponse(BASE / "static/index.html")


@app.get("/api/catalog")
def catalog():
    return dict(style=STYLE, topics=TOPICS, skills=SKILLS, goals=GOALS, sectors=SECTORS,
                tasks={k: dict(title=i.title, minutes=i.minutes, onsite=i.onsite,
                               next_step=i.next_step, success=i.success,
                               duty=DUTIES[k][0], action=DUTIES[k][1]) for k, i in BY_ID.items()})


@app.get("/api/assessment")
def assessment_questions():
    return questionnaire()


@app.post("/api/assessment")
def assessment_result(request: AssessmentRequest):
    return evaluate_assessment(request.profile, request.answers)


@app.post("/api/suggest")
def suggestions(profile: Profile):
    return suggest(profile)


@app.post("/api/plan/summary")
def plan_summary(journal: Journal, today: IsoDay):
    return summarize(journal, today)


@app.post("/api/plan/restore", response_model_exclude_unset=True)
def restore_plan(journal: Journal) -> Journal:
    return journal


class Answer(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    choice: int = Field(ge=0, le=2)


@app.post("/api/tasks/{key}/check")
def check(key: str, answer: Answer):
    item = BY_ID.get(key)
    if not item:
        raise HTTPException(404, "Brak takiego zadania")
    return dict(correct=answer.choice == item.answer, explanation=item.why)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=3000, access_log=False)
