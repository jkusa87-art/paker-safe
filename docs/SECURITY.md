# Model bezpieczeństwa / Security model
## Cel i granica ochrony
Ochrona poufności i integralności kontenera **w spoczynku**, przed osobą mającą kopię zamkniętego sejfu bez hasła. Nie chroni przed administratorem, złośliwym oprogramowaniem, keyloggerem, osobą mającą dostęp do procesu lub zmodyfikowanym programem. Osoba na wspólnym koncie Windows może usunąć, podmienić lub skopiować zaszyfrowany plik, a podczas pracy potencjalnie odczytać pamięć. Samo szyfrowanie nie jest izolacją aplikacji.
 
## Format PSafe v1
Binary layout: 7-byte magic/version (PKSAFE + 0x01), 16-byte random salt, 12-byte random nonce, AES-256-GCM ciphertext including 16-byte authentication tag. Associated data: magic/version and salt. Argon2id derives 32 bytes from UTF-8 passphrase, 64 MiB memory, 3 iterations, 4 lanes, fixed parameters per format version. Random nonce generated for every rewrite from OS CSPRNG. Authenticated JSON contains version, random entry IDs, type, names, base64 file content or external EXE path. No custom encryption primitive. Native cryptography library.
 
## Trwałość i limity
- Lock OS (cooperating processes only), full-file authenticated rewrite into same directory, flush and fsync, atomic replace; external modification check via SHA-256. Atomic create/export/backup via hard link (local NTFS or supported POSIX filesystem); no destructive fallback.
- The lockfile itself is not confidential. File size and timestamps remain visible. A sync service can observe access metadata. No anti-rollback guarantee; valid older copies remain valid. Power-loss durability across platforms is not yet demonstrated.
- Entire vault held in memory while unlocked. Multi-file imports are one transaction with an aggregate encoded-size cap; a failed item aborts the set. Existing v1 containers remain readable. Python references are dropped on lock but secure memory erasure, pagefile, crash dumps, cold-boot protection are not guaranteed. Manual lock does not close external apps. Inactivity timer measures only events in this window; OS session lock/sleep hook remains unimplemented.
- Plaintext original remains after import. Explicit export produces a new plaintext file and warns user. Neither secure deletion nor wiping old backups is implemented.
- External EXEs run with current user permissions, outside vault. No shell is invoked; no auto-launch. Only user-selected trusted EXEs should be used. Path identity is not pinned to executable hash.
- No telemetry, web service, AI access or Google credentials in this build. Installer script accesses package registry to install the pinned dependency; no dependency hash lock or signed binary yet.
- Password rotation reauthenticates with the current password and atomically rewrites with a fresh random salt and key; failures roll back in-memory state before retry. Older snapshots remain decryptable using the old password. Authenticated backup restore copies only to a new filename. No forgotten-password recovery, key escrow, biometrics, or account-based unlocking. Strong unique passphrase and offline backup are necessary. Never use as sole storage.
 
## Release gates
Windows test matrix (NTFS, lock contention, crash, power loss, sleep/resume, Unicode paths, screen lock, scaling), dependency vulnerability scan, fuzz malformed containers, third-party crypto/design review and signed reproducible installer. No claim of production readiness or independent audit.

## References
- https://cryptography.io/en/latest/hazmat/primitives/key-derivation-functions/
- https://cryptography.io/en/latest/hazmat/primitives/aead/
- https://www.rfc-editor.org/rfc/rfc9106.html
