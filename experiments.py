"""Voluntary mini-project library, separate from the eight-task personal plan.

The caller selects their own time, learning methods and topics. The server
returns factual constraints in authored order and optionally checks a small
artifact against fictional source material. No user ranking, employment or
personality assessments, automatic assignments, storage or code execution.
"""
from dataclasses import asdict
import hashlib
import json
import re
from types import MappingProxyType
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Path
from pydantic import Field, model_validator

from api_contract import Problem, WRITE_ERRORS
from bounded_record import BoundedRecord
from experiment_content import EXPERIMENTS, ExperimentContent, FieldContent
from history import Revision

VERSION = 'experiments.v1'
Focus = Literal['diagnosis','precision','systems','planning','handover']
Method = Literal['paper','spreadsheet','python']
Kind = Literal['integer','token','boolean','digest']
Cell = int | str | bool | None
Key = Annotated[str, Field(min_length=1,max_length=48,pattern=r'^[a-z0-9][a-z0-9-]*$')]
Token = Annotated[str, Field(min_length=1,max_length=64,pattern=r'^[a-zA-Z0-9][a-zA-Z0-9._-]*$')]
SmallInt = Annotated[int, Field(ge=-1000000,le=1000000)]
ArtifactValue = SmallInt | bool | Token | None
Minutes = Annotated[int, Field(ge=0,le=480)]
Estimate = Annotated[int, Field(ge=15,le=90)]
Blocker = Literal['time','method','focus']
Unknown = Literal['time','method']
State = Literal['missing','match','review']
MAX_FIELDS=32
FOCUS_LABELS = {
    'diagnosis':'Analiza danych i przyczyn',
    'precision':'Dokładność i kontrola informacji',
    'systems':'Procesy i logika techniczna',
    'planning':'Planowanie i zależności',
    'handover':'Dokumentacja i współpraca',
}
METHOD_LABELS={'paper':'Papier / obliczenia ręczne','spreadsheet':'Arkusz kalkulacyjny','python':'Lokalny Python'}
FOCUS_NOTE='Wybierasz temat do samodzielnej nauki, nie profil osobowości ani rolę zawodową. Dane każdego projektu są fikcyjne; czas jest orientacyjną długością samodzielnej pracy.'
FIT_NOTE='Zgodność dotyczy tylko jawnie podanych warunków. Brak danych nie jest niedopasowaniem. Pusty wybór obszarów oznacza brak filtra. Nie jest to ranking ludzi ani rekomendacja zatrudnienia.'
DETAIL_NOTE='Wytwórz własny niewielki artefakt z dostarczonych danych. Możesz użyć wybranej metody lokalnie. Sprawdzenie jest dobrowolne; nie wysyłaj plików, kodu ani rzeczywistych danych.'
CHECK_NOTE='Informacja zwrotna dotyczy wyłącznie tego fikcyjnego artefaktu. Brak odpowiedzi nie jest wynikiem zerowym. Nie potwierdza kompetencji, uprawnień ani przydatności zawodowej.'
BY_ID=MappingProxyType({item.id:item for item in EXPERIMENTS})


class FocusOption(BoundedRecord):
    id: Focus
    label: str


class MethodOption(BoundedRecord):
    id: Method
    label: str


class ExperimentMeta(BoundedRecord):
    id: Key
    title: str
    focus: list[Focus] = Field(min_length=1,max_length=5)
    minutes: Estimate
    methods: list[Method] = Field(min_length=1,max_length=3)
    deliverable: str
    brief: str


class ExperimentCatalog(BoundedRecord):
    version: Literal['experiments.v1']
    focus: list[FocusOption]
    methods: list[MethodOption]
    items: list[ExperimentMeta]
    note: str


class SourceTable(BoundedRecord):
    title: str
    columns: list[str]
    rows: list[list[Cell]]


class ArtifactField(BoundedRecord):
    id: Key
    label: str
    kind: Kind
    nullable: bool
    minimum: int | None
    maximum: int | None
    choices: list[str]


class ExperimentDetail(BoundedRecord):
    version: Literal['experiments.v1']
    item: ExperimentMeta
    sources: list[SourceTable]
    steps: list[str]
    fields: list[ArtifactField] = Field(min_length=1,max_length=MAX_FIELDS)
    criteria: list[str]
    note: str


class FitRequest(BoundedRecord):
    minutes: Minutes | None = Field(description='null = nie podano, 0 = jawnie zero dostępnych minut')
    methods: list[Method] | None = Field(max_length=3,description='null = nie podano, [] = żadna z metod nie jest dostępna')
    focus: list[Focus] = Field(max_length=5,description='[] = brak filtra obszarów')

    @model_validator(mode='after')
    def distinct_choices(self):
        if len(set(self.focus))!=len(self.focus) or (self.methods is not None and len(set(self.methods))!=len(self.methods)):
            raise ValueError('Wybierz każdą metodę i obszar co najwyżej raz.')
        return self


