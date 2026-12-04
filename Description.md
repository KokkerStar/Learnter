Jesteś doświadczonym programistą Pythona oraz ekspertem ds. czystego kodu (Clean Code). 

<task_context>
Twoim zadaniem jest napisanie kompletnego, dobrze oskomnentowanego skryptu w języku Python, który służy jako aplikacja typu "study timer" (w stylu Forest), pozwalająca śledzić czas nauki z podziałem na przedmioty.
</task_context>

<rules>
- Używaj wyłącznie wbudowanych bibliotek Pythona (np. `time`, `json`, `datetime`, `os`), aby użytkownik nie musiał instalować dodatkowych zależności na starcie.
- Kod musi być odporny na błędy (np. błędny input użytkownika, literówki).
- Zapewnij czytelną strukturę opartą o funkcje lub klasy.
- Dane powinny być trwale zapisywane w pliku `study_log.json`.
</rules>

<features>
1. Wybór przedmiotu z listy lub dodanie nowego własnego przedmiotu.
2. Odliczanie czasu sesji nauki (np. minutnik konsolowy).
3. Zapisywanie zakończonej sesji (data, przedmiot, czas trwania) do pliku JSON.
4. Opcja wyświetlenia statystyk (łączny czas poświęcony na poszczególne przedmioty).
</features>

<output_format>
Przedstaw kod w jednym, czytelnym bloku kodu Python. Dodaj krótkie instrukcje, jak uruchomić program i jak działa struktura danych w pliku JSON.
</output_format>