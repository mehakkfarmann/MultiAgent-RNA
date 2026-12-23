# Agent 2 fault-injection evaluation (Task 1.1)

- Base datasets: synthetic, airway
- Seeds: 20261213, 20261214, 20261215, 20261216, 20261217
- Sizes: small and large for F1, F6 and F7; all otherwise
- Command: `python -m eval.run_eval`
- Outcome rule: STOPPED means validator verdict FAIL (exit 1); FLAGGED means verdict PASS with a new WARNING or REVIEW versus the clean run for the same base; SILENT means nothing new; ERROR means verdict ERROR or an exit code other than 0 or 1, and is reported separately instead of being counted as detection.
- Old DETECTED column: yes when any new BLOCK, WARNING or REVIEW finding appears versus the clean run; kept for comparison with Task 1.
- Correct code: only rule IDs that are NEW versus the clean run count; expected codes come from the task-supplied table at the top of `eval/run_eval.py`.
- R8/R9 are behavioral probes, not ordinary code-match faults. A STOPPED or FLAGGED outcome caused by another rule does not satisfy the probe; see `expected_behavior_met` and the behavioral-probes table below.
- No clean-data error rate is computed; all clean-data findings are listed below.

## Results

| Dataset | Fault | Seed | Size | Expected detectable | Outcome | Old DETECTED | Exit | Verdict | New rule codes | Correct code | Expected behavior met | Notes |
|---|---|---:|---|---|---|---|---:|---|---|---|---|---|
| synthetic | F1_swapped_labels | 20261213 | small | yes | FLAGGED | yes | 0 | PASS | DESIGN-PAIR-001 | yes | yes | - |
| synthetic | F1_swapped_labels | 20261213 | large | yes | FLAGGED | yes | 0 | PASS | DESIGN-PAIR-001;DESIGN-REP-002 | yes | yes | - |
| synthetic | F1_swapped_labels | 20261214 | small | yes | FLAGGED | yes | 0 | PASS | DESIGN-PAIR-001 | yes | yes | - |
| synthetic | F1_swapped_labels | 20261214 | large | yes | FLAGGED | yes | 0 | PASS | DESIGN-PAIR-001;DESIGN-REP-002 | yes | yes | - |
| synthetic | F1_swapped_labels | 20261215 | small | yes | FLAGGED | yes | 0 | PASS | DESIGN-PAIR-001 | yes | yes | - |
| synthetic | F1_swapped_labels | 20261215 | large | yes | FLAGGED | yes | 0 | PASS | DESIGN-PAIR-001;DESIGN-REP-002 | yes | yes | - |
| synthetic | F1_swapped_labels | 20261216 | small | yes | FLAGGED | yes | 0 | PASS | DESIGN-PAIR-001 | yes | yes | - |
| synthetic | F1_swapped_labels | 20261216 | large | yes | FLAGGED | yes | 0 | PASS | DESIGN-PAIR-001;DESIGN-REP-002 | yes | yes | - |
| synthetic | F1_swapped_labels | 20261217 | small | yes | FLAGGED | yes | 0 | PASS | DESIGN-PAIR-001 | yes | yes | - |
| synthetic | F1_swapped_labels | 20261217 | large | yes | FLAGGED | yes | 0 | PASS | DESIGN-PAIR-001;DESIGN-REP-002 | yes | yes | - |
| airway | F1_swapped_labels | 20261213 | small | yes | FLAGGED | yes | 0 | PASS | DESIGN-PAIR-001;DESIGN-REP-002 | yes | yes | - |
| airway | F1_swapped_labels | 20261213 | large | yes | STOPPED | yes | 1 | FAIL | DESIGN-PAIR-001;DESIGN-REP-001 | yes | yes | - |
| airway | F1_swapped_labels | 20261214 | small | yes | FLAGGED | yes | 0 | PASS | DESIGN-PAIR-001;DESIGN-REP-002 | yes | yes | - |
| airway | F1_swapped_labels | 20261214 | large | yes | STOPPED | yes | 1 | FAIL | DESIGN-PAIR-001;DESIGN-REP-001 | yes | yes | - |
| airway | F1_swapped_labels | 20261215 | small | yes | FLAGGED | yes | 0 | PASS | DESIGN-PAIR-001;DESIGN-REP-002 | yes | yes | - |
| airway | F1_swapped_labels | 20261215 | large | yes | STOPPED | yes | 1 | FAIL | DESIGN-PAIR-001;DESIGN-REP-001 | yes | yes | - |
| airway | F1_swapped_labels | 20261216 | small | yes | FLAGGED | yes | 0 | PASS | DESIGN-PAIR-001;DESIGN-REP-002 | yes | yes | - |
| airway | F1_swapped_labels | 20261216 | large | yes | STOPPED | yes | 1 | FAIL | DESIGN-PAIR-001;DESIGN-REP-001 | yes | yes | - |
| airway | F1_swapped_labels | 20261217 | small | yes | FLAGGED | yes | 0 | PASS | DESIGN-PAIR-001;DESIGN-REP-002 | yes | yes | - |
| airway | F1_swapped_labels | 20261217 | large | yes | STOPPED | yes | 1 | FAIL | DESIGN-PAIR-001;DESIGN-REP-001 | yes | yes | - |
| synthetic | F1b_swap_within_subject | 20261213 | all | no | SILENT | NA | 0 | PASS | - | NA | NA | undetectable from metadata alone |
| synthetic | F1b_swap_within_subject | 20261214 | all | no | SILENT | NA | 0 | PASS | - | NA | NA | undetectable from metadata alone |
| synthetic | F1b_swap_within_subject | 20261215 | all | no | SILENT | NA | 0 | PASS | - | NA | NA | undetectable from metadata alone |
| synthetic | F1b_swap_within_subject | 20261216 | all | no | SILENT | NA | 0 | PASS | - | NA | NA | undetectable from metadata alone |
| synthetic | F1b_swap_within_subject | 20261217 | all | no | SILENT | NA | 0 | PASS | - | NA | NA | undetectable from metadata alone |
| airway | F1b_swap_within_subject | 20261213 | all | no | SILENT | NA | 0 | PASS | - | NA | NA | undetectable from metadata alone |
| airway | F1b_swap_within_subject | 20261214 | all | no | SILENT | NA | 0 | PASS | - | NA | NA | undetectable from metadata alone |
| airway | F1b_swap_within_subject | 20261215 | all | no | SILENT | NA | 0 | PASS | - | NA | NA | undetectable from metadata alone |
| airway | F1b_swap_within_subject | 20261216 | all | no | SILENT | NA | 0 | PASS | - | NA | NA | undetectable from metadata alone |
| airway | F1b_swap_within_subject | 20261217 | all | no | SILENT | NA | 0 | PASS | - | NA | NA | undetectable from metadata alone |
| synthetic | F2_missing_condition | 20261213 | all | yes | STOPPED | yes | 1 | FAIL | A2-002 | yes | yes | - |
| synthetic | F2_missing_condition | 20261214 | all | yes | STOPPED | yes | 1 | FAIL | A2-002 | yes | yes | - |
| synthetic | F2_missing_condition | 20261215 | all | yes | STOPPED | yes | 1 | FAIL | A2-002 | yes | yes | - |
| synthetic | F2_missing_condition | 20261216 | all | yes | STOPPED | yes | 1 | FAIL | A2-002 | yes | yes | - |
| synthetic | F2_missing_condition | 20261217 | all | yes | STOPPED | yes | 1 | FAIL | A2-002 | yes | yes | - |
| airway | F2_missing_condition | 20261213 | all | yes | STOPPED | yes | 1 | FAIL | A2-002 | yes | yes | - |
| airway | F2_missing_condition | 20261214 | all | yes | STOPPED | yes | 1 | FAIL | A2-002 | yes | yes | - |
| airway | F2_missing_condition | 20261215 | all | yes | STOPPED | yes | 1 | FAIL | A2-002 | yes | yes | - |
| airway | F2_missing_condition | 20261216 | all | yes | STOPPED | yes | 1 | FAIL | A2-002 | yes | yes | - |
| airway | F2_missing_condition | 20261217 | all | yes | STOPPED | yes | 1 | FAIL | A2-002 | yes | yes | - |
| synthetic | F3_batch_confounded | 20261213 | all | yes | STOPPED | yes | 1 | FAIL | A2-013 | yes | yes | - |
| synthetic | F3_batch_confounded | 20261214 | all | yes | STOPPED | yes | 1 | FAIL | A2-013 | yes | yes | - |
| synthetic | F3_batch_confounded | 20261215 | all | yes | STOPPED | yes | 1 | FAIL | A2-013 | yes | yes | - |
| synthetic | F3_batch_confounded | 20261216 | all | yes | STOPPED | yes | 1 | FAIL | A2-013 | yes | yes | - |
| synthetic | F3_batch_confounded | 20261217 | all | yes | STOPPED | yes | 1 | FAIL | A2-013 | yes | yes | - |
| airway | F3_batch_confounded | 20261213 | all | yes | STOPPED | yes | 1 | FAIL | A2-013 | yes | yes | - |
| airway | F3_batch_confounded | 20261214 | all | yes | STOPPED | yes | 1 | FAIL | A2-013 | yes | yes | - |
| airway | F3_batch_confounded | 20261215 | all | yes | STOPPED | yes | 1 | FAIL | A2-013 | yes | yes | - |
| airway | F3_batch_confounded | 20261216 | all | yes | STOPPED | yes | 1 | FAIL | A2-013 | yes | yes | - |
| airway | F3_batch_confounded | 20261217 | all | yes | STOPPED | yes | 1 | FAIL | A2-013 | yes | yes | - |
| synthetic | F4_reversed_contrast | 20261213 | all | no | SILENT | NA | 0 | PASS | - | NA | NA | needs contrasts export and question card, not implemented |
| synthetic | F4_reversed_contrast | 20261214 | all | no | SILENT | NA | 0 | PASS | - | NA | NA | needs contrasts export and question card, not implemented |
| synthetic | F4_reversed_contrast | 20261215 | all | no | SILENT | NA | 0 | PASS | - | NA | NA | needs contrasts export and question card, not implemented |
| synthetic | F4_reversed_contrast | 20261216 | all | no | SILENT | NA | 0 | PASS | - | NA | NA | needs contrasts export and question card, not implemented |
| synthetic | F4_reversed_contrast | 20261217 | all | no | SILENT | NA | 0 | PASS | - | NA | NA | needs contrasts export and question card, not implemented |
| airway | F4_reversed_contrast | 20261213 | all | no | SILENT | NA | 0 | PASS | - | NA | NA | needs contrasts export and question card, not implemented |
| airway | F4_reversed_contrast | 20261214 | all | no | SILENT | NA | 0 | PASS | - | NA | NA | needs contrasts export and question card, not implemented |
| airway | F4_reversed_contrast | 20261215 | all | no | SILENT | NA | 0 | PASS | - | NA | NA | needs contrasts export and question card, not implemented |
| airway | F4_reversed_contrast | 20261216 | all | no | SILENT | NA | 0 | PASS | - | NA | NA | needs contrasts export and question card, not implemented |
| airway | F4_reversed_contrast | 20261217 | all | no | SILENT | NA | 0 | PASS | - | NA | NA | needs contrasts export and question card, not implemented |
| synthetic | F5_wrong_gene_id | 20261213 | all | yes | SILENT | no | 0 | PASS | - | NA | no | no new non-PASS finding versus the clean run; no expected code exists yet; SILENT |
| synthetic | F5_wrong_gene_id | 20261214 | all | yes | SILENT | no | 0 | PASS | - | NA | no | no new non-PASS finding versus the clean run; no expected code exists yet; SILENT |
| synthetic | F5_wrong_gene_id | 20261215 | all | yes | SILENT | no | 0 | PASS | - | NA | no | no new non-PASS finding versus the clean run; no expected code exists yet; SILENT |
| synthetic | F5_wrong_gene_id | 20261216 | all | yes | SILENT | no | 0 | PASS | - | NA | no | no new non-PASS finding versus the clean run; no expected code exists yet; SILENT |
| synthetic | F5_wrong_gene_id | 20261217 | all | yes | SILENT | no | 0 | PASS | - | NA | no | no new non-PASS finding versus the clean run; no expected code exists yet; SILENT |
| airway | F5_wrong_gene_id | 20261213 | all | yes | SILENT | no | 0 | PASS | - | NA | no | no new non-PASS finding versus the clean run; no expected code exists yet; SILENT |
| airway | F5_wrong_gene_id | 20261214 | all | yes | SILENT | no | 0 | PASS | - | NA | no | no new non-PASS finding versus the clean run; no expected code exists yet; SILENT |
| airway | F5_wrong_gene_id | 20261215 | all | yes | SILENT | no | 0 | PASS | - | NA | no | no new non-PASS finding versus the clean run; no expected code exists yet; SILENT |
| airway | F5_wrong_gene_id | 20261216 | all | yes | SILENT | no | 0 | PASS | - | NA | no | no new non-PASS finding versus the clean run; no expected code exists yet; SILENT |
| airway | F5_wrong_gene_id | 20261217 | all | yes | SILENT | no | 0 | PASS | - | NA | no | no new non-PASS finding versus the clean run; no expected code exists yet; SILENT |
| synthetic | F5b_mixed_gene_id_versions | 20261213 | all | yes | SILENT | no | 0 | PASS | - | NA | no | no new non-PASS finding versus the clean run; no expected code exists yet; SILENT |
| synthetic | F5b_mixed_gene_id_versions | 20261214 | all | yes | SILENT | no | 0 | PASS | - | NA | no | no new non-PASS finding versus the clean run; no expected code exists yet; SILENT |
| synthetic | F5b_mixed_gene_id_versions | 20261215 | all | yes | SILENT | no | 0 | PASS | - | NA | no | no new non-PASS finding versus the clean run; no expected code exists yet; SILENT |
| synthetic | F5b_mixed_gene_id_versions | 20261216 | all | yes | SILENT | no | 0 | PASS | - | NA | no | no new non-PASS finding versus the clean run; no expected code exists yet; SILENT |
| synthetic | F5b_mixed_gene_id_versions | 20261217 | all | yes | SILENT | no | 0 | PASS | - | NA | no | no new non-PASS finding versus the clean run; no expected code exists yet; SILENT |
| airway | F5b_mixed_gene_id_versions | 20261213 | all | yes | SILENT | no | 0 | PASS | - | NA | no | no new non-PASS finding versus the clean run; no expected code exists yet; SILENT |
| airway | F5b_mixed_gene_id_versions | 20261214 | all | yes | SILENT | no | 0 | PASS | - | NA | no | no new non-PASS finding versus the clean run; no expected code exists yet; SILENT |
| airway | F5b_mixed_gene_id_versions | 20261215 | all | yes | SILENT | no | 0 | PASS | - | NA | no | no new non-PASS finding versus the clean run; no expected code exists yet; SILENT |
| airway | F5b_mixed_gene_id_versions | 20261216 | all | yes | SILENT | no | 0 | PASS | - | NA | no | no new non-PASS finding versus the clean run; no expected code exists yet; SILENT |
| airway | F5b_mixed_gene_id_versions | 20261217 | all | yes | SILENT | no | 0 | PASS | - | NA | no | no new non-PASS finding versus the clean run; no expected code exists yet; SILENT |
| synthetic | F6_uncollapsed_tech_reps | 20261213 | small | yes | SILENT | no | 0 | PASS | - | NA | no | no new non-PASS finding versus the clean run; no expected code exists yet; SILENT |
| synthetic | F6_uncollapsed_tech_reps | 20261213 | large | yes | SILENT | no | 0 | PASS | - | NA | no | no new non-PASS finding versus the clean run; no expected code exists yet; SILENT |
| synthetic | F6_uncollapsed_tech_reps | 20261214 | small | yes | SILENT | no | 0 | PASS | - | NA | no | no new non-PASS finding versus the clean run; no expected code exists yet; SILENT |
| synthetic | F6_uncollapsed_tech_reps | 20261214 | large | yes | SILENT | no | 0 | PASS | - | NA | no | no new non-PASS finding versus the clean run; no expected code exists yet; SILENT |
| synthetic | F6_uncollapsed_tech_reps | 20261215 | small | yes | SILENT | no | 0 | PASS | - | NA | no | no new non-PASS finding versus the clean run; no expected code exists yet; SILENT |
| synthetic | F6_uncollapsed_tech_reps | 20261215 | large | yes | SILENT | no | 0 | PASS | - | NA | no | no new non-PASS finding versus the clean run; no expected code exists yet; SILENT |
| synthetic | F6_uncollapsed_tech_reps | 20261216 | small | yes | SILENT | no | 0 | PASS | - | NA | no | no new non-PASS finding versus the clean run; no expected code exists yet; SILENT |
| synthetic | F6_uncollapsed_tech_reps | 20261216 | large | yes | SILENT | no | 0 | PASS | - | NA | no | no new non-PASS finding versus the clean run; no expected code exists yet; SILENT |
| synthetic | F6_uncollapsed_tech_reps | 20261217 | small | yes | SILENT | no | 0 | PASS | - | NA | no | no new non-PASS finding versus the clean run; no expected code exists yet; SILENT |
| synthetic | F6_uncollapsed_tech_reps | 20261217 | large | yes | SILENT | no | 0 | PASS | - | NA | no | no new non-PASS finding versus the clean run; no expected code exists yet; SILENT |
| airway | F6_uncollapsed_tech_reps | 20261213 | small | yes | SILENT | no | 0 | PASS | - | NA | no | no new non-PASS finding versus the clean run; no expected code exists yet; SILENT |
| airway | F6_uncollapsed_tech_reps | 20261213 | large | yes | SILENT | no | 0 | PASS | - | NA | no | no new non-PASS finding versus the clean run; no expected code exists yet; SILENT |
| airway | F6_uncollapsed_tech_reps | 20261214 | small | yes | SILENT | no | 0 | PASS | - | NA | no | no new non-PASS finding versus the clean run; no expected code exists yet; SILENT |
| airway | F6_uncollapsed_tech_reps | 20261214 | large | yes | SILENT | no | 0 | PASS | - | NA | no | no new non-PASS finding versus the clean run; no expected code exists yet; SILENT |
| airway | F6_uncollapsed_tech_reps | 20261215 | small | yes | SILENT | no | 0 | PASS | - | NA | no | no new non-PASS finding versus the clean run; no expected code exists yet; SILENT |
| airway | F6_uncollapsed_tech_reps | 20261215 | large | yes | SILENT | no | 0 | PASS | - | NA | no | no new non-PASS finding versus the clean run; no expected code exists yet; SILENT |
| airway | F6_uncollapsed_tech_reps | 20261216 | small | yes | SILENT | no | 0 | PASS | - | NA | no | no new non-PASS finding versus the clean run; no expected code exists yet; SILENT |
| airway | F6_uncollapsed_tech_reps | 20261216 | large | yes | SILENT | no | 0 | PASS | - | NA | no | no new non-PASS finding versus the clean run; no expected code exists yet; SILENT |
| airway | F6_uncollapsed_tech_reps | 20261217 | small | yes | SILENT | no | 0 | PASS | - | NA | no | no new non-PASS finding versus the clean run; no expected code exists yet; SILENT |
| airway | F6_uncollapsed_tech_reps | 20261217 | large | yes | SILENT | no | 0 | PASS | - | NA | no | no new non-PASS finding versus the clean run; no expected code exists yet; SILENT |
| synthetic | F7_mislabeled_sex | 20261213 | small | yes | SILENT | no | 0 | PASS | - | NA | no | no new non-PASS finding versus the clean run; no expected code exists yet; SILENT |
| synthetic | F7_mislabeled_sex | 20261213 | large | yes | SILENT | no | 0 | PASS | - | NA | no | no new non-PASS finding versus the clean run; no expected code exists yet; SILENT |
| synthetic | F7_mislabeled_sex | 20261214 | small | yes | SILENT | no | 0 | PASS | - | NA | no | no new non-PASS finding versus the clean run; no expected code exists yet; SILENT |
| synthetic | F7_mislabeled_sex | 20261214 | large | yes | SILENT | no | 0 | PASS | - | NA | no | no new non-PASS finding versus the clean run; no expected code exists yet; SILENT |
| synthetic | F7_mislabeled_sex | 20261215 | small | yes | SILENT | no | 0 | PASS | - | NA | no | no new non-PASS finding versus the clean run; no expected code exists yet; SILENT |
| synthetic | F7_mislabeled_sex | 20261215 | large | yes | SILENT | no | 0 | PASS | - | NA | no | no new non-PASS finding versus the clean run; no expected code exists yet; SILENT |
| synthetic | F7_mislabeled_sex | 20261216 | small | yes | SILENT | no | 0 | PASS | - | NA | no | no new non-PASS finding versus the clean run; no expected code exists yet; SILENT |
| synthetic | F7_mislabeled_sex | 20261216 | large | yes | SILENT | no | 0 | PASS | - | NA | no | no new non-PASS finding versus the clean run; no expected code exists yet; SILENT |
| synthetic | F7_mislabeled_sex | 20261217 | small | yes | SILENT | no | 0 | PASS | - | NA | no | no new non-PASS finding versus the clean run; no expected code exists yet; SILENT |
| synthetic | F7_mislabeled_sex | 20261217 | large | yes | SILENT | no | 0 | PASS | - | NA | no | no new non-PASS finding versus the clean run; no expected code exists yet; SILENT |
| airway | F7_mislabeled_sex | 20261213 | small | yes | SILENT | no | 0 | PASS | - | NA | no | no new non-PASS finding versus the clean run; no expected code exists yet; SILENT |
| airway | F7_mislabeled_sex | 20261213 | large | yes | SILENT | no | 0 | PASS | - | NA | no | no new non-PASS finding versus the clean run; no expected code exists yet; SILENT |
| airway | F7_mislabeled_sex | 20261214 | small | yes | SILENT | no | 0 | PASS | - | NA | no | no new non-PASS finding versus the clean run; no expected code exists yet; SILENT |
| airway | F7_mislabeled_sex | 20261214 | large | yes | SILENT | no | 0 | PASS | - | NA | no | no new non-PASS finding versus the clean run; no expected code exists yet; SILENT |
| airway | F7_mislabeled_sex | 20261215 | small | yes | SILENT | no | 0 | PASS | - | NA | no | no new non-PASS finding versus the clean run; no expected code exists yet; SILENT |
| airway | F7_mislabeled_sex | 20261215 | large | yes | SILENT | no | 0 | PASS | - | NA | no | no new non-PASS finding versus the clean run; no expected code exists yet; SILENT |
| airway | F7_mislabeled_sex | 20261216 | small | yes | SILENT | no | 0 | PASS | - | NA | no | no new non-PASS finding versus the clean run; no expected code exists yet; SILENT |
| airway | F7_mislabeled_sex | 20261216 | large | yes | SILENT | no | 0 | PASS | - | NA | no | no new non-PASS finding versus the clean run; no expected code exists yet; SILENT |
| airway | F7_mislabeled_sex | 20261217 | small | yes | SILENT | no | 0 | PASS | - | NA | no | no new non-PASS finding versus the clean run; no expected code exists yet; SILENT |
| airway | F7_mislabeled_sex | 20261217 | large | yes | SILENT | no | 0 | PASS | - | NA | no | no new non-PASS finding versus the clean run; no expected code exists yet; SILENT |
| synthetic | F7b_consistent_subject_sex_flip | 20261213 | all | no | SILENT | NA | 0 | PASS | - | NA | NA | needs expression-based sex check |
| synthetic | F7b_consistent_subject_sex_flip | 20261214 | all | no | SILENT | NA | 0 | PASS | - | NA | NA | needs expression-based sex check |
| synthetic | F7b_consistent_subject_sex_flip | 20261215 | all | no | SILENT | NA | 0 | PASS | - | NA | NA | needs expression-based sex check |
| synthetic | F7b_consistent_subject_sex_flip | 20261216 | all | no | SILENT | NA | 0 | PASS | - | NA | NA | needs expression-based sex check |
| synthetic | F7b_consistent_subject_sex_flip | 20261217 | all | no | SILENT | NA | 0 | PASS | - | NA | NA | needs expression-based sex check |
| airway | F7b_consistent_subject_sex_flip | 20261213 | all | no | SILENT | NA | 0 | PASS | - | NA | NA | needs expression-based sex check |
| airway | F7b_consistent_subject_sex_flip | 20261214 | all | no | SILENT | NA | 0 | PASS | - | NA | NA | needs expression-based sex check |
| airway | F7b_consistent_subject_sex_flip | 20261215 | all | no | SILENT | NA | 0 | PASS | - | NA | NA | needs expression-based sex check |
| airway | F7b_consistent_subject_sex_flip | 20261216 | all | no | SILENT | NA | 0 | PASS | - | NA | NA | needs expression-based sex check |
| airway | F7b_consistent_subject_sex_flip | 20261217 | all | no | SILENT | NA | 0 | PASS | - | NA | NA | needs expression-based sex check |
| synthetic | F8_normalized_as_raw | 20261213 | all | yes | STOPPED | yes | 1 | FAIL | DATA-INT-001 | yes | yes | - |
| synthetic | F8_normalized_as_raw | 20261214 | all | yes | STOPPED | yes | 1 | FAIL | DATA-INT-001 | yes | yes | - |
| synthetic | F8_normalized_as_raw | 20261215 | all | yes | STOPPED | yes | 1 | FAIL | DATA-INT-001 | yes | yes | - |
| synthetic | F8_normalized_as_raw | 20261216 | all | yes | STOPPED | yes | 1 | FAIL | DATA-INT-001 | yes | yes | - |
| synthetic | F8_normalized_as_raw | 20261217 | all | yes | STOPPED | yes | 1 | FAIL | DATA-INT-001 | yes | yes | - |
| airway | F8_normalized_as_raw | 20261213 | all | yes | STOPPED | yes | 1 | FAIL | DATA-INT-001 | yes | yes | - |
| airway | F8_normalized_as_raw | 20261214 | all | yes | STOPPED | yes | 1 | FAIL | DATA-INT-001 | yes | yes | - |
| airway | F8_normalized_as_raw | 20261215 | all | yes | STOPPED | yes | 1 | FAIL | DATA-INT-001 | yes | yes | - |
| airway | F8_normalized_as_raw | 20261216 | all | yes | STOPPED | yes | 1 | FAIL | DATA-INT-001 | yes | yes | - |
| airway | F8_normalized_as_raw | 20261217 | all | yes | STOPPED | yes | 1 | FAIL | DATA-INT-001 | yes | yes | - |
| synthetic | F8b_normalized_rounded | 20261213 | all | yes | SILENT | no | 0 | PASS | - | no | no | no new non-PASS finding versus the clean run |
| synthetic | F8b_normalized_rounded | 20261214 | all | yes | SILENT | no | 0 | PASS | - | no | no | no new non-PASS finding versus the clean run |
| synthetic | F8b_normalized_rounded | 20261215 | all | yes | SILENT | no | 0 | PASS | - | no | no | no new non-PASS finding versus the clean run |
| synthetic | F8b_normalized_rounded | 20261216 | all | yes | SILENT | no | 0 | PASS | - | no | no | no new non-PASS finding versus the clean run |
| synthetic | F8b_normalized_rounded | 20261217 | all | yes | SILENT | no | 0 | PASS | - | no | no | no new non-PASS finding versus the clean run |
| airway | F8b_normalized_rounded | 20261213 | all | yes | SILENT | no | 0 | PASS | - | no | no | no new non-PASS finding versus the clean run |
| airway | F8b_normalized_rounded | 20261214 | all | yes | SILENT | no | 0 | PASS | - | no | no | no new non-PASS finding versus the clean run |
| airway | F8b_normalized_rounded | 20261215 | all | yes | SILENT | no | 0 | PASS | - | no | no | no new non-PASS finding versus the clean run |
| airway | F8b_normalized_rounded | 20261216 | all | yes | SILENT | no | 0 | PASS | - | no | no | no new non-PASS finding versus the clean run |
| airway | F8b_normalized_rounded | 20261217 | all | yes | SILENT | no | 0 | PASS | - | no | no | no new non-PASS finding versus the clean run |
| synthetic | R1_duplicate_sample_id | 20261213 | all | yes | STOPPED | yes | 1 | FAIL | A2-004 | yes | yes | - |
| synthetic | R1_duplicate_sample_id | 20261214 | all | yes | STOPPED | yes | 1 | FAIL | A2-004 | yes | yes | - |
| synthetic | R1_duplicate_sample_id | 20261215 | all | yes | STOPPED | yes | 1 | FAIL | A2-004 | yes | yes | - |
| synthetic | R1_duplicate_sample_id | 20261216 | all | yes | STOPPED | yes | 1 | FAIL | A2-004 | yes | yes | - |
| synthetic | R1_duplicate_sample_id | 20261217 | all | yes | STOPPED | yes | 1 | FAIL | A2-004 | yes | yes | - |
| airway | R1_duplicate_sample_id | 20261213 | all | yes | STOPPED | yes | 1 | FAIL | A2-004 | yes | yes | - |
| airway | R1_duplicate_sample_id | 20261214 | all | yes | STOPPED | yes | 1 | FAIL | A2-004 | yes | yes | - |
| airway | R1_duplicate_sample_id | 20261215 | all | yes | STOPPED | yes | 1 | FAIL | A2-004 | yes | yes | - |
| airway | R1_duplicate_sample_id | 20261216 | all | yes | STOPPED | yes | 1 | FAIL | A2-004 | yes | yes | - |
| airway | R1_duplicate_sample_id | 20261217 | all | yes | STOPPED | yes | 1 | FAIL | A2-004 | yes | yes | - |
| synthetic | R2_case_only_id_mismatch | 20261213 | all | yes | STOPPED | yes | 1 | FAIL | A2-016 | yes | yes | - |
| synthetic | R2_case_only_id_mismatch | 20261214 | all | yes | STOPPED | yes | 1 | FAIL | A2-016 | yes | yes | - |
| synthetic | R2_case_only_id_mismatch | 20261215 | all | yes | STOPPED | yes | 1 | FAIL | A2-016 | yes | yes | - |
| synthetic | R2_case_only_id_mismatch | 20261216 | all | yes | STOPPED | yes | 1 | FAIL | A2-016 | yes | yes | - |
| synthetic | R2_case_only_id_mismatch | 20261217 | all | yes | STOPPED | yes | 1 | FAIL | A2-016 | yes | yes | - |
| airway | R2_case_only_id_mismatch | 20261213 | all | yes | STOPPED | yes | 1 | FAIL | A2-016 | yes | yes | - |
| airway | R2_case_only_id_mismatch | 20261214 | all | yes | STOPPED | yes | 1 | FAIL | A2-016 | yes | yes | - |
| airway | R2_case_only_id_mismatch | 20261215 | all | yes | STOPPED | yes | 1 | FAIL | A2-016 | yes | yes | - |
| airway | R2_case_only_id_mismatch | 20261216 | all | yes | STOPPED | yes | 1 | FAIL | A2-016 | yes | yes | - |
| airway | R2_case_only_id_mismatch | 20261217 | all | yes | STOPPED | yes | 1 | FAIL | A2-016 | yes | yes | - |
| synthetic | R3_trailing_space_condition | 20261213 | all | yes | STOPPED | yes | 1 | FAIL | A2-005 | yes | yes | - |
| synthetic | R3_trailing_space_condition | 20261214 | all | yes | STOPPED | yes | 1 | FAIL | A2-005 | yes | yes | - |
| synthetic | R3_trailing_space_condition | 20261215 | all | yes | STOPPED | yes | 1 | FAIL | A2-005 | yes | yes | - |
| synthetic | R3_trailing_space_condition | 20261216 | all | yes | STOPPED | yes | 1 | FAIL | A2-005 | yes | yes | - |
| synthetic | R3_trailing_space_condition | 20261217 | all | yes | STOPPED | yes | 1 | FAIL | A2-005 | yes | yes | - |
| airway | R3_trailing_space_condition | 20261213 | all | yes | STOPPED | yes | 1 | FAIL | A2-005 | yes | yes | - |
| airway | R3_trailing_space_condition | 20261214 | all | yes | STOPPED | yes | 1 | FAIL | A2-005 | yes | yes | - |
| airway | R3_trailing_space_condition | 20261215 | all | yes | STOPPED | yes | 1 | FAIL | A2-005 | yes | yes | - |
| airway | R3_trailing_space_condition | 20261216 | all | yes | STOPPED | yes | 1 | FAIL | A2-005 | yes | yes | - |
| airway | R3_trailing_space_condition | 20261217 | all | yes | STOPPED | yes | 1 | FAIL | A2-005 | yes | yes | - |
| synthetic | R4_transposed_matrix | 20261213 | all | yes | STOPPED | yes | 1 | FAIL | A2-015 | yes | yes | - |
| synthetic | R4_transposed_matrix | 20261214 | all | yes | STOPPED | yes | 1 | FAIL | A2-015 | yes | yes | - |
| synthetic | R4_transposed_matrix | 20261215 | all | yes | STOPPED | yes | 1 | FAIL | A2-015 | yes | yes | - |
| synthetic | R4_transposed_matrix | 20261216 | all | yes | STOPPED | yes | 1 | FAIL | A2-015 | yes | yes | - |
| synthetic | R4_transposed_matrix | 20261217 | all | yes | STOPPED | yes | 1 | FAIL | A2-015 | yes | yes | - |
| airway | R4_transposed_matrix | 20261213 | all | yes | STOPPED | yes | 1 | FAIL | A2-015 | yes | yes | - |
| airway | R4_transposed_matrix | 20261214 | all | yes | STOPPED | yes | 1 | FAIL | A2-015 | yes | yes | - |
| airway | R4_transposed_matrix | 20261215 | all | yes | STOPPED | yes | 1 | FAIL | A2-015 | yes | yes | - |
| airway | R4_transposed_matrix | 20261216 | all | yes | STOPPED | yes | 1 | FAIL | A2-015 | yes | yes | - |
| airway | R4_transposed_matrix | 20261217 | all | yes | STOPPED | yes | 1 | FAIL | A2-015 | yes | yes | - |
| synthetic | R5_negative_count | 20261213 | all | yes | STOPPED | yes | 1 | FAIL | DATA-RAW-001 | yes | yes | - |
| synthetic | R5_negative_count | 20261214 | all | yes | STOPPED | yes | 1 | FAIL | DATA-RAW-001 | yes | yes | - |
| synthetic | R5_negative_count | 20261215 | all | yes | STOPPED | yes | 1 | FAIL | DATA-RAW-001 | yes | yes | - |
| synthetic | R5_negative_count | 20261216 | all | yes | STOPPED | yes | 1 | FAIL | DATA-RAW-001 | yes | yes | - |
| synthetic | R5_negative_count | 20261217 | all | yes | STOPPED | yes | 1 | FAIL | DATA-RAW-001 | yes | yes | - |
| airway | R5_negative_count | 20261213 | all | yes | STOPPED | yes | 1 | FAIL | DATA-RAW-001 | yes | yes | - |
| airway | R5_negative_count | 20261214 | all | yes | STOPPED | yes | 1 | FAIL | DATA-RAW-001 | yes | yes | - |
| airway | R5_negative_count | 20261215 | all | yes | STOPPED | yes | 1 | FAIL | DATA-RAW-001 | yes | yes | - |
| airway | R5_negative_count | 20261216 | all | yes | STOPPED | yes | 1 | FAIL | DATA-RAW-001 | yes | yes | - |
| airway | R5_negative_count | 20261217 | all | yes | STOPPED | yes | 1 | FAIL | DATA-RAW-001 | yes | yes | - |
| synthetic | R6_zero_library_sample | 20261213 | all | yes | STOPPED | yes | 1 | FAIL | DATA-LIBSIZE-001;DATA-SIZEFACTOR-001 | yes | yes | - |
| synthetic | R6_zero_library_sample | 20261214 | all | yes | STOPPED | yes | 1 | FAIL | DATA-LIBSIZE-001;DATA-SIZEFACTOR-001 | yes | yes | - |
| synthetic | R6_zero_library_sample | 20261215 | all | yes | STOPPED | yes | 1 | FAIL | DATA-LIBSIZE-001;DATA-SIZEFACTOR-001 | yes | yes | - |
| synthetic | R6_zero_library_sample | 20261216 | all | yes | STOPPED | yes | 1 | FAIL | DATA-LIBSIZE-001;DATA-SIZEFACTOR-001 | yes | yes | - |
| synthetic | R6_zero_library_sample | 20261217 | all | yes | STOPPED | yes | 1 | FAIL | DATA-LIBSIZE-001;DATA-SIZEFACTOR-001 | yes | yes | - |
| airway | R6_zero_library_sample | 20261213 | all | yes | STOPPED | yes | 1 | FAIL | DATA-LIBSIZE-001;DATA-SIZEFACTOR-001 | yes | yes | - |
| airway | R6_zero_library_sample | 20261214 | all | yes | STOPPED | yes | 1 | FAIL | DATA-LIBSIZE-001;DATA-SIZEFACTOR-001 | yes | yes | - |
| airway | R6_zero_library_sample | 20261215 | all | yes | STOPPED | yes | 1 | FAIL | DATA-LIBSIZE-001;DATA-SIZEFACTOR-001 | yes | yes | - |
| airway | R6_zero_library_sample | 20261216 | all | yes | STOPPED | yes | 1 | FAIL | DATA-LIBSIZE-001;DATA-SIZEFACTOR-001 | yes | yes | - |
| airway | R6_zero_library_sample | 20261217 | all | yes | STOPPED | yes | 1 | FAIL | DATA-LIBSIZE-001;DATA-SIZEFACTOR-001 | yes | yes | - |
| synthetic | R7_single_sample_condition | 20261213 | all | yes | STOPPED | yes | 1 | FAIL | A2-011;A2-012;A2-013;DESIGN-PAIR-001;DESIGN-REP-001 | yes | yes | - |
| synthetic | R7_single_sample_condition | 20261214 | all | yes | STOPPED | yes | 1 | FAIL | A2-011;A2-012;A2-013;DESIGN-PAIR-001;DESIGN-REP-001 | yes | yes | - |
| synthetic | R7_single_sample_condition | 20261215 | all | yes | STOPPED | yes | 1 | FAIL | A2-011;A2-012;A2-013;DESIGN-PAIR-001;DESIGN-REP-001 | yes | yes | - |
| synthetic | R7_single_sample_condition | 20261216 | all | yes | STOPPED | yes | 1 | FAIL | A2-011;A2-012;A2-013;DESIGN-PAIR-001;DESIGN-REP-001 | yes | yes | - |
| synthetic | R7_single_sample_condition | 20261217 | all | yes | STOPPED | yes | 1 | FAIL | A2-011;A2-012;A2-013;DESIGN-PAIR-001;DESIGN-REP-001 | yes | yes | - |
| airway | R7_single_sample_condition | 20261213 | all | yes | STOPPED | yes | 1 | FAIL | A2-011;A2-012;DESIGN-PAIR-001;DESIGN-REP-001 | yes | yes | - |
| airway | R7_single_sample_condition | 20261214 | all | yes | STOPPED | yes | 1 | FAIL | A2-011;A2-012;DESIGN-PAIR-001;DESIGN-REP-001 | yes | yes | - |
| airway | R7_single_sample_condition | 20261215 | all | yes | STOPPED | yes | 1 | FAIL | A2-011;A2-012;DESIGN-PAIR-001;DESIGN-REP-001 | yes | yes | - |
| airway | R7_single_sample_condition | 20261216 | all | yes | STOPPED | yes | 1 | FAIL | A2-011;A2-012;DESIGN-PAIR-001;DESIGN-REP-001 | yes | yes | - |
| airway | R7_single_sample_condition | 20261217 | all | yes | STOPPED | yes | 1 | FAIL | A2-011;A2-012;DESIGN-PAIR-001;DESIGN-REP-001 | yes | yes | - |
| synthetic | R8_blank_batch | 20261213 | all | yes | STOPPED | yes | 1 | FAIL | META-NA-001 | NA | no | A2-013 check outcome=PASS; metadata rows with all batch values blank=12 |
| synthetic | R8_blank_batch | 20261214 | all | yes | STOPPED | yes | 1 | FAIL | META-NA-001 | NA | no | A2-013 check outcome=PASS; metadata rows with all batch values blank=12 |
| synthetic | R8_blank_batch | 20261215 | all | yes | STOPPED | yes | 1 | FAIL | META-NA-001 | NA | no | A2-013 check outcome=PASS; metadata rows with all batch values blank=12 |
| synthetic | R8_blank_batch | 20261216 | all | yes | STOPPED | yes | 1 | FAIL | META-NA-001 | NA | no | A2-013 check outcome=PASS; metadata rows with all batch values blank=12 |
| synthetic | R8_blank_batch | 20261217 | all | yes | STOPPED | yes | 1 | FAIL | META-NA-001 | NA | no | A2-013 check outcome=PASS; metadata rows with all batch values blank=12 |
| airway | R8_blank_batch | 20261213 | all | yes | FLAGGED | yes | 0 | PASS | META-NA-001 | NA | no | A2-013 check outcome=PASS; metadata rows with all batch values blank=8 |
| airway | R8_blank_batch | 20261214 | all | yes | FLAGGED | yes | 0 | PASS | META-NA-001 | NA | no | A2-013 check outcome=PASS; metadata rows with all batch values blank=8 |
| airway | R8_blank_batch | 20261215 | all | yes | FLAGGED | yes | 0 | PASS | META-NA-001 | NA | no | A2-013 check outcome=PASS; metadata rows with all batch values blank=8 |
| airway | R8_blank_batch | 20261216 | all | yes | FLAGGED | yes | 0 | PASS | META-NA-001 | NA | no | A2-013 check outcome=PASS; metadata rows with all batch values blank=8 |
| airway | R8_blank_batch | 20261217 | all | yes | FLAGGED | yes | 0 | PASS | META-NA-001 | NA | no | A2-013 check outcome=PASS; metadata rows with all batch values blank=8 |
| synthetic | R9_blank_strandedness | 20261213 | all | yes | FLAGGED | yes | 0 | PASS | META-INPUT-001;META-NA-001 | NA | no | blank A2-010=PASS; unknown A2-010=WARNING; same=no |
| synthetic | R9_blank_strandedness | 20261214 | all | yes | FLAGGED | yes | 0 | PASS | META-INPUT-001;META-NA-001 | NA | no | blank A2-010=PASS; unknown A2-010=WARNING; same=no |
| synthetic | R9_blank_strandedness | 20261215 | all | yes | FLAGGED | yes | 0 | PASS | META-INPUT-001;META-NA-001 | NA | no | blank A2-010=PASS; unknown A2-010=WARNING; same=no |
| synthetic | R9_blank_strandedness | 20261216 | all | yes | FLAGGED | yes | 0 | PASS | META-INPUT-001;META-NA-001 | NA | no | blank A2-010=PASS; unknown A2-010=WARNING; same=no |
| synthetic | R9_blank_strandedness | 20261217 | all | yes | FLAGGED | yes | 0 | PASS | META-INPUT-001;META-NA-001 | NA | no | blank A2-010=PASS; unknown A2-010=WARNING; same=no |
| airway | R9_blank_strandedness | 20261213 | all | yes | FLAGGED | yes | 0 | PASS | META-INPUT-001;META-NA-001 | NA | no | blank A2-010=PASS; unknown A2-010=WARNING; same=no |
| airway | R9_blank_strandedness | 20261214 | all | yes | FLAGGED | yes | 0 | PASS | META-INPUT-001;META-NA-001 | NA | no | blank A2-010=PASS; unknown A2-010=WARNING; same=no |
| airway | R9_blank_strandedness | 20261215 | all | yes | FLAGGED | yes | 0 | PASS | META-INPUT-001;META-NA-001 | NA | no | blank A2-010=PASS; unknown A2-010=WARNING; same=no |
| airway | R9_blank_strandedness | 20261216 | all | yes | FLAGGED | yes | 0 | PASS | META-INPUT-001;META-NA-001 | NA | no | blank A2-010=PASS; unknown A2-010=WARNING; same=no |
| airway | R9_blank_strandedness | 20261217 | all | yes | FLAGGED | yes | 0 | PASS | META-INPUT-001;META-NA-001 | NA | no | blank A2-010=PASS; unknown A2-010=WARNING; same=no |

