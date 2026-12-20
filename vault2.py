"""Experimental v2: SQLite transaction container, authenticated encrypted chunks."""
import hmac
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import stat
import shutil
import tempfile
import uuid

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from vault import Vault, VaultError, FileLock, derive, safe_name
from operations import checkpoint

CHUNK = 1024 * 1024
MAX_ITEMS = 10000
MAX_FILE = 1 << 40  # explicit 1 TiB bound; actual storage and performance vary
MAX_MANIFEST = 16 * 1024 * 1024
SCHEMA = {
    "meta": "CREATE TABLE meta (id INTEGER PRIMARY KEY CHECK(id=1), salt BLOB NOT NULL, vid BLOB NOT NULL, blob BLOB NOT NULL)",
    "chunks": "CREATE TABLE chunks (fid TEXT NOT NULL, seq INTEGER NOT NULL, blob BLOB NOT NULL, PRIMARY KEY(fid,seq)) WITHOUT ROWID",
}


def seal(key, data, aad):
    nonce = os.urandom(12)
    return nonce + AESGCM(key).encrypt(nonce, data, aad)


def unseal(key, raw, aad):
    if not isinstance(raw, bytes) or len(raw) < 28:
        raise VaultError("authentication")
    try:
        return AESGCM(key).decrypt(raw[:12], raw[12:], aad)
    except InvalidTag as e:
        raise VaultError("authentication") from e


def manifest_aad(vid, salt):
    return b"PKSAFE2-manifest\0" + vid + salt


def chunk_aad(vid, ident, seq):
    return b"PKSAFE2-chunk\0" + vid + bytes.fromhex(ident) + seq.to_bytes(8, "big")


def portable_name(name):
    if not safe_name(name) or name[-1] in ". " or any(ord(c)<32 or c in '<>"|?*' for c in name):
        return False
    return name.split(".")[0].upper() not in {"CON","PRN","AUX","NUL",*(f"COM{i}" for i in range(1,10)),*(f"LPT{i}" for i in range(1,10))}


def regular(path):
    if path.is_symlink() or not stat.S_ISREG(path.stat().st_mode):
        raise VaultError("file")


