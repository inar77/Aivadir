#!/usr/bin/env python3
"""Aivadir: local starter for fictional project data (experiments.v1).

Read the public source JSON downloaded from Laboratory → Projects. Inspect the
sources, or create an empty, version-pinned solution file. Nothing connects to
the web, executes user code, calculates answers, records a result, or overwrites
an existing file. Python 3.8+; standard library only.
"""

import argparse
import json
from pathlib import Path
import re
import sys

VERSION = "experiments.v1"
MAX_SOURCE_BYTES = 1024 * 1024
MAX_SAFE_INTEGER = 2**53 - 1
MAX_TABLES, MAX_COLUMNS, MAX_ROWS = 24, 24, 200
MAX_CELL_TEXT = 4000
PROJECT_ID = re.compile(r"[a-z0-9][a-z0-9-]{0,47}\Z")


class SourceError(ValueError):
    """The selected file is not a supported public project source export."""


def require(condition, message):
    if not condition:
        raise SourceError(message)


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "Powtórzony klucz w JSON.")
        result[key] = value
    return result


def reject_constant(_value):
    raise SourceError("NaN i Infinity nie są wartościami dozwolonymi w JSON.")


def is_text(value, maximum, nonempty=False):
    if type(value) is not str:
        return False
    try:
        # JavaScript String.length counts UTF-16 code units. Invalid Unicode
        # surrogates cannot be rendered safely as a UTF-8 source export.
        length = len(value.encode("utf-16-le")) // 2
    except UnicodeError:
        return False
    return length <= maximum and (not nonempty or bool(value.strip()))


def valid_cell(value):
    return (value is None or type(value) is bool or
            (type(value) is int and -MAX_SAFE_INTEGER <= value <= MAX_SAFE_INTEGER) or
            is_text(value, MAX_CELL_TEXT))


def validate_sources(document):
    """Check only the public source shape; never infer or score solutions.

    Return the original document unchanged, including exact types and text.
    Structural validity is not authenticity or confirmation of a server ID.
    """
    require(type(document) is dict and set(document) == {"version", "project_id", "sources"},
            "Oczekiwano wyłącznie version, project_id i sources z pobranych danych.")
    require(document["version"] == VERSION, "Nieobsługiwana wersja danych projektu.")
    identity = document["project_id"]
    require(type(identity) is str and PROJECT_ID.fullmatch(identity), "Nieprawidłowy identyfikator projektu.")
    tables = document["sources"]
    require(type(tables) is list and 1 <= len(tables) <= MAX_TABLES, "Nieprawidłowa liczba tabel źródłowych.")
    for table in tables:
        require(type(table) is dict and set(table) == {"title", "columns", "rows"},
                "Tabela ma zawierać tylko title, columns i rows.")
        require(is_text(table["title"], 200, True), "Nieprawidłowy tytuł tabeli.")
        columns, rows = table["columns"], table["rows"]
        require(type(columns) is list and 1 <= len(columns) <= MAX_COLUMNS and
                all(is_text(name, MAX_CELL_TEXT, True) for name in columns),
                "Nieprawidłowe kolumny tabeli.")
        require(type(rows) is list and 1 <= len(rows) <= MAX_ROWS, "Nieprawidłowa liczba wierszy tabeli.")
        for row in rows:
            require(type(row) is list and len(row) == len(columns), "Wiersz nie odpowiada kolumnom tabeli.")
            require(all(valid_cell(value) for value in row), "Nieobsługiwany typ lub zakres wartości źródłowej.")
    return document


def load_sources(path):
    """Load exactly one explicitly selected UTF-8 source file; no other reads."""
    source = Path(path)
    require(source.is_file(), "Wskaż istniejący zwykły plik danych JSON.")
    with source.open("rb") as file:
        payload = file.read(MAX_SOURCE_BYTES + 1)
    require(len(payload) <= MAX_SOURCE_BYTES, "Plik danych przekracza 1 MiB.")
    try:
        document = json.loads(payload.decode("utf-8-sig"), object_pairs_hook=unique_object,
                              parse_constant=reject_constant)
    except SourceError:
        raise
    except (UnicodeError, ValueError, RecursionError):
        raise SourceError("Plik nie jest poprawnym JSON UTF-8.") from None
    return validate_sources(document)


