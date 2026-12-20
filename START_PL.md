# Watchline — projekt 18

## Jak uruchomić

1. Rozpakuj cały ZIP. Wejdź do katalogu ai-cybersecurity-assistant.
2. Kliknij dwukrotnie start_windows.bat. W PowerShell w VS Code możesz użyć `.\start_windows.bat`. Potrzebujesz Pythona 3.12–3.14 z poleceniem py. Pierwsze uruchomienie pobiera biblioteki.
3. Przeglądarka otworzy się automatycznie. Jeśli tak się nie stanie, skopiuj adres po słowie Watchline w terminalu. Pozostaw terminal otwarty. Ctrl+C zatrzyma program.
4. W razie problemu sprawdź wersję przez `py -V`. Do podstawowego demo nie potrzebujesz Dockera, klucza API ani Ollamy.

## Pierwsze dochodzenie

Panel otwiera fikcyjny dziennik. Zawiera 31 wierszy. Jeden się powtarza, więc program analizuje 30 zdarzeń i tworzy pięć spraw. Kilka spraw może dotyczyć tego samego użytkownika.

1. Wybierz pierwszą sprawę ROLE-EV-027. W Evidence widać cztery nieudane logowania, późniejsze udane logowanie i nadanie roli. Wszystkie dotyczą tego samego konta i urządzenia.
2. Otwórz Incident brief i kliknij Create local summary. Porównaj identyfikatory źródeł z zakładką Evidence.
3. W polu notatki wpisz „Sprawdzić zgodę na zmianę roli”. Ustaw Escalate. To oznaczenie do dalszej analizy. Program nie wysyła wiadomości i nie blokuje kont.
4. Otwórz Unusual export volume. Model k-NN porównuje rozmiar eksportu z rozmiarami wcześniejszych eksportów użytkownika. Przyjrzyj się trzem najbliższym przykładom. Duży eksport może wynikać z cyklicznego raportu.
5. Kliknij Export report. Raport JSON zapisuje wszystkie sprawy z notatkami i dowodami. Odświeżenie strony usuwa robocze decyzje. Import logs służy do wczytywania dzienników JSONL, a nie raportów.

## Ćwiczenie z Pythona

Kliknij Sample JSONL i zapisz kopię pliku. Otwórz ją w VS Code. W zdarzeniu EV-028 zmień wartość size_kib z 16384 na 620. Zapisz plik i wybierz Import logs. Liczba spraw powinna spaść z pięciu do czterech. Sprawdź w watchline/engine.py, jak funkcja neighbors oblicza odległość.

Testy uruchomisz w terminalu poleceniem `.\.venv\Scripts\python.exe -m unittest -v`.

## Opcjonalnie z lokalnym modelem językowym

Jeśli używasz lokalnej Ollamy, sprawdź nazwy zainstalowanych modeli przez `ollama list`. W PowerShell wpisz `$env:WATCHLINE_MODEL="nazwa-modelu"`, zastępując nazwę swoim lokalnym modelem. Uruchom `.\start_windows.bat` w tym samym oknie. Kliknij Draft with Ollama. Przy braku odpowiedzi lub błędnych źródłach program użyje szablonu. Zawsze porównaj tekst z dowodami.

Do testów używaj tylko fikcyjnych danych. Nie wczytuj służbowych logów ani danych klientów.
