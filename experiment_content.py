"""Authored synthetic mini-projects and deterministic reference artifacts.

All instances are fictional. No device commands, uploads, actual workplace
records, network operations, learner identity, external AI or code execution.
Tables are public material; reference values are only used by explicit checks.
"""
from dataclasses import dataclass
from hashlib import sha256
from functools import lru_cache

Value = int | str | bool | None


@dataclass(frozen=True)
class Source:
    title: str
    columns: tuple[str, ...]
    rows: tuple[tuple[Value, ...], ...]


@dataclass(frozen=True)
class FieldContent:
    id: str
    label: str
    kind: str
    expected: Value
    hint: str
    nullable: bool = False
    minimum: int | None = None
    maximum: int | None = None
    choices: tuple[str, ...] = ()


@dataclass(frozen=True)
class ExperimentContent:
    id: str
    title: str
    focus: tuple[str, ...]
    minutes: int
    methods: tuple[str, ...]
    brief: str
    deliverable: str
    sources: tuple[Source, ...]
    steps: tuple[str, ...]
    fields: tuple[FieldContent, ...]
    criteria: tuple[str, ...]


METHODS_ALL = ('paper', 'spreadsheet', 'python')
METHODS_COMPUTER = ('spreadsheet', 'python')


def integer(id, label, expected, hint, *, nullable=False, minimum=0, maximum=1000000):
    return FieldContent(id,label,'integer',expected,hint,nullable,minimum,maximum)


def token(id, label, expected, hint, choices, *, nullable=False):
    return FieldContent(id,label,'token',expected,hint,nullable,choices=tuple(choices))


def boolean(id, label, expected, hint):
    return FieldContent(id,label,'boolean',expected,hint)


def digest(id, label, expected, hint):
    return FieldContent(id,label,'digest',expected,hint)


def clean_table() -> ExperimentContent:
    rows=(('r01','A',12,'g'),('r02','A',12000,'mg'),('r03','B',8000,'mg'),('r04','C',None,'g'),
          ('r05','D',5,'g'),('r06','D',6,'g'),('r07','E',-2,'g'),('r08','F',3000,'mg'),('r09','G',2,'kg'))
    factors={'g':1000,'mg':1}; valid={}
    for id,record,value,unit in rows:
        if type(value) is int and value>=0 and unit in factors:
            valid.setdefault(record,[]).append((id,value*factors[unit]))
    selected={}; statuses={}
    for id,record,value,unit in rows:
        if not (type(value) is int and value>=0 and unit in factors):statuses[id]='invalid'
        elif len({v for _,v in valid[record]})>1:statuses[id]='conflict'
        elif record in selected:statuses[id]='duplicate'
        else:statuses[id]='accepted';selected[record]=value*factors[unit]
    opts=('accepted','duplicate','conflict','invalid');hint='Najpierw odrzuć brak, ujemną wartość lub inną jednostkę; konflikt ID wyklucza wszystkie jego prawidłowe wiersze. Duplikat po normalizacji liczysz tylko raz.'
    fields=[token(id+'-status',f'{id}: status',statuses[id],hint,opts) for id,*_ in rows]
    fields.extend((integer('accepted-count','Liczba przyjętych rekordów',len(selected),'Policz tylko accepted.'),
                   integer('total-mg','Suma przyjętych wartości [mg]',sum(selected.values()),'Przelicz wszystkie accepted do mg; 1 g = 1000 mg.')))
    return ExperimentContent('clean-table','Czyszczenie tabeli pomiarów',('diagnosis',),45,METHODS_ALL,
      'Fikcyjny plik z pomiarami masy ma brak, dwa sposoby zapisu jednostki i sprzeczne odczyty tego samego ID.','Tabela decyzji dla dziewięciu wierszy i kontrolna suma oczyszczonych danych.',
      (Source('Surowe odczyty',('Wiersz','ID rekordu','Wartość','Jednostka'),rows),),
      ('Brak (null), liczba ujemna lub jednostka poza g/mg daje invalid.',
       'Przelicz prawidłowe wartości na mg. Jeżeli prawidłowe wiersze tego samego ID mają różne wartości po przeliczeniu, wszystkie te wiersze oznacz conflict.',
       'Dla niesprzecznego ID zachowaj pierwszy prawidłowy wiersz (accepted); kolejny identyczny to duplicate. Nie doliczaj go do sumy.',
       'Zbuduj tabelę statusów i sprawdź liczbę oraz sumę przyjętych rekordów.'),tuple(fields),
      ('Każdy wiersz ma jeden status ustalony według jawnej kolejności reguł.','Nie zamieniasz braków danych na zero.','Suma obejmuje wyłącznie accepted i ma jednostkę mg.'))


