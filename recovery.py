"""Offline recovery capsule for PSafe2 snapshots. Two independent pieces required."""
import base64
import hmac
import os
from pathlib import Path
import re
import tempfile

from vault import VaultError, atomic_write, derive, read_limited
from vault2 import ChunkVault, seal, unseal
from operations import checkpoint

MAGIC=b"PKRECOV\x01"
# magic + authenticated vault ID, salt + 12-byte nonce + 32-byte key + 16-byte tag
LENGTH=len(MAGIC)+16+16+12+32+16


def encode_code(secret):
    compact=base64.b32encode(secret).decode("ascii").rstrip("=")
    return "-".join(compact[i:i+4] for i in range(0,len(compact),4))


def decode_code(code):
    if not isinstance(code,str) or len(code)>128:
        raise VaultError("recovery_code")
    compact=code.replace("-","").replace(" ","").upper()
    if not re.fullmatch(r"[A-Z2-7]{52}",compact):
        raise VaultError("recovery_code")
    try:
        secret=base64.b32decode(compact+"====")
    except ValueError:
        raise VaultError("recovery_code") from None
    if len(secret)!=32 or encode_code(secret).replace("-","")!=compact:
        raise VaultError("recovery_code")
    return secret


def create_kit(vault,password,target):
    """Authenticate password, save encrypted capsule; return code once, not persisted."""
    if not isinstance(vault,ChunkVault):
        raise VaultError("legacy")
    vault._check()
    if not hmac.compare_digest(vault.key,derive(password,vault.salt)):
        raise VaultError("authentication")
    target=Path(target)
    if target.suffix.lower()!=".psafek":
        raise VaultError("format")
    # Refuse recovery kit creation for an already corrupt vault.
    vault.verify()
    secret=os.urandom(32)
    header=MAGIC+vault.vid+vault.salt
    blob=seal(secret,vault.key,header)
    if not hmac.compare_digest(unseal(secret,blob,header),vault.key):
        raise VaultError("authentication")
    atomic_write(target,header+blob,exclusive=True)
    return encode_code(secret)


def _read_kit(path,code):
    raw=read_limited(path,LENGTH)
    if len(raw)!=LENGTH or not raw.startswith(MAGIC):
        raise VaultError("format")
    n=len(MAGIC)
    header=raw[:n+32]
    vid,salt=raw[n:n+16],raw[n+16:n+32]
    key=unseal(decode_code(code),raw[n+32:],header)
    if len(key)!=32:
        raise VaultError("authentication")
    def provide(actual_salt,actual_vid):
        if not hmac.compare_digest(salt,actual_salt) or not hmac.compare_digest(vid,actual_vid):
            raise VaultError("recovery_mismatch")
        return key
    return provide


def recover_copy(source,kit,code,target,new_password):
    """Authenticate capsule and source, publish a re-encrypted copy with fresh salt."""
    if len(new_password)<12:
        raise VaultError("password_length")
    target=Path(target)
    if target.suffix.lower()!=".psafe2":
        raise VaultError("format")
    if target.exists():
        raise FileExistsError(target)
    provide=_read_kit(kit,code)
    old=ChunkVault._open_using(source,provide)
    try:
        with tempfile.TemporaryDirectory(prefix=".paker-recover-",dir=target.parent) as stage:
            staged=Path(stage)/"recovered.psafe2"
            old.backup(staged)
            v=ChunkVault._open_using(staged,provide)
            try:
                v._rotate_key(new_password)
            finally:
                v.close()
            check=ChunkVault.open(staged,new_password)
            try:
                if check.items!=old.items:
                    raise VaultError("authentication")
                check.verify()
            finally:
                check.close()
            with staged.open("r+b") as f:
                os.fsync(f.fileno())
            checkpoint("publishing")
            os.link(staged,target)
            return target
    finally:
        old.close()