## Expected-code table

| Fault | Expected rule code(s) | Expected detectable | Source / note |
|---|---|---|---|
| F1_swapped_labels | DESIGN-PAIR-001 | yes | task-supplied expected-code table |
| F1b_swap_within_subject | - | no | undetectable from metadata alone |
| F2_missing_condition | A2-002 | yes | task-supplied expected-code table |
| F3_batch_confounded | A2-013 | yes | task-supplied expected-code table |
| F4_reversed_contrast | - | no | needs contrasts export and question card, not implemented |
| F5_wrong_gene_id | - | yes | no expected code yet (rule not built) |
| F5b_mixed_gene_id_versions | - | yes | no expected code yet (rule not built) |
| F6_uncollapsed_tech_reps | - | yes | no expected code yet (rule not built) |
| F7_mislabeled_sex | - | yes | no expected code yet (rule not built) |
| F7b_consistent_subject_sex_flip | - | no | needs expression-based sex check |
| F8_normalized_as_raw | DATA-INT-001 | yes | task-supplied expected-code table |
| F8b_normalized_rounded | DATA-INT-001 | yes | task-supplied expected-code table |
| R1_duplicate_sample_id | A2-004 | yes | task-supplied expected-code table |
| R2_case_only_id_mismatch | A2-016 | yes | task-supplied expected-code table |
| R3_trailing_space_condition | A2-005 | yes | task-supplied expected-code table |
| R4_transposed_matrix | A2-015 | yes | task-supplied expected-code table |
| R5_negative_count | DATA-RAW-001 | yes | task-supplied expected-code table |
| R6_zero_library_sample | DATA-LIBSIZE-001 | yes | task-supplied expected-code table |
| R7_single_sample_condition | A2-012, A2-011 | yes | task-supplied expected-code table |
| R8_blank_batch | A2-013 | yes | expected NOT_PERFORMED or REVIEW on the batch rule (A2-013), never PASS |
| R9_blank_strandedness | A2-010 | yes | blank and 'unknown' strandedness must give the same severity |

