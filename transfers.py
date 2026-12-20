"""Non-destructive, authenticated offline migration and snapshot publication."""
import base64
from datetime import datetime, timezone
import hmac
import os
from pathlib import Path
import tempfile
import uuid

from vault import Vault, VaultError, derive
from operations import checkpoint
from vault2 import ChunkVault, CHUNK, MAX_ITEMS, portable_name, seal, chunk_aad


def _authenticate(vault, password):
    if vault.key is None:
        raise VaultError("locked")
    if not hmac.compare_digest(vault.key, derive(password, vault.salt)):
        raise VaultError("authentication")


def _checked_copy(path, password, kind, expected):
    candidate = kind.open(path, password)
    try:
        if candidate.items != expected:
            raise VaultError("authentication")
        if isinstance(candidate, ChunkVault):
            candidate.verify()
    finally:
        candidate.close()


def migrate_legacy(source, target, password, new_password=None):
    """Preserve v1 original; publish only a verified v2 in a new location.

    The legacy file contents exist in process memory, never as plaintext temp files.
    The target's filesystem must support hard links. No cloud API calls.
    """
    target = Path(target)
    if target.suffix.lower() != ".psafe2":
        raise VaultError("format")
    if target.exists():
        raise FileExistsError(target)
    old = Vault.open(source, password)
    try:
        if len(old.items) > MAX_ITEMS:
            raise VaultError("size")
        chosen_password = password if new_password is None else new_password
        with tempfile.TemporaryDirectory(prefix=".paker-migrate-", dir=target.parent) as stage:
            path = Path(stage) / "staged.psafe2"
            new = ChunkVault.create(path, chosen_password)
            expected = {}
            try:
                with new.db:
                    new.db.execute("BEGIN IMMEDIATE")
                    for ident, entry in old.items.items():
                        name = entry["name"]
                        if not portable_name(name):
                            raise VaultError("invalid_name")
                        if entry["kind"] == "file":
                            data = base64.b64decode(entry["data"], validate=True)
                            expected[ident] = {"kind": "file", "name": name, "folder": [], "size": len(data)}
                            for seq, start in enumerate(range(0, len(data), CHUNK)):
                                chunk = data[start:start+CHUNK]
                                checkpoint("encrypting",len(chunk))
                                new.db.execute("INSERT INTO chunks VALUES (?,?,?)",
                                               (ident,seq,seal(new.key,chunk,chunk_aad(new.vid,ident,seq))))
                        else:
                            expected[ident] = {"kind": "app", "name": name, "path": entry["path"]}
                    new._save(expected)
                new.items = expected.copy()
                new.verify()
            finally:
                new.close()
            _checked_copy(path, chosen_password, ChunkVault, expected)
            # Compare migrated plaintext to authenticated v1 data without an export.
            check = ChunkVault.open(path, chosen_password)
            try:
                for ident, entry in old.items.items():
                    if entry["kind"] != "file":
                        continue
                    data = base64.b64decode(entry["data"], validate=True)
                    for seq, chunk in check._chunks(ident, check.items[ident]):
                        if not hmac.compare_digest(chunk, data[seq*CHUNK:(seq+1)*CHUNK]):
                            raise VaultError("authentication")
            finally:
                check.close()
            with path.open("r+b") as f:
                os.fsync(f.fileno())
            checkpoint("publishing")
            os.link(path, target)
            return target
    finally:
        old.close()


def create_snapshot(vault, folder, password):
    """Make an encrypted immutable-by-convention revision in a chosen folder.

    Intended for user-selected local mirror folders, including cloud clients.
    Never opens/edits a live cloud database or uses an OAuth token.
    """
    _authenticate(vault,password)
    folder = Path(folder)
    if not folder.is_dir():
        raise VaultError("file")
    kind = ChunkVault if isinstance(vault,ChunkVault) else Vault
    suffix = ".psafe2" if kind is ChunkVault else ".psafe"
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    target = folder / ("PakerSafe-" + stamp + "-" + uuid.uuid4().hex + suffix)
    with tempfile.TemporaryDirectory(prefix=".paker-snapshot-",dir=folder) as stage:
        path = Path(stage) / ("snapshot" + suffix)
        vault.backup(path)
        _checked_copy(path,password,kind,vault.items)
        with path.open("r+b") as f:
            os.fsync(f.fileno())
        checkpoint("publishing")
        os.link(path,target)
    return target


