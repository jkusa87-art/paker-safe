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

## 0.3.0-alpha
Linux Python 3.12.16; source compilation passed. 40 tests passed, including round-trip of 70 MiB and SHA-256 comparison, authenticated folder export, corruption detection and password rotation rollback. Windows CI pending at record time; no interactive UI test.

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
test_backup_restore (test_vault2.ChunkTests.test_backup_restore) ... ok
test_batch_rollback (test_vault2.ChunkTests.test_batch_rollback) ... ok
test_busy_and_no_overwrite (test_vault2.ChunkTests.test_busy_and_no_overwrite) ... ok
test_chunk_swap (test_vault2.ChunkTests.test_chunk_swap) ... ok
test_chunk_tampering (test_vault2.ChunkTests.test_chunk_tampering) ... ok
test_deleted_chunk (test_vault2.ChunkTests.test_deleted_chunk) ... ok
test_duplicate_export (test_vault2.ChunkTests.test_duplicate_export) ... ok
test_empty_file (test_vault2.ChunkTests.test_empty_file) ... ok
test_folder_roundtrip (test_vault2.ChunkTests.test_folder_roundtrip) ... ok
test_legacy_dispatch (test_vault2.ChunkTests.test_legacy_dispatch) ... ok
test_remove_persists (test_vault2.ChunkTests.test_remove_persists) ... ok
test_rotate (test_vault2.ChunkTests.test_rotate) ... ok
test_rotation_rollback (test_vault2.ChunkTests.test_rotation_rollback) ... ok
test_roundtrip_large_file (test_vault2.ChunkTests.test_roundtrip_large_file) ... ok
test_wrong_password (test_vault2.ChunkTests.test_wrong_password) ... ok

----------------------------------------------------------------------
Ran 40 tests in 53.792s

OK
```

## 0.4.0-alpha
Prior 0.3.0-alpha Windows and Ubuntu CI passed (run 50608016104). Linux source compilation; 47 storage/transfer tests plus two headless UI logic tests passed. No interactive UI or real cloud transfer test. New Windows CI pending at record time.

```text
test_migrate_no_overwrite (test_transfers.TransfersTests.test_migrate_no_overwrite) ... ok
test_migrate_wrong_password_and_failure (test_transfers.TransfersTests.test_migrate_wrong_password_and_failure) ... ok
test_migration_invalid_legacy_filename (test_transfers.TransfersTests.test_migration_invalid_legacy_filename) ... ok
test_migration_preserves_file_original_and_shortcut (test_transfers.TransfersTests.test_migration_preserves_file_original_and_shortcut) ... ok
test_snapshot_rejects_corruption_and_no_publish_on_failure (test_transfers.TransfersTests.test_snapshot_rejects_corruption_and_no_publish_on_failure) ... ok
test_snapshot_v2_integrity_and_versions (test_transfers.TransfersTests.test_snapshot_v2_integrity_and_versions) ... ok
test_versioned_snapshot_legacy (test_transfers.TransfersTests.test_versioned_snapshot_legacy) ... ok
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
test_backup_restore (test_vault2.ChunkTests.test_backup_restore) ... ok
test_batch_rollback (test_vault2.ChunkTests.test_batch_rollback) ... ok
test_busy_and_no_overwrite (test_vault2.ChunkTests.test_busy_and_no_overwrite) ... ok
test_chunk_swap (test_vault2.ChunkTests.test_chunk_swap) ... ok
test_chunk_tampering (test_vault2.ChunkTests.test_chunk_tampering) ... ok
test_deleted_chunk (test_vault2.ChunkTests.test_deleted_chunk) ... ok
test_duplicate_export (test_vault2.ChunkTests.test_duplicate_export) ... ok
test_empty_file (test_vault2.ChunkTests.test_empty_file) ... ok
test_folder_roundtrip (test_vault2.ChunkTests.test_folder_roundtrip) ... ok
test_legacy_dispatch (test_vault2.ChunkTests.test_legacy_dispatch) ... ok
test_remove_persists (test_vault2.ChunkTests.test_remove_persists) ... ok
test_rotate (test_vault2.ChunkTests.test_rotate) ... ok
test_rotation_rollback (test_vault2.ChunkTests.test_rotation_rollback) ... ok
test_roundtrip_large_file (test_vault2.ChunkTests.test_roundtrip_large_file) ... ok
test_wrong_password (test_vault2.ChunkTests.test_wrong_password) ... ok