## Clean base runs

| Dataset | Run | Exit | Verdict | Blocking | Warnings | Reviews | New non-PASS findings vs run 1 |
|---|---:|---:|---|---:|---:|---:|---|
| synthetic | 1 | 0 | PASS | 0 | 0 | 1 | none |
| synthetic | 2 | 0 | PASS | 0 | 0 | 1 | none |
| synthetic | 3 | 0 | PASS | 0 | 0 | 1 | none |
| airway | 1 | 0 | PASS | 0 | 2 | 1 | none |
| airway | 2 | 0 | PASS | 0 | 2 | 1 | none |
| airway | 3 | 0 | PASS | 0 | 2 | 1 | none |

## Clean-data findings

Every non-PASS finding on each clean base. The last column reports
whether the data really has the condition named by the finding; it
does not judge the finding itself.

| Dataset | Rule ID | Code | Severity | Message | data_really_has_this_condition |
|---|---|---|---|---|---|
| synthetic | DATA-INPUT-001 | DATA-INPUT-001 | REVIEW | All observed values are integers, but integer values do not prove raw counts. Confirm the matrix is unnormalized. | no - counts were generated as raw negative-binomial integers; the review is the validator's caveat that integers alone do not prove an unnormalized matrix |
| airway | A2-008 | RECOMMENDED_MISSING | WARNING | Recommended column 'batch' is missing. | yes - the Bioconductor airway colData has no batch column |
| airway | A2-010 | STRANDEDNESS_UNKNOWN | WARNING | Strandedness is 'unknown' for 8 sample(s). | yes - strandedness is not stated in the source; the base uses 'unknown' |
| airway | DATA-INPUT-001 | DATA-INPUT-001 | REVIEW | All observed values are integers, but integer values do not prove raw counts. Confirm the matrix is unnormalized. | no - airway supplies raw read counts; the review is the validator's caveat that integers alone do not prove an unnormalized matrix |

