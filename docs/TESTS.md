# Test results

Environment: Linux, Python 3.12.16, cryptography 50.0.0. No Windows host or interactive UI test. Source compilation passed.

```text
test_backup (test_vault.VaultTests.test_backup) ... ok
test_busy (test_vault.VaultTests.test_busy) ... ok
test_external_app_shortcut (test_vault.VaultTests.test_external_app_shortcut) ... ok
test_external_change (test_vault.VaultTests.test_external_change) ... ok
test_locked (test_vault.VaultTests.test_locked) ... ok
test_no_overwrite (test_vault.VaultTests.test_no_overwrite) ... ok
test_nonce_changes (test_vault.VaultTests.test_nonce_changes) ... ok
test_remove_persists (test_vault.VaultTests.test_remove_persists) ... ok
test_rollback_on_write_error (test_vault.VaultTests.test_rollback_on_write_error) ... ok
test_roundtrip_metadata_and_export (test_vault.VaultTests.test_roundtrip_metadata_and_export) ... ok
test_short_password (test_vault.VaultTests.test_short_password) ... ok
test_size_cap (test_vault.VaultTests.test_size_cap) ... ok
test_tampering (test_vault.VaultTests.test_tampering) ... ok
test_truncated_header (test_vault.VaultTests.test_truncated_header) ... ok
test_wrong_password (test_vault.VaultTests.test_wrong_password) ... ok

----------------------------------------------------------------------
Ran 15 tests in 7.136s

OK
```
