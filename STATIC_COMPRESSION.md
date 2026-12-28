# Kompresja wyłącznie statycznych materiałów publicznych

**Rekomendacja:** warto rozważyć ten mały patch po ponownej integracyjnej
regresji. W sparowanym lokalnym teście sieciowym oszczędza ok. 67% bajtów
początkowych zasobów CSS/JS/fontów i połowę czasu cold-load. Nie zmienia
interfejsu, danych, algorytmu rekomendacji, banku prób ani odpowiedzi API.

## Dlaczego nie globalny GZipMiddleware?

W używanej lokalnie wersji Starlette 1.6 `GZipMiddleware` wykrywa substring
`gzip` w `Accept-Encoding`, także gdy klient jawnie deklaruje `gzip;q=0`.
Kompresowanie całego API mogłoby ponadto naruszyć oczekiwaną separację
publicznych i osobistych danych. Nadpisanie nagłówków FileResponse po
warunkowym GET grozi współdzieleniem silnego ETag pomiędzy kompresją a
identity. Dlatego nie dodajemy ogólnego middleware do aplikacji.

`static_compression.PublicStaticFiles` jest ograniczonym rozszerzeniem
istniejącego serwera plików statycznych (dotychczasowe mechanizmy lokalizacji
plików i identity FileResponse pozostają). Jedyna integracja to zmiana dwóch
wierszy w `main.py`: import i konstruktor istniejącego mount `/static`.
Kompresujemy tylko zaufane lokalne `.css`, `.js`, `.mjs`, `.svg`, `.ttf`,
`.otf`. Nie HTML, JSON/API, eksporty, treści użytkownika ani potencjalne
przyszłe załączniki. Żadna nowa zależność runtime, plik sidecar, reguła
hostingu, pamięć użytkownika ani operacja sieciowa.

## Bezpieczeństwo i HTTP

- Start serwera tworzy jednorazowe warianty gzip w pamięci, z niezmiennych
  publicznych danych. 128 plików maks., plik do 512 KiB, łączny odczyt 4 MiB
  (do jednego dodatkowego bajtu na plik w celu wykrycia zmiany rozmiaru);
  oszczędność musi wynosić co najmniej 128 B. Skompresowany snapshot jest
  mniejszy od budżetu; brak per-request cache growth. Domyślne pominięcie
  dowiązań i plików wychodzących poza publiczny katalog.
- To wzorzec dla niemodyfikowalnych plików wydania. Jeśli aktualny stat już
  nie odpowiada fingerprintowi (rozmiar, mtime_ns, ctime_ns, inode, device),
  nie wysyłamy starego gzip. Przy braku zaakceptowanego identity dajemy 406
  dla znanego wariantu; poza tym zwykłe identity. Zmiany dev assetów nie są
  ponownie kompresowane bez restartu. Nie gwarantujemy atomowego przełączania
  dowolnie zmienianego katalogu edycyjnego podczas równoczesnych żądań.
- Dokładna, case-insensitive negocjacja typu i `q` z pełną składnią jakości.
  Jawna odmowa gzip wygrywa z wildcard; preferencja identity respektowana.
  Brak nagłówka oznacza konserwatywnie identity; przy wadliwej składni lub
  sprzecznych powtórzeniach wracamy do identity zamiast zgadywać gzip.
  Limit 4096 znaków na łączny Accept-Encoding dla parsera.
- Znany wariant, którego obie reprezentacje jawnie wykluczono, zwraca pusty
  406. Niekompresowane ścieżki (np. HTML, API, bardzo małe pliki) mają stare
  zachowanie, w tym brak nowej globalnej negocjacji i 406.
- `Vary: Accept-Encoding` w odpowiedziach znanych wariantów identity/gzip,
  także 304. ETag gzip jest SHA-256 *zakodowanych* bajtów, niezależny od
  dotychczasowego ETag identity; `If-None-Match` exact/weak, obcy tag i data
  `If-Modified-Since` przetestowane osobno, gzip 304 respektuje też `*`.
  `HEAD` daje nagłówki wybranej reprezentacji, ale nie wysyła body.
- Range i If-Range obsługiwane przez dotychczasowy FileResponse identity,
  gdy identity jest dozwolone. Dla klienta, który akceptuje tylko gzip,
  pełne gzip 200 bez częściowego Content-Range (dozwolone zignorowanie
  Range). Brak nowego algorytmu obsługi złożonych zakresów. Odpowiedzi
  technicznych błędów zakresu pozostają niekompresowane.