def copy_encrypted_folder(vault, ident, target, password, new_password):
    """Create a separate PSafe2 containing only the selected top-level folder.

    Source stays untouched; new vault ID, file IDs, salt and key are independent.
    No plaintext file staging, no cloud or automatic executable launch.
    """
    from contextlib import closing
    import hashlib

    if not isinstance(vault, ChunkVault):
        raise VaultError("legacy")
    _authenticate(vault,password)
    if len(new_password) < 12:
        raise VaultError("password_length")
    if password == new_password:
        raise VaultError("same_password")
    target = Path(target)
    if target.suffix.lower() != ".psafe2":
        raise VaultError("format")
    if target.exists():
        raise FileExistsError(target)
    _, ids = vault.folder_members(ident)
    paths, dirs = set(), {}
    for member in ids:
        entry = vault.items[member]
        vault._validate_export_path((*entry["folder"],entry["name"]),paths,dirs)
    vault.verify()
    with tempfile.TemporaryDirectory(prefix=".paker-folder-copy-",dir=target.parent) as stage:
        staged = Path(stage)/"folder.psafe2"
        new = ChunkVault.create(staged,new_password)
        expected, hashes = {}, {}
        try:
            with new.db:
                new.db.execute("BEGIN IMMEDIATE")
                for member in ids:
                    entry = vault.items[member]
                    new_ident = uuid.uuid4().hex
                    expected[new_ident] = {**entry,"folder":list(entry["folder"])}
                    digest = hashlib.sha256()
                    with closing(vault._chunks(member,entry)) as chunks:
                        for seq, plain in chunks:
                            checkpoint("encrypting",len(plain))
                            digest.update(plain)
                            new.db.execute("INSERT INTO chunks VALUES (?,?,?)",
                                           (new_ident,seq,seal(new.key,plain,chunk_aad(new.vid,new_ident,seq))))
                    hashes[new_ident] = digest.digest()
                new._save(expected)
            new.items = expected.copy()
            new.verify()
        finally:
            new.close()
        check = ChunkVault.open(staged,new_password)
        try:
            if check.items != expected:
                raise VaultError("authentication")
            check.verify()
            for member,entry in check.items.items():
                digest = hashlib.sha256()
                with closing(check._chunks(member,entry)) as chunks:
                    for _, plain in chunks:
                        digest.update(plain)
                if not hmac.compare_digest(digest.digest(),hashes[member]):
                    raise VaultError("authentication")
        finally:
            check.close()
        with staged.open("r+b") as f:
            os.fsync(f.fileno())
        checkpoint("publishing")
        os.link(staged,target)
    return target


def import_encrypted_folder(vault, source_path, password, label):
    """Import a single-folder PSafe2 package in one destination transaction.

    Neither the source file nor existing destination entries are replaced.
    Re-encrypt a bounded stream under the destination key; verify before commit.
    """
    from contextlib import closing
    import hashlib

    if not isinstance(vault, ChunkVault):
        raise VaultError("legacy")
    vault._check()
    if not portable_name(label):
        raise VaultError("invalid_name")
    source_path = Path(source_path)
    if source_path.suffix.lower() != ".psafe2":
        raise VaultError("format")
    if source_path.samefile(vault.path):
        raise VaultError("self_import")
    for entry in vault.items.values():
        if entry["kind"] == "file":
            top = (entry["folder"] or [entry["name"]])[0]
            if top.casefold() == label.casefold():
                raise VaultError("duplicate_path")
    source = ChunkVault.open(source_path,password)
    try:
        # Only accept a single top-level folder of files, never a full mixed
        # desktop or external shortcuts. A user must explicitly name the copy.
        if source.vid == vault.vid:
            raise VaultError("self_import")
        if not source.items or any(e["kind"]!="file" or not e["folder"] for e in source.items.values()):
            raise VaultError("package_scope")
        roots = {e["folder"][0] for e in source.items.values()}
        if len(roots) != 1:
            raise VaultError("package_scope")
        if len(vault.items)+len(source.items)>MAX_ITEMS:
            raise VaultError("size")
        paths, dirs = set(), {}
        for entry in source.items.values():
            vault._validate_export_path((label,*entry["folder"][1:],entry["name"]),paths,dirs)
        source.verify()
        vault.verify()
        items, identifiers = dict(vault.items), []
        with vault.db:
            vault.db.execute("BEGIN IMMEDIATE")
            for old_id,entry in source.items.items():
                ident = uuid.uuid4().hex
                expected = {**entry,"folder":[label,*entry["folder"][1:]]}
                digest = hashlib.sha256()
                with closing(source._chunks(old_id,entry)) as chunks:
                    for seq,plain in chunks:
                        checkpoint("encrypting",len(plain))
                        digest.update(plain)
                        vault.db.execute("INSERT INTO chunks VALUES (?,?,?)",
                                         (ident,seq,seal(vault.key,plain,chunk_aad(vault.vid,ident,seq))))
                check = hashlib.sha256()
                with closing(vault._chunks(ident,expected)) as chunks:
                    for _,plain in chunks:
                        check.update(plain)
                if not hmac.compare_digest(digest.digest(),check.digest()):
                    raise VaultError("authentication")
                items[ident] = expected
                identifiers.append(ident)
            vault._save(items)
        vault.items = items
        return identifiers
    finally:
        source.close()
