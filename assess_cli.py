"""Dobrowolne próby rozwojowe w terminalu. Uruchom przez python -m assess_cli."""
from argparse import ArgumentParser
import os
from pathlib import Path

from assessment import AssessmentAnswers, BANK_VERSION, METHOD_VERSION, evaluate_assessment
from assessment_catalog import BEHAVIOR_OPTIONS, CAPABILITIES, SAMPLES
from catalog import GOALS, SECTORS, SKILLS, STYLE, TOPICS
from engine import Profile
from history import AttemptHistory
from journal_seal import sealed_revision
from journal_v3 import DraftAnswers, ENCODING, LocalDraft, LocalJournalV3, classify_draft
from planner import Journal, PlanEntry


def choose(prompt: str, options: list[str]) -> int | None:
    print(f"\n{prompt}")
    for index, option in enumerate(options, start=1):
        print(f"  {index}. {option}")
    while True:
        response = input("Numer odpowiedzi albo Enter, aby pominąć: ").strip()
        if response == "":
            return None
        if response.isascii() and len(response) <= 2 and response.isdigit():
            value = int(response)
            if 1 <= value <= len(options):
                return value - 1
        print("Wybierz numer z listy.")


def choose_key(prompt: str, options: dict[str, str], default: str) -> str:
    index = choose(prompt, list(options.values()))
    return default if index is None else list(options)[index]


def read_profile() -> Profile:
    sector = choose_key("Wybierz branżę", SECTORS, "all")
    goal = choose_key("Co chcesz rozwinąć?", GOALS, "explore")
    interest = choose_key("Która dziedzina interesuje Cię najbardziej?", TOPICS, "")
    durations = [15, 30, 45, 60]
    time = choose("Ile masz czasu na jedno ćwiczenie?", [f"{n} min" for n in durations])
    onsite = choose("Czy możesz pracować na miejscu?", ["Tak", "Nie"]) == 0
    styles = []
    for question, left, right in STYLE:
        selection = choose(question, [left, "Obie formy", right])
        styles.append(None if selection is None else selection * 2)
    return Profile(skills=dict.fromkeys(SKILLS), topics=[interest] if interest else [],
                   goal=goal, sector=sector, minutes=45 if time is None else durations[time],
                   onsite=onsite, style=styles)


def read_answers() -> AssessmentAnswers:
    behavior = {
        key: choose(f"{item.question}\n{item.behavior}", BEHAVIOR_OPTIONS)
        for key, item in CAPABILITIES.items()
    }
    answers = {}
    for key, item in SAMPLES.items():
        print(f"\n{CAPABILITIES[item.skill].label}\n{item.prompt}")
        for row in (item.columns, *item.rows):
            print("  " + " | ".join(row))
        answers[key] = choose(item.question, list(item.choices))
    return AssessmentAnswers(behavior=behavior, samples=answers)


def print_report(report: dict) -> None:
    print(f"\nWyniki · {report['attempted']} z {report['total_samples']} prób")
    print(report["evidence_note"])
    for item in report["skills"]:
        result = f"{item['correct']} / {item['attempted']}" if item["attempted"] else "brak próby"
        print(f"  {item['label']}: {result}; dostępne: {item['total']}")
    print("\nĆwiczenia do samodzielnego wyboru")
    if not report["duties"]:
        print("  Brak ćwiczeń do pokazania.")
    for duty in report["duties"][:3]:
        print(f"\n{duty['title']} · {duty['minutes']} min")
        print(f"  {duty['action']}")
        if duty["confirmed"]:
            print("  Wszystkie próby w obszarze poprawne: " + ", ".join(duty["confirmed"]))
        if duty["pending"]:
            print("  Do sprawdzenia: " + ", ".join(duty["pending"]))
        for reason in duty["reasons"]:
            print(f"  {reason}")
        print(f"  Ćwiczenie do wypróbowania: {duty['trial']}")
        print(f"  Kryterium: {duty['success']}")


def _private_create(filename: str, flags: int) -> int:
    # Native exclusive creation from mode 'x'; restrict POSIX permissions even
    # under a permissive umask. Windows additionally relies on directory ACLs.
    return os.open(filename, flags, 0o600)


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    outputs = parser.add_mutually_exclusive_group()
    outputs.add_argument("--save", type=Path, help=(
        "Zapisz dotychczasowy plik v1 (w WWW odzyskasz plan, bez wznowienia odpowiedzi)."))
    outputs.add_argument("--save-v3", type=Path, metavar="PLIK", help=(
        "Zapisz plik v3 do wznowienia odpowiedzi w WWW. Plik nie jest szyfrowany."))
    args = parser.parse_args()
    target = args.save_v3 or args.save
    revision: tuple[str, str] | None = None
    if args.save_v3:
        if args.save_v3.exists():
            parser.exit(1, "Plik już istnieje. Wybierz nową nazwę.\n")
        if not sealed_revision():
            parser.exit(1, "Nie potwierdzono wersji prób. Nie rozpoczęto zapisu v3.\n")
        # Only answers collected AFTER this point may be assigned these versions.
        revision = (BANK_VERSION, METHOD_VERSION)
    try:
        profile = read_profile()
        answers = read_answers()
        report = evaluate_assessment(profile, answers)
        print_report(report)
        if target:
            duties = report["duties"][:3]
            choice = choose("Które ćwiczenie dodać do własnego planu?", [d["title"] for d in duties]) if duties else None
            entries = {duties[choice]["id"]: PlanEntry(duty=True)} if choice is not None else {}
            if revision is not None:
                draft = LocalDraft(encoding=ENCODING, bank_version=revision[0],
                                   method_version=revision[1], answers=DraftAnswers(**answers.model_dump()),
                                   saved_snapshot_id=None)
                assessed = (report.get("bank_version"), report.get("method_version"))
                if assessed != revision or classify_draft(draft) != "ready":
                    parser.exit(1, "Nie można potwierdzić wersji tych odpowiedzi. Nie zapisano pliku.\n")
                journal = LocalJournalV3(
                    version=3, profile=profile, entries=entries, samples={}, assessment_draft=draft,
                    history=AttemptHistory(version=1, attempts=[], active_attempt_id=None), detached_drafts=[])
            else:
                journal = Journal(version=1, profile=profile, entries=entries, samples={}, assessment=answers)
            # Prepare the validated document before creating its destination.
            document = journal.model_dump_json(indent=2) + "\n"
            with open(target, "x", encoding="utf-8", opener=_private_create if args.save_v3 else None) as file:
                file.write(document)
            print(f"Zapisano plan do {target}")
            if args.save_v3:
                print("Plik zawiera profil i własne odpowiedzi; nie jest szyfrowany. Historia pozostaje pusta do świadomego zapisania próby w aplikacji.")
    except (KeyboardInterrupt, EOFError):
        parser.exit(1, "\nPrzerwano ocenę.\n")
    except OSError as error:
        parser.exit(1, f"\nNie można zapisać planu: {error}\n")


if __name__ == "__main__":
    main()
