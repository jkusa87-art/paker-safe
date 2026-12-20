"""Experimental, bounded, authenticated local vault. No network access."""
import base64
import hashlib
import json
import os
from pathlib import Path
import tempfile
import uuid

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.argon2 import Argon2id

MAGIC = b"PKSAFE\x01"
MAX_FILE = 16 * 1024 * 1024
MAX_CONTAINER = 64 * 1024 * 1024
MAX_ITEMS = 1000


class VaultError(Exception):
    pass


def derive(password, salt):
    return Argon2id(salt=salt, length=32, iterations=3, lanes=4,
                    memory_cost=65536).derive(password.encode("utf-8"))


def read_limited(path, limit):
    with open(path, "rb") as f:
        data = f.read(limit + 1)
    if len(data) > limit:
        raise VaultError("size")
    return data


def atomic_write(path, data, exclusive=False):
    fd, temp = tempfile.mkstemp(prefix=".pakersafe-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        if exclusive:
            # Atomically refuse to replace an existing target (NTFS or POSIX).
            os.link(temp, path)
        else:
            os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


class FileLock:
    """Cooperating processes only; persistent empty lock files are intentional."""
    def __init__(self, path):
        self.f = open(str(path) + ".lock", "a+b")
        try:
            self.f.seek(0)
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(self.f.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(self.f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as e:
            self.f.close()
            raise VaultError("busy") from e

    def close(self):
        self.f.close()


class Vault:
    def __init__(self, path):
        self.path = Path(path).resolve()
        self.lock = FileLock(self.path)
        self.key = None
        self.salt = None
        self.items = {}
        self.digest = None

    @classmethod
    def create(cls, path, password):
        if len(password) < 12:
            raise VaultError("password_length")
        v = cls(path)
        try:
            if v.path.exists():
                raise VaultError("exists")
            v.salt = os.urandom(16)
            v.key = derive(password, v.salt)
            v.save()
            return v
        except BaseException:
            v.close()
            raise

    @classmethod
    def open(cls, path, password):
        v = cls(path)
        try:
            raw = read_limited(v.path, MAX_CONTAINER)
            n = len(MAGIC)
            if len(raw) < n + 16 + 12 + 16 or not raw.startswith(MAGIC):
                raise VaultError("format")
            v.salt = raw[n:n+16]
            v.key = derive(password, v.salt)
            try:
                payload = AESGCM(v.key).decrypt(raw[n+16:n+28], raw[n+28:], raw[:n+16])
            except InvalidTag as e:
                raise VaultError("authentication") from e
            try:
                obj = json.loads(payload)
                if obj["version"] != 1 or not isinstance(obj["items"], dict):
                    raise ValueError()
                if len(obj["items"]) > MAX_ITEMS:
                    raise ValueError()
                for ident, entry in obj["items"].items():
                    if uuid.UUID(ident).hex != ident or not isinstance(entry["name"], str):
                        raise ValueError()
                    if entry["kind"] == "file":
                        if len(base64.b64decode(entry["data"], validate=True)) > MAX_FILE:
                            raise ValueError()
                    elif entry["kind"] == "app":
                        if not isinstance(entry["path"], str):
                            raise ValueError()
                    else:
                        raise ValueError()
                v.items = obj["items"]
            except (ValueError, KeyError, TypeError, AttributeError) as e:
                raise VaultError("format") from e
            v.digest = hashlib.sha256(raw).digest()
            return v
        except BaseException:
            v.close()
            raise

    def save(self):
        if self.key is None:
            raise VaultError("locked")
        if len(self.items) > MAX_ITEMS:
            raise VaultError("size")
        payload = json.dumps({"version": 1, "items": self.items},
                             ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        header = MAGIC + self.salt
        nonce = os.urandom(12)
        raw = header + nonce + AESGCM(self.key).encrypt(nonce, payload, header)
        if len(raw) > MAX_CONTAINER:
            raise VaultError("size")
        if self.digest is not None:
            if hashlib.sha256(read_limited(self.path, MAX_CONTAINER)).digest() != self.digest:
                raise VaultError("conflict")
        atomic_write(self.path, raw, exclusive=self.digest is None)
        self.digest = hashlib.sha256(raw).digest()

    def _change(self, items):
        if self.key is None:
            raise VaultError("locked")
        original = self.items
        self.items = items
        try:
            self.save()
        except BaseException:
            self.items = original
            raise

    def _add(self, entry):
        ident = uuid.uuid4().hex
        self._change({**self.items, ident: entry})
        return ident

    def import_file(self, path):
        p = Path(path)
        return self._add({"kind": "file", "name": p.name,
                          "data": base64.b64encode(read_limited(p, MAX_FILE)).decode("ascii")})

    def add_app(self, path):
        p = Path(path).resolve(strict=True)
        if p.suffix.lower() != ".exe" or not p.is_file():
            raise VaultError("exe")
        return self._add({"kind": "app", "name": p.stem, "path": str(p)})

    def export_file(self, ident, target):
        if self.key is None:
            raise VaultError("locked")
        entry = self.items[ident]
        if entry["kind"] != "file":
            raise VaultError("file")
        atomic_write(Path(target), base64.b64decode(entry["data"]), exclusive=True)

    def remove(self, ident):
        entries = self.items.copy()
        del entries[ident]
        self._change(entries)

    def backup(self, target):
        if self.key is None:
            raise VaultError("locked")
        raw = read_limited(self.path, MAX_CONTAINER)
        if hashlib.sha256(raw).digest() != self.digest:
            raise VaultError("conflict")
        atomic_write(Path(target), raw, exclusive=True)

    def close(self):
        self.items.clear()
        self.key = None
        self.salt = None
        self.lock.close()
