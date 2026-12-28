"""Fit a learner's explicitly selected catalog tasks into their own day budgets.

Up to eight indivisible exercises and seven dates: exact bounded subset DP
avoids greedy packing errors. Nothing here persists deadlines, allocates staff,
reads profiles, or marks tasks done. No date means no deadline, not zero time.
"""
from datetime import date
from typing import Annotated, Literal

from bounded_record import BoundedRecord
from pydantic import AfterValidator, Field, model_validator

from assessment_catalog import DUTIES
from catalog import BY_ID

# The algorithm's hard limits do not silently grow along with the catalog.
MAX_TASKS = 8
MAX_DAYS = 7
MAX_MINUTES = 480
_ORDER = {id: i for i, id in enumerate(BY_ID)}
VERSION = "study-week.v1"


def _real_day(value: str) -> str:
    date.fromisoformat(value)  # includes valid leap years and rejects year 0000
    return value


# Date-only strings are unambiguous: never coerce Unix timestamps or times.
LocalDay = Annotated[str, Field(min_length=10, max_length=10,
                               pattern=r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$"), AfterValidator(_real_day)]
TaskId = Annotated[str, Field(min_length=1, max_length=32)]
Minutes = Annotated[int, Field(ge=0, le=MAX_MINUTES)]
Reason = Literal["before_window", "onsite_unavailable", "no_minutes", "short_day", "capacity_taken"]


class _Record(BoundedRecord):
    pass


class WeekEntry(_Record):
    id: TaskId
    done: bool
    due: LocalDay | None
    duty: bool = False  # use the same authored title as in the learner's plan


class DayBudget(_Record):
    date: LocalDay
    minutes: Minutes
    onsite: bool = False  # no unconfirmed access to a physical practice station


class StudyWeekRequest(_Record):
    entries: list[WeekEntry] = Field(max_length=MAX_TASKS)
    days: list[DayBudget] = Field(min_length=1, max_length=MAX_DAYS)

    @model_validator(mode="after")
    def check_window(self):
        ids = {x.id for x in self.entries}
        if len(ids) != len(self.entries) or ids - BY_ID.keys():
            raise ValueError("Wybierz różne ćwiczenia z katalogu.")
        dates = {date.fromisoformat(x.date) for x in self.days}
        if len(dates) != len(self.days) or (max(dates) - min(dates)).days >= MAX_DAYS:
            raise ValueError("Wybierz różne daty w jednym siedmiodniowym oknie.")
        return self


class TaskSlot(_Record):
    id: str
    title: str
    minutes: int = Field(gt=0)
    onsite: bool
    due: LocalDay | None


class ScheduledDay(DayBudget):
    used_minutes: Minutes
    free_minutes: Minutes
    tasks: list[TaskSlot]


class Unscheduled(TaskSlot):
    reason: Reason
    detail: str
    best_day: LocalDay | None
    extra_minutes: int | None = Field(ge=1)
    related_ids: list[str]


class WeekSummary(_Record):
    selected: int
    completed: int
    scheduled: int
    unscheduled: int
    available_minutes: int
    scheduled_minutes: int
    free_minutes: int


class StudyWeekReport(_Record):
    version: Literal["study-week.v1"]
    days: list[ScheduledDay]
    conflicts: list[Unscheduled]
    completed_ids: list[str]
    summary: WeekSummary
    note: str


NOTE = ("To propozycja, nie zapis w planie. Mieści najwięcej całych ćwiczeń w podanych limitach; "
        "przy remisie pierwszeństwo mają bliższe terminy, potem kolejność katalogu. "
        "Termin obejmuje cały wskazany dzień.")


def _slot(entry: WeekEntry) -> TaskSlot:
    task = BY_ID[entry.id]
    return TaskSlot(id=task.id, title=DUTIES[task.id][0] if entry.duty else task.title,
                    minutes=task.minutes, onsite=task.onsite, due=entry.due)


def _solve(jobs: list[TaskSlot], days: list[DayBudget]) -> tuple[int, ...]:
    """For each completed subset retain its earliest lexicographic assignment.

    Earlier days are closed at each DP step; future feasibility depends only
    on the subset already placed. Thus discarding later equivalent placements
    cannot eliminate a feasible schedule. Complexity O(D*N*3^N), memory
    O(N*2^N), N<=8, D<=7. An unassigned job gets the sentinel day len(days).
    """
    n = len(jobs)
    cost = [0] * (1 << n)
    for mask in range(1, len(cost)):
        low = mask & -mask
        cost[mask] = cost[mask ^ low] + jobs[low.bit_length() - 1].minutes

    states = {0: (len(days),) * n}
    for day_index, day in enumerate(days):
        if not day.minutes:
            continue
        compatible = sum(1 << i for i, task in enumerate(jobs)
                         if (task.due is None or day.date <= task.due)
                         and (not task.onsite or day.onsite) and task.minutes <= day.minutes)
        if not compatible:
            continue
        final = dict(states)  # option to leave some or all of this day unused
        for used, old in states.items():
            remaining = compatible & ~used
            subset = remaining
            while subset:
                if cost[subset] <= day.minutes:
                    new = used | subset
                    placement = tuple(day_index if subset & (1 << i) else value
                                      for i, value in enumerate(old))
                    if new not in final or placement < final[new]:
                        final[new] = placement
                subset = (subset - 1) & remaining
        states = final

    # Optimize count first, then inclusion in deadline/catalog order. For this
    # specific subset its chosen vector places higher-priority jobs earlier.
    def objective(mask: int) -> tuple[int, tuple[bool, ...]]:
        return mask.bit_count(), tuple(bool(mask & (1 << i)) for i in range(n))

    return states[max(states, key=objective)]


def _explain(task: TaskSlot, days: list[ScheduledDay]) -> Unscheduled:
    due_days = [day for day in days if task.due is None or day.date <= task.due]
    possible_days = [day for day in due_days if not task.onsite or day.onsite]
    day = min(possible_days, key=lambda x: (max(0, task.minutes - x.free_minutes), x.date),
              default=None)
    extra = task.minutes - day.free_minutes if day is not None else None
    # A chosen maximal-count schedule cannot leave any eligible unassigned
    # exercise that would fit completely in an eligible day's *free* space.
    if not due_days:
        reason, detail = "before_window", "Termin wypada przed pierwszym z wybranych dni."
    elif day is None:
        reason = "onsite_unavailable"
        detail = ("Do terminu nie wskazano dnia z dostępem do stanowiska." if task.due is not None
                  else "W wybranych dniach nie wskazano dostępu do stanowiska.")
    elif all(x.minutes == 0 for x in possible_days):
        reason, detail = "no_minutes", "W dniach dostępnych dla tego ćwiczenia podano 0 minut."
    elif all(x.minutes < task.minutes for x in possible_days):
        reason, detail = "short_day", f"Ćwiczenie zajmuje {task.minutes} min. Żaden odpowiedni dzień nie ma tak długiej sesji."
    else:
        reason, detail = "capacity_taken", "W tej propozycji dostępny czas zajmują pozostałe wybrane ćwiczenia."
    return Unscheduled(
        **task.model_dump(), reason=reason, detail=detail,
        best_day=day.date if day else None, extra_minutes=extra,
        related_ids=[x.id for x in day.tasks] if day is not None else [],
    )


def study_week(request: StudyWeekRequest) -> StudyWeekReport:
    """Produce a suggestion for these selections only; all state is per call."""
    selected = sorted(request.entries, key=lambda e: (e.due is None, e.due or "", _ORDER[e.id]))
    completed = [e.id for e in selected if e.done]
    jobs = [_slot(e) for e in selected if not e.done]
    days = sorted(request.days, key=lambda day: day.date)
    placement = _solve(jobs, days)

    timeline = []
    for i, day in enumerate(days):
        tasks = [task for task, index in zip(jobs, placement) if index == i]
        used = sum(task.minutes for task in tasks)
        timeline.append(ScheduledDay(**day.model_dump(), used_minutes=used,
                                     free_minutes=day.minutes - used, tasks=tasks))
    conflicts = [_explain(task, timeline) for task, index in zip(jobs, placement) if index == len(days)]
    available = sum(d.minutes for d in timeline)
    scheduled_minutes = sum(d.used_minutes for d in timeline)
    summary = WeekSummary(
        selected=len(selected), completed=len(completed), scheduled=len(jobs) - len(conflicts),
        unscheduled=len(conflicts), available_minutes=available, scheduled_minutes=scheduled_minutes,
        free_minutes=available - scheduled_minutes,
    )
    return StudyWeekReport(version=VERSION, days=timeline, completed_ids=completed, conflicts=conflicts,
                           summary=summary, note=NOTE)