class ChunkVault:
    def __init__(self, path):
        self.path = Path(path).resolve()
        self.lock = FileLock(self.path)
        self.db = None
        self.key = None
        self.salt = self.vid = None
        self.items = {}

    def _connect(self):
        # mode=rw refuses accidental creation for an invalid path.
        self.db = sqlite3.connect(self.path.as_uri() + "?mode=rw", uri=True, timeout=1, check_same_thread=False)
        self.db.execute("PRAGMA trusted_schema=OFF")
        self.db.execute("PRAGMA secure_delete=ON")
        self.db.execute("PRAGMA locking_mode=EXCLUSIVE")
        self.db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, MAX_MANIFEST + 1024)
        self.db.setlimit(sqlite3.SQLITE_LIMIT_SQL_LENGTH, 100000)

    @classmethod
    def create(cls, path, password):
        if len(password) < 12:
            raise VaultError("password_length")
        v = cls(path)
        created = False
        try:
            fd = os.open(v.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            os.close(fd)
            created = True
            v._connect()
            v.db.execute("PRAGMA journal_mode=DELETE")
            v.db.execute("PRAGMA synchronous=FULL")
            v.vid, v.salt = os.urandom(16), os.urandom(16)
            v.key = derive(password, v.salt)
            with v.db:
                for ddl in SCHEMA.values():
                    v.db.execute(ddl)
                v.db.execute("INSERT INTO meta VALUES (1,?,?,?)",
                             (v.salt, v.vid, v._encode({})))
            return v
        except BaseException:
            v.close()
            if created:
                v.path.unlink(missing_ok=True)
            raise

    @classmethod
    def open(cls, path, password):
        return cls._open_using(path,lambda salt,vid:derive(password,salt))

    @classmethod
    def _open_using(cls, path, key_provider):
        """Internal authenticated open; key provider must bind the vault identity."""
        v = cls(path)
        try:
            regular(v.path)
            v._connect()
            schema = dict(v.db.execute("SELECT name,sql FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'"))
            if schema != SCHEMA or v.db.execute("PRAGMA journal_mode").fetchone()[0] != "delete":
                raise VaultError("format")
            v.db.execute("PRAGMA synchronous=FULL")
            row = v.db.execute("SELECT salt,vid,blob FROM meta WHERE id=1").fetchone()
            if not row or not all(isinstance(x, bytes) for x in row) or len(row[0]) != 16 or len(row[1]) != 16:
                raise VaultError("format")
            v.salt, v.vid, blob = row
            v.key = key_provider(v.salt,v.vid)
            if not isinstance(v.key,bytes) or len(v.key)!=32:
                raise VaultError("authentication")
            plain = unseal(v.key, blob, manifest_aad(v.vid, v.salt))
            obj = json.loads(plain)
            if obj["version"] != 2 or not isinstance(obj["items"], dict) or len(obj["items"]) > MAX_ITEMS:
                raise VaultError("format")
            for ident, entry in obj["items"].items():
                if uuid.UUID(ident).hex != ident or not portable_name(entry["name"]):
                    raise VaultError("format")
                if entry["kind"] == "file":
                    if type(entry["size"]) is not int or not 0 <= entry["size"] <= MAX_FILE:
                        raise VaultError("format")
                    if not isinstance(entry["folder"], list) or not all(portable_name(x) for x in entry["folder"]):
                        raise VaultError("format")
                elif entry["kind"] == "app":
                    if not isinstance(entry["path"], str):
                        raise VaultError("format")
                else:
                    raise VaultError("format")
            v.items = obj["items"]
            return v
        except (sqlite3.Error, ValueError, KeyError, TypeError, AttributeError) as e:
            v.close()
            raise VaultError("format") from e
        except BaseException:
            v.close()
            raise

    def _check(self):
        if self.key is None:
            raise VaultError("locked")

    def _encode(self, items, key=None, salt=None):
        data = json.dumps({"version": 2, "items": items}, ensure_ascii=False, separators=(",", ":")).encode()
        if len(data) > MAX_MANIFEST or len(items) > MAX_ITEMS:
            raise VaultError("size")
        return seal(key if key is not None else self.key, data,
                    manifest_aad(self.vid, salt if salt is not None else self.salt))

    def _save(self, items):
        checkpoint("publishing")
        self.db.execute("UPDATE meta SET blob=? WHERE id=1", (self._encode(items),))

    def _import(self, entries):
        self._check()
        items, identifiers = dict(self.items), []
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            for path, folder in entries:
                checkpoint("encrypting")
                p = Path(path)
                if len(items) >= MAX_ITEMS or not all(portable_name(x) for x in [*folder, p.name]):
                    raise VaultError("invalid_name" if len(items)<MAX_ITEMS else "size")
                regular(p)
                if p.resolve() in {self.path, *(Path(str(self.path)+suffix) for suffix in (".lock","-journal","-wal","-shm"))}:
                    raise VaultError("self_import")
                ident, size = uuid.uuid4().hex, 0
                with p.open("rb") as f:
                    if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
                        raise VaultError("file")
                    start = os.fstat(f.fileno())
                    if start.st_size > MAX_FILE:
                        raise VaultError("size")
                    seq = 0
                    while data := f.read(CHUNK):
                        size += len(data)
                        if size > MAX_FILE:
                            raise VaultError("size")
                        self.db.execute("INSERT INTO chunks VALUES (?,?,?)",
                                        (ident, seq, seal(self.key, data, chunk_aad(self.vid, ident, seq))))
                        seq += 1
                        checkpoint("encrypting", len(data))
                    end = os.fstat(f.fileno())
                    if size != start.st_size or end.st_size != start.st_size or end.st_mtime_ns != start.st_mtime_ns:
                        raise VaultError("conflict")
                items[ident] = {"kind": "file", "name": p.name, "folder": list(folder), "size": size}
                identifiers.append(ident)
            if identifiers:
                self._save(items)
        self.items = items
        return identifiers

    def import_files(self, paths):
        return self._import((p, []) for p in paths)

    def import_file(self, path):
        return self.import_files([path])[0]

    def _folder_entries(self, root, label):
        root = Path(root)
        if root.is_symlink() or (hasattr(root, "is_junction") and root.is_junction()) or not root.is_dir():
            raise VaultError("file")
        if not portable_name(label):
            raise VaultError("invalid_name")
        # Never import the active container, its lock or journal through a directory walk.
        if self.path.is_relative_to(root.resolve()):
            raise VaultError("self_import")
        for directory, dirs, files in os.walk(root, followlinks=False, onerror=lambda e: (_ for _ in ()).throw(e)):
            checkpoint("reading")
            for name in dirs:
                p = Path(directory) / name
                if p.is_symlink() or (hasattr(p, "is_junction") and p.is_junction()):
                    raise VaultError("file")
            for name in files:
                p = Path(directory) / name
                yield p, [label, *p.relative_to(root).parts[:-1]]

    def import_folder(self, root):
        root = Path(root)
        return self._import(self._folder_entries(root, root.name))

    def import_portable(self, root, label):
        """Store a trusted portable folder as encrypted files; never execute it."""
        self._check()
        if not portable_name(label):
            raise VaultError("invalid_name")
        for entry in self.items.values():
            if entry["kind"] == "file":
                top = (entry["folder"] or [entry["name"]])[0]
                if top.casefold() == label.casefold():
                    raise VaultError("duplicate_path")
        entries, paths, dirs = [], set(), {}
        has_exe = False
        for p, folder in self._folder_entries(root, label):
            if len(entries) + len(self.items) >= MAX_ITEMS:
                raise VaultError("size")
            regular(p)
            parts = (*folder, p.name)
            self._validate_export_path(parts, paths, dirs)
            has_exe |= p.suffix.lower() == ".exe"
            entries.append((p, folder))
        if not has_exe:
            raise VaultError("exe")
        return self._import(entries)

    def _chunks(self, ident, entry):
        n = (entry["size"] + CHUNK - 1) // CHUNK
        cursor = self.db.execute("SELECT seq,blob FROM chunks WHERE fid=? ORDER BY seq", (ident,))
        try:
            for expected in range(n):
                row = cursor.fetchone()
                checkpoint("verifying")
                if not row or row[0] != expected:
                    raise VaultError("authentication")
                plain = unseal(self.key, row[1], chunk_aad(self.vid, ident, expected))
                if len(plain) != min(CHUNK, entry["size"] - expected*CHUNK):
                    raise VaultError("authentication")
                checkpoint("verifying", len(plain))
                yield expected, plain
            if cursor.fetchone() is not None:
                raise VaultError("authentication")
        finally:
            cursor.close()

    def verify(self):
        self._check()
        checkpoint("verifying")
        total = 0
        for ident, entry in self.items.items():
            if entry["kind"] == "file":
                for _ in self._chunks(ident, entry):
                    total += 1
        if total != self.db.execute("SELECT count(*) FROM chunks").fetchone()[0]:
            raise VaultError("authentication")

    def export_file(self, ident, target):
        self._check()
        entry = self.items[ident]
        if entry["kind"] != "file":
            raise VaultError("file")
        target = Path(target)
        fd, tmp = tempfile.mkstemp(prefix=".paker-export-", dir=target.parent)
        try:
            with os.fdopen(fd, "wb") as f:
                with closing(self._chunks(ident, entry)) as chunks:
                    for _, plain in chunks:
                        f.write(plain)
                        checkpoint()
                f.flush()
                os.fsync(f.fileno())
            checkpoint("publishing")
            os.link(tmp, target)
        finally:
            os.unlink(tmp)

    @staticmethod
    def _validate_export_path(parts, paths, dirs):
        if not parts or not all(portable_name(x) for x in parts):
            raise VaultError("invalid_name")
        normalized = tuple(x.casefold() for x in parts)
        ancestors = {normalized[:n]: parts[:n] for n in range(1,len(normalized))}
        if normalized in paths or normalized in dirs or ancestors.keys() & paths:
            raise VaultError("duplicate_path")
        if any(key in dirs and dirs[key] != value for key,value in ancestors.items()):
            raise VaultError("duplicate_path")
        paths.add(normalized)
        dirs.update(ancestors)

    def _export_entries(self, parent, entries):
        self._check()
        paths, dirs, files = set(), {}, []
        for ident, entry in entries:
            parts = (*entry["folder"], entry["name"])
            self._validate_export_path(parts, paths, dirs)
            files.append((ident, parts))
        if not files:
            raise VaultError("empty")
        self.verify()
        root = Path(tempfile.mkdtemp(prefix="Paker-export-", dir=parent))
        try:
            for ident, parts in files:
                dest = root.joinpath(*parts)
                dest.parent.mkdir(parents=True, exist_ok=True)
                self.export_file(ident,dest)
            checkpoint("publishing")
            return root
        except BaseException:
            shutil.rmtree(root)
            raise

    def export_tree(self, parent):
        """Export all file entries into a fresh directory, preserving relative paths."""
        self._check()
        return self._export_entries(parent, ((i,e) for i,e in self.items.items() if e["kind"]=="file"))

    def folder_members(self, ident):
        """Return the exact top-level folder and member IDs, refusing ambiguous case."""
        self._check()
        entry = self.items.get(ident)
        if not entry or entry["kind"] != "file" or not entry["folder"]:
            raise VaultError("select_folder")
        label = entry["folder"][0]
        selected = [(i,e) for i,e in self.items.items()
                    if e["kind"]=="file" and e["folder"] and e["folder"][0].casefold()==label.casefold()]
        if any(e["folder"][0] != label for _,e in selected):
            raise VaultError("duplicate_path")
        return label, [i for i,_ in selected]

    def export_folder(self, ident, parent):
        """Export only the selected entry's top-level folder into a fresh directory."""
        _, ids = self.folder_members(ident)
        return self._export_entries(parent, ((i,self.items[i]) for i in ids))

    def relocate_file(self, ident, relative_path):
        """Rename or move a file within the encrypted manifest, not on the host."""
        self._check()
        entry = self.items.get(ident)
        if not entry or entry["kind"] != "file":
            raise VaultError("file")
        if not isinstance(relative_path,str):
            raise VaultError("invalid_name")
        parts = tuple(relative_path.split("/"))
        if not all(portable_name(x) for x in parts):
            raise VaultError("invalid_name")
        previous = (*entry["folder"], entry["name"])
        if parts == previous:
            return False
        normalized = tuple(x.casefold() for x in parts)
        # Compare only the moved entry against all others; unrelated old duplicates
        # can then be repaired individually without rejecting the entire manifest.
        for other_id, other in self.items.items():
            checkpoint("reading")
            if other_id == ident or other["kind"] != "file":
                continue
            other_parts = (*other["folder"], other["name"])
            other_normalized = tuple(x.casefold() for x in other_parts)
            n = min(len(normalized),len(other_normalized))
            if normalized[:n] == other_normalized[:n]:
                raise VaultError("duplicate_path")
            for depth in range(1,n):
                if normalized[:depth] == other_normalized[:depth] and parts[:depth] != other_parts[:depth]:
                    raise VaultError("duplicate_path")
        items = dict(self.items)
        items[ident] = {**entry, "name": parts[-1], "folder": list(parts[:-1])}
        with self.db:
            self._save(items)
        self.items = items
        return True

    def remove_folder(self, ident):
        """Delete selected top-level folder from this vault in a single transaction."""
        _, ids = self.folder_members(ident)
        items = dict(self.items)
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            for member in ids:
                checkpoint("writing")
                del items[member]
                self.db.execute("DELETE FROM chunks WHERE fid=?", (member,))
            self._save(items)
        self.items = items
        return len(ids)

    def add_app(self, path):
        self._check()
        p = Path(path).resolve(strict=True)
        if not p.is_file() or p.suffix.lower() != ".exe" or not portable_name(p.stem):
            raise VaultError("exe")
        ident = uuid.uuid4().hex
        items = {**self.items, ident: {"kind":"app", "name":p.stem, "path":str(p)}}
        with self.db:
            self._save(items)
        self.items = items
        return ident

    def remove(self, ident):
        self._check()
        items = dict(self.items)
        del items[ident]
        with self.db:
            self.db.execute("DELETE FROM chunks WHERE fid=?", (ident,))
            self._save(items)
        self.items = items

    def change_password(self, old, new):
        self._check()
        if not hmac.compare_digest(self.key, derive(old, self.salt)):
            raise VaultError("authentication")
        if old == new:
            raise VaultError("same_password")
        self._rotate_key(new)

    def _rotate_key(self,new):
        """Internal: must only be invoked after password or recovery authentication."""
        self._check()
        if len(new)<12:
            raise VaultError("password_length")
        self.verify()
        salt = os.urandom(16)
        key = derive(new, salt)
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            for ident, entry in self.items.items():
                if entry["kind"] != "file":
                    continue
                for seq in range((entry["size"] + CHUNK - 1)//CHUNK):
                    checkpoint("encrypting")
                    aad = chunk_aad(self.vid, ident, seq)
                    raw = self.db.execute("SELECT blob FROM chunks WHERE fid=? AND seq=?",(ident,seq)).fetchone()[0]
                    self.db.execute("UPDATE chunks SET blob=? WHERE fid=? AND seq=?",
                                    (seal(key, unseal(self.key,raw,aad),aad),ident,seq))
            checkpoint("publishing")
            self.db.execute("UPDATE meta SET salt=?,blob=? WHERE id=1",
                            (salt,self._encode(self.items,key,salt)))
        self.salt,self.key = salt,key

    def _copy_database(self, path):
        with closing(sqlite3.connect(path)) as dest:
            def progress(status, remaining, total):
                checkpoint("copying")
            self.db.backup(dest, pages=128, progress=progress)

    def _verify_backup(self, path):
        # Bind the candidate to this vault and password generation. No password
        # prompt or plaintext file is necessary while the source is unlocked.
        def key_provider(salt, vid):
            if salt != self.salt or vid != self.vid:
                raise VaultError("authentication")
            return self.key

        copy = self._open_using(path, key_provider)
        try:
            if copy.items != self.items:
                raise VaultError("authentication")
            copy.verify()
            # AEAD alone cannot detect replay of an older valid chunk with the
            # same identity. Compare the exact encrypted rows to the source.
            sql = "SELECT fid,seq,blob FROM chunks ORDER BY fid,seq"
            with closing(self.db.execute(sql)) as original, closing(copy.db.execute(sql)) as candidate:
                while True:
                    checkpoint("verifying")
                    left, right = original.fetchone(), candidate.fetchone()
                    if left != right:
                        raise VaultError("authentication")
                    if left is None:
                        break
        finally:
            copy.close()

    def backup(self, target):
        self._check()
        target = Path(target)
        if os.path.lexists(target):
            raise FileExistsError(target)
        self.verify()
        # A private stage groups SQLite's database, journal and lock sidecar.
        # Publish only after reopening and verifying the staged database.
        with tempfile.TemporaryDirectory(prefix=".paker-backup-", dir=target.parent) as stage:
            path = Path(stage) / "backup.psafe2"
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            os.close(fd)
            self._copy_database(path)
            self._verify_backup(path)
            with path.open("r+b") as f:
                os.fsync(f.fileno())
            checkpoint("publishing")
            os.link(path, target)

    @classmethod
    def restore_backup(cls, source, target, password):
        v = cls.open(source,password)
        try:
            v.backup(target)
        finally:
            v.close()

    def close(self):
        self.items.clear()
        self.key = self.salt = self.vid = None
        if self.db is not None:
            self.db.close()
            self.db = None
        self.lock.close()


def vault_type(path):
    regular(Path(path))
    with open(path, "rb") as f:
        header = f.read(16)
    return ChunkVault if header == b"SQLite format 3\0" else Vault