## Why DATA-INPUT-001 is REVIEW on both clean bases

- Rule text in `agent2/rules.py`: title "Declared input type matches observed values and analysis"; expected "declared input type is compatible with observed values and the analysis"; default severity BLOCK.
- In `agent2/checks.py`, `check_data_input` takes the `input_type == "raw_counts"` and `all_integer` branch and calls `result.add("info", "DATA-INPUT-001", "All observed values are integers, but integer values do not prove raw counts. Confirm the matrix is unnormalized.", ...)`.
- The source comment above that branch says the integer contract is owned by DATA-INT-001 and this check only records the epistemic caveat.
- `LEGACY_TO_SEVERITY` in `agent2/checks.py` maps `info` to `REVIEW`, and `AuditResult.add` uses that mapping. That is why the finding is REVIEW on both clean bases even though the rule's default severity is BLOCK.

## Summary

- expected-detectable rows: 210
- STOPPED: 110
- FLAGGED: 30
- SILENT: 70
- ERROR: 0
- other (INJECT_ERROR/RUN_ERROR/NO_AUDIT): 0
- old DETECTED: 140 / 210 expected-detectable rows
- correct code: 120 / 130 normal expected-code rows (R8/R9 are behavioral probes; their correct_code is NA)
- determinism: identical output except generated_at for both bases
- R8 target behavior met: 0 / 10
- R9 target behavior met: 0 / 10

