# Paker Safe – Private Desktop
**0.8.4-alpha – experimental source preview / eksperymentalna wersja źródłowa.**

PL | Prywatny pulpit z lokalnym szyfrowanym sejfem. Nie jest piaskownicą ani maszyną wirtualną. Nie przechowuj jedynej kopii ważnych plików. Brak audytu zewnętrznego i interaktywnych testów Windows.

EN | Private desktop with a local encrypted vault. Not a sandbox or VM. Never store your only copy of important files here. No independent audit or interactive Windows UI testing yet.

## Windows
1. Install 64-bit Python 3.12 from python.org with Tcl/Tk.
2. Extract the source archive into a local folder (NTFS).
3. Run `run-windows.bat` (installs the pinned dependency from PyPI, then launches).
4. Create a new `.psafe2` file with a unique, long passphrase. Keep a separate encrypted backup.
5. Import a test document, lock, reopen, export under a new filename and compare.

Alternatively: `python -m pip install -r requirements.txt`, then `python app.py`.
Tests: `python -m unittest discover -s tests -v`.

## PL — obecne możliwości
- Sejf AES-256-GCM z Argon2id, szyfrowanie treści i nazw.
- Import wielu plików w jednej transakcji, eksport kopii, usuwanie pozycji, szyfrowana kopia zapasowa i odtwarzanie pod nową nazwą.
- Zmiana hasła z ponownym uwierzytelnieniem i nową losową solą. Starsze kopie nadal wymagają starego hasła.
- Prywatny panel PL/EN, ręczna blokada i blokada po 5 min bezczynności okna.
- Skróty do istniejących aplikacji Portable EXE (bez izolacji i bez synchronizacji ich ustawień).
- Nowy format PSafe2: szyfrowane fragmenty 1 MiB, import folderów, eksport struktury, kontrola integralności. Testowany plik 70 MiB. Limit projektowy: 1 TiB na plik, 10 000 pozycji, zależny od systemu plików i wolnego miejsca; nie był testowany przy maksymalnym rozmiarze. Stary PSafe1: 16 MiB/plik, 64 MiB/kontener, 1000 pozycji.
- Migracja PSafe1 do nowego PSafe2: oryginał zachowany, nowa kopia weryfikowana przed publikacją.
- Wersjonowane kopie do lokalnego folderu lub bezpośrednio na Dysk Google (eksperymentalna integracja API, wymaga własnego klienta OAuth Desktop i konfiguracji projektu).
- Wyszukiwanie nazw i ścieżek wewnątrz odblokowanego sejfu, skrót Ctrl+L do blokady.
- Duże operacje w tle, wskaźnik etapu i przetworzonych MiB, anulowanie w bezpiecznych punktach. Blokada i wyjście czekają na bezpieczne zakończenie.
- Eksport nie zastępuje istniejących plików. Import NIE usuwa oryginału.
- Opcjonalny zestaw awaryjny dla PSafe2: zaszyfrowany plik PSafeK i osobny losowy kod. Odzyskuje nową kopię z nowym hasłem, bez nadpisywania oryginału. Bez hasła lub wcześniej przygotowanego kompletnego zestawu odzyskanie nie jest możliwe.

## EN — current capabilities
- AES-256-GCM and Argon2id vault, including encrypted filenames.
- Transactional multi-file import, export copies, delete entries, encrypted backup and restore to a new filename.
- Password rotation with reauthentication and a new random salt. Older backups still need the old password.
- PL/EN workspace, manual lock and 5-minute in-window inactivity lock.
- Shortcuts to existing Portable EXEs (no isolation or profile synchronization).
- PSafe2: 1 MiB authenticated chunks, folder import and tree export, integrity verification. Tested with a 70 MiB file. Design cap 1 TiB per file, 10,000 entries, subject to disk/filesystem; maximum untested. Legacy PSafe1: 16 MiB/file, 64 MiB/container, 1000 entries.
- Verified non-destructive PSafe1-to-PSafe2 migration.
- Versioned snapshots to a selected local folder or directly to Google Drive (experimental API integration, requires desktop OAuth client and project configuration).
- Search filenames and paths in the unlocked vault; Ctrl+L locks.
- Background operations with phase/processed MiB display and cooperative cancellation. Lock and exit defer until safe stop.
- Export refuses to overwrite existing files. Import does not delete the original.
- Optional PSafe2 recovery kit: encrypted PSafeK file and separate random recovery code. Restores a new copy with a new password without overwriting the original. Without the password or complete previously generated kit, recovery is unavailable.