class FitRow(BoundedRecord):
    id: Key
    fits_conditions: bool  # no known contradictory conditions; see unknown
    time_fits: bool | None
    method_fits: bool | None
    common_methods: list[Method]
    focus_matches: list[Focus]
    focus_filter_applied: bool
    focus_fits: bool
    time_shortfall_minutes: int | None
    blockers: list[Blocker]
    unknown: list[Unknown]


class FitReport(BoundedRecord):
    version: Literal['experiments.v1']
    rows: list[FitRow]
    note: str


class ArtifactRequest(BoundedRecord):
    version: Revision
    values: dict[Key,ArtifactValue] = Field(max_length=MAX_FIELDS,
        description='Własne pola fikcyjnego artefaktu; brak klucza oznacza brak odpowiedzi, jawny null tylko dla pól nullable.')


class ArtifactResultField(BoundedRecord):
    id: Key
    state: State
    detail: str
    expected: ArtifactValue


class ArtifactReport(BoundedRecord):
    version: Literal['experiments.v1']
    id: Key
    checks: list[ArtifactResultField]
    note: str


def _meta(item: ExperimentContent) -> ExperimentMeta:
    return ExperimentMeta(id=item.id,title=item.title,focus=list(item.focus),minutes=item.minutes,
                          methods=list(item.methods),deliverable=item.deliverable,brief=item.brief)


def _public_field(field: FieldContent) -> ArtifactField:
    return ArtifactField(id=field.id,label=field.label,kind=field.kind,nullable=field.nullable,
                         minimum=field.minimum,maximum=field.maximum,choices=list(field.choices))


def _allowed(field: FieldContent, value: ArtifactValue) -> bool:
    if value is None:return field.nullable
    if field.kind=='integer':
        return type(value) is int and field.minimum <= value <= field.maximum
    if field.kind=='boolean':return type(value) is bool
    if field.kind=='token':return type(value) is str and value in field.choices
    if field.kind=='digest':return type(value) is str and re.fullmatch(r'[0-9a-f]{64}',value) is not None
    return False


def content_digest() -> str:
    """Revision integrity guard for authored fixtures and reference values."""
    return hashlib.sha256(json.dumps([asdict(x) for x in EXPERIMENTS],sort_keys=True,
                   ensure_ascii=False,separators=(',',':')).encode('utf-8')).hexdigest()


REVISION_SEALS={'experiments.v1':'4f971153df81848df35fcfe1363707de9907058cc922a0f3b7ce9991512cacd0'}


def revision_ready() -> bool:
    return REVISION_SEALS.get(VERSION)==content_digest()


def _assert_authored_specs() -> None:
    """Development guard: the static schema must represent every expected value."""
    if len(EXPERIMENTS)!=len(BY_ID):raise ValueError('Powtarzające się identyfikatory projektów.')
    for item in EXPERIMENTS:
        _meta(item)
        if not 1<=len(item.fields)<=MAX_FIELDS or len({field.id for field in item.fields})!=len(item.fields):
            raise ValueError('Niepoprawny zestaw pól projektu.')
        for source in item.sources:
            if any(len(row)!=len(source.columns) for row in source.rows):raise ValueError('Niespójna tabela źródłowa.')
        for field in item.fields:
            _public_field(field)
            if field.kind=='integer' and (field.minimum is None or field.maximum is None or field.minimum>field.maximum):
                raise ValueError('Niepoprawny zakres pola.')
            if field.kind=='token' and (not field.choices or len(set(field.choices))!=len(field.choices)):
                raise ValueError('Niepoprawne warianty pola.')
            if not _allowed(field,field.expected):raise ValueError('Odpowiedź nie pasuje do deklarowanego pola.')


_assert_authored_specs()
# Source data are static in this module/process. A deliberate revision bump and
# new digest is required if their meaning changes. Fail closed on checks rather
# than preventing the rest of the Aivadir application from starting.
_SEALED = revision_ready()


def _lookup(id: str) -> ExperimentContent:
    item=BY_ID.get(id)
    if item is None:raise HTTPException(404,'Nie ma takiego projektu rozwojowego.')
    return item


def get_catalog() -> ExperimentCatalog:
    return ExperimentCatalog(version=VERSION,focus=[FocusOption(id=k,label=v) for k,v in FOCUS_LABELS.items()],
        methods=[MethodOption(id=k,label=v) for k,v in METHOD_LABELS.items()],items=[_meta(x) for x in EXPERIMENTS],note=FOCUS_NOTE)


