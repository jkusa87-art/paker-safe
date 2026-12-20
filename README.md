# Paker Safe – Private Desktop
**0.6.0-alpha – experimental source preview / eksperymentalna wersja źródłowa.**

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
- Zapomnianego hasła nie można odzyskać. Kopia kontenera wymaga tego samego hasła.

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
- No forgotten-password recovery; backup requires the passphrase in use when it was created.

See [security architecture](docs/SECURITY.md), [technical roadmap](docs/ROADMAP.md) and [test results](docs/TESTS.md).

New vaults use PSafe2; existing PSafe1 vaults open unchanged. Migration is optional and creates a new file without changing the source. Empty folders are not retained; links/junctions are refused. Export tree creates a new directory and refuses ambiguous duplicate paths. Large operations run in one background worker with cooperative cancellation and a progress indicator. The vault view is hidden while working; lock/exit requests wait for a safe stop. Progress shows processed data by phase, not an estimated percentage. Do not synchronize live SQLite containers.

### Cloud folder snapshot / Kopia do folderu chmury (bez API)
Select a writable **local** folder that supports hard links, explicitly confirm and re-enter the vault password. The app creates and reopens an encrypted copy to verify it, then publishes under a unique timestamp/random filename. The external sync client, if configured, owns the cloud upload. Never put the live opened database into a sync folder. Snapshots accumulate: manage retention manually, and remember old snapshots are still protected by the password used when created. Cloud provider may observe size/timing; no account or credential is stored.

### Google Drive API — experimental / wersja testowa
PL: w Google Cloud Console włącz Drive API, skonfiguruj ekran zgody OAuth, użytkowników testowych i klienta **Desktop app**. Pobierz JSON konfiguracji do prywatnego katalogu (nie do repozytorium). W Paker Safe wybierz „Połącz Dysk Google”, wskazując JSON. Zaloguj się w systemowej przeglądarce i potwierdź zakres drive.file. Otwórz sejf i wybierz przesłanie kopii; przywracanie z Dysku wybierzesz z zablokowanego ekranu po połączeniu. Hasło sejfu służy wyłącznie lokalnie do uwierzytelnienia i kontroli kopii. Blokada sejfu odrzuca token. Kopia przesyłana jest jako nowy obiekt, nie nadpisuje starych. Pobieranie sprawdza oznaczenie, rozmiar, sumę kontrolną oraz uwierzytelnienie szyfrowania przed publikacją nowego pliku lokalnego.

EN: enable Drive API, configure the OAuth consent screen/test users and create a Desktop app OAuth client in Google Cloud Console. Download its JSON to a private directory outside the repository. Connect via Paker Safe and authorize drive.file in the system browser. Upload an unlocked vault as a new snapshot; restore from the locked screen into a new local file. The app drops its in-memory access token on vault lock/disconnect. No persistent token, background sync, cloud deletion, or automatic reattempt after a network failure. Cloud credentials and end-to-end live API testing are not yet configured or performed; simulated API tests only. Large transfers run in the background; cancellation is cooperative and can wait for a network request or atomic commit. Check Google Drive after cancellation because a remote copy may already exist. The resumable-upload protocol is used for chunks; resuming interrupted sessions across runs is not implemented. You may need basic OAuth app verification before wider distribution.

Google documentation: https://developers.google.com/identity/protocols/oauth2/native-app ; https://developers.google.com/workspace/drive/api/guides/api-specific-auth ; https://developers.google.com/workspace/drive/api/guides/manage-uploads