----------------------------------------------------------------------
Ran 47 tests in 74.323s

OK
test_locked_search_and_translations (test_ui_logic.UILogicTests.test_locked_search_and_translations) ... ok
test_search_filters_name_and_relative_path_without_mutating_vault (test_ui_logic.UILogicTests.test_search_filters_name_and_relative_path_without_mutating_vault) ... ok

----------------------------------------------------------------------
Ran 2 tests in 0.006s

OK
```

## 0.5.0-alpha
Prior 0.4.0-alpha Windows and Ubuntu CI passed (run 50608535699). Linux compileall passed. Full regression: 57 tests; after final defensive parsing/idle changes, all 8 Drive tests and all 3 headless UI tests reran successfully (58 distinct tests total). Simulated Drive transport and loopback OAuth callback; no live Google account, registered OAuth client, or interactive OS desktop test. New Windows CI pending at record time.

```text
test_corrupted_download_rejected (test_drive.DriveTests.test_corrupted_download_rejected) ... ok
test_desktop_oauth_simulated (test_drive.DriveTests.test_desktop_oauth_simulated) ... ok
test_pkce_and_state (test_drive.DriveTests.test_pkce_and_state) ... ok
test_unmarked_file_rejected (test_drive.DriveTests.test_unmarked_file_rejected) ... ok
test_untrusted_upload_redirect_rejected (test_drive.DriveTests.test_untrusted_upload_redirect_rejected) ... ok
test_upload_and_restore_authenticated_multichunk (test_drive.DriveTests.test_upload_and_restore_authenticated_multichunk) ... ok
test_valid_checksum_wrong_password_rejected (test_drive.DriveTests.test_valid_checksum_wrong_password_rejected) ... ok
test_wrong_password_blocks_upload (test_drive.DriveTests.test_wrong_password_blocks_upload) ... ok
test_migrate_no_overwrite (test_transfers.TransfersTests.test_migrate_no_overwrite) ... ok
test_migrate_wrong_password_and_failure (test_transfers.TransfersTests.test_migrate_wrong_password_and_failure) ... ok
test_migration_invalid_legacy_filename (test_transfers.TransfersTests.test_migration_invalid_legacy_filename) ... ok
test_migration_preserves_file_original_and_shortcut (test_transfers.TransfersTests.test_migration_preserves_file_original_and_shortcut) ... ok
test_snapshot_rejects_corruption_and_no_publish_on_failure (test_transfers.TransfersTests.test_snapshot_rejects_corruption_and_no_publish_on_failure) ... ok
test_snapshot_v2_integrity_and_versions (test_transfers.TransfersTests.test_snapshot_v2_integrity_and_versions) ... ok
test_versioned_snapshot_legacy (test_transfers.TransfersTests.test_versioned_snapshot_legacy) ... ok
test_locked_search_and_translations (test_ui_logic.UILogicTests.test_locked_search_and_translations) ... ok
test_search_filters_name_and_relative_path_without_mutating_vault (test_ui_logic.UILogicTests.test_search_filters_name_and_relative_path_without_mutating_vault) ... ok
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
test_backup_restore (test_vault2.ChunkTests.test_backup_restore) ... ok
test_batch_rollback (test_vault2.ChunkTests.test_batch_rollback) ... ok
test_busy_and_no_overwrite (test_vault2.ChunkTests.test_busy_and_no_overwrite) ... ok
test_chunk_swap (test_vault2.ChunkTests.test_chunk_swap) ... ok
test_chunk_tampering (test_vault2.ChunkTests.test_chunk_tampering) ... ok
test_deleted_chunk (test_vault2.ChunkTests.test_deleted_chunk) ... ok
test_duplicate_export (test_vault2.ChunkTests.test_duplicate_export) ... ok
test_empty_file (test_vault2.ChunkTests.test_empty_file) ... ok
test_folder_roundtrip (test_vault2.ChunkTests.test_folder_roundtrip) ... ok
test_legacy_dispatch (test_vault2.ChunkTests.test_legacy_dispatch) ... ok
test_remove_persists (test_vault2.ChunkTests.test_remove_persists) ... ok
test_rotate (test_vault2.ChunkTests.test_rotate) ... ok
test_rotation_rollback (test_vault2.ChunkTests.test_rotation_rollback) ... ok
test_roundtrip_large_file (test_vault2.ChunkTests.test_roundtrip_large_file) ... ok
test_wrong_password (test_vault2.ChunkTests.test_wrong_password) ... ok

