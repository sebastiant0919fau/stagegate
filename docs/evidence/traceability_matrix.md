# Requirement-to-test matrix (generated)

| Requirement | Tests | Passing | Test functions |
|---|---|---|---|
| FR-01 | 16 | 16 | `test_fr01_fr02_attribute_matrix`, `test_fr01_invalid_intake_is_rejected` |
| FR-02 | 12 | 12 | `test_fr01_fr02_attribute_matrix`, `test_fr02_reasons_name_the_rules_that_fired`, `test_fr02_malformed_rules_table_cannot_be_published`, `test_fr02_versions_must_be_sequential` |
| FR-03 | 5 | 5 | `test_fr03_status_persists_with_identity_and_timestamp`, `test_fr03_illegal_transitions_are_refused`, `test_fr03_rejection_requires_a_comment`, `test_fr03_stage_not_required_for_asset_is_refused`, `test_fr03_task_queue_shows_each_role_only_its_own_open_stages` |
| FR-04 | 3 | 3 | `test_fr04_incomplete_required_stage_blocks_ready_to_launch`, `test_fr04_all_required_completed_allows_ready`, `test_fr04_rejected_stage_still_blocks` |
| FR-05 | 10 | 10 | `test_fr05_override_without_real_justification_is_rejected`, `test_fr05_non_directors_cannot_override_and_the_attempt_is_logged`, `test_fr05_valid_override_is_recorded_with_all_fields`, `test_fr05_override_not_needed_when_everything_is_complete`, `test_fr05_resubmission_voids_the_override` |
| FR-06 | 6 | 6 | `test_fr06_no_alert_just_before_threshold_alert_exactly_at_it`, `test_fr06_recipients_are_campaign_manager_and_marketing_ops`, `test_fr06_sweep_is_idempotent`, `test_fr06_completed_and_rejected_stages_do_not_alert`, `test_fr06_configurable_threshold`, `test_fr06_only_ops_can_trigger_a_sweep` |
| FR-07 | 2 | 2 | `test_fr07_audit_trail_matches_the_actions_performed_in_order`, `test_fr07_only_ops_and_director_can_read_the_audit_log` |
| FR-08 | 4 | 4 | `test_fr08_only_the_owning_role_may_change_a_stage`, `test_fr08_no_other_code_path_sets_a_stage_to_completed` |
| NFR-01 | 2 | 2 | `test_nfr01_schema_has_no_customer_pii_columns`, `test_nfr01_sample_data_is_synthetic` |
| NFR-02 | 2 | 2 | `test_nfr02_invalid_and_missing_tokens_are_rejected`, `test_nfr02_tokens_are_stored_hashed_not_in_plaintext` |
| NFR-03 | 2 | 2 | `test_nfr03_asset_keeps_rules_version_and_determination_is_reproducible`, `test_nfr03_resubmission_picks_up_the_current_rules_version` |
| NFR-04 | 1 | 1 | `test_nfr04_decision_is_visible_immediately` |
| NFR-06 | 1 | 1 | `test_nfr06_determination_under_three_seconds` |
| NFR-07 | 6 | 6 | `test_nfr07_unconfirmed_ai_suggestion_is_refused`, `test_nfr07_confirmed_vs_edited_suggestion_is_recorded`, `test_nfr07_suggestion_is_labelled_and_never_writes`, `test_nfr07_ai_module_cannot_reach_registry_gate_or_database`, `test_nfr07_ai_outage_falls_back_to_manual_entry`, `test_nfr07_only_campaign_managers_use_the_suggester` |
| NFR-08 | 1 | 1 | `test_nfr08_gate_is_the_only_writer_of_overall_status` |
| NFR-10 | 2 | 2 | `test_nfr10_audit_log_rejects_update_and_delete`, `test_nfr10_hash_chain_detects_tampering_even_if_triggers_are_dropped` |