def detail(id: str) -> ExperimentDetail:
    item=_lookup(id)
    return ExperimentDetail(version=VERSION,item=_meta(item),
        sources=[SourceTable(title=s.title,columns=list(s.columns),rows=[list(row) for row in s.rows]) for s in item.sources],
        steps=list(item.steps),fields=[_public_field(f) for f in item.fields],criteria=list(item.criteria),note=DETAIL_NOTE)


def fit(request: FitRequest) -> FitReport:
    rows=[]
    for item in EXPERIMENTS:
        time_fits=None if request.minutes is None else item.minutes<=request.minutes
        common_methods=[] if request.methods is None else [x for x in item.methods if x in request.methods]
        method_fits=None if request.methods is None else bool(common_methods)
        focus_matches=[x for x in item.focus if x in request.focus]
        focus_fits=not request.focus or bool(focus_matches)
        blockers=[];unknown=[]
        if time_fits is False:blockers.append('time')
        if time_fits is None:unknown.append('time')
        if method_fits is False:blockers.append('method')
        if method_fits is None:unknown.append('method')
        if not focus_fits:blockers.append('focus')
        rows.append(FitRow(id=item.id,fits_conditions=not blockers,time_fits=time_fits,method_fits=method_fits,
              common_methods=common_methods,focus_matches=focus_matches,focus_filter_applied=bool(request.focus),
              focus_fits=focus_fits,time_shortfall_minutes=(None if request.minutes is None else max(0,item.minutes-request.minutes)),
              blockers=blockers,unknown=unknown))
    return FitReport(version=VERSION,rows=rows,note=FIT_NOTE)


def _bad_artifact():
    # Match the public request-validation shape, without reflecting user data.
    return HTTPException(422,detail=[{'loc':['body'],'type':'validation_error','msg':'Niepoprawne dane wejściowe.'}])


def check_artifact(id: str, request: ArtifactRequest) -> ArtifactReport:
    item=_lookup(id)
    if request.version!=VERSION or not _SEALED:
        raise HTTPException(409,'Wersja biblioteki nie pasuje do artefaktu. Zachowaj swój wynik i otwórz aktualne dane.')
    lookup={f.id:f for f in item.fields}
    if request.values.keys()-lookup.keys():raise _bad_artifact()
    if any(not _allowed(lookup[key],value) for key,value in request.values.items()):raise _bad_artifact()
    results=[]
    for field in item.fields:
        if field.id not in request.values:
            results.append(ArtifactResultField(id=field.id,state='missing',detail='Brak przesłanej wartości. Uzupełnij pole na podstawie danych źródłowych.',expected=None))
            continue
        actual=request.values[field.id];matched=type(actual) is type(field.expected) and actual==field.expected
        results.append(ArtifactResultField(id=field.id,state='match' if matched else 'review',
           detail=('Zgodne z danymi. ' if matched else 'Sprawdź jeszcze raz. ')+field.hint,expected=field.expected))
    return ArtifactReport(version=VERSION,id=item.id,checks=results,note=CHECK_NOTE)


router=APIRouter(prefix='/api/experiments',tags=['Projekty rozwojowe'])
NOT_FOUND={404:{'model':Problem,'description':'Nieznany projekt rozwojowy.'}}


@router.get('',response_model=ExperimentCatalog,summary='Biblioteka niezależnych mini-projektów')
def experiments_catalog():
    return get_catalog()


@router.post('/fit',response_model=FitReport,summary='Porównanie własnych jawnych warunków nauki',responses=WRITE_ERRORS)
def experiments_fit(request: FitRequest):
    return fit(request)


@router.get('/{id}',response_model=ExperimentDetail,summary='Dane fikcyjne i pola artefaktu bez rozwiązania',responses={**NOT_FOUND,422:WRITE_ERRORS[422]})
def experiments_detail(id: Annotated[str,Path(min_length=1,max_length=48,pattern=r'^[a-z0-9][a-z0-9-]*$')]):
    return detail(id)


@router.post('/{id}/check',response_model=ArtifactReport,summary='Dobrowolne sprawdzenie własnego artefaktu, bez oceny osoby',
             responses={**WRITE_ERRORS,**NOT_FOUND,409:{'model':Problem,'description':'Inna lub niepotwierdzona wersja biblioteki.'}})
def experiments_check(id: Annotated[str,Path(min_length=1,max_length=48,pattern=r'^[a-z0-9][a-z0-9-]*$')],request: ArtifactRequest):
    return check_artifact(id,request)
