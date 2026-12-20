# Technical roadmap / Specyfikacja
## Architecture
UI (Tkinter for MVP) -> legacy vault service (vault.py) or chunk vault (vault2.py) -> cryptography primitives -> local .psafe/.psafe2 storage. UI never receives a Google token. Storage/crypto independent of UI. Next versions add sync adapter, integration broker and isolation backend.
 
### 0.1.0-alpha
Password-gated local document/shortcut workspace. PL/EN. No browser profiles, cloud login, third party IPC, arbitrary app installation or VM. Source release only.
 
### 0.2.0-alpha — completed
Password rotation with current password and random salt, authenticated restore without overwrite, transactional bulk import and validation. Format v1 unchanged.

### 0.3.0-alpha — file scale (implemented)
Separate authenticated chunk storage, folder import, tree export and integrity checks. Legacy v1 remains readable.

### 0.4.0-alpha — migration and snapshot (implemented)
Verified v1-to-v2 migration, timestamped snapshots to a user-selected mirror folder, search and manual lock shortcut.

### 0.6.0-alpha — background operations
Serialized worker, progress phase/bytes, cooperative cancellation, deferred lock/exit.

### 0.7.0-alpha — offline recovery
Separate PSafeK and recovery code, new copy with new password, authenticated before publication.

### Next — storage UX
Auto-lock on Windows session events. Evaluate wrapped data keys for a future format; current rotation re-encrypts all chunks.
 
### 0.5.0-alpha — Google Drive adapter (implemented; simulated testing only)
Desktop OAuth PKCE and drive.file upload/list/restore, encrypted snapshot only. Requires configured Google project/client and live acceptance test.

### Next — cloud reliability
Optional OS-secured token persistence only after explicit user opt-in; offline queue, resumable-session recovery, cancellation/progress, revision conflicts kept as separate copies. No raw live .psafe/.psafe2 synchronization; initial manual encrypted snapshot import/export is the only supported workflow. Detect quota exhaustion, token revocation, offline edits, interrupted transfers and device revocation. Cloud provider sees metadata. Obtain required OAuth configuration and Google verification separately.
 
### 0.8 — Portable profiles / browser
Per-application adapters for encrypted profiles, explicit privacy warnings, cleanup after normal and abnormal exits. No stealth hooks or unsupported promises of isolation. Do not copy browser passwords without user's explicit import; use established browser profile APIs. Stronger isolation needs dedicated Windows account or VM; guest with minimal sharing and disabled host clipboard by default, using supported virtualization APIs. Requires compatible Windows editions and hardware.
 
### 0.9 — Paker ecosystem
Menedżer Paker: signed update metadata and packages, verified hashes, explicit updates. File Manager / PDF / Office: user-selected file exchange through scoped broker, no unrestricted vault path. Cleaner: no deletion of vault or backups. Security: opt-in, local scanning of selected decrypted content, no upload without consent. AI: disabled by default; opt-in to a specific document, show destination and data scope, no stored master credentials. Each integration needs a threat review, authentication, permissions and compatibility tests. No integrations implemented in alpha.
 
### Release
Windows CI tests and desktop smoke test prior to binary packaging; code signing, SBOM, dependency review, migration test, restore test and external security audit before production use. English and Polish documentation maintained in parallel.

### 0.7.1-alpha — Windows candidate
Explicit read-cursor closure during cancellation, early cancellation checkpoint and automated Windows x64 standalone packaging gated on both test jobs and a bundled Tk/crypto smoke test. Candidate artifact only; no stable catalog entry.

### 0.8.0-alpha — session privacy
Best-effort native Windows session notification registration, minimize lock, latch-based cancellation, invalidation of pending OAuth on lock. Real lock, logoff, remote disconnect and suspend acceptance tests are still required. Windows preview is published only after CI and checksum gates, never as latest or in the stable Paker catalog.

### 0.8.1-alpha — Portable package storage
Encrypted import of a selected EXE-containing folder with unique top-level label; export only the selected top-level folder into a fresh plaintext destination. Compatibility with PSafe2 unchanged. No execution or isolation; automatic profile capture, trusted application adapters, OS sandbox/VM, signed installer and external audit remain future work.

### 0.8.2-alpha — organization
Transactionally rename/move PSafe2 files and remove a selected top-level folder after confirmation. No container format change; test collision handling, rollback, scoped deletion and preserved chunk identity.

### 0.8.3-alpha — scoped encrypted transfer
Copy a selected top-level folder into an independently encrypted PSafe2 with separate password and new identities, without plaintext staging. Supports manual encrypted package/profile transport; no automatic browser profile import, merge, or live synchronization.

### 0.8.4-alpha — import encrypted package
Receive an independently encrypted single-folder PSafe2 under a new label in an unlocked destination vault. Re-encrypt and verify in one transaction; reject overwriting, self-import, root files and shortcuts. Manual encrypted transport works both ways; automatic profile refresh and cloud reconciliation remain future work.

### 0.8.5-alpha — verified backup staging
Reopen and authenticate the complete PSafe2 backup before publication, compare ciphertext rows with the source, retain no-overwrite semantics and clean staging files on ordinary failure or cancellation. Automatic scheduling and backup retention are still future work.