def event_pairs() -> ExperimentContent:
    rows=(('e01','B','finish',35),('e02','A','start',10),('e03','C','start',20),('e04','A','finish',27),
          ('e05','B','start',30),('e06','D','finish',44),('e07','E','start',50),('e08','E','finish',48))
    jobs=('A','B','C','D','E'); durations={}
    for job in jobs:
        starts=[t for _,j,kind,t in rows if j==job and kind=='start'];ends=[t for _,j,kind,t in rows if j==job and kind=='finish']
        durations[job]=ends[0]-starts[0] if len(starts)==len(ends)==1 and ends[0]>=starts[0] else None
    fields=tuple(integer('duration-'+j.lower(),f'{j}: czas [min] lub null',durations[j],
      'Dopasuj zdarzenia po ID, nie po kolejności wierszy. Jeżeli brakuje końca/początku lub koniec jest wcześniejszy, wynik pozostaje null.',nullable=True) for j in jobs)
    fields+=(integer('unresolved-count','Ile przypadków nierozstrzygniętych?',sum(v is None for v in durations.values()),'Policz tylko identyfikatory z wynikiem null.'),)
    return ExperimentContent('event-pairs','Parowanie zdarzeń z dziennika',('diagnosis',),40,METHODS_COMPUTER,
      'Zapis fikcyjnego procesu archiwizacji przyszedł poza kolejnością. Nie wszystkie zdarzenia można połączyć.','Tabela czasu trwania dla pięciu ID i liczba brakujących lub niespójnych par.',
      (Source('Zdarzenia; czas od początku symulacji w minutach',('Wpis','ID sprawy','Zdarzenie','Minuta'),rows),),
      ('Pogrupuj wiersze według ID sprawy. Nie używaj kolejności fizycznej w pliku jako chronologii.',
       'Para jest poprawna, gdy ma dokładnie jeden start i finish oraz finish >= start. Czas = finish − start.',
       'Niepełna lub odwrócona para daje null, a nie czas zero.'),fields,
      ('Każda z pięciu spraw występuje w artefakcie dokładnie raz.','Nie dopisujesz brakującego zdarzenia.','Liczba nierozstrzygniętych zgadza się z liczbą wartości null.'))


def temporal_join() -> ExperimentContent:
    versions=(('P','A',2,'approved'),('P','B',5,'draft'),('P','C',7,'approved'),('Q','X',4,'approved'))
    observations=(('o1','P',1),('o2','P',4),('o3','P',6),('o4','P',7),('o5','Q',4),('o6','Z',8))
    matched={}
    for id,item,day in observations:
        eligible=[(start,rev) for key,rev,start,state in versions if key==item and state=='approved' and start<=day]
        matched[id]=max(eligible)[1] if eligible else None
    fields=tuple(token(id+'-revision',f'{id}: zatwierdzona rewizja lub null',matched[id],
       'Wybierz ostatnią zatwierdzoną rewizję tego ID obowiązującą w dniu zapisu. Projekt (draft) nie obowiązuje.',('A','B','C','X'),nullable=True) for id,*_ in observations)
    fields+=(integer('unmatched-count','Liczba bez dopasowania',sum(v is None for v in matched.values()),'Policz tylko zapisy bez obowiązującej zatwierdzonej wersji.'),)
    return ExperimentContent('temporal-join','Łączenie danych z rewizją w czasie',('diagnosis',),55,METHODS_COMPUTER,
      'W archiwum przykładowych formularzy trzeba połączyć każdy zapis z wersją instrukcji obowiązującą w chwili zapisu.','Tabela sześciu powiązań ID → rewizja lub null i lista braków ujęta liczbowo.',
      (Source('Rejestr wersji instrukcji',('ID','Rewizja','Dzień wejścia w życie','Stan'),versions),
       Source('Zapisy; dni oznaczają dni fikcyjnej symulacji',('Wpis','ID instrukcji','Dzień zapisu'),observations)),
      ('Porównuj wyłącznie wiersze z tym samym ID instrukcji i stanem approved.',
       'Odrzuć wersje późniejsze niż zapis. Spośród pozostałych wybierz największy dzień wejścia w życie; równość dat jest dopuszczona.',
       'Jeżeli nie ma kandydata, zapisz null. Nie przenoś najnowszej wersji wstecz.'),fields,
      ('Każdy zapis jest przypisany na podstawie dwóch warunków: ID i czasu.','Draft nigdy nie wygrywa z zatwierdzoną wersją.','Brak powiązania pozostaje jawny.'))