----------------------------------------------------------------------
Ran 57 tests in 49.123s

OK
test_corrupted_download_rejected (test_drive.DriveTests.test_corrupted_download_rejected) ... ok
test_desktop_oauth_simulated (test_drive.DriveTests.test_desktop_oauth_simulated) ... ok
test_pkce_and_state (test_drive.DriveTests.test_pkce_and_state) ... ok
test_unmarked_file_rejected (test_drive.DriveTests.test_unmarked_file_rejected) ... ok
test_untrusted_upload_redirect_rejected (test_drive.DriveTests.test_untrusted_upload_redirect_rejected) ... ok
test_upload_and_restore_authenticated_multichunk (test_drive.DriveTests.test_upload_and_restore_authenticated_multichunk) ... ok
test_valid_checksum_wrong_password_rejected (test_drive.DriveTests.test_valid_checksum_wrong_password_rejected) ... ok
test_wrong_password_blocks_upload (test_drive.DriveTests.test_wrong_password_blocks_upload) ... ok

----------------------------------------------------------------------
Ran 8 tests in 8.353s

OK
test_idle_disconnect_even_when_vault_locked (test_ui_logic.UILogicTests.test_idle_disconnect_even_when_vault_locked) ... ok
test_locked_search_and_translations (test_ui_logic.UILogicTests.test_locked_search_and_translations) ... ok
test_search_filters_name_and_relative_path_without_mutating_vault (test_ui_logic.UILogicTests.test_search_filters_name_and_relative_path_without_mutating_vault) ... ok

----------------------------------------------------------------------
Ran 3 tests in 0.003s

OK
```

## 0.6.0-alpha
Prior 0.5.0-alpha Windows and Ubuntu CI passed (run 50609191054). Linux compileall passed. Full regression 66 tests; after final UI completion status change, all nine operation tests passed (67 distinct tests total). Tests cover controlled cancellation at chunk boundaries, transaction rollback, no destination on interrupted export/backup, worker access and non-concurrent lock. No interactive UI/real cloud testing. New Windows CI pending at record time.

```text
test_corrupted_download_rejected (test_drive.DriveTests.test_corrupted_download_rejected) ... ok
test_desktop_oauth_simulated (test_drive.DriveTests.test_desktop_oauth_simulated) ... ok
test_pkce_and_state (test_drive.DriveTests.test_pkce_and_state) ... ok
test_unmarked_file_rejected (test_drive.DriveTests.test_unmarked_file_rejected) ... ok
test_untrusted_upload_redirect_rejected (test_drive.DriveTests.test_untrusted_upload_redirect_rejected) ... ok
test_upload_and_restore_authenticated_multichunk (test_drive.DriveTests.test_upload_and_restore_authenticated_multichunk) ... ok
test_valid_checksum_wrong_password_rejected (test_drive.DriveTests.test_valid_checksum_wrong_password_rejected) ... ok
test_wrong_password_blocks_upload (test_drive.DriveTests.test_wrong_password_blocks_upload) ... ok
test_cancel_after_published_reports_actual_success (test_operations.JobTests.test_cancel_after_published_reports_actual_success) ... ok
test_cancel_backup_no_destination (test_operations.JobTests.test_cancel_backup_no_destination) ... ok
test_cancel_export_keeps_no_plaintext_target (test_operations.JobTests.test_cancel_export_keeps_no_plaintext_target) ... ok
test_cancel_import_transaction (test_operations.JobTests.test_cancel_import_transaction) ... ok
test_cancel_password_rotation_rolls_back (test_operations.JobTests.test_cancel_password_rotation_rolls_back) ... ok
test_progress_phase_reset_and_cancel (test_operations.JobTests.test_progress_phase_reset_and_cancel) ... ok
test_ui_lock_deferred_while_worker_owns_vault (test_operations.JobTests.test_ui_lock_deferred_while_worker_owns_vault) ... ok
test_worker_access_and_progress (test_operations.JobTests.test_worker_access_and_progress) ... ok
test_migrate_no_overwrite (test_transfers.TransfersTests.test_migrate_no_overwrite) ... ok
test_migrate_wrong_password_and_failure (test_transfers.TransfersTests.test_migrate_wrong_password_and_failure) ... ok
test_migration_invalid_legacy_filename (test_transfers.TransfersTests.test_migration_invalid_legacy_filename) ... ok
test_migration_preserves_file_original_and_shortcut (test_transfers.TransfersTests.test_migration_preserves_file_original_and_shortcut) ... ok
test_snapshot_rejects_corruption_and_no_publish_on_failure (test_transfers.TransfersTests.test_snapshot_rejects_corruption_and_no_publish_on_failure) ... ok
test_snapshot_v2_integrity_and_versions (test_transfers.TransfersTests.test_snapshot_v2_integrity_and_versions) ... ok
test_versioned_snapshot_legacy (test_transfers.TransfersTests.test_versioned_snapshot_legacy) ... ok
test_idle_disconnect_even_when_vault_locked (test_ui_logic.UILogicTests.test_idle_disconnect_even_when_vault_locked) ... ok
test_locked_search_and_translations (test_ui_logic.UILogicTests.test_locked_search_and_translations) ... ok
test_search_filters_name_and_relative_path_without_mutating_vault (test_ui_logic.UILogicTests.test_search_filters_name_and_relative_path_without_mutating_vault) ... ok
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
test_backup_restore (test_vault2.ChunkTests.test_backup_restore) ... ok
test_batch_rollback (test_vault2.ChunkTests.test_batch_rollback) ... ok
test_busy_and_no_overwrite (test_vault2.ChunkTests.test_busy_and_no_overwrite) ... ok
test_chunk_swap (test_vault2.ChunkTests.test_chunk_swap) ... ok
test_chunk_tampering (test_vault2.ChunkTests.test_chunk_tampering) ... ok
test_deleted_chunk (test_vault2.ChunkTests.test_deleted_chunk) ... ok
test_duplicate_export (test_vault2.ChunkTests.test_duplicate_export) ... ok
test_empty_file (test_vault2.ChunkTests.test_empty_file) ... ok
test_folder_roundtrip (test_vault2.ChunkTests.test_folder_roundtrip) ... ok
test_legacy_dispatch (test_vault2.ChunkTests.test_legacy_dispatch) ... ok
test_remove_persists (test_vault2.ChunkTests.test_remove_persists) ... ok
test_rotate (test_vault2.ChunkTests.test_rotate) ... ok
test_rotation_rollback (test_vault2.ChunkTests.test_rotation_rollback) ... ok
test_roundtrip_large_file (test_vault2.ChunkTests.test_roundtrip_large_file) ... ok
test_wrong_password (test_vault2.ChunkTests.test_wrong_password) ... ok