See [security architecture](docs/SECURITY.md), [technical roadmap](docs/ROADMAP.md) and [test results](docs/TESTS.md).

New vaults use PSafe2; existing PSafe1 vaults open unchanged. Migration is optional and creates a new file without changing the source. Empty folders are not retained; links/junctions are refused. Export tree creates a new directory and refuses ambiguous duplicate paths. Large operations run in one background worker with cooperative cancellation and a progress indicator. The vault view is hidden while working; lock/exit requests wait for a safe stop. Progress shows processed data by phase, not an estimated percentage. Do not synchronize live SQLite containers.

### Cloud folder snapshot / Kopia do folderu chmury (bez API)
Select a writable **local** folder that supports hard links, explicitly confirm and re-enter the vault password. The app creates and reopens an encrypted copy to verify it, then publishes under a unique timestamp/random filename. The external sync client, if configured, owns the cloud upload. Never put the live opened database into a sync folder. Snapshots accumulate: manage retention manually, and remember old snapshots are still protected by the password used when created. Cloud provider may observe size/timing; no account or credential is stored.

### Google Drive API — experimental / wersja testowa
PL: w Google Cloud Console włącz Drive API, skonfiguruj ekran zgody OAuth, użytkowników testowych i klienta **Desktop app**. Pobierz JSON konfiguracji do prywatnego katalogu (nie do repozytorium). W Paker Safe wybierz „Połącz Dysk Google”, wskazując JSON. Zaloguj się w systemowej przeglądarce i potwierdź zakres drive.file. Otwórz sejf i wybierz przesłanie kopii; przywracanie z Dysku wybierzesz z zablokowanego ekranu po połączeniu. Hasło sejfu służy wyłącznie lokalnie do uwierzytelnienia i kontroli kopii. Blokada sejfu odrzuca token. Kopia przesyłana jest jako nowy obiekt, nie nadpisuje starych. Pobieranie sprawdza oznaczenie, rozmiar, sumę kontrolną oraz uwierzytelnienie szyfrowania przed publikacją nowego pliku lokalnego.

EN: enable Drive API, configure the OAuth consent screen/test users and create a Desktop app OAuth client in Google Cloud Console. Download its JSON to a private directory outside the repository. Connect via Paker Safe and authorize drive.file in the system browser. Upload an unlocked vault as a new snapshot; restore from the locked screen into a new local file. The app drops its in-memory access token on vault lock/disconnect. No persistent token, background sync, cloud deletion, or automatic reattempt after a network failure. Cloud credentials and end-to-end live API testing are not yet configured or performed; simulated API tests only. Large transfers run in the background; cancellation is cooperative and can wait for a network request or atomic commit. Check Google Drive after cancellation because a remote copy may already exist. The resumable-upload protocol is used for chunks; resuming interrupted sessions across runs is not implemented. You may need basic OAuth app verification before wider distribution.

Google documentation: https://developers.google.com/identity/protocols/oauth2/native-app ; https://developers.google.com/workspace/drive/api/guides/api-specific-auth ; https://developers.google.com/workspace/drive/api/guides/manage-uploads

### Odzyskiwanie awaryjne / Offline recovery
1. W odblokowanym PSafe2 wybierz Klucz awaryjny / Recovery kit i ponownie podaj obecne hasło. Zapisz plik PSafeK pod nową nazwą.
2. Zapisz wyświetlony 52-znakowy kod (grupy oddzielone myślnikami) w niezależnym bezpiecznym miejscu. Nie przechowuj kodu razem z plikiem PSafeK. Program nie zapisuje sekretu ani nie umieszcza go automatycznie w schowku.
3. Jeżeli zapomnisz hasła, wybierz Odzyskaj sejf / Recover vault na ekranie zablokowanym. Wskaż oryginał lub pasującą kopię PSafe2, PSafeK, kod oraz nowe hasło i nowy plik docelowy. Weryfikacja obejmuje wszystkie fragmenty.
4. Po zmianie hasła lub odzyskaniu utwórz nowy zestaw. Stary zestaw nadal może odszyfrować pasujące wcześniejsze kopie. Można utworzyć kilka zestawów dla tej samej wersji hasła; wszystkie są wtedy ważne. Nie publikuj kodu/PSafeK w GitHub, e-mailu ani komunikatorze.

