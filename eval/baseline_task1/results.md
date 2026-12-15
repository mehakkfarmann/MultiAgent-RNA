# Agent 2 fault-injection evaluation

- Base datasets: synthetic, airway
- Seed: 20261213
- Command: `python -m eval.run_eval`
- Detection rule: a fault is DETECTED when its audit contains a BLOCK, WARNING, or REVIEW finding that is absent from the clean baseline audit for the same dataset. A severity escalation counts as a new finding.
- Correct code: DETECTED and the audit's non-PASS rule IDs include at least one expected rule ID.

## Results

| Dataset | Fault | Expected detectable | Status | Exit | Verdict | New rule codes | New findings | Correct code |
|---|---|---|---|---:|---|---|---|---|
| synthetic | F1_swapped_labels | yes | DETECTED | 0 | PASS | DESIGN-PAIR-001 | DESIGN-PAIR-001:REVIEW | yes |
| airway | F1_swapped_labels | yes | DETECTED | 0 | PASS | DESIGN-PAIR-001;DESIGN-REP-002 | DESIGN-PAIR-001:REVIEW;DESIGN-PAIR-001:WARNING;DESIGN-REP-002:WARNING | yes |
| synthetic | F2_missing_condition | yes | DETECTED | 1 | FAIL | A2-002 | A2-002:BLOCK | yes |
| airway | F2_missing_condition | yes | DETECTED | 1 | FAIL | A2-002 | A2-002:BLOCK | yes |
| synthetic | F3_batch_confounded | yes | DETECTED | 1 | FAIL | A2-013 | A2-013:BLOCK | yes |
| airway | F3_batch_confounded | yes | DETECTED | 1 | FAIL | A2-013 | A2-013:BLOCK | yes |
| synthetic | F4_reversed_contrast | no | NOT_COUNTED | 0 | PASS | - | - | NA |
| airway | F4_reversed_contrast | no | NOT_COUNTED | 0 | PASS | - | - | NA |
| synthetic | F5_wrong_gene_id | yes | MISSED | 0 | PASS | - | - | no |
| airway | F5_wrong_gene_id | yes | MISSED | 0 | PASS | - | - | no |
| synthetic | F6_uncollapsed_tech_reps | yes | MISSED | 0 | PASS | - | - | no |
| airway | F6_uncollapsed_tech_reps | yes | MISSED | 0 | PASS | - | - | no |
| synthetic | F7_mislabeled_sex | yes | MISSED | 0 | PASS | - | - | no |
| airway | F7_mislabeled_sex | yes | MISSED | 0 | PASS | - | - | no |
| synthetic | F8_normalized_as_raw | yes | DETECTED | 1 | FAIL | DATA-INT-001 | DATA-INT-001:BLOCK | yes |
| airway | F8_normalized_as_raw | yes | DETECTED | 1 | FAIL | DATA-INT-001 | DATA-INT-001:BLOCK | yes |

## Expected-code table

| Fault | Expected rule code(s) | Justification |
|---|---|---|
| F1_swapped_labels | DESIGN-PAIR-001 | Swapping condition across subjects leaves paired subjects without a full set of condition levels; the paired-design rule should flag it. |
| F2_missing_condition | A2-002 | condition is an unconditional required metadata column; deleting it is a missing-column schema violation. |
| F3_batch_confounded | A2-013 | Every batch containing only one condition is perfect confounding with the condition variable. |
| F4_reversed_contrast | - | Needs contrasts export and question card, not implemented; the validator does not read contrast.txt. |
| F5_wrong_gene_id | - | Ruleset 1.2.0 has no gene-ID version or format consistency rule; a domain expert would expect one. |
| F6_uncollapsed_tech_reps | - | Ruleset 1.2.0 has no near-duplicate-sample or technical-replicate rule; a domain expert would expect one. |
| F7_mislabeled_sex | - | Ruleset 1.2.0 has no sex-consistency rule across samples from the same subject; a domain expert would expect one. |
| F8_normalized_as_raw | DATA-INT-001 | Declared raw_counts must be integer-valued; CPM-like normalized values violate the raw-count integer contract. |

## Clean base runs

| Dataset | Run | Exit | Verdict | Blocking | Warnings | Reviews | New BLOCK/WARNING vs run 1 |
|---|---:|---:|---|---:|---:|---:|---|
| synthetic | 1 | 0 | PASS | 0 | 0 | 1 | none |
| synthetic | 2 | 0 | PASS | 0 | 0 | 1 | none |
| synthetic | 3 | 0 | PASS | 0 | 0 | 1 | none |
| airway | 1 | 0 | PASS | 0 | 2 | 1 | none |
| airway | 2 | 0 | PASS | 0 | 2 | 1 | none |
| airway | 3 | 0 | PASS | 0 | 2 | 1 | none |

## Summary

- denominator note: 14 rows = 7 expected-detectable faults x 2 bases; 4 of 7 fault types were detected
- detected / total (expected_detectable=True): 8 / 14
- detected with correct code: 8 / 8 detected faults (8 / 14 expected-detectable faults)
- false alarms on clean bases: 0 / 2 bases
- determinism: identical except generated_at for both bases

## MISSED faults

- F5_wrong_gene_id: synthetic, airway
- F6_uncollapsed_tech_reps: synthetic, airway
- F7_mislabeled_sex: synthetic, airway

## Not counted

- F4_reversed_contrast (synthetic): needs contrasts export and question card, not implemented
- F4_reversed_contrast (airway): needs contrasts export and question card, not implemented

## Determinism

| Dataset | audit.json hash (timestamp normalized) | audit_report.md hash (timestamp normalized) | Other output hash | All compared files identical across 3 runs |
|---|---|---|---|---|
| synthetic | 95fd66c924569d65 | f761cf8f3b29f7d7 | ac118789f71a8e22 | yes |
| airway | c8dd9e5600f92b7d | 7811b029710c56c3 | 70aa13765eb46f8e | yes |