def empty_solution(document):
    """Create the exact manual-import envelope; values intentionally empty."""
    document = validate_sources(document)
    return {"version": document["version"], "project_id": document["project_id"], "values": {}}


def new_solution(source, destination):
    """Use exclusive-create mode; never overwrite an existing destination."""
    answer = empty_solution(load_sources(source))
    with Path(destination).open("x", encoding="utf-8", newline="\n") as file:
        json.dump(answer, file, ensure_ascii=False, indent=2)
        file.write("\n")


def literal(value):
    # JSON notation deliberately leaves 0, false, null, "" and "...\n"
    # distinct. Escape Unicode formatting controls in terminal output only.
    encoded = json.dumps(value, ensure_ascii=False)
    return "".join("\\u%04x" % ord(char) if char in "\u061c\u200e\u200f\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069" else char
                   for char in encoded)


def cell_type(value):
    return "null" if value is None else {bool: "bool", int: "int", str: "str"}[type(value)]


def inspect_sources(document):
    """Return source rows and their types as display text, not an algorithm."""
    document = validate_sources(document)
    lines = [f"Projekt: {document['project_id']} · {document['version']}",
             'Typy: int = liczba całkowita; bool = true/false; str = tekst; null = brak wartości.',
             'Tekst ma cudzysłów; "" to pusty tekst, \\n to znak nowego wiersza.']
    for table in document["sources"]:
        lines.append("")
        lines.append(f"{literal(table['title'])} ({len(table['rows'])} wierszy × {len(table['columns'])} kolumn)")
        lines.append(" | ".join(literal(name) for name in table["columns"]))
        kinds = ["/".join(dict.fromkeys(cell_type(row[i]) for row in table["rows"]))
                 for i in range(len(table["columns"]))]
        lines.append(" | ".join(kinds))
        for row in table["rows"]:
            lines.append(" | ".join(literal(value) for value in row))
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Aivadir: samodzielny start pracy z fikcyjnym projektem. Bez klucza odpowiedzi i internetu.")
    commands = parser.add_subparsers(dest="command", required=True)
    inspect = commands.add_parser("inspect", help="Pokaż jawne tabele i typy z pobranego JSON.")
    inspect.add_argument("source", type=Path, help="Pobrany plik danych źródłowych.")
    create = commands.add_parser("new-solution", help="Utwórz pusty, zgodny z importem plik rozwiązania (bez nadpisywania).")
    create.add_argument("source", type=Path, help="Ten sam pobrany plik danych źródłowych.")
    create.add_argument("destination", type=Path, help="Nowy plik JSON rozwiązania.")
    args = parser.parse_args(argv)
    # Windows terminals differ in encoding; if a character cannot be drawn,
    # an escape is safer than changing the file contents or losing a value.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="backslashreplace")
    try:
        if args.command == "inspect":
            print(inspect_sources(load_sources(args.source)))
        else:
            new_solution(args.source, args.destination)
            print("Utworzono pusty plik rozwiązania. Uzupełnij values własnymi wynikami zgodnie z polami tego projektu.")
    except FileExistsError:
        print("Plik docelowy już istnieje. Nie został nadpisany; wybierz inną nazwę.", file=sys.stderr)
        return 2
    except SourceError as error:
        print(f"Nieprawidłowe dane: {error}", file=sys.stderr)
        return 2
    except OSError:
        # Do not echo arbitrary private path names or file contents in errors.
        print("Nie udało się odczytać danych lub utworzyć pliku. Sprawdź nazwę i uprawnienia.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