English: open an unlocked PSafe2, reauthenticate, save a new PSafeK and securely record the displayed code separately. To recover, select a matching original/backup, kit, code, new password and a new destination. Original unchanged; new output verified. Both pieces together grant full decryption access to matching snapshots. A password change invalidates kits for the current generation, not older snapshots. No external service or master backdoor. If the code dialog is closed or cancelled before recording, create a new kit. Test recovery using a disposable vault before relying on it.

## Windows build candidate / Pakiet testowy Windows

CI builds a Windows x64 standalone folder using PyInstaller only after both OS test jobs pass, then runs the bundled GUI/crypto smoke test and uploads an unsigned ZIP and SHA-256 as a workflow artifact. Extract the entire folder before launching PakerSafe.exe. Not a signed installer or a stable update; do not add it to the production Paker catalog. A manually verified signed installer and external security review remain release gates.

CI tworzy samodzielny folder Windows x64 po zaliczeniu obu zestawów testów, uruchamia test startowy aplikacji i szyfrowania, a następnie zapisuje niepodpisany ZIP i SHA-256 jako artefakt workflow. Rozpakuj cały folder przed uruchomieniem PakerSafe.exe. To nie jest podpisany instalator ani stabilna aktualizacja; nie dodawać do produkcyjnego katalogu Paker. Wymagane są nadal testy ręczne, podpisanie instalatora i niezależny audyt bezpieczeństwa.

## 0.8.0-alpha: session privacy / prywatność sesji

PL: Na Windows program próbuje zarejestrować powiadomienia bieżącej sesji (blokada, wylogowanie, rozłączenie) i obsługuje sygnał uśpienia. Blokada okna następuje również przy minimalizacji. W trakcie pracy w tle blokada anuluje operację i zamyka sejf dopiero po bezpiecznym zakończeniu. Stan rejestracji jest widoczny; w razie niepowodzenia pozostaje blokada ręczna, czasowa i przy minimalizacji. Nie jest to izolacja procesów; zewnętrzne programy, wyeksportowane pliki i natywne okna dialogowe mogą pozostać niezabezpieczone. Dostarczenie rzeczywistych komunikatów Windows wymaga ręcznego testu.

EN: Windows session notifications (lock, logoff and disconnect) and suspend signals are handled on a best-effort basis; minimizing the window also requests lock. Background work is cancelled cooperatively before closing the vault. The UI shows registration status; if unavailable, manual, idle and minimize lock still apply. External processes, exported files and native dialogs are not isolated. Real OS events require manual acceptance testing.

## 0.8.1-alpha: encrypted Portable folders / szyfrowane foldery Portable

PL: Wybierz **Dodaj pakiet Portable**, wskaż zaufany folder zawierający EXE i nazwę pakietu. Program kopiuje pliki oraz podfoldery do PSafe2, nie uruchamia EXE, nie usuwa oryginału i nie zmienia formatu sejfu. Aby wydobyć pakiet, wybierz dowolny jego plik i **Eksportuj wybrany folder**. Powstaje nowy niezaszyfrowany folder zawierający tylko dane wybranego pakietu. Nie jest to bezpieczne środowisko uruchomieniowe ani automatyczna synchronizacja profilu; pamięć, rejestr Windows i zapisy aplikacji poza folderem nie są chronione przez Paker Safe. Nie eksportuj na niezaufany lub współdzielony dysk. Puste foldery nie są zapisywane.

EN: Choose **Import Portable package** and select a trusted EXE-containing folder and package label. Files are copied into PSafe2 without launching executables, deleting originals or changing the vault format. Select any contained file and **Export selected folder** to create a fresh plaintext folder containing only that package. No automatic execution, process isolation, profile synchronization or protection of external registry/files. Empty directories are not stored.

## 0.8.2-alpha: organize vault files / porządkowanie plików