----------------------------------------------------------------------
Ran 66 tests in 59.898s

OK
test_cancel_after_published_reports_actual_success (test_operations.JobTests.test_cancel_after_published_reports_actual_success) ... ok
test_cancel_backup_no_destination (test_operations.JobTests.test_cancel_backup_no_destination) ... ok
test_cancel_export_keeps_no_plaintext_target (test_operations.JobTests.test_cancel_export_keeps_no_plaintext_target) ... ok
test_cancel_import_transaction (test_operations.JobTests.test_cancel_import_transaction) ... ok
test_cancel_password_rotation_rolls_back (test_operations.JobTests.test_cancel_password_rotation_rolls_back) ... ok
test_progress_phase_reset_and_cancel (test_operations.JobTests.test_progress_phase_reset_and_cancel) ... ok
test_ui_lock_completes_only_after_worker_result (test_operations.JobTests.test_ui_lock_completes_only_after_worker_result) ... ok
test_ui_lock_deferred_while_worker_owns_vault (test_operations.JobTests.test_ui_lock_deferred_while_worker_owns_vault) ... ok
test_worker_access_and_progress (test_operations.JobTests.test_worker_access_and_progress) ... ok

----------------------------------------------------------------------
Ran 9 tests in 7.318s

OK
```

## 0.7.0-alpha – offline recovery

- Previous 0.6.0-alpha GitHub Actions run 50610916644: Windows and Ubuntu jobs succeeded.
- Local regression: `python -m unittest discover -s tests -v` — 77 tests passed (83.254 s).
- New recovery tests: canonical code, wrong password/code, mutated kit, mismatched vault/generation, corrupted vault, preservation of original, no overwrite, cancellation and recovery of a matching older snapshot.
- Interactive Windows UI, live Google Drive and independent security audit remain unverified. These results do not establish protection against a compromised host.

## 0.7.1-alpha – Windows cancellation regression
0.7.0-alpha workflow 50612026077: Ubuntu passed, Windows failed one recovery cancellation test (error/generic instead of cancelled). Explicit cursor closure and pre-read cancellation checkpoint address the suspected SQLite handle lifetime during Windows temporary-directory cleanup; root cause remains to be confirmed on Windows CI. Candidate packaging and bundled smoke testing are CI-only; not a production release.
Local results: 77 existing regression tests passed (65.671 s) and two new cursor lifetime tests passed in a separate invocation, 79 total. Python compile and YAML parse passed. Windows candidate test pending remote CI.

**Verified remote result:** workflow 50612870070 completed successfully on Windows and Ubuntu; the packaged Windows x64 executable passed the automated smoke test. Artifact 17360557407 was downloaded and its outer SHA-256 matched GitHub metadata (`bcff24d8ad91836e63b985dc0044a742535f745317c61201a6306cc5fed68de7`). Inner ZIP CRC checks passed and its SHA-256 matched the included checksum (`01418290ecb1fe5ddb91186878241258fa73206fd3316c6e4b237cdea28a69a7`); contained a Windows PE executable. This does not constitute a signature or independent security review. A one-version publication workflow reuses only this exact verified artifact and creates a prerelease, never latest.

## 0.8.0-alpha – session guard
Local regression: 87 tests run, 86 passed, 1 skipped (native HWND test requires Windows), 31.826 s. New logic: lock/disconnect/logoff/suspend signal latch, unrelated events, minimize, pending OAuth invalidation and native synthetic-message test. Python compile and workflow YAML parse passed. Actual Windows session transitions and manual UI acceptance are not verified; CI build and gated prerelease pending.

## 0.8.1-alpha — Portable package storage
Previous 0.8.0-alpha remote run 50621901449 passed all 87 Windows tests (including synthetic HWND message), Ubuntu and EXE smoke, then published the verified unsigned preview. Local 0.8.1-alpha regression: 95 tests run, 94 passed, 1 Windows-only test skipped (55.553 s); 8 new portable storage tests all passed. Tests cover selective export, preserved original, encrypted filename/content, collision refusal, self-import refusal, EXE requirement, root-file refusal, rollback and plaintext folder cleanup on cancellation. Python compile and YAML parse passed. Actual Windows release build, new packaged smoke and interactive acceptance remain to be verified.

## 0.8.2-alpha — organization
Previous 0.8.1-alpha remote run 50622851365 passed 95 Windows tests, Ubuntu, packaged smoke and publication; downloaded artifact and checksum verified. Local regression for 0.8.2-alpha: 105 tests run, 104 passed, 1 Windows-only test skipped (50.515 s), plus one separately executed UI cancellation/confirmation test passed, 106 distinct tests total. New tests cover stable file ID and unchanged ciphertext, reopened location, invalid path/collision checks, existing duplicate repair, no-op, transactional cancellation, scoped deletion, old case ambiguity and confirmation behavior. Python compile and YAML parse passed. GitHub Windows build and extended packaged smoke pending.

## 0.8.3-alpha — encrypted folder copy
Previous remote run 50626699745: 106 Windows tests, Ubuntu, packaged smoke and publication all passed; downloaded artifact and checksum verified. Local regression: 112 tests run, 111 passed, 1 Windows-only test skipped (92.944 s); all six new copy tests passed, including independent IDs/key, exact file content and scope, source preservation, no overwrite, incorrect/reused/short password, corrupt source and cancellation cleanup. Python compile and YAML parse passed. Windows build, packaged copy smoke and prerelease publication pending.

## 0.8.4-alpha — encrypted package import
Previous remote run 50630092130: 112 Windows tests, Ubuntu, packaged smoke and publication all passed; downloaded artifact and checksum verified. Local regression: 118 tests run, 117 passed, 1 Windows-only test skipped (92.623 s); all six new import tests passed, including re-encrypted scoped content, source unchanged, existing entries preserved, collision and wrong password refusal, mixed-source refusal, corrupt input and partial transaction rollback. Python compile and YAML parse passed. Windows build, packaged import smoke and prerelease publication pending.

## 0.8.5-alpha — staged backup verification
Added seven cases: exact ciphertext roundtrip, staged corruption, valid-but-different chunk, authenticated changed manifest, wrong vault identity, cancellation cleanup and late destination collision. Packaged smoke test opens a new backup and verifies its manifest and contents. CI must pass on Windows and Ubuntu before preview publication.
