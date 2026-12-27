"""Dobrowolne próby rozwojowe w terminalu. Uruchom przez python -m assess_cli."""
from argparse import ArgumentParser
from pathlib import Path

from assessment import AssessmentAnswers, evaluate_assessment
from assessment_catalog import BEHAVIOR_OPTIONS, CAPABILITIES, SAMPLES
from catalog import GOALS, SECTORS, SKILLS, STYLE, TOPICS
from engine import Profile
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


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--save", type=Path, help="Zapisz dziennik JSON do nowego pliku.")
    args = parser.parse_args()
    try:
        profile = read_profile()
        answers = read_answers()
        report = evaluate_assessment(profile, answers)
        print_report(report)
        if args.save:
            duties = report["duties"][:3]
            choice = choose("Które ćwiczenie dodać do własnego planu?", [d["title"] for d in duties]) if duties else None
            entries = {duties[choice]["id"]: PlanEntry(duty=True)} if choice is not None else {}
            journal = Journal(version=1, profile=profile, entries=entries, samples={}, assessment=answers)
            with args.save.open("x", encoding="utf-8") as file:
                file.write(journal.model_dump_json(indent=2) + "\n")
            print(f"Zapisano plan do {args.save}")
    except (KeyboardInterrupt, EOFError):
        parser.exit(1, "\nPrzerwano ocenę.\n")
    except OSError as error:
        parser.exit(1, f"\nNie można zapisać planu: {error}\n")


if __name__ == "__main__":
    main()
