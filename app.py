"""Paker Safe – experimental desktop application."""
import os
import sqlite3
import queue
import threading
from pathlib import Path
import subprocess
import time
import sys
import tempfile
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

from vault import Vault, VaultError, safe_name
from vault2 import ChunkVault, vault_type
from transfers import migrate_legacy, create_snapshot, copy_encrypted_folder, import_encrypted_folder
from drive import DriveError, authorize
from operations import Task
from recovery import create_kit, recover_copy
from session_guard import SessionGuard

VERSION = "0.8.5-alpha"
STRINGS = {
    "title": ("Prywatny pulpit", "Private desktop"),
    "make_recovery": ("Klucz awaryjny", "Recovery kit"),
    "recover": ("Odzyskaj sejf", "Recover vault"),
    "recovery_notice": ("Zapiszesz zaszyfrowany plik PSafeK i otrzymasz jednorazowo wyświetlony kod. Do odzyskania potrzebujesz obu oraz kopii sejfu. Przechowuj kod oddzielnie od pliku. Zmiana hasła wymaga nowego zestawu. Kontynuować?", "Save an encrypted PSafeK file and receive a code displayed once. Recovery requires both and a vault copy. Store the code separately from the file. Password changes require a new kit. Continue?"),
    "recovery_display": ("Zapisz ten kod bezpiecznie, osobno od pliku PSafeK. Nie zostanie zapisany przez program ani ponownie wyświetlony.", "Store this code securely, separately from the PSafeK file. The app does not save or redisplay it."),
    "recovery_prompt": ("Kod awaryjny z zestawu PSafeK", "Recovery code from the PSafeK kit"),
    "recovery_code": ("Nieprawidłowy format kodu awaryjnego.", "Invalid recovery code format."),
    "recovery_mismatch": ("Zestaw nie pasuje do tego sejfu lub jego wersji hasła.", "Kit does not match this vault or password generation."),
    "recovery_done": ("Odzyskano i zweryfikowano nową kopię. Oryginał zachowany. Utwórz nowy zestaw awaryjny.", "New copy recovered and verified. Original preserved. Create a new recovery kit."),
    "recovery_close": ("Zamknij kod", "Close code"),

    "working": ("Przetwarzanie…", "Working…"),
    "authenticating": ("Uwierzytelnianie", "Authenticating"),
    "reading": ("Odczyt", "Reading"),
    "writing": ("Zapis", "Writing"),
    "encrypting": ("Szyfrowanie", "Encrypting"),
    "verifying": ("Weryfikacja", "Verifying"),
    "copying": ("Kopiowanie", "Copying"),
    "publishing": ("Zatwierdzanie zapisu", "Publishing"),
    "uploading": ("Wysyłanie do chmury", "Uploading"),
    "downloading": ("Pobieranie z chmury", "Downloading"),
    "cancel": ("Anuluj operację", "Cancel operation"),
    "cancel_pending": ("Anulowanie przy najbliższym bezpiecznym punkcie…", "Cancelling at the next safe checkpoint…"),
    "cancelled": ("Operacja została przerwana. Przy transferze sprawdź, czy w Google nie pozostała kopia.", "Operation interrupted. For a transfer, check whether a copy remains in Google."),
    "lock_pending": ("Blokada po zakończeniu bezpiecznego zatrzymania", "Lock after safe stop"),
    "completed_before_cancel": ("Operacja zakończyła się przed skutecznym anulowaniem.", "Operation completed before cancellation took effect."),
    "working_private": ("Nazwy i dokumenty są ukryte podczas operacji.", "Names and documents are hidden during the operation."),

    "locked": ("Sejf zablokowany", "Vault locked"),
    "unlocked": ("Sejf odblokowany", "Vault unlocked"),
    "intro": ("Twórz lub otwieraj szyfrowane sejfy lokalne.", "Create or open encrypted local vaults."),
    "notice": ("Wersja eksperymentalna • nie używaj jako jedynej kopii danych", "Experimental version • never use as your only copy"),
    "new": ("Utwórz sejf", "Create vault"),
    "open": ("Otwórz sejf", "Open vault"),
    "lock": ("Zablokuj", "Lock"),
    "password": ("Hasło sejfu (minimum 12 znaków przy tworzeniu)", "Vault password (at least 12 characters when creating)"),
    "repeat": ("Powtórz hasło", "Repeat password"),
    "mismatch": ("Hasła są różne.", "Passwords do not match."),
    "import": ("Dodaj pliki", "Import files"),
    "change_password": ("Zmień hasło", "Change password"),
    "current_password": ("Obecne hasło", "Current password"),
    "new_password": ("Nowe hasło (min. 12 znaków)", "New password (min. 12 characters)"),
    "same_password": ("Wybierz inne hasło.", "Choose a different password."),
    "password_warning": ("Starsze kopie sejfu nadal wymagają starego hasła. Zestaw awaryjny nie pasuje do nowej wersji. Utwórz nową kopię i zestaw. Kontynuować?", "Older backups still require the old password. The recovery kit will not match the new generation. Make a new backup and kit. Continue?"),
    "restore": ("Odtwórz kopię", "Restore backup"),
    "migrate": ("Przenieś stary sejf do PSafe2", "Migrate legacy vault to PSafe2"),
    "migration_done": ("Nowy sejf zweryfikowano. Oryginał zachowany.", "New vault verified. Original preserved."),
    "snapshot": ("Kopia do folderu chmury", "Cloud folder snapshot"),
    "snapshot_notice": ("Zapiszesz nową zaszyfrowaną kopię w wybranym folderze. Jeżeli folder synchronizuje chmura, jej klient może przesłać kopię. Paker Safe nie łączy się z chmurą ani nie potwierdza przesłania. Kontynuować?", "A new encrypted snapshot will be written in the chosen folder. If it is synced, the cloud client may upload it. Paker Safe does not connect to the cloud or confirm transfer. Continue?"),
    "snapshot_done": ("Zaszyfrowana kopia sprawdzona i zapisana lokalnie.", "Encrypted snapshot verified and saved locally."),
    "search": ("Szukaj w sejfie", "Search vault"),
    "connect_drive": ("Połącz Dysk Google", "Connect Google Drive"),
    "disconnect_drive": ("Rozłącz Dysk Google", "Disconnect Google Drive"),
    "drive_upload": ("Wyślij kopię na Dysk Google", "Upload snapshot to Google Drive"),
    "drive_restore": ("Przywróć z Dysku Google", "Restore from Google Drive"),
    "drive_connecting": ("Zaloguj się w przeglądarce (do 3 minut)", "Sign in using your browser (up to 3 minutes)"),
    "drive_config": ("Wybierz prawidłowy plik OAuth klienta aplikacji komputerowej.", "Select a valid desktop OAuth client configuration file."),
    "drive_consent": ("Wybierz plik konfiguracji klienta OAuth typu Desktop app. Otworzy się przeglądarka Google; program poprosi tylko o zakres drive.file. Hasło sejfu nie jest przekazywane do Google. Kontynuować?", "Select your desktop-app OAuth client configuration. Google will open in your browser and request only drive.file access. Your vault password is never sent. Continue?"),
    "drive_auth": ("Logowanie nieudane, wygasłe lub brak uprawnień. Połącz ponownie.", "Authorization failed, expired or insufficient permission. Reconnect."),
    "drive_failed": ("Transfer niepotwierdzony. Sprawdź konto, połączenie i ewentualną częściową kopię. Nie ponawiamy automatycznie.", "Transfer not confirmed. Check account, connection and possible partial copy. No automatic retry."),
    "drive_endpoint": ("Odrzucono nieoczekiwany adres transferu.", "Unexpected transfer endpoint rejected."),
    "drive_integrity": ("Nie potwierdzono integralności transferu.", "Transfer integrity could not be confirmed."),
    "drive_not_snapshot": ("Plik nie jest rozpoznaną kopią Paker Safe.", "File is not a recognized Paker Safe snapshot."),
    "drive_upload_confirm": ("Wysłać nową zaszyfrowaną kopię na połączone konto Google? Google zobaczy wielkość i datę kopii. Operacja może potrwać.", "Upload a new encrypted snapshot to the connected Google account? Google sees the size and date. This may take time."),
    "drive_uploaded": ("Google potwierdził rozmiar i sumę kontrolną kopii.", "Google confirmed snapshot size and checksum."),
    "drive_empty": ("Brak rozpoznanych kopii Paker Safe.", "No recognized Paker Safe snapshots."),
    "drive_pick": ("Wybierz kopię", "Select snapshot"),
    "drive_connected": ("Połączono bieżącą sesję Google", "Google session connected"),


    "restored": ("Kopia sprawdzona i odtworzona pod nową nazwą.", "Backup authenticated and restored under a new filename."),
    "invalid_name": ("Nieobsługiwana nazwa pliku.", "Unsupported filename."),
    "export": ("Eksportuj plik", "Export file"),
    "folder": ("Dodaj folder", "Import folder"),
    "portable_import": ("Dodaj pakiet Portable", "Import Portable package"),
    "encrypted_import": ("Importuj szyfrowany folder", "Import encrypted folder"),
    "encrypted_import_notice": ("Wybierz osobny sejf PSafe2 zawierający jeden folder. Pliki zostaną zweryfikowane i skopiowane pod nową nazwą do obecnego sejfu. Nic nie zostanie nadpisane ani uruchomione. Kontynuować?", "Choose a separate PSafe2 vault containing one folder. Files will be verified and copied under a new name into the current vault. Nothing is overwritten or executed. Continue?"),
    "encrypted_import_password": ("Hasło importowanego sejfu", "Password of imported vault"),
    "encrypted_import_label": ("Nowa nazwa folderu w bieżącym sejfie", "New folder name in current vault"),
    "encrypted_import_done": ("Zaimportowano i zweryfikowano pliki: ", "Imported and verified files: "),
    "package_scope": ("Wymagany osobny sejf z jednym folderem plików, bez skrótów i plików głównych.", "A separate single-folder vault is required, without shortcuts or root files."),
    "encrypted_folder": ("Szyfrowana kopia folderu", "Encrypted folder copy"),
    "encrypted_folder_notice": ("Utworzyć osobny sejf z folderem {label} ({count} plików)? Potrzebne będzie obecne hasło oraz inne, nowe hasło dla kopii. Oryginał pozostanie bez zmian.", "Create a separate vault with folder {label} ({count} files)? You need the current password and a different new password for the copy. Original remains unchanged."),
    "encrypted_folder_done": ("Nowy, niezależny sejf zweryfikowany i zapisany. Zachowaj jego osobne hasło.", "New independent vault verified and saved. Keep its separate password."),
    "relocate": ("Zmień nazwę / przenieś", "Rename / move"),
    "relocate_prompt": ("Podaj nową ścieżkę w sejfie, np. Dokumenty/plik.pdf. Używaj ukośnika /.", "Enter the new vault path, e.g. Documents/file.pdf. Use / as the separator."),
    "remove_folder": ("Usuń cały folder", "Remove entire folder"),
    "remove_folder_confirm": ("Usunąć cały folder {label} ({count} plików) z sejfu? Operacja nie usuwa oryginałów ani kopii zapasowych.", "Remove entire folder {label} ({count} files) from the vault? This does not remove original files or backups."),
    "folder_export": ("Eksportuj wybrany folder", "Export selected folder"),
    "portable_label": ("Nazwa folderu pakietu wewnątrz sejfu", "Package folder name inside vault"),
    "portable_notice": ("Wskaż zaufany folder aplikacji Portable z plikiem EXE. Pliki zostaną skopiowane do sejfu, a oryginał pozostanie na dysku. Nie uruchamiamy aplikacji ani nie izolujemy jej procesu. Kontynuować?", "Choose a trusted Portable app folder containing an EXE. Files are copied into the vault; the original stays on disk. Apps are not launched or isolated. Continue?"),
    "select_folder": ("Wybierz plik znajdujący się w folderze sejfu.", "Select a file inside a vault folder."),
    "self_import": ("Nie można importować otwartego sejfu ani jego plików roboczych.", "Cannot import the open vault or its working files."),
    "export_tree": ("Eksportuj wszystkie pliki", "Export all files"),
    "duplicate_path": ("Powtarzające się ścieżki. Wyeksportuj pliki osobno.", "Duplicate paths. Export files individually."),
    "verified": ("Sprawdzono integralność wszystkich fragmentów.", "All chunks authenticated."),
    "verify": ("Sprawdź integralność", "Verify integrity"),
    "legacy": ("Funkcja dostępna w nowych sejfach PSafe2.", "Available in new PSafe2 vaults."),
    "addapp": ("Dodaj skrót Portable", "Add Portable shortcut"),
    "launch": ("Uruchom aplikację", "Launch app"),
    "remove": ("Usuń z sejfu", "Remove from vault"),
    "backup_verified": ("Kopia PSafe2 sprawdzona i zapisana pod nową nazwą.", "PSafe2 backup verified and saved under a new filename."),
    "backup": ("Zapisz szyfrowaną kopię", "Save encrypted backup"),
    "name": ("Nazwa", "Name"),
    "type": ("Rodzaj", "Type"),
    "file": ("Plik", "File"),
    "app": ("Skrót zewnętrzny", "External shortcut"),
    "empty": ("Wybierz pozycję.", "Select an item."),
    "exportwarn": ("Eksport utworzy niezaszyfrowaną kopię poza sejfem. Kontynuować?", "Export creates a plaintext copy outside the vault. Continue?"),
    "appwarn": ("Program uruchomi się poza sejfem i nie jest izolowany. Może pozostawić dane w Windows. Uruchamiać jedynie zaufane aplikacje. Kontynuować?", "The program runs outside the vault, without isolation. It can leave traces in Windows. Launch trusted programs only. Continue?"),
    "removeask": ("Usunąć wybraną pozycję z sejfu? Kopie zewnętrzne pozostaną.", "Remove selected item from vault? External copies remain."),
    "success": ("Zapisano.", "Saved."),
    "err": ("Nie wykonano operacji", "Operation failed"),
    "size": ("Przekroczono limit wybranego formatu sejfu.", "Vault format limit exceeded."),
    "busy": ("Sejf jest już otwarty albo blokada jest niedostępna.", "Vault is already open or its lock is unavailable."),
    "password_length": ("Hasło musi mieć co najmniej 12 znaków.", "Password must contain at least 12 characters."),
    "authentication": ("Niepoprawne hasło lub uszkodzony sejf.", "Wrong password or damaged vault."),
    "format": ("Nieobsługiwany lub uszkodzony format.", "Unsupported or damaged format."),
    "exists": ("Plik już istnieje. Wybierz inną nazwę.", "File already exists. Choose another name."),
    "conflict": ("Sejf zmieniono poza programem. Zablokuj i otwórz ponownie.", "Vault changed externally. Lock and reopen."),
    "exe": ("Wybierz istniejący plik EXE.", "Select an existing EXE file."),
    "generic": ("Sprawdź uprawnienia, dostępność pliku i wolne miejsce. Eksport oraz kopia wymagają nowej nazwy i obsługi dowiązań twardych.", "Check permissions, file availability and free space. Export and backup need a new filename and hard-link support."),
    "windows": ("Uruchamianie EXE możliwe tylko w Windows.", "EXE launch is available only on Windows."),
    "footer": ("Blokada po 5 min bezczynności lub minimalizacji • aplikacje zewnętrzne nie są izolowane", "Locks after 5 min of inactivity or minimization • external apps are not isolated"),
    "session_active": ("Powiadomienia o blokadzie sesji Windows: włączone", "Windows session lock notifications: enabled"),
    "session_unavailable": ("Powiadomienia sesji Windows niedostępne — działa blokada ręczna, czasowa i przy minimalizacji.", "Windows session notifications unavailable — manual, idle and minimize lock remain active."),
    "cloud": ("Kopie lokalne i Dysk Google", "Local snapshots and Google Drive"),
}
IDLE = 300