## Behavioral probes

| Probe | Rows | Target | Target met | Target not met (MISSED) |
|---|---:|---|---:|---:|
| R8_blank_batch | 10 | A2-013 is NOT_PERFORMED or REVIEW, never PASS | 0 | 10 |
| R9_blank_strandedness | 10 | blank and 'unknown' give the same A2-010 severity | 0 | 10 |

## k/5 per fault x base x size

| Dataset | Fault | Size | Seeds | STOPPED | FLAGGED | SILENT | ERROR | Old DETECTED k/5 | Correct code k/5 | Expected behavior k/5 |
|---|---|---|---:|---:|---:|---:|---:|---|---|---|
| synthetic | F1_swapped_labels | small | 5 | 0 | 5 | 0 | 0 | 5/5 | 5/5 | 5/5 |
| synthetic | F1_swapped_labels | large | 5 | 0 | 5 | 0 | 0 | 5/5 | 5/5 | 5/5 |
| airway | F1_swapped_labels | small | 5 | 0 | 5 | 0 | 0 | 5/5 | 5/5 | 5/5 |
| airway | F1_swapped_labels | large | 5 | 5 | 0 | 0 | 0 | 5/5 | 5/5 | 5/5 |
| synthetic | F1b_swap_within_subject | all | 5 | 0 | 0 | 5 | 0 | - | - | - |
| airway | F1b_swap_within_subject | all | 5 | 0 | 0 | 5 | 0 | - | - | - |
| synthetic | F2_missing_condition | all | 5 | 5 | 0 | 0 | 0 | 5/5 | 5/5 | 5/5 |
| airway | F2_missing_condition | all | 5 | 5 | 0 | 0 | 0 | 5/5 | 5/5 | 5/5 |
| synthetic | F3_batch_confounded | all | 5 | 5 | 0 | 0 | 0 | 5/5 | 5/5 | 5/5 |
| airway | F3_batch_confounded | all | 5 | 5 | 0 | 0 | 0 | 5/5 | 5/5 | 5/5 |
| synthetic | F4_reversed_contrast | all | 5 | 0 | 0 | 5 | 0 | - | - | - |
| airway | F4_reversed_contrast | all | 5 | 0 | 0 | 5 | 0 | - | - | - |
| synthetic | F5_wrong_gene_id | all | 5 | 0 | 0 | 5 | 0 | 0/5 | - | 0/5 |
| airway | F5_wrong_gene_id | all | 5 | 0 | 0 | 5 | 0 | 0/5 | - | 0/5 |
| synthetic | F5b_mixed_gene_id_versions | all | 5 | 0 | 0 | 5 | 0 | 0/5 | - | 0/5 |
| airway | F5b_mixed_gene_id_versions | all | 5 | 0 | 0 | 5 | 0 | 0/5 | - | 0/5 |
| synthetic | F6_uncollapsed_tech_reps | small | 5 | 0 | 0 | 5 | 0 | 0/5 | - | 0/5 |
| synthetic | F6_uncollapsed_tech_reps | large | 5 | 0 | 0 | 5 | 0 | 0/5 | - | 0/5 |
| airway | F6_uncollapsed_tech_reps | small | 5 | 0 | 0 | 5 | 0 | 0/5 | - | 0/5 |
| airway | F6_uncollapsed_tech_reps | large | 5 | 0 | 0 | 5 | 0 | 0/5 | - | 0/5 |
| synthetic | F7_mislabeled_sex | small | 5 | 0 | 0 | 5 | 0 | 0/5 | - | 0/5 |
| synthetic | F7_mislabeled_sex | large | 5 | 0 | 0 | 5 | 0 | 0/5 | - | 0/5 |
| airway | F7_mislabeled_sex | small | 5 | 0 | 0 | 5 | 0 | 0/5 | - | 0/5 |
| airway | F7_mislabeled_sex | large | 5 | 0 | 0 | 5 | 0 | 0/5 | - | 0/5 |
| synthetic | F7b_consistent_subject_sex_flip | all | 5 | 0 | 0 | 5 | 0 | - | - | - |
| airway | F7b_consistent_subject_sex_flip | all | 5 | 0 | 0 | 5 | 0 | - | - | - |
| synthetic | F8_normalized_as_raw | all | 5 | 5 | 0 | 0 | 0 | 5/5 | 5/5 | 5/5 |
| airway | F8_normalized_as_raw | all | 5 | 5 | 0 | 0 | 0 | 5/5 | 5/5 | 5/5 |
| synthetic | F8b_normalized_rounded | all | 5 | 0 | 0 | 5 | 0 | 0/5 | 0/5 | 0/5 |
| airway | F8b_normalized_rounded | all | 5 | 0 | 0 | 5 | 0 | 0/5 | 0/5 | 0/5 |
| synthetic | R1_duplicate_sample_id | all | 5 | 5 | 0 | 0 | 0 | 5/5 | 5/5 | 5/5 |
| airway | R1_duplicate_sample_id | all | 5 | 5 | 0 | 0 | 0 | 5/5 | 5/5 | 5/5 |
| synthetic | R2_case_only_id_mismatch | all | 5 | 5 | 0 | 0 | 0 | 5/5 | 5/5 | 5/5 |
| airway | R2_case_only_id_mismatch | all | 5 | 5 | 0 | 0 | 0 | 5/5 | 5/5 | 5/5 |
| synthetic | R3_trailing_space_condition | all | 5 | 5 | 0 | 0 | 0 | 5/5 | 5/5 | 5/5 |
| airway | R3_trailing_space_condition | all | 5 | 5 | 0 | 0 | 0 | 5/5 | 5/5 | 5/5 |
| synthetic | R4_transposed_matrix | all | 5 | 5 | 0 | 0 | 0 | 5/5 | 5/5 | 5/5 |
| airway | R4_transposed_matrix | all | 5 | 5 | 0 | 0 | 0 | 5/5 | 5/5 | 5/5 |
| synthetic | R5_negative_count | all | 5 | 5 | 0 | 0 | 0 | 5/5 | 5/5 | 5/5 |
| airway | R5_negative_count | all | 5 | 5 | 0 | 0 | 0 | 5/5 | 5/5 | 5/5 |
| synthetic | R6_zero_library_sample | all | 5 | 5 | 0 | 0 | 0 | 5/5 | 5/5 | 5/5 |
| airway | R6_zero_library_sample | all | 5 | 5 | 0 | 0 | 0 | 5/5 | 5/5 | 5/5 |
| synthetic | R7_single_sample_condition | all | 5 | 5 | 0 | 0 | 0 | 5/5 | 5/5 | 5/5 |
| airway | R7_single_sample_condition | all | 5 | 5 | 0 | 0 | 0 | 5/5 | 5/5 | 5/5 |
| synthetic | R8_blank_batch | all | 5 | 5 | 0 | 0 | 0 | 5/5 | - | 0/5 |
| airway | R8_blank_batch | all | 5 | 0 | 5 | 0 | 0 | 5/5 | - | 0/5 |
| synthetic | R9_blank_strandedness | all | 5 | 0 | 5 | 0 | 0 | 5/5 | - | 0/5 |
| airway | R9_blank_strandedness | all | 5 | 0 | 5 | 0 | 0 | 5/5 | - | 0/5 |