- `PrivacyMiddleware` działa zewnętrznie jak wcześniej. Wszystkie testowane
  odpowiedzi zachowują `Cache-Control: no-store`, CSP, nosniff, no-referrer,
  X-Frame-Options i Permissions-Policy; brak cookies. Brak kompresji treści
  z endpointów, błędów prywatnych, openapi, HTML. Kod nie ujawnia żadnych
  danych prywatnych. Nie otwiera dodatkowej ścieżki dostępu do plików.

## Dane pomiarowe (lokalny Uvicorn, Chromium headless)

Punkt odniesienia `wave7-pre`; dokładnie ten sam katalog statyczny w obu
wersjach (`diff -qr` bez zmian). Wariant zmienia wyłącznie montowanie statyczne
oraz nowy moduł. Realne pomiary wire nie są szacowanym rozmiarem gzip.

**Cold start:** cache wyłączony, ten sam scenariusz landing → lab → warianty
→ tabela/diagram → prawidłowa odpowiedź → casebook → prawidłowy wynik.
Na wolnym profilu CDP: CPU 4× wolniejsze, latency 180 ms, 256 KiB/s down i
128 KiB/s up; po 3 alternowane pary old/new na każdym viewport. Lokalny test
bez spowolnienia ma tylko jedną parę na viewport, nie podstawę do uogólnień.

| Viewport | Stary cold-load | Nowy cold-load | Zmiana | n na wariant |
|---|---:|---:|---:|---:|
| 390, throttled mediana | 5044.4 ms | 2486.3 ms | −50.7% | 3 |
| 1440, throttled mediana | 5027.7 ms | 2414.0 ms | −52.0% | 3 |
| 390, bez throttlingu | 258.1 ms | 248.1 ms | −3.9% | 1 |
| 1440, bez throttlingu | 181.9 ms | 285.2 ms | +56.8% | 1 |

42 załadowane na zimno statyczne zasoby, **1 092 220 B → 356 857 B na wire
(−67.33%)**, dokładnie 1 092 220 B po dekodowaniu w każdej próbie. W 16 pełnych
przebiegach scenariusza brak błędów JS/HTTP/obcych requestów i poziomego
overflow. Nie ogłaszamy poprawy szybkości interakcji CPU ani desktopowego
cold-start w szybkiej sieci: wyniki jednostkowe są zmienne, 1440 native był
nawet wolniejszy. N=3 to mediana, nie p95. To emulacja lokalna, nie fizyczny
telefon, rzeczywisty operator sieci, produkcyjny serwer lub CDN.

**Raw HTTP (bez dekodowania po stronie klienta):** 216 żądań do dwóch
rzeczywistych loopback Uvicorn; 45/45 statycznych plików (w tym 41 gzip),
1 109 156 B → 373 793 B gdy poproszono o gzip, dokładne bajty źródła i
Content-Type identyczne. Brak Accept-Encoding daje te same bajty co stary
serwer. Dodatkowo raw GET/HEAD, q=0/406, ETag gzip/identity, If-None-Match,
If-Modified-Since, Range/If-Range oraz 6 reprezentatywnych API/starych ścieżek
GET/POST byte-identical w tym błędna odpowiedź POST. Każdy z 216 response miał
wcześniejsze wymagane nagłówki prywatności/bezpieczeństwa.

Lokalna jednorazowa ocena kompresji wszystkich 42 kwalifikujących się plików
~26 ms w tym środowisku; nie jest to pomiar pełnego startu procesu. Snapshot
41 plików bez zmiany źródła i cap 4 MiB. Brak dodatkowego kosztu kompresji
na każde żądanie, ale service workerów, wielu procesów, CPU kontenera,
proxy/CDN lub reverse proxy kompresującego ponownie nie testowano.

## Testy i dowody

- `python -B -m unittest discover -s tests -p test_static_compression.py -v`
  **7/7** grup, wszystkie 41 wariantów, negocjacja, warunkowe odpowiedzi,
  zakresy, stale snapshot, ograniczenie pamięci i wyłączenie API. Test zmiany
  pliku zachowuje mtime i rozmiar, sprawdza ctime i brak starej reprezentacji.
- `proof/http_compare.py` / `proof/http-result.json` (216 rzeczywistych
  requestów), `proof/browser_compare.py` / `proof/browser_measure.py` /
  `proof/browser-result.json` (16 sesji Chromium, surowe pomiary).
  Skrypty zakładają sąsiednią kopię `wave7-pre` i istniejące środowisko
  Playwright, `/tmp/chromium`; nie są runtime aplikacji.

Wszystko w izolowanej kopii `static-gzip-proto`; żadnego push, merge,
wdrożenia lub zmiany użytkownikowi. Przed zastosowaniem na hostingu z CDN
sprawdź, czy proxy już obsługuje gzip/Brotli i nie powiela tej warstwy.