PL: Wybierz plik i **Zmień nazwę / przenieś**, a następnie wpisz ścieżkę względną wewnątrz sejfu, np. Dokumenty/2026/faktura.pdf. Identyfikator pliku i jego zaszyfrowane fragmenty pozostają niezmienione; zmienia się wyłącznie szyfrowany manifest. Kolizje nazw i ścieżki nieprzenośne są odrzucane. **Usuń cały folder** usuwa wszystkie pliki wybranego folderu najwyższego poziomu po wyraźnym potwierdzeniu nazwy i liczby plików, w jednej transakcji. Nie usuwa oryginałów poza sejfem ani kopii zapasowych. Nie jest to bezpieczne nadpisanie dysku. Wymaga PSafe2.

EN: Select a file and **Rename / move** using a relative vault path. The file ID and encrypted chunks remain unchanged; only the authenticated encrypted manifest changes. Collisions and invalid paths are rejected. **Remove entire folder** deletes all files in the selected top-level folder after confirming its name and file count, in one transaction. Host originals and backups remain; this is not physical secure erasure. PSafe2 only.

## 0.8.3-alpha: encrypted folder copy / szyfrowana kopia folderu

PL: Wybierz plik z folderu najwyższego poziomu, kliknij **Szyfrowana kopia folderu**, podaj obecne hasło, inne nowe hasło (minimum 12 znaków) i nową ścieżkę .psafe2. Program tworzy osobny sejf zawierający wyłącznie ten folder, z niezależnym identyfikatorem i kluczem. Sprawdza integralność źródła, ponownie szyfruje fragmenty w pamięci, sprawdza odzyskane wartości w kopii i nie nadpisuje istniejących plików. Nowy sejf można otworzyć na innym komputerze; nie jest to synchronizacja ani automatyczny import profilu przeglądarki. Zachowaj osobne hasło i kopie zapasowe. Oryginał pozostaje bez zmian.

EN: Select a file in a top-level folder and choose **Encrypted folder copy**. Enter the current password and a different new password (at least 12 characters), and choose a new .psafe2 file. Only that folder is copied to an independent vault. The source is authenticated, chunks re-encrypted in memory, and the copy verified before non-overwriting publication. It can be opened on another computer; this is not browser-profile automation or synchronization. Keep its separate password and backups.

## 0.8.4-alpha: import encrypted packages / import zaszyfrowanych pakietów

PL: W otwartym PSafe2 wybierz **Importuj szyfrowany folder**. Wskaż osobny plik PSafe2 z jednym folderem, podaj jego hasło oraz wolną nazwę folderu w docelowym sejfie. Program weryfikuje źródło, ponownie szyfruje zawartość kluczem bieżącego sejfu i sprawdza każdą kopię przed zatwierdzeniem jednej transakcji. Nie tworzy pośrednich jawnych plików ani nie nadpisuje danych. Nie importuje skrótów, plików głównych ani mieszanych sejfów. Plik źródłowy pozostaje; może powstać zwykły plik blokady .lock. Program nie uruchamia aplikacji ani nie synchronizuje automatycznie profili.

EN: With a PSafe2 open, choose **Import encrypted folder**. Select a separate single-folder PSafe2, provide its password and a free destination folder name. The package is authenticated and re-encrypted under the destination key, then checked within one transaction. No plaintext staging or overwrite; shortcuts, root files and mixed vaults are refused. Source data remains; a normal .lock sidecar may be created. No automatic app execution or profile synchronization.

## 0.8.5-alpha — verified local backups / zweryfikowane kopie lokalne

PL: Zapis kopii PSafe2 (również przy odtwarzaniu) ponownie otwiera tymczasowy zaszyfrowany plik, sprawdza jego identyfikator, generację hasła, manifest i wszystkie fragmenty oraz porównuje zaszyfrowane rekordy ze źródłem. Dopiero wtedy zapisuje kopię pod nową nazwą; nigdy nie nadpisuje istniejącego pliku. Błąd lub anulowanie przed publikacją usuwa katalog roboczy. Weryfikacja wydłuża operację; korzystaj z niezależnych kopii i okresowo sprawdzaj ich odtwarzanie. Nie chroni przed późniejszą awarią nośnika ani przed złośliwym oprogramowaniem działającym podczas korzystania z sejfu.

EN: PSafe2 backup and restore reopen the staged encrypted database, validate identity, password generation, manifest and every chunk, and compare encrypted rows against the source before non-overwriting publication. Failure or cancellation before publication cleans the staging directory. Verification takes extra time; maintain independent copies and periodically test restoration. It does not protect against later storage failure or malware running during vault access. Legacy PSafe1 behavior is unchanged.