def counter_reset() -> ExperimentContent:
    rows=(('s1',100,False),('s2',108,False),('s3',4,True),('s4',10,False),('s5',None,False),
          ('s6',15,False),('s7',13,False),('s8',20,False))
    deltas={}
    for (_,prev,_),(id,cur,reset) in zip(rows,rows[1:]):
        deltas[id]=cur if reset and cur is not None else (cur-prev if prev is not None and cur is not None and cur>=prev else None)
    fields=tuple(integer(id+'-increment',f'Do {id}: przyrost lub null',deltas[id],
        'Jawny reset ma początek w zerze, zwykły odczyt odejmuje poprzedni. Brak lub nieoznaczony spadek to null, nie minus.',nullable=True) for id,*_ in rows[1:])
    fields+=(integer('observed-total','Suma znanych przyrostów',sum(v for v in deltas.values() if v is not None),'Zsumuj tylko znane przyrosty, bez szacowania luk.'),
             integer('unknown-count','Liczba nieznanych odcinków',sum(v is None for v in deltas.values()),'Policz odcinki null, bez początkowej pozycji s1.'))
    return ExperimentContent('counter-reset','Przyrosty licznika i luki',('systems',),35,METHODS_ALL,
      'Fikcyjny licznik wydrukowanych etykiet ma oznaczony reset, brak odczytu i nieoznaczony spadek wartości.','Tabela siedmiu odcinków z przyrostem lub null, suma tylko znanych zmian.',
      (Source('Kolejne odczyty; s1 jest wyłącznie stanem początkowym',('Odczyt','Stan licznika','Jawny reset od poprzedniego'),rows),),
      ('Po oznaczonym resecie i znanym nowym stanie przyjmij przyrost równy nowemu stanowi; początek po resecie to zero.',
       'Bez resetu i przy dwóch znanych odczytach oblicz różnicę tylko gdy stan nie maleje. Brak stanu lub nieoznaczony spadek daje null.',
       'Każdy kolejny odczyt jest nową bazą dla następnego odcinka, także po luce. Nie szacuj brakujących przyrostów.'),fields,
      ('Przyrosty są nieujemne lub nieznane.','Null nie jest obserwacją zerowego przyrostu.','Suma obejmuje wyłącznie odcinki znane.'))


def workflow_trace() -> ExperimentContent:
    states=('draft','review','approved','archived')
    transitions=(('draft','submit','review'),('review','return','draft'),('review','approve','approved'),('approved','archive','archived'))
    events=(('q1','submit'),('q2','archive'),('q3','return'),('q4','approve'),('q5','submit'),('q6','approve'),('q7','edit'),('q8','archive'),('q9','submit'))
    allowed={(s,e):n for s,e,n in transitions};current='draft';rejected=0;fields=[]
    for id,event in events:
        if (current,event) in allowed:current=allowed[(current,event)]
        else:rejected+=1
        fields.append(token(id+'-state',f'{id}: stan po zdarzeniu',current,'Sprawdź parę (poprzedni stan, zdarzenie) w tabeli przejść. Bez pasującego przejścia stan się nie zmienia.',states))
    fields.append(integer('rejected-count','Liczba odrzuconych zdarzeń',rejected,'Policz pary nieujęte w tabeli, również po archiwizacji.'))
    return ExperimentContent('workflow-trace','Maszyna stanów dokumentu',('systems',),45,METHODS_COMPUTER,
      'Odtwórz stan fikcyjnego formularza po serii zdarzeń, również niedozwolonych. Nie ma połączenia z żadnym systemem przemysłowym.','Tabela przebiegu stanów q1–q9, liczba odrzuconych przejść.',
      (Source('Dozwolone przejścia; początkowy stan = draft',('Stan przed','Zdarzenie','Stan po'),transitions),
       Source('Dziennik zdarzeń w kolejności',('Wpis','Zdarzenie'),events)),
      ('Rozpocznij od draft. Przetwarzaj q1–q9 po kolei.',
       'Jeżeli para stan + zdarzenie jest w tabeli, przejdź do wskazanego stanu. W przeciwnym razie odrzuć zdarzenie bez zmiany stanu.',
       'Po każdym zdarzeniu zanotuj stan, nawet jeśli nie nastąpiło przejście.'),tuple(fields),
      ('Każdy wiersz ma stan z tabeli, nie dowolny opis.','Niedozwolone zdarzenie nie zmienia stanu.','Licznik odrzuceń odpowiada liczbie niedozwolonych par.'))


