"""One reproducible local verification command; no network, writes only requested artifacts.

Exit code is non-zero when a selected check fails or times out. All failures are
reported, not silently skipped. Browser checks use synthetic data.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time
from dataclasses import asdict, dataclass

ROOT = Path(__file__).resolve().parents[1]
BROWSER_CHECKS = (
    "browser_flow.py", "practice_browser.py", "development_browser.py",
    "visual_map_browser.py", "custom_browser.py", "workspace_browser.py",
    "cross_segment_browser.py", "segments_capture.py", "theme_browser.py", "navigation_browser.py",
    "worksheet_browser.py", "overnight_workspace_browser.py", "casebook_browser.py", "progress_browser.py",
    "career_compare_browser.py", "board_movement_browser.py", "study_week_browser.py",
    "journal_browser.py", "revision_client_browser.py", "casebook_workbench_browser.py", "map_refinement_browser.py", "plan_tools_browser.py",
    "workspace_states_browser.py", "casebook_feedback_browser.py", "visual_polish_browser.py",
    "learner_journey_browser.py", "cli_journal_browser.py", "import_tools_lock_browser.py", "studio_accessibility_browser.py", "privacy_journey_browser.py", "navigation_history_browser.py", "casebook_edition3_browser.py", "forced_selection_browser.py", "weekly_action_bridge_browser.py", "first_contact_browser.py", "contract_edge_probe.py", "contract_edge_year_probe.py", "local_backup_guard_browser.py", "practice_edition2_browser.py", "plan_print_browser.py", "exercise_illustration_browser.py", "custom_editor_browser.py", "practice_visual_browser.py", "resilience_tabs_browser.py", "experiments_browser.py", "lab_deadline_browser.py", "experiments_result_browser.py", "experiments_final_example_browser.py", "experiment_artifact_import_browser.py", "project_starter_browser.py", "project_starter_import_cross_browser.py", "experiments_direction_browser.py", "experiment_source_diagrams_browser.py",
)
# These scripts discover their checkout from __file__; the others expose --checkout.
NO_CHECKOUT = frozenset({"browser_flow.py", "navigation_browser.py",
                         "overnight_workspace_browser.py", "casebook_browser.py", "progress_browser.py",
                         "career_compare_browser.py", "board_movement_browser.py", "study_week_browser.py",
                         "journal_browser.py", "revision_client_browser.py",
                         "casebook_workbench_browser.py", "map_refinement_browser.py", "plan_tools_browser.py",
                         "workspace_states_browser.py", "casebook_feedback_browser.py", "visual_polish_browser.py",
                         "learner_journey_browser.py", "cli_journal_browser.py", "import_tools_lock_browser.py", "studio_accessibility_browser.py", "privacy_journey_browser.py", "navigation_history_browser.py", "casebook_edition3_browser.py", "forced_selection_browser.py", "weekly_action_bridge_browser.py", "contract_edge_probe.py", "contract_edge_year_probe.py", "local_backup_guard_browser.py", "practice_edition2_browser.py", "plan_print_browser.py", "practice_visual_browser.py", "experiments_browser.py", "lab_deadline_browser.py", "experiments_result_browser.py", "experiment_artifact_import_browser.py", "project_starter_browser.py", "project_starter_import_cross_browser.py", "experiments_direction_browser.py"})


@dataclass
class Result:
    check: str
    exit_code: int
    elapsed_seconds: float
    timed_out: bool = False


def execute(label: str, argv: list[str], timeout: int) -> Result:
    start = time.monotonic()
    print(f"\n=== {label} ===", flush=True)
    try:
        completed = subprocess.run(argv, cwd=ROOT, timeout=timeout, check=False)
        return Result(label, completed.returncode, round(time.monotonic() - start, 2))
    except subprocess.TimeoutExpired:
        print(f"Limit czasu: {timeout} s", file=sys.stderr)
        return Result(label, 124, round(time.monotonic() - start, 2), True)
    except OSError as exc:
        print(f"Nie można uruchomić kontroli: {exc}", file=sys.stderr)
        return Result(label, 127, round(time.monotonic() - start, 2))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser", action="store_true", help="Uruchom również utrzymywane scenariusze Chromium.")
    parser.add_argument("--chromium", help="Ścieżka do lokalnej przeglądarki; domyślnie Playwright.")
    parser.add_argument("--artifacts", type=Path, help="Katalog na syntetyczne zrzuty i raport JSON.")
    parser.add_argument("--browser-timeout", type=int, default=300)
    args = parser.parse_args()
    if args.browser_timeout < 1:
        parser.error("--browser-timeout powinno być dodatnie")
    artifacts = args.artifacts.resolve() if args.artifacts else None
    if args.browser and artifacts is None:
        parser.error("--browser wymaga --artifacts (część testów zapisuje zrzuty)")
    if artifacts:
        artifacts.mkdir(parents=True, exist_ok=True)

    results = [execute("Python: testy jednostkowe i API", [
        sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"
    ], 180)]
    node = shutil.which("node")
    if not node:
        print("Brak Node.js do kontroli składni JavaScript.", file=sys.stderr)
        results.append(Result("JavaScript: brak Node.js", 127, 0))
    else:
        for path in sorted((ROOT / "static").rglob("*.js")):
            results.append(execute("JS: " + str(path.relative_to(ROOT)), [node, "--check", str(path)], 20))
        results.append(execute("JS: jednoznaczne pola pliku planu", [node, "--test", "tests/journal_json_guard.test.cjs", "tests/journal_v3_shape.test.cjs"], 20))
    if args.browser:
        assert artifacts
        for filename in BROWSER_CHECKS:
            path = ROOT / "tests" / filename
            argv = [sys.executable, str(path)]
            if filename not in NO_CHECKOUT:
                argv += ["--checkout", str(ROOT)]
            if args.chromium:
                argv += ["--chromium", args.chromium]
            flag = ("--shots" if filename in {"casebook_browser.py","casebook_workbench_browser.py","casebook_feedback_browser.py","casebook_edition3_browser.py","practice_edition2_browser.py","practice_visual_browser.py","lab_deadline_browser.py","project_starter_browser.py","project_starter_import_cross_browser.py"}
                    else "--evidence" if filename in {"learner_journey_browser.py", "import_tools_lock_browser.py", "privacy_journey_browser.py","weekly_action_bridge_browser.py","plan_print_browser.py","experiments_browser.py","experiments_result_browser.py","experiments_direction_browser.py"}
                    else "--screenshots")
            if filename in {"first_contact_browser.py", "exercise_illustration_browser.py", "experiment_source_diagrams_browser.py"}:
                argv += ["--candidate"]
            if filename in {"lab_deadline_browser.py", "project_starter_browser.py", "project_starter_import_cross_browser.py"}:
                argv += ["--out", str(artifacts / (path.stem + "-result.json"))]
            if filename not in {"contract_edge_probe.py", "contract_edge_year_probe.py"}:
                argv += [flag, str(artifacts / path.stem)]
            results.append(execute("Chromium: " + filename, argv, args.browser_timeout))

    failed = [result.check for result in results if result.exit_code]
    if artifacts:
        with (artifacts / "verification.json").open("w", encoding="utf-8") as file:
            json.dump({"checks": [asdict(r) for r in results], "failed": failed,
                       "browser_requested": args.browser}, file, ensure_ascii=False, indent=2)
    print(f"\n{len(results) - len(failed)}/{len(results)} kroków zakończonych poprawnie.")
    if not args.browser:
        print("Nie uruchomiono testów przeglądarkowych (dodaj --browser).")
    if failed:
        print("Nieudane:", *failed, sep="\n- ")
    return int(bool(failed))


if __name__ == "__main__":
    raise SystemExit(main())