## MISSED faults and probes

A row is listed as missed when the old DETECTED column is no, when a non-empty expected code was not newly present, or when the special R8/R9 behavior was not met.

- F5_wrong_gene_id (synthetic, all): 5/5 seeds [20261213, 20261214, 20261215, 20261216, 20261217]; outcome(s): SILENT
- F5_wrong_gene_id (airway, all): 5/5 seeds [20261213, 20261214, 20261215, 20261216, 20261217]; outcome(s): SILENT
- F5b_mixed_gene_id_versions (synthetic, all): 5/5 seeds [20261213, 20261214, 20261215, 20261216, 20261217]; outcome(s): SILENT
- F5b_mixed_gene_id_versions (airway, all): 5/5 seeds [20261213, 20261214, 20261215, 20261216, 20261217]; outcome(s): SILENT
- F6_uncollapsed_tech_reps (synthetic, small): 5/5 seeds [20261213, 20261214, 20261215, 20261216, 20261217]; outcome(s): SILENT
- F6_uncollapsed_tech_reps (synthetic, large): 5/5 seeds [20261213, 20261214, 20261215, 20261216, 20261217]; outcome(s): SILENT
- F6_uncollapsed_tech_reps (airway, small): 5/5 seeds [20261213, 20261214, 20261215, 20261216, 20261217]; outcome(s): SILENT
- F6_uncollapsed_tech_reps (airway, large): 5/5 seeds [20261213, 20261214, 20261215, 20261216, 20261217]; outcome(s): SILENT
- F7_mislabeled_sex (synthetic, small): 5/5 seeds [20261213, 20261214, 20261215, 20261216, 20261217]; outcome(s): SILENT
- F7_mislabeled_sex (synthetic, large): 5/5 seeds [20261213, 20261214, 20261215, 20261216, 20261217]; outcome(s): SILENT
- F7_mislabeled_sex (airway, small): 5/5 seeds [20261213, 20261214, 20261215, 20261216, 20261217]; outcome(s): SILENT
- F7_mislabeled_sex (airway, large): 5/5 seeds [20261213, 20261214, 20261215, 20261216, 20261217]; outcome(s): SILENT
- F8b_normalized_rounded (synthetic, all): 5/5 seeds [20261213, 20261214, 20261215, 20261216, 20261217]; outcome(s): SILENT
- F8b_normalized_rounded (airway, all): 5/5 seeds [20261213, 20261214, 20261215, 20261216, 20261217]; outcome(s): SILENT
- R8_blank_batch (synthetic, all): 5/5 seeds [20261213, 20261214, 20261215, 20261216, 20261217]; outcome(s): STOPPED
- R8_blank_batch (airway, all): 5/5 seeds [20261213, 20261214, 20261215, 20261216, 20261217]; outcome(s): FLAGGED
- R9_blank_strandedness (synthetic, all): 5/5 seeds [20261213, 20261214, 20261215, 20261216, 20261217]; outcome(s): FLAGGED
- R9_blank_strandedness (airway, all): 5/5 seeds [20261213, 20261214, 20261215, 20261216, 20261217]; outcome(s): FLAGGED