def idempotent_log() -> ExperimentContent:
    events=(('t1','R1','N-A'),('t2','R1','N-A'),('t3','R2','N-B'),('t4','R1','N-X'),
            ('t5','R3','N-C'),('t6','R2','N-B'),('t7','R2','N-Y'),('t8','R4','N-A'))
    registry={};statuses=[];choices=('accepted','replay','conflict')
    for id,request,payload in events:
        if request not in registry:registry[request]=payload;status='accepted'
        elif registry[request]==payload:status='replay'
        else:status='conflict'
        statuses.append(status)
    hint='Pierwszy payload danego ID pozostaje w rejestrze. Identyczny powrót to replay, inny payload dla tego samego ID to conflict.'
    fields=tuple(token(row[0]+'-status',f'{row[0]}: wynik obsługi',s,hint,choices) for row,s in zip(events,statuses))
    fields+=(integer('accepted-count','Nowe wpisy',statuses.count('accepted'),'Policz pierwsze przyjęcia ID.'),
             integer('replay-count','Powtórzenia',statuses.count('replay'),'Policz tylko powtórki identycznego payloadu.'),
             integer('conflict-count','Konflikty',statuses.count('conflict'),'Policz zmienione powtórki tego samego ID.'))
    return ExperimentContent('idempotent-log','Ponowienia w rejestrze zgłoszeń',('systems',),50,METHODS_COMPUTER,
      'Symulowany rejestr notatek otrzymuje niektóre żądania więcej niż raz. Sprawdź, kiedy nowe ID oznacza nowy wpis.','Tabela accepted/replay/conflict i trzy bilanse przetworzonych zdarzeń.',
      (Source('Zdarzenia w kolejności nadejścia',('Wpis','ID żądania','Kod treści'),events),),
      ('Dla pierwszego ID zapamiętaj jego kod treści i oznacz accepted.',
       'Kolejny identyczny kod tego samego ID to replay; nie dodawaj nowego wpisu. Zmieniony kod tego ID to conflict; nie nadpisuj pierwszej wartości.',
       'Różne ID porównuj osobno, nawet jeśli kod treści jest identyczny.'),fields,
      ('Każdy wpis ma dokładnie jeden status.','Replay i conflict nie modyfikują pierwszego przyjętego wpisu.','Trzy liczniki sumują się do liczby wierszy źródła.'))


def boundary_matrix() -> ExperimentContent:
    rows=(('b1',1,'report',True),('b2',5,'note',False),('b3',0,'report',True),('b4',6,'note',True),
          ('b5','2','report',True),('b6',True,'report',True),('b7',2,'unknown',False),('b8',3,'note','true'),('b9',None,'unknown','yes'))
    statuses=[];choices=('accepted','invalid-copies','invalid-kind','invalid-verified')
    for id,copies,kind,verified in rows:
        status='invalid-copies' if type(copies) is not int or not 1<=copies<=5 else ('invalid-kind' if kind not in ('report','note') else ('invalid-verified' if type(verified) is not bool else 'accepted'))
        statuses.append(status)
    fields=tuple(token(row[0]+'-status',f'{row[0]}: oczekiwana odpowiedź walidatora',s,
         'Sprawdzaj copies → kind → verified. Brak koercji: true nie jest liczbą całkowitą, a napis nie jest liczbą ani wartością logiczną.',choices) for row,s in zip(rows,statuses))
    fields+=(integer('accepted-count','Liczba przypadków prawidłowych',statuses.count('accepted'),'Obie wartości graniczne 1 i 5 są dopuszczalne; verified=false to prawidłowa wartość logiczna.'),)
    return ExperimentContent('boundary-matrix','Tabela testów granicznych API',('precision',),30,METHODS_ALL,
      'Zamiast uruchamiać cudzy kod przygotuj oczekiwane wyniki testów fikcyjnego walidatora formularza. Wartości w tabeli mają dokładne typy JSON.','Macierz dziewięciu przypadków testowych: status pierwszego błędu albo accepted.',
      (Source('Dane testowe JSON: napis „2” nie jest liczbą 2',('Przypadek','copies','kind','verified'),rows),),
      ('copies musi mieć typ liczby całkowitej 1–5 włącznie; null, napisy i boolean nie są liczbami w tym kontrakcie.',
       'kind jest jednym z napisów report, note. verified jest wartością logiczną true lub false, nie napisem.',
       'Sprawdzaj w kolejności copies, kind, verified. Zapisz pierwszy błąd albo accepted, jeśli nie ma błędu.'),fields,
      ('Uwzględniasz granice włącznie, bez automatycznej zmiany typu danych.','Każdy przypadek ma dokładnie jeden oczekiwany status.','W macierzy widać przypadki prawidłowe i nieprawidłowe.'))


