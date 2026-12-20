# Test results

## 0.1.0-alpha
GitHub Actions run 50607133727: Ubuntu and Windows matrix jobs completed successfully. 15 core tests per job. Not an interactive desktop test.

## 0.2.0-alpha
Environment: Linux, Python 3.12.16, cryptography 50.0.0. No interactive UI test. Source compilation passed. The new Windows CI run is pending at the time of this record.

```text
test_backup (test_vault.VaultTests.test_backup) ... ok
test_batch_import (test_vault.VaultTests.test_batch_import) ... ok
test_batch_import_failure_is_atomic (test_vault.VaultTests.test_batch_import_failure_is_atomic) ... ok
test_batch_size_limit_is_atomic (test_vault.VaultTests.test_batch_size_limit_is_atomic) ... ok
test_busy (test_vault.VaultTests.test_busy) ... ok
test_empty_batch_no_rewrite (test_vault.VaultTests.test_empty_batch_no_rewrite) ... ok
test_external_app_shortcut (test_vault.VaultTests.test_external_app_shortcut) ... ok
test_external_change (test_vault.VaultTests.test_external_change) ... ok
test_locked (test_vault.VaultTests.test_locked) ... ok
test_no_overwrite (test_vault.VaultTests.test_no_overwrite) ... ok
test_nonce_changes (test_vault.VaultTests.test_nonce_changes) ... ok
test_old_backup_requires_old_password_after_rotation (test_vault.VaultTests.test_old_backup_requires_old_password_after_rotation) ... ok
test_password_change (test_vault.VaultTests.test_password_change) ... ok
test_password_change_requires_old_password (test_vault.VaultTests.test_password_change_requires_old_password) ... ok
test_password_change_rollback (test_vault.VaultTests.test_password_change_rollback) ... ok
test_remove_persists (test_vault.VaultTests.test_remove_persists) ... ok
test_restore_backup_no_overwrite_and_authentication (test_vault.VaultTests.test_restore_backup_no_overwrite_and_authentication) ... ok
test_rollback_on_write_error (test_vault.VaultTests.test_rollback_on_write_error) ... ok
test_roundtrip_metadata_and_export (test_vault.VaultTests.test_roundtrip_metadata_and_export) ... ok
test_same_password_rejected (test_vault.VaultTests.test_same_password_rejected) ... ok
test_short_password (test_vault.VaultTests.test_short_password) ... ok
test_size_cap (test_vault.VaultTests.test_size_cap) ... ok
test_tampering (test_vault.VaultTests.test_tampering) ... ok
test_truncated_header (test_vault.VaultTests.test_truncated_header) ... ok
test_wrong_password (test_vault.VaultTests.test_wrong_password) ... ok

----------------------------------------------------------------------
Ran 25 tests in 21.954s

OK
```