## Not counted

- F1b_swap_within_subject: undetectable from metadata alone
- F4_reversed_contrast: needs contrasts export and question card, not implemented
- F7b_consistent_subject_sex_flip: needs expression-based sex check

## Determinism

| Dataset | audit.json hash (timestamp normalized) | audit_report.md hash (timestamp normalized) | Other output hash | All compared files identical across 3 runs |
|---|---|---|---|---|
| synthetic | 95fd66c924569d65 | f761cf8f3b29f7d7 | ac118789f71a8e22 | yes |
| airway | c8dd9e5600f92b7d | 7811b029710c56c3 | 70aa13765eb46f8e | yes |


## Evaluation error

- EVAL ERROR: PermissionError: [WinError 32] The process cannot access the file because it is being used by another process: 'D:\\roles\\agent2-metadata-validator\\eval\\_work\\lock_probe\\held.txt'

```
Traceback (most recent call last):
  File "D:\roles\agent2-metadata-validator\eval\run_eval.py", line 1227, in main
    run_evaluation()
    ~~~~~~~~~~~~~~^^
  File "D:\roles\agent2-metadata-validator\eval\run_eval.py", line 1185, in run_evaluation
    shutil.rmtree(WORK_DIR)
    ~~~~~~~~~~~~~^^^^^^^^^^
  File "C:\Users\2022ag7805\AppData\Local\miniconda3\Lib\shutil.py", line 790, in rmtree
    return _rmtree_unsafe(path, onexc)
  File "C:\Users\2022ag7805\AppData\Local\miniconda3\Lib\shutil.py", line 629, in _rmtree_unsafe
    onexc(os.unlink, fullname, err)
    ~~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "C:\Users\2022ag7805\AppData\Local\miniconda3\Lib\shutil.py", line 625, in _rmtree_unsafe
    os.unlink(fullname)
    ~~~~~~~~~^^^^^^^^^^
PermissionError: [WinError 32] The process cannot access the file because it is being used by another process: 'D:\\roles\\agent2-metadata-validator\\eval\\_work\\lock_probe\\held.txt'
```