def checksum_manifest() -> ExperimentContent:
    texts=(('notes','Notatka A\n','Notatka A\n'),('data','x;y\n1;2\n','x;y\n1;3\n'),
           ('readme','Żółć\n','Żółć'),('empty','',''))  # name, actual text, text from the claimed manifest
    source=tuple((name,actual,sha256(claimed.encode('utf-8')).hexdigest()) for name,actual,claimed in texts)
    fields=[]
    for name,actual,claim in source:
        computed=sha256(actual.encode('utf-8')).hexdigest()
        fields.append(digest(name+'-sha256',f'{name}: obliczony SHA-256',computed,'Oblicz SHA-256 z dokładnych bajtów UTF-8 treści, z zachowaniem znaków nowej linii.'))
        fields.append(boolean(name+'-matches',f'{name}: zgodność z manifestem?',computed==claim,'Porównaj obliczony skrót z deklaracją, znak po znaku.'))
    return ExperimentContent('checksum-manifest','Weryfikator integralności fikcyjnych plików',('precision',),30,('python',),
      'Sprawdź manifest czterech krótkich, wyłącznie syntetycznych treści. Nie jest potrzebny dostęp do żadnego rzeczywistego pliku.','Tabela lokalnie obliczonych skrótów SHA-256 i zgodności z dostarczonym manifestem.',
      (Source('Treść to dokładny łańcuch UTF-8, bez dopisanej nowej linii',('Etykieta','Treść','Deklarowany SHA-256'),source),),
      ('Skopiuj wartości z JSON źródła, interpretując zapis \\n jako jeden znak nowej linii; nie dodawaj końcowego znaku ani nie usuwaj istniejącego.',
       'W lokalnym Pythonie użyj hashlib.sha256 na bajtach UTF-8. Wynik wpisz jako 64 małe znaki szesnastkowe.',
       'Osobno zapisz true, jeśli obliczony digest równa się manifestowi, inaczej false.'),tuple(fields),
      ('Każdy skrót odnosi się do dokładnej treści z tabeli, także pustej.','Różnica jednego znaku lub nowej linii musi dać inną deklarację zgodności.','Nie przesyłasz treści prywatnych ani własnych plików.'))


def minimal_projection() -> ExperimentContent:
    rows=(('record_id','SYN-01'),('kind','note'),('duration_min',17),('verified',False),
          ('local_note','NOTATKA-A'),('local_token','TOKEN-A'),('local_trace','TRACE-A'),('saved_at','DZIEN-3'))
    allowed=('record_id','kind','duration_min','verified');fields=[]
    for name,value in rows:fields.append(boolean(name.replace('_','-')+'-keep',f'{name}: zachować?',name in allowed,'Zachowaj tylko dokładne nazwy z jawnej allowlisty. Podobieństwo nazwy nie wystarcza.'))
    fields.extend((integer('kept-count','Liczba zachowanych pól',len(allowed),'Policz pola z allowlisty, też gdy wartość jest false.'),
        integer('omitted-count','Liczba pominiętych pól',len(rows)-len(allowed),'Policz wszystkie pola spoza allowlisty.'),
        token('record-id-value','Zachowana wartość record_id','SYN-01','Przenoś oryginalną wartość, nie generuj identyfikatora zastępczego.',('SYN-01','SYN-02')),
        token('kind-value','Zachowana wartość kind','note','Skopiuj rzeczywisty typ dokumentu z dopuszczonego pola, nie zastępuj go inną kategorią.',('note','report')),
        integer('duration-value','Zachowana wartość duration_min',17,'Skopiuj rzeczywistą liczbę z tabeli.'),boolean('verified-value','Zachowana wartość verified',False,'False jest danymi logicznymi, nie powodem do usunięcia pola.')))
    return ExperimentContent('minimal-projection','Minimalna projekcja danych',('precision',),25,METHODS_ALL,
      'W fikcyjnej wymianie formularzy wolno przesłać tylko jawnie wskazane pola. Pozostałe wartości są syntetycznymi markerami lokalnych danych.','Mapa zachowaj/pomiń dla każdej kolumny oraz wybrane wartości wynikowej projekcji.',
      (Source('Przykładowy lokalny rekord',('Nazwa pola','Wartość'),rows),
       Source('Jawna allowlista pól wspólnego formularza',('Nazwa pola',),tuple((k,) for k in allowed))),
      ('Porównaj dokładne identyfikatory pól z allowlistą. Pola spoza niej pomiń, nawet jeśli wydają się przydatne.',
       'Dopuszczone pole zachowaj w oryginalnym typie i wartości, również jeżeli verified=false.',
       'Zbuduj nową projekcję zamiast przekazywać źródło w całości. Policz zachowane i pominięte pola.'),tuple(fields),
      ('Brak pola spoza jawnej listy.','Wartości i typy wybranych pól pozostają bez zmian.','Liczby zachowanych i pominiętych pól sumują się do całego rekordu.'))