class App:
    def __init__(self, root):
        self.root, self.lang, self.vault = root, 0, None
        self.last = time.monotonic()
        self.drive = None
        self.drive_pending = False
        self.drive_invalidated = False
        self.drive_generation = 0
        self.job = None
        self.lock_after_job = False
        self.exit_after_job = False
        self.job_done = None
        self.session_guard = SessionGuard()
        root.title("Paker Safe – " + VERSION)
        root.geometry("1050x780")
        root.minsize(840, 720)
        root.configure(bg="#101c2a")
        style = ttk.Style(root)
        style.theme_use("clam")
        style.configure("Treeview", background="#152537", foreground="#e9f1fb",
                        fieldbackground="#152537", rowheight=36, borderwidth=0)
        style.configure("Treeview.Heading", background="#243b50", foreground="#dce8f8")
        style.map("Treeview", background=[("selected", "#246c9b")])
        root.bind_all("<KeyPress>", self.activity)
        root.bind_all("<ButtonPress>", self.activity)
        root.protocol("WM_DELETE_WINDOW", self.exit)
        root.bind("<Control-l>", lambda _event: self.lock() if self.has_private_session() else None)
        root.update_idletasks()
        if os.name == "nt":
            self.session_guard.install(root.winfo_id())
        self.render()
        root.after(1000, self.tick)

    def t(self, key):
        return STRINGS[key][self.lang]

    def activity(self, _event=None):
        self.last = time.monotonic()

    def has_private_session(self):
        return bool(self.vault or self.drive or getattr(self,"job",None) or (getattr(self,"drive_pending",False) and not getattr(self,"drive_invalidated",False)))

    def guard_requested(self):
        guard = getattr(self, "session_guard", None)
        requested = guard.consume() if guard else False
        return requested or self.root.state() == "iconic"

    def tick(self):
        requested = self.guard_requested()
        if self.has_private_session() and (requested or time.monotonic() - self.last >= IDLE):
            self.lock()
        self.root.after(250, self.tick)

    def label(self, parent, text, size=11, color="#a9c2d7"):
        return tk.Label(parent, text=text, font=("Segoe UI", size), fg=color, bg=parent["bg"], anchor="w")

    def button(self, parent, text, action, primary=False):
        return tk.Button(parent, text=text, command=lambda: self.safe(action),
                         fg="white", bg="#1979a8" if primary else "#263f54",
                         activebackground="#388db7", activeforeground="white",
                         relief="flat", padx=12, pady=9, font=("Segoe UI", 10), cursor="hand2")

    def safe(self, action):
        if self.job and action not in (self.cancel_job,self.lock,self.exit):
            return
        try:
            action()
        except (VaultError, DriveError) as e:
            self.error(str(e) if str(e) in STRINGS else "generic")
        except (OSError, ValueError, KeyError, sqlite3.Error):
            self.error("generic")

    def error(self, key):
        messagebox.showerror(self.t("err"), self.t(key), parent=self.root)

    def start_job(self,func,done=None):
        if self.job:
            return
        self.job_done=done
        self.lock_after_job=self.exit_after_job=False
        self.activity()
        self.job=Task(func)
        self.render()
        self.root.after(100,self.poll_job)

    def cancel_job(self):
        if self.job:
            self.job.control.cancel()
            self.render()

    def poll_job(self):
        job=self.job
        if not job:
            return
        if getattr(self,"session_guard",None) and self.guard_requested():
            self.lock()
        result=job.poll()
        if result is None:
            progress=job.control.progress()
            label=self.t(progress.phase)
            if progress.bytes_done:
                label+=f" · {progress.bytes_done / (1024*1024):.1f} MiB"
            if job.control.cancelled:
                label=self.t("cancel_pending")
            self.progress_label.configure(text=label)
            self.root.after(100,self.poll_job)
            return
        status,value=result
        done=self.job_done
        lock,exit_=self.lock_after_job,self.exit_after_job
        self.job=self.job_done=None
        self.lock_after_job=self.exit_after_job=False
        if lock or exit_:
            if status=="ok" and isinstance(value,(Vault,ChunkVault)):
                value.close()
            if exit_:
                self.exit()
            else:
                self.lock()
                if status=="ok":
                    self.info("completed_before_cancel")
                elif status=="cancelled":
                    self.info("cancelled")
                else:
                    self.error(value if value in STRINGS else "generic")
            return
        self.activity()
        self.render()
        if status=="ok":
            if done:
                self.safe(lambda:done(value))
            elif job.control.cancelled:
                self.info("completed_before_cancel")
        elif status=="cancelled":
            messagebox.showinfo("Paker Safe",self.t("cancelled"),parent=self.root)
        else:
            self.error(value if value in STRINGS else "generic")

    def info(self,key,suffix=""):
        messagebox.showinfo("Paker Safe",self.t(key)+suffix,parent=self.root)

    def render(self):
        if hasattr(self, "search_var"):
            for mode, cb in self.search_var.trace_info():
                self.search_var.trace_remove(mode, cb)
            self.search_var.set("")
            del self.search_var
        if hasattr(self, "panel"):
            self.panel.destroy()
        self.panel = tk.Frame(self.root, bg="#101c2a")
        self.panel.pack(fill="both", expand=True)
        head = tk.Frame(self.panel, bg="#101c2a")
        head.pack(fill="x", padx=28, pady=(22, 8))
        self.label(head, "PAKER SAFE", 23, "#ffffff").pack(side="left")
        if self.job:
            body=tk.Frame(self.panel,bg="#172a3d")
            body.pack(fill="both",expand=True,padx=28,pady=24)
            self.label(body,self.t("working_private"),14,"#ffffff").pack(pady=(90,20))
            self.progress_label=self.label(body,self.t("working"),14)
            self.progress_label.pack(pady=12)
            bar=ttk.Progressbar(body,mode="indeterminate",length=360)
            bar.pack(pady=12)
            bar.start(16)
            self.button(body,self.t("cancel"),self.cancel_job).pack(pady=8)
            self.button(body,self.t("lock"),self.lock).pack(pady=8)
            if self.lock_after_job or self.exit_after_job:
                self.label(body,self.t("lock_pending")).pack(pady=12)
            return
        self.button(head, "EN" if self.lang == 0 else "PL", self.toggle).pack(side="right")
        self.label(self.panel, self.t("title"), 16, "#ffffff").pack(anchor="w", padx=28)
        self.label(self.panel, self.t("notice"), 10, "#e6b96b").pack(anchor="w", padx=28, pady=(5, 5))
        if os.name == "nt":
            active = self.session_guard.installed
            self.label(self.panel, self.t("session_active" if active else "session_unavailable"), 10,
                       "#a9c2d7" if active else "#e6b96b").pack(anchor="w", padx=28, pady=(0, 8))
        bar = tk.Frame(self.panel, bg="#172a3d")
        bar.pack(fill="x", padx=28, pady=4)
        self.label(bar, "●  " + self.t("unlocked" if self.vault else "locked"), 12,
                   "#71e5ae" if self.vault else "#e6b96b").pack(side="left", padx=12, pady=12)
        if self.vault:
            self.button(bar, self.t("lock"), self.lock).pack(side="right", padx=8)
            self.button(bar, self.t("snapshot"), self.snapshot).pack(side="right", padx=8)
            self.button(bar, self.t("make_recovery"), self.make_recovery).pack(side="right", padx=8)
        cloudbar=tk.Frame(self.panel,bg="#172a3d")
        cloudbar.pack(fill="x",padx=28,pady=4)
        if self.drive_pending:
            self.label(cloudbar,self.t("drive_connecting")).pack(side="left",padx=8,pady=8)
        elif self.drive:
            self.button(cloudbar,self.t("disconnect_drive"),self.disconnect_drive).pack(side="right",padx=8)
            action=self.upload_drive if self.vault else self.restore_drive
            key="drive_upload" if self.vault else "drive_restore"
            self.button(cloudbar,self.t(key),action).pack(side="left",padx=8,pady=4)
        else:
            self.button(cloudbar,self.t("connect_drive"),self.connect_drive).pack(side="left",padx=8,pady=4)
        if not self.vault:
            body = tk.Frame(self.panel, bg="#172a3d")
            body.pack(fill="both", expand=True, padx=28, pady=12)
            self.label(body, self.t("intro"), 15, "#ffffff").pack(pady=(70, 24), padx=15)
            self.button(body, self.t("new"), lambda: self.open_vault(True), True).pack(pady=5)
            self.button(body, self.t("open"), lambda: self.open_vault(False)).pack(pady=5)
            self.button(body, self.t("restore"), self.restore_backup).pack(pady=5)
            self.button(body, self.t("migrate"), self.migrate).pack(pady=5)
            self.button(body, self.t("recover"), self.recover).pack(pady=5)
            self.label(body, self.t("cloud")).pack(pady=25)
            return
        body = tk.Frame(self.panel, bg="#101c2a")
        body.pack(fill="both", expand=True, padx=28, pady=12)
        sidebar = tk.Frame(body, bg="#172a3d")
        sidebar.pack(side="left", fill="y", padx=(0, 12))
        for key, action in [("import", self.import_file), ("export", self.export_file),
                            ("addapp", self.add_app), ("launch", self.launch),
                            ("remove", self.remove), ("backup", self.backup),
                            ("change_password", self.change_password), ("folder", self.import_folder),
                            ("export_tree", self.export_tree), ("portable_import", self.import_portable),
                            ("folder_export", self.export_folder), ("verify", self.verify)]:
            self.button(sidebar, self.t(key), action, key == "import").pack(fill="x", padx=9, pady=3)
        self.label(sidebar, self.t("cloud"), 10).pack(padx=10, pady=18)
        content = tk.Frame(body, bg="#101c2a")
        content.pack(side="left", fill="both", expand=True)
        self.label(content, self.t("search")).pack(anchor="w", pady=(0,4))
        self.search_var = tk.StringVar()
        entry = ttk.Entry(content, textvariable=self.search_var)
        entry.pack(fill="x", pady=(0,8))
        if isinstance(self.vault, ChunkVault):
            actions = tk.Frame(content,bg="#101c2a")
            actions.pack(fill="x",pady=(0,8))
            self.button(actions,self.t("relocate"),self.relocate_selected).pack(side="left",padx=(0,6))
            self.button(actions,self.t("remove_folder"),self.remove_selected_folder).pack(side="left")
            transfer_actions=tk.Frame(content,bg="#101c2a")
            transfer_actions.pack(fill="x",pady=(0,8))
            self.button(transfer_actions,self.t("encrypted_folder"),self.encrypted_folder).pack(side="left",padx=(0,6))
            self.button(transfer_actions,self.t("encrypted_import"),self.encrypted_import).pack(side="left")
        table = tk.Frame(content, bg="#101c2a")
        table.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(table, columns=("name", "kind"), show="headings", selectmode="browse")
        self.tree.heading("name", text=self.t("name"))
        self.tree.heading("kind", text=self.t("type"))
        self.tree.column("name", width=300)
        self.tree.column("kind", width=155)
        scroll = ttk.Scrollbar(table, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.tree.pack(side="left", fill="both", expand=True)
        self.search_var.trace_add("write", self.refresh_list)
        self.refresh_list()
        self.label(self.panel, self.t("footer"), 10).pack(anchor="w", padx=28, pady=(0, 14))

    def refresh_list(self, *_):
        if not self.vault:
            return
        query = self.search_var.get().casefold().strip()
        children = self.tree.get_children()
        if children:
            self.tree.delete(*children)
        for ident, entry in sorted(self.vault.items.items(), key=lambda x: x[1]["name"].casefold()):
            name = "/".join([*entry.get("folder", []), entry["name"]])
            if query not in name.casefold():
                continue
            self.tree.insert("", "end", iid=ident, values=(name, self.t(entry["kind"])))

    def toggle(self):
        self.lang = 1 - self.lang
        self.render()

    def open_vault(self, create):
        choose = filedialog.asksaveasfilename if create else filedialog.askopenfilename
        types = [("Paker Safe 2", "*.psafe2")] if create else [("Paker Safe 2", "*.psafe2"), ("Paker Safe 1", "*.psafe")]
        path = choose(parent=self.root, defaultextension=".psafe2", filetypes=types)
        if create and path and Path(path).suffix.lower() != ".psafe2":
            path += ".psafe2"
        if not path:
            return
        pwd = simpledialog.askstring("Paker Safe", self.t("password"), show="*", parent=self.root)
        if pwd is None:
            return
        if create:
            confirm = simpledialog.askstring("Paker Safe", self.t("repeat"), show="*", parent=self.root)
            if confirm is None:
                return
            if pwd != confirm:
                self.error("mismatch")
                return
        def accept(v):
            self.vault=v
            self.activity()
            self.render()
        self.start_job(lambda:(ChunkVault.create if create else vault_type(path).open)(path,pwd),accept)

    def lock(self):
        if getattr(self,"drive_pending",False) and not getattr(self,"drive_invalidated",False):
            self.drive_invalidated = True
            self.drive_generation += 1
        if getattr(self,"recovery_dialog",None):
            if self.recovery_dialog.winfo_exists():
                self.recovery_dialog.destroy()
            self.recovery_dialog=None
        if self.job:
            if not self.lock_after_job:
                self.lock_after_job=True
                self.cancel_job()
            return
        self.drive_generation+=1
        if self.drive:
            self.drive.close()
            self.drive=None
        if self.vault:
            self.vault.close()
            self.vault = None
        self.render()

    def connect_drive(self):
        if self.drive_pending or self.drive:
            return
        if not messagebox.askyesno("Paker Safe",self.t("drive_consent"),parent=self.root):
            return
        config=filedialog.askopenfilename(parent=self.root,filetypes=[("OAuth JSON","*.json")])
        if not config:
            return
        self.drive_pending=True
        self.drive_invalidated=False
        generation=self.drive_generation
        results=queue.Queue()
        def worker():
            try:
                results.put((authorize(config),None))
            except DriveError as e:
                results.put((None,str(e)))
            except Exception:
                results.put((None,"drive_auth"))
        threading.Thread(target=worker,daemon=True).start()
        self.render()
        def check():
            try:
                client,err=results.get_nowait()
            except queue.Empty:
                self.root.after(200,check)
                return
            if self.guard_requested():
                self.lock()
            self.drive_pending=False
            self.drive_invalidated=False
            if generation!=self.drive_generation:
                if client:
                    client.close()
                self.render()
                return
            self.drive=client
            self.activity()
            self.render()
            if not self.job:
                if err:
                    self.error(err if err in STRINGS else "drive_auth")
                else:
                    self.info("drive_connected")
        self.root.after(200,check)

    def disconnect_drive(self):
        self.drive_generation+=1
        if self.drive:
            self.drive.close()
            self.drive=None
        self.render()

    def upload_drive(self):
        v,client=self.vault,self.drive
        if not messagebox.askyesno("Paker Safe",self.t("drive_upload_confirm"),parent=self.root):
            return
        if self.vault is not v or self.drive is not client:
            return
        pwd=simpledialog.askstring("Paker Safe",self.t("current_password"),show="*",parent=self.root)
        if pwd is None or self.vault is not v or self.drive is not client:
            return
        self.start_job(lambda:client.upload_vault(v,pwd),lambda meta:self.info("drive_uploaded","\n"+meta["name"]))

    def restore_drive(self):
        client=self.drive
        self.start_job(client.list_snapshots,lambda items:self.choose_drive_snapshot(client,items))

    def choose_drive_snapshot(self,client,items):
        if self.drive is not client:
            return
        if not items:
            self.error("drive_empty")
            return
        # A modal list chooses an existing, app-marked snapshot; no raw paths from cloud.
        selected=[]
        window=tk.Toplevel(self.root)
        window.title(self.t("drive_pick"))
        window.transient(self.root)
        window.geometry("760x400")
        listing=tk.Listbox(window,selectmode="browse")
        listing.pack(fill="both",expand=True,padx=12,pady=12)
        for record in items:
            listing.insert("end",record["name"])
        def choose():
            if listing.curselection():
                selected.append(items[listing.curselection()[0]])
                window.destroy()
        tk.Button(window,text=self.t("drive_pick"),command=choose).pack(pady=8)
        window.grab_set()
        self.root.wait_window(window)
        if not selected or self.drive is not client:
            return
        record=selected[0]
        ext=".psafe2" if record["name"].endswith(".psafe2") else ".psafe"
        pwd=simpledialog.askstring("Paker Safe",self.t("password"),show="*",parent=self.root)
        if pwd is None or self.drive is not client:
            return
        target=filedialog.asksaveasfilename(parent=self.root,defaultextension=ext,filetypes=[("Paker Safe","*"+ext)])
        if target and self.drive is client:
            self.start_job(lambda:client.restore_snapshot(record["id"],target,pwd),lambda _:self.info("restored"))

    def make_recovery(self):
        v=self.vault
        if not isinstance(v,ChunkVault):
            raise VaultError("legacy")
        if not messagebox.askyesno("Paker Safe",self.t("recovery_notice"),parent=self.root) or self.vault is not v:
            return
        pwd=simpledialog.askstring("Paker Safe",self.t("current_password"),show="*",parent=self.root)
        if pwd is None or self.vault is not v:
            return
        target=filedialog.asksaveasfilename(parent=self.root,defaultextension=".psafek",filetypes=[("Paker Recovery","*.psafek")])
        if target and self.vault is v:
            self.start_job(lambda:create_kit(v,pwd,target),self.show_recovery_code)

    def show_recovery_code(self,code):
        if not self.vault:
            return
        window=tk.Toplevel(self.root)
        self.recovery_dialog=window
        window.title(self.t("make_recovery"))
        window.transient(self.root)
        window.geometry("760x210")
        tk.Label(window,text=self.t("recovery_display"),wraplength=700,justify="left").pack(padx=18,pady=16)
        # Read-only, manually selectable; no clipboard writes or logs by the app.
        codebox=ttk.Entry(window,width=72,font=("Consolas",13))
        codebox.insert(0,code)
        codebox.configure(state="readonly")
        codebox.pack(padx=18,pady=12)
        tk.Button(window,text=self.t("recovery_close"),command=window.destroy).pack(pady=12)
        window.grab_set()
        self.root.wait_window(window)
        self.recovery_dialog=None

    def recover(self):
        source=filedialog.askopenfilename(parent=self.root,filetypes=[("Paker Safe 2","*.psafe2")])
        if not source:
            return
        kit=filedialog.askopenfilename(parent=self.root,filetypes=[("Paker Recovery","*.psafek")])
        if not kit:
            return
        code=simpledialog.askstring("Paker Safe",self.t("recovery_prompt"),show="*",parent=self.root)
        if code is None:
            return
        pwd=simpledialog.askstring("Paker Safe",self.t("new_password"),show="*",parent=self.root)
        if pwd is None:
            return
        confirm=simpledialog.askstring("Paker Safe",self.t("repeat"),show="*",parent=self.root)
        if confirm is None:
            return
        if confirm!=pwd:
            self.error("mismatch")
            return
        target=filedialog.asksaveasfilename(parent=self.root,defaultextension=".psafe2",filetypes=[("Paker Safe 2","*.psafe2")])
        if target:
            self.start_job(lambda:recover_copy(source,kit,code,target,pwd),lambda _:self.info("recovery_done"))

    def migrate(self):
        source = filedialog.askopenfilename(parent=self.root, filetypes=[("Paker Safe 1", "*.psafe")])
        if not source:
            return
        pwd = simpledialog.askstring("Paker Safe", self.t("current_password"), show="*", parent=self.root)
        if pwd is None:
            return
        target = filedialog.asksaveasfilename(parent=self.root, defaultextension=".psafe2", filetypes=[("Paker Safe 2", "*.psafe2")])
        if not target:
            return
        self.start_job(lambda:migrate_legacy(source,target,pwd),lambda _:self.info("migration_done"))

    def snapshot(self):
        v = self.vault
        if not messagebox.askyesno("Paker Safe", self.t("snapshot_notice"), parent=self.root) or self.vault is not v:
            return
        folder = filedialog.askdirectory(parent=self.root)
        if not folder or self.vault is not v:
            return
        pwd = simpledialog.askstring("Paker Safe", self.t("current_password"), show="*", parent=self.root)
        if pwd is None or self.vault is not v:
            return
        self.start_job(lambda:create_snapshot(v,folder,pwd),lambda target:self.info("snapshot_done","\n"+str(target)))

    def import_file(self):
        v = self.vault
        paths = filedialog.askopenfilenames(parent=self.root)
        if paths and self.vault is v:
            self.start_job(lambda:v.import_files(paths))

    def import_folder(self):
        v = self.vault
        if not isinstance(v, ChunkVault):
            raise VaultError("legacy")
        folder = filedialog.askdirectory(parent=self.root)
        if folder and self.vault is v:
            self.start_job(lambda:v.import_folder(folder))

    def import_portable(self):
        v = self.vault
        if not isinstance(v, ChunkVault):
            raise VaultError("legacy")
        if not messagebox.askyesno("Paker Safe", self.t("portable_notice"), parent=self.root) or self.vault is not v:
            return
        folder = filedialog.askdirectory(parent=self.root)
        if not folder or self.vault is not v:
            return
        label = simpledialog.askstring("Paker Safe", self.t("portable_label"), initialvalue=Path(folder).name, parent=self.root)
        if label and self.vault is v:
            self.start_job(lambda:v.import_portable(folder,label))

    def export_folder(self):
        v = self.vault
        if not isinstance(v, ChunkVault):
            raise VaultError("legacy")
        ident = self.selected()
        entry = v.items[ident]
        if entry["kind"] != "file" or not entry.get("folder"):
            raise VaultError("select_folder")
        if not messagebox.askyesno("Paker Safe",self.t("exportwarn"),parent=self.root) or self.vault is not v:
            return
        parent = filedialog.askdirectory(parent=self.root)
        if parent and self.vault is v:
            self.start_job(lambda:v.export_folder(ident,parent),lambda target:self.info("success","\n"+str(target)))

    def encrypted_import(self):
        v = self.vault
        if not isinstance(v, ChunkVault):
            raise VaultError("legacy")
        if not messagebox.askyesno("Paker Safe",self.t("encrypted_import_notice"),parent=self.root) or self.vault is not v:
            return
        path = filedialog.askopenfilename(parent=self.root,filetypes=[("Paker Safe 2","*.psafe2")])
        if not path or self.vault is not v:
            return
        password = simpledialog.askstring("Paker Safe",self.t("encrypted_import_password"),show="*",parent=self.root)
        if password is None or self.vault is not v:
            return
        label = simpledialog.askstring("Paker Safe",self.t("encrypted_import_label"),parent=self.root)
        if label and self.vault is v:
            self.start_job(lambda:import_encrypted_folder(v,path,password,label),lambda ids:self.info("encrypted_import_done",str(len(ids))))

    def encrypted_folder(self):
        v, ident = self.vault, self.selected()
        if not isinstance(v, ChunkVault):
            raise VaultError("legacy")
        label, ids = v.folder_members(ident)
        if not messagebox.askyesno("Paker Safe",self.t("encrypted_folder_notice").format(label=label,count=len(ids)),parent=self.root) or self.vault is not v:
            return
        old = simpledialog.askstring("Paker Safe",self.t("current_password"),show="*",parent=self.root)
        if old is None or self.vault is not v:
            return
        new = simpledialog.askstring("Paker Safe",self.t("new_password"),show="*",parent=self.root)
        if new is None or self.vault is not v:
            return
        repeat = simpledialog.askstring("Paker Safe",self.t("repeat"),show="*",parent=self.root)
        if repeat is None or self.vault is not v:
            return
        if new != repeat:
            raise VaultError("mismatch")
        target = filedialog.asksaveasfilename(parent=self.root,defaultextension=".psafe2",filetypes=[("Paker Safe 2","*.psafe2")])
        if target and self.vault is v:
            self.start_job(lambda:copy_encrypted_folder(v,ident,target,old,new),lambda p:self.info("encrypted_folder_done","\n"+str(p)))

    def export_tree(self):
        v = self.vault
        if not isinstance(v, ChunkVault):
            raise VaultError("legacy")
        if not messagebox.askyesno("Paker Safe", self.t("exportwarn"), parent=self.root) or self.vault is not v:
            return
        parent = filedialog.askdirectory(parent=self.root)
        if parent and self.vault is v:
            self.start_job(lambda:v.export_tree(parent),lambda target:self.info("success","\n"+str(target)))

    def verify(self):
        if not isinstance(self.vault, ChunkVault):
            raise VaultError("legacy")
        v=self.vault
        self.start_job(v.verify,lambda _:self.info("verified"))

    def change_password(self):
        v = self.vault
        if not messagebox.askyesno("Paker Safe", self.t("password_warning"), parent=self.root) or self.vault is not v:
            return
        old = simpledialog.askstring("Paker Safe", self.t("current_password"), show="*", parent=self.root)
        if old is None or self.vault is not v:
            return
        new = simpledialog.askstring("Paker Safe", self.t("new_password"), show="*", parent=self.root)
        if new is None or self.vault is not v:
            return
        confirm = simpledialog.askstring("Paker Safe", self.t("repeat"), show="*", parent=self.root)
        if confirm is None or self.vault is not v:
            return
        if confirm != new:
            self.error("mismatch")
            return
        def done(_):
            self.lock()
            self.info("success")
        self.start_job(lambda:v.change_password(old,new),done)

    def restore_backup(self):
        source = filedialog.askopenfilename(parent=self.root, filetypes=[("Paker Safe 2", "*.psafe2"), ("Paker Safe 1", "*.psafe")])
        if not source:
            return
        password = simpledialog.askstring("Paker Safe", self.t("password"), show="*", parent=self.root)
        if password is None:
            return
        kind = vault_type(source)
        ext = ".psafe2" if kind is ChunkVault else ".psafe"
        target = filedialog.asksaveasfilename(parent=self.root, defaultextension=ext, filetypes=[("Paker Safe", "*" + ext)])
        if not target:
            return
        self.start_job(lambda:kind.restore_backup(source,target,password),lambda _:self.info("restored"))

    def add_app(self):
        v = self.vault
        p = filedialog.askopenfilename(parent=self.root, filetypes=[("EXE", "*.exe")])
        if p and self.vault is v:
            self.start_job(lambda:v.add_app(p))

    def selected(self):
        s = self.tree.selection()
        if not s:
            raise VaultError("empty")
        return s[0]

    def export_file(self):
        v, ident = self.vault, self.selected()
        if v.items[ident]["kind"] != "file":
            raise VaultError("file")
        if not messagebox.askyesno("Paker Safe", self.t("exportwarn"), parent=self.root) or self.vault is not v:
            return
        name = v.items[ident]["name"]
        p = filedialog.asksaveasfilename(parent=self.root, initialfile=name if safe_name(name) else "export")
        if p and self.vault is v:
            self.start_job(lambda:v.export_file(ident,p),lambda _:self.info("success"))

    def launch(self):
        v, ident = self.vault, self.selected()
        entry = v.items[ident]
        if entry["kind"] != "app":
            raise VaultError("exe")
        if os.name != "nt":
            raise VaultError("windows")
        if not messagebox.askyesno("Paker Safe", self.t("appwarn"), parent=self.root) or self.vault is not v:
            return
        p = Path(entry["path"])
        if not p.is_absolute() or p.suffix.lower() != ".exe" or not p.is_file():
            raise VaultError("exe")
        subprocess.Popen([str(p)], cwd=str(p.parent), shell=False)

    def relocate_selected(self):
        v, ident = self.vault, self.selected()
        if not isinstance(v, ChunkVault):
            raise VaultError("legacy")
        entry = v.items[ident]
        if entry["kind"] != "file":
            raise VaultError("file")
        old = "/".join([*entry["folder"],entry["name"]])
        target = simpledialog.askstring("Paker Safe",self.t("relocate_prompt"),initialvalue=old,parent=self.root)
        if target is not None and self.vault is v:
            self.start_job(lambda:v.relocate_file(ident,target))

    def remove_selected_folder(self):
        v, ident = self.vault, self.selected()
        if not isinstance(v, ChunkVault):
            raise VaultError("legacy")
        label, ids = v.folder_members(ident)
        if messagebox.askyesno("Paker Safe",self.t("remove_folder_confirm").format(label=label,count=len(ids)),parent=self.root) and self.vault is v:
            self.start_job(lambda:v.remove_folder(ident))

    def remove(self):
        v, ident = self.vault, self.selected()
        if messagebox.askyesno("Paker Safe", self.t("removeask"), parent=self.root) and self.vault is v:
            self.start_job(lambda:v.remove(ident))

    def backup(self):
        v = self.vault
        ext = ".psafe2" if isinstance(v, ChunkVault) else ".psafe"
        p = filedialog.asksaveasfilename(parent=self.root, defaultextension=ext, filetypes=[("Paker Safe", "*" + ext)])
        if p and self.vault is v:
            self.start_job(lambda:v.backup(p),lambda _:self.info("backup_verified" if isinstance(v,ChunkVault) else "success"))

    def exit(self):
        if self.job:
            self.exit_after_job=True
            self.cancel_job()
            return
        if self.drive:
            self.drive.close()
        if self.vault:
            self.vault.close()
        if getattr(self,"session_guard",None):
            self.session_guard.close()
        self.root.destroy()


def smoke_test():
    """Exercise bundled Tk and crypto with synthetic data; no real user files."""
    root = tk.Tk()
    app = None
    try:
        app = App(root)
        root.update()
        app.toggle()
        root.update()
        with tempfile.TemporaryDirectory(prefix="paker-smoke-") as tmp:
            directory = Path(tmp)
            password = "synthetic smoke test passphrase"
            source = directory / "demo.txt"
            source.write_bytes(b"synthetic data")
            vault_path = directory / "demo.psafe2"
            app.vault = ChunkVault.create(vault_path, password)
            try:
                ident = app.vault.import_file(source)
                app.render()
                root.update()
                app.vault.verify()
                app.vault.export_file(ident, directory / "out.txt")
                if (directory / "out.txt").read_bytes() != b"synthetic data":
                    raise RuntimeError("smoke roundtrip")
                portable = directory / "portable"
                portable.mkdir()
                (portable / "demo.exe").write_bytes(b"synthetic executable not runnable")
                (portable / "profile.ini").write_bytes(b"synthetic profile")
                entries = app.vault.import_portable(portable, "DemoPackage")
                exported = app.vault.export_folder(entries[0], directory)
                if (exported / "DemoPackage" / "profile.ini").read_bytes() != b"synthetic profile" or (exported / "demo.txt").exists():
                    raise RuntimeError("portable scope smoke")
                copied = copy_encrypted_folder(app.vault,entries[0],directory/"package.psafe2",password,"different synthetic package password")
                check_copy = ChunkVault.open(copied,"different synthetic package password")
                try:
                    if len(check_copy.items) != 2 or any(e["folder"][0] != "DemoPackage" for e in check_copy.items.values()):
                        raise RuntimeError("encrypted copy scope smoke")
                    check_copy.verify()
                finally:
                    check_copy.close()
                imported = import_encrypted_folder(app.vault,copied,"different synthetic package password","ImportedPackage")
                if len(imported)!=2 or any(app.vault.items[i]["folder"][0]!="ImportedPackage" for i in imported):
                    raise RuntimeError("encrypted import smoke")
                app.vault.verify()
                if not app.vault.relocate_file(ident,"Documents/moved.txt"):
                    raise RuntimeError("relocation smoke")
                if app.vault.remove_folder(entries[0]) != 2 or ident not in app.vault.items:
                    raise RuntimeError("folder removal smoke")
                app.vault.verify()
                backup_path = directory / "backup.psafe2"
                app.vault.backup(backup_path)
                backup = ChunkVault.open(backup_path, password)
                try:
                    backup.verify()
                    if backup.items != app.vault.items:
                        raise RuntimeError("backup verification smoke")
                finally:
                    backup.close()
                from session_guard import WM_WTSSESSION_CHANGE
                app.session_guard.signal(WM_WTSSESSION_CHANGE, 7)
                app.tick()
                if app.vault is not None:
                    raise RuntimeError("session lock smoke")
            finally:
                if app.vault:
                    app.lock()
            check = ChunkVault.open(vault_path, password)
            try:
                check.verify()
            finally:
                check.close()
            root.update()
    finally:
        if app and app.vault:
            app.vault.close()
        if app:
            app.session_guard.close()
        root.destroy()


if __name__ == "__main__":
    if sys.argv[1:] == ["--smoke-test"]:
        smoke_test()
    else:
        App(tk.Tk()).root.mainloop()
