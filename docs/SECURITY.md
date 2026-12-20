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

## PSafe2 (experimental)
- Separate SQLite container, recognized by its file header, with exact expected schema. SQLite tables store ciphertext, random vault/file identifiers, chunk sequence numbers and public salt only. The encrypted manifest contains paths, sizes, item kind and shortcut details. AES-256-GCM encrypts the manifest and each 1 MiB chunk; AAD binds vault ID, file ID and sequence; manifest AAD also binds salt. Random 96-bit nonce per encryption; direct Argon2id-derived 256-bit key, same parameters as v1. No invented cryptographic primitive.
- The authenticated size defines expected chunk count/length; reordering, truncation and replacement with other chunks are rejected. Opening checks manifest only; explicit verify, backup and tree export authenticate all chunks. Single export authenticates its own file. Whole authenticated older vault rollback cannot be prevented. No live cloud sync or adversarial concurrent file modification support.
- SQLite transactions and FULL synchronous rollback journal protect ordinary application failures, not proven power-loss safety. Encrypted database/journal metadata may reveal item counts, approximate sizes and access patterns. Secure-delete setting is not a guarantee of erasure from SSDs, journals or backups. Password rotation verifies all chunks and re-encrypts them with a new salt/key in one transaction; needs time and free disk space. Older copies retain the old password.
- A single export stages plaintext beside destination and links without overwrite after verification; explicit folder export creates a new directory. A crash may leave staged plaintext or a partial exported tree. Do not export to an untrusted folder. Copies remain outside the vault. Empty folders are not preserved. Files and folders with ambiguous/reserved names are refused, duplicate relative paths require individual export. No protection from hostile same-account users.
- Large file data is streamed; manifest is in memory (16 MiB limit) and SQLite uses bounded page cache. 10,000 entries, 1 TiB per file, no old 64 MiB aggregate cap. Actual capacity depends on SQLite/file system/disk; tested only 70 MiB here. Operations block the UI; auto-lock checks resume once they finish. Avoid live sync, removable exFAT (hard-link support absent), network shares and unsafe shutdown. No third-party audit.