def dependency_dag() -> ExperimentContent:
    rows=(('D',10,'B,C'),('A',20,'-'),('F',5,'D,E'),('C',30,'A'),('E',20,'B'),('B',15,'A'))
    specs={id:(duration,tuple(deps.split(',')) if deps!='-' else ()) for id,duration,deps in rows}
    @lru_cache(None)
    def finish(id):
        duration,deps=specs[id];start=max((finish(d)[1] for d in deps),default=0)
        return start,start+duration
    fields=[]
    for id in sorted(specs):
        start,end=finish(id)
        fields.append(integer(id.lower()+'-start',f'{id}: najwcześniejszy start [min]',start,'Początek = najpóźniejsze zakończenie wszystkich poprzedników (lub 0 bez zależności).'))
        fields.append(integer(id.lower()+'-finish',f'{id}: najwcześniejszy koniec [min]',end,'Koniec = start + czas danej czynności.'))
    last=max(specs,key=lambda k:finish(k)[1]);chain=[];current=last
    while True:
        chain.append(current);deps=specs[current][1]
        if not deps:break
        current=max(deps,key=lambda k:finish(k)[1])
    key='-'.join(reversed(chain))
    fields.extend((integer('project-finish','Najwcześniejsze zakończenie całości [min]',finish(last)[1],'Wybierz najpóźniejsze zakończenie spośród czynności.'),
                   token('critical-chain','Łańcuch wyznaczający zakończenie',key,'Idź wstecz od ostatniego końca przez poprzednika o najpóźniejszym końcu.',('A-C-D-F','A-B-E-F','A-B-D-F'))))
    return ExperimentContent('dependency-dag','Mapa zależności projektu',('planning',),60,METHODS_COMPUTER,
      'Fikcyjne zadania dokumentacyjne mogą być równoległe, lecz nie wolno rozpocząć ich przed wszystkimi poprzednikami.','Tabela najwcześniejszych startów i końców dla sześciu zadań oraz łańcuch wyznaczający czas całości.',
      (Source('Czynności, czasy i wymagani poprzednicy',('ID','Czas [min]','Poprzednicy (- = brak)'),rows),),
      ('Nie zakładaj kolejności wierszy jako kolejności realizacji. Zacznij od zadań bez poprzedników w minucie 0.',
       'Najwcześniejszy start to maksimum najwcześniejszych końców wymaganych poprzedników. Przyjmij nieograniczoną równoległość i brak przerw; nie jest to plan tygodniowych budżetów.',
       'Zakończenie projektu to ostatni koniec. Idąc wstecz, wybierz poprzednika o najpóźniejszym końcu, aby znaleźć łańcuch ograniczający.'),tuple(fields),
      ('Żadne zadanie nie zaczyna się przed końcem poprzednika.','Równoległe czynności nie są bez powodu sumowane szeregowo.','Czas całego projektu zgadza się z najdłuższym łańcuchem zależności.'))


