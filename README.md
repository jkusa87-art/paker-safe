# Paker Safe – Private Desktop
**0.2.0-alpha – experimental source preview / eksperymentalna wersja źródłowa.**

PL | Prywatny pulpit z lokalnym szyfrowanym sejfem. Nie jest piaskownicą ani maszyną wirtualną. Nie przechowuj jedynej kopii ważnych plików. Brak audytu zewnętrznego i interaktywnych testów Windows.

EN | Private desktop with a local encrypted vault. Not a sandbox or VM. Never store your only copy of important files here. No independent audit or interactive Windows UI testing yet.

## Windows
1. Install 64-bit Python 3.12 from python.org with Tcl/Tk.
2. Extract the source archive into a local folder (NTFS).
3. Run `run-windows.bat` (installs the pinned dependency from PyPI, then launches).
4. Create a new `.psafe` file with a unique, long passphrase. Keep a separate encrypted backup.
5. Import a test document, lock, reopen, export under a new filename and compare.

Alternatively: `python -m pip install -r requirements.txt`, then `python app.py`.
Tests: `python -m unittest discover -s tests -v`.

## PL — obecne możliwości
- Sejf AES-256-GCM z Argon2id, szyfrowanie treści i nazw.
- Import wielu plików w jednej transakcji, eksport kopii, usuwanie pozycji, szyfrowana kopia zapasowa i odtwarzanie pod nową nazwą.
- Zmiana hasła z ponownym uwierzytelnieniem i nową losową solą. Starsze kopie nadal wymagają starego hasła.
- Prywatny panel PL/EN, ręczna blokada i blokada po 5 min bezczynności okna.
- Skróty do istniejących aplikacji Portable EXE (bez izolacji i bez synchronizacji ich ustawień).
- Limit 16 MiB na plik, 64 MiB na zaszyfrowany kontener, 1000 pozycji.
- Eksport nie zastępuje istniejących plików. Import NIE usuwa oryginału.
- Zapomnianego hasła nie można odzyskać. Kopia kontenera wymaga tego samego hasła.

## EN — current capabilities
- AES-256-GCM and Argon2id vault, including encrypted filenames.
- Transactional multi-file import, export copies, delete entries, encrypted backup and restore to a new filename.
- Password rotation with reauthentication and a new random salt. Older backups still need the old password.
- PL/EN workspace, manual lock and 5-minute in-window inactivity lock.
- Shortcuts to existing Portable EXEs (no isolation or profile synchronization).
- 16 MiB per file, 64 MiB encrypted container, 1000 entries.
- Export refuses to overwrite existing files. Import does not delete the original.
- No forgotten-password recovery; backup requires the passphrase in use when it was created.

See [security architecture](docs/SECURITY.md), [technical roadmap](docs/ROADMAP.md) and [test results](docs/TESTS.md).