def batch_size() -> ExperimentContent:
    n,setup,unit,limit=23,4,2,8; options=(3,4,6,8,10)
    values={b: (n*unit+((n+b-1)//b)*setup if b<=limit else None) for b in options}
    best=min((b for b in options if values[b] is not None),key=lambda b:(values[b],b))
    fields=tuple(integer(f'b{b}-minutes',f'Wariant {b}: łączny czas [min] lub null',v,
        'Gdy rozmiar przekracza limit, wpisz null. W przeciwnym razie zaokrąglij liczbę partii w górę; każda partia ma pełny narzut, również ostatnia niepełna.',nullable=True) for b,v in values.items())
    fields+=(token('best-size','Najkrótszy dopuszczalny wariant',f'b{best}','Wybierz najmniejszy łączny czas spośród dopuszczalnych wariantów.',tuple(f'b{b}' for b in options)),)
    return ExperimentContent('batch-size','Wybór wielkości partii dokumentów',('planning',),35,METHODS_ALL,
      'Fikcyjna drukarnia ma jedną niepodzielną pracę przygotowawczą dla każdej partii formularzy papierowych.','Tabela czasu dla pięciu wielkości partii i wybór najkrótszego dopuszczalnego wariantu.',
      (Source('Parametry zadania edukacyjnego',('Parametr','Wartość'),(('Liczba formularzy',n),('Przygotowanie partii [min]',setup),('Praca na formularz [min]',unit),('Maksymalna wielkość partii',limit))),
       Source('Rozważane rozmiary',('Wielkość partii',),tuple((b,) for b in options))),
      ('Rozmiar partii > 8 nie jest dopuszczalny; zapisuj null, nie czas.',
       'Liczba partii to ceil(liczba formularzy / wielkość). Przygotowanie zajmuje czas w każdej partii, także niepełnej.',
       'Łączny czas = liczba formularzy × czas na formularz + liczba partii × czas przygotowania. Wybierz najkrótszy dopuszczalny wariant.'),fields,
      ('Wszystkie 23 formularze są ujęte.','Ostatnia niepełna partia nadal zużywa pełny czas przygotowania.','Wariant przekraczający limit nie może wygrać.'))


def allocation_rounding() -> ExperimentContent:
    counts=(('A',4),('B',3),('C',3),('D',2));slots=10;total=sum(n for _,n in counts)
    parts={name:divmod(slots*n,total) for name,n in counts};remaining=slots-sum(f for f,_ in parts.values())
    order=sorted(parts,key=lambda k:(-parts[k][1],k));allocated={k:parts[k][0]+int(k in order[:remaining]) for k,_ in counts}
    fields=[]
    for k,_ in counts:
        fields.append(integer(k.lower()+'-floor',f'{k}: część całkowita udziału',parts[k][0],'Podziel (10 × liczba dokumentów) przez sumę dokumentów, bez zaokrąglenia w górę.'))
        fields.append(integer(k.lower()+'-allocated',f'{k}: ostateczne sloty',allocated[k],'Rozdaj pozostałe sloty według największej reszty; przy tej samej reszcie alfabetycznie.'))
    fields.append(integer('allocated-total','Suma przydzielonych slotów',sum(allocated.values()),'Suma ostatecznych przydziałów musi wynosić 10.'))
    return ExperimentContent('allocation-rounding','Proporcjonalny podział slotów odczytu',('planning',),45,METHODS_ALL,
      'Dziesięć fikcyjnych slotów odczytu dokumentów rozdzielamy między kategorie, proporcjonalnie do liczby dokumentów. To nie jest przydział pracy ludziom.','Tabela części całkowitych i ostatecznej liczby slotów dla czterech kategorii, bilans 10.',
      (Source('Dokumenty w kategoriach; do dyspozycji 10 slotów',('Kategoria','Liczba dokumentów'),counts),),
      ('Oblicz udział kategorii jako 10 × liczba dokumentów kategorii / suma dokumentów.',
       'Przydziel każdej kategorii część całkowitą udziału. Zachowaj dokładną resztę z dzielenia całkowitego.',
       'Pozostałe sloty rozdaj po jednym od największej reszty do najmniejszej. Remis rozstrzygnij alfabetycznie rosnąco (A przed B).'),tuple(fields),
      ('Liczby slotów są nieujemnymi liczbami całkowitymi.','Suma ostatecznych przydziałów to dokładnie 10.','Remis nie jest rozstrzygany losowo.'))


def document_diff() -> ExperimentContent:
    old=(('s1','Otwórz zestaw'),('s2','Porównaj liczby'),('s3','Zapisz wynik'),('s4','Archiwizuj'),('s6','Zamknij szkic'),('s7','Zapisz notatkę'))
    new=(('s2','Porównaj liczby'),('s1','Otwórz kopię zestawu'),('s5','Dodaj identyfikator'),('s3','Zapisz wynik'),('s6','Zamknij szkic'),('s7','Dodaj notatkę'))
    before={id:(i,text) for i,(id,text) in enumerate(old,1)};after={id:(i,text) for i,(id,text) in enumerate(new,1)}
    statuses={};options=('added','removed','moved','text-changed','moved-and-text-changed','unchanged')
    for id in sorted(before.keys()|after.keys()):
        if id not in before:st='added'
        elif id not in after:st='removed'
        else:
            moved=before[id][0]!=after[id][0];changed=before[id][1]!=after[id][1]
            st='moved-and-text-changed' if moved and changed else 'moved' if moved else 'text-changed' if changed else 'unchanged'
        statuses[id]=st
    fields=tuple(token(id+'-change',f'{id}: rodzaj zmiany',st,'Porównaj po ID, nie po pozycji. Dla tego samego ID sprawdź osobno indeks (od 1) i dokładny tekst.',options) for id,st in statuses.items())
    fields+=(integer('changed-count','Liczba ID ze zmianą',sum(st!='unchanged' for st in statuses.values()),'Uwzględnij każde różne ID z added/removed/moved/text-changed/moved-and-text-changed dokładnie raz.'),)
    return ExperimentContent('document-diff','Rejestr zmian dokumentu po ID',('handover',),45,METHODS_COMPUTER,
      'Dwie fikcyjne wersje listy czynności mają zmienioną kolejność i tekst. Stabilne ID pozwala opisać faktyczną zmianę.','Rejestr zmian wszystkich ID z obu wersji i liczba zmienionych elementów.',
      (Source('Wersja przed, kolejność od góry',('ID','Tekst'),old),Source('Wersja po, kolejność od góry',('ID','Tekst'),new)),
      ('Zbuduj sumę zbiorów ID obu wersji. Brak przed to added, brak po to removed.',
       'Dla ID w obu wersjach porównaj pozycję liczoną od 1 oraz tekst. Przesunięcie to moved, zmiana tekstu text-changed, obie zmiany moved-and-text-changed.',
       'Gdy nie zmieniło się nic, wpisz unchanged. Licz każde ID raz, nawet jeśli zmieniły się dwa pola.'),fields,
      ('Przesunięty rekord nie jest dodany i usunięty tylko z powodu pozycji.','Dla ID obecnych w obu wersjach rozróżniasz tekst od kolejności.','Suma zmian odnosi się do różnych ID.'))


def test_traceability() -> ExperimentContent:
    reqs=(('R1','Zapis obecności'),('R2','Wskazanie wersji'),('R3','Przenoszenie notatki'),('R4','Opis konfliktu'),('R5','Czytelność listy'))
    tests=(('t1','R1','pass'),('t2','R1','fail'),('t3','R2','pass'),('t4','R3','pending'),('t5','R9','pass'),('t6','R2','pass'),('t7','R5','skipped'))
    choices=('failed','all-pass','pending','missing');fields=[]
    for key,label in reqs:
        linked=[status for _,r,status in tests if r==key]
        st='missing' if not linked else 'failed' if 'fail' in linked else 'all-pass' if all(x=='pass' for x in linked) else 'pending'
        fields.append(token(key.lower()+'-status',f'{key}: stan pokrycia',st,'Fail ma pierwszeństwo. Bez testów jest missing; wszystkie pass oznacza all-pass; reszta pending.',choices))
    known={k for k,_ in reqs};fields.append(integer('orphan-tests','Testy bez istniejącego wymagania',sum(r not in known for _,r,_ in tests),'Policz testy, których ID wymagania nie występuje w rejestrze wymagań.'))
    return ExperimentContent('test-traceability','Macierz wymagań i testów',('handover',),50,METHODS_COMPUTER,
      'Przygotuj czytelną notatkę o pokryciu fikcyjnej funkcji testami. Nie myl obecności testu z wynikiem ani wyniku z pełną gwarancją.','Tabela stanów pięciu wymagań i liczba osieroconych testów.',
      (Source('Wymagania fikcyjnego formularza',('ID','Wymaganie'),reqs),Source('Zapis testów',('Test','Wymaganie','Stan'),tests)),
      ('Połącz testy z wymaganiami dokładnie po ID. Nie dokładaj wymagania spoza rejestru.',
       'Brak testów to missing. W przeciwnym razie choć jeden fail daje failed, wszystkie pass dają all-pass, pozostałe kombinacje pending.',
       'Osobno policz testy, których wymaganie nie istnieje. Nie nazywaj all-pass dowodem pełnej poprawności.'),tuple(fields),
      ('Fail nie znika przez obecność innego testu pass.','Skipped i pending nie są zaliczeniem.','Osierocone testy nie podnoszą pokrycia istniejącego wymagania.'))


def three_way_merge() -> ExperimentContent:
    rows=(('f1','x','x','x'),('f2','a','A','a'),('f3','b','b','B'),('f4','c','C','C'),
          ('f5','d','D1','D2'),('f6','e',None,'e'),('f7','f',None,None))
    choices=('unchanged','use-a','use-b','both-agree','conflict');fields=[];statuses=[]
    for id,base,a,b in rows:
        st='unchanged' if a==b==base else 'both-agree' if a==b else 'use-a' if b==base else 'use-b' if a==base else 'conflict'
        statuses.append(st);fields.append(token(id+'-action',f'{id}: decyzja o scaleniu',st,'Porównaj oba warianty ze wspólną bazą. Null oznacza świadome usunięcie, nie brak odczytu.',choices))
    fields.append(integer('conflict-count','Ile konfliktów wymaga decyzji?',statuses.count('conflict'),'Policz ID zmienione różnie w obu wariantach, bez nadpisywania ich automatycznie.'))
    return ExperimentContent('three-way-merge','Notatka o zbieżnych i sprzecznych edycjach',('handover',),55,METHODS_COMPUTER,
      'Dwie osoby w fikcyjnym przykładzie zrobiły niezależne kopie listy wartości. Zestaw ich zmiany ze wspólną bazą, bez oceny osób.','Mapa decyzji dla każdego ID i lista konfliktów ujęta liczbowo.',
      (Source('Wartości fikcyjnych pól; null = świadome usunięcie',('ID','Baza','Wariant A','Wariant B'),rows),),
      ('Jeżeli A i B są identyczne z bazą, wybierz unchanged. Jeżeli A i B są jednakowe lecz inne niż baza, both-agree.',
       'Jeżeli tylko A różni się od bazy, use-a; jeżeli tylko B, use-b.',
       'Jeżeli obie kopie zmieniły bazę inaczej, conflict. Zostaw konflikt do uzgodnienia, bez arbitralnego nadpisania.'),tuple(fields),
      ('Rozróżniasz usunięcie null od nieznanej wartości.','Jednostronna zmiana nie jest konfliktem.','Niejednakowe dwustronne zmiany nie są scalane automatycznie.'))


BUILDERS=(clean_table,event_pairs,temporal_join,boundary_matrix,checksum_manifest,minimal_projection,counter_reset,
          workflow_trace,idempotent_log,dependency_dag,batch_size,allocation_rounding,document_diff,test_traceability,three_way_merge)
EXPERIMENTS=tuple(build() for build in BUILDERS)
