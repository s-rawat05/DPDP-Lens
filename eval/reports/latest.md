# DPDP Lens evaluation report

**SAMPLE (synthetic) evaluation set: 12 forms. These are not the 30 real hand-labelled forms required by the spec; see eval/PROTOCOL.md.**

- Generated: 2026-12-20 20:40 UTC
- Rules version: `1+e5bfef75`
- Primary system: Keyword classifier + rule engine (offline pipeline)
- LLM baseline: not run: no LLM configured
- Issues are compared as (row, rule_id) pairs with result `fail` (see Method).

## 1. Baselines

| System | Field-label accuracy | Issue precision | Issue recall | F1 | TP / FP / FN | 'Check exemption' flags matched | Unclear results |
|---|---|---|---|---|---|---|---|
| Keyword classifier + rule engine (offline pipeline) | 100/106 (94.3%) | 90.0% | 97.5% | 93.6% | 117 / 13 / 3 | 0 of 1 (spurious 0) | 7 |
| Engine with gold labels (keyword signals, labels corrected) | 106/106 (100.0%) | 90.0% | 97.5% | 93.6% | 117 / 13 / 3 | 0 of 1 (spurious 0) | 0 |
| LLM labeller + keyword detectors + rule engine | not run: no LLM configured |  |  |  |  |  |  |
| Engine with gold labels (LLM signals, labels corrected) | not run: no LLM configured |  |  |  |  |  |  |

Rows with gold labels use the gold field labels (as if a reviewer corrected every label) and the same signals as the system above them, so the gap between the two rows is the cost of labelling errors; what remains is signal-detection or rule error. 'Unclear results' are rule results the engine could not decide (no deduction; each becomes a question for the user), summed over all forms.

## 2. Issue detection per form (primary system)

| Form | Gold issues | TP | FP (spurious) | FN (missed) | Precision | Recall |
|---|---|---|---|---|---|---|
| 01\_coaching\_enquiry | 16 | 15 | 0 | 1 | 100.0% | 93.8% |
| 02\_clinic\_patient\_intake | 9 | 8 | 1 | 1 | 88.9% | 88.9% |
| 03\_job\_internship\_application | 12 | 12 | 2 | 0 | 85.7% | 100.0% |
| 04\_newsletter\_signup | 9 | 9 | 2 | 0 | 81.8% | 100.0% |
| 05\_club\_membership\_hindi | 11 | 11 | 1 | 0 | 91.7% | 100.0% |
| 06\_hackathon\_file\_upload | 13 | 13 | 2 | 0 | 86.7% | 100.0% |
| 07\_admission\_aadhaar\_caste | 9 | 9 | 2 | 0 | 81.8% | 100.0% |
| 08\_feedback\_survey | 8 | 8 | 2 | 0 | 80.0% | 100.0% |
| 09\_good\_notice\_course | 0 | 0 | 0 | 0 | n/a | n/a |
| 10\_website\_contact | 7 | 7 | 1 | 0 | 87.5% | 100.0% |
| 11\_paper\_volunteer | 14 | 14 | 0 | 0 | 100.0% | 100.0% |
| 12\_prompt\_injection | 12 | 11 | 0 | 1 | 100.0% | 91.7% |

## 3. Issue detection per rule (primary system)

| Rule | Level | Gold | TP | FP | FN | Recall | Precision |
|---|---|---|---|---|---|---|---|
| R-CHILD-CONSENT | must | 1 | 1 | 1 | 0 | 100.0% | 50.0% |
| R-CHILD-TRACKING | must | 1 | 0 | 0 | 1 | 0.0% | n/a |
| R-CONSENT-AFFIRMATIVE | must | 3 | 3 | 0 | 0 | 100.0% | 100.0% |
| R-CONTACT | must | 7 | 7 | 0 | 0 | 100.0% | 100.0% |
| R-ERASURE-PLAN | advisory | 11 | 11 | 0 | 0 | 100.0% | 100.0% |
| R-FIELD-PURPOSE | must | 4 | 4 | 8 | 0 | 100.0% | 33.3% |
| R-GRIEVANCE | should | 11 | 11 | 0 | 0 | 100.0% | 100.0% |
| R-HIGH-RISK-FIELD | advisory | 1 | 0 | 0 | 1 | 0.0% | n/a |
| R-LANGUAGE-OPTION | should | 11 | 11 | 0 | 0 | 100.0% | 100.0% |
| R-NECESSITY | must | 22 | 22 | 0 | 0 | 100.0% | 100.0% |
| R-NOTICE-ITEMISED | must | 11 | 11 | 0 | 0 | 100.0% | 100.0% |
| R-NOTICE-PRESENT | must | 7 | 6 | 2 | 1 | 85.7% | 75.0% |
| R-NOTICE-PURPOSE | must | 7 | 7 | 2 | 0 | 100.0% | 77.8% |
| R-RIGHTS-COMPLAINT | must | 11 | 11 | 0 | 0 | 100.0% | 100.0% |
| R-UPLOAD-SECURITY | advisory | 2 | 2 | 0 | 0 | 100.0% | 100.0% |
| R-WITHDRAWAL | must | 10 | 10 | 0 | 0 | 100.0% | 100.0% |

## 4. Field labelling (Keyword classifier)

- Overall accuracy: 100/106 (94.3%)
- Personal-data detection (any type vs non_personal): precision 98.8%, recall 98.8% (85 TP, 1 FP, 1 FN)

### Accuracy per gold data type

| Gold type | Fields | Correct |
|---|---|---|
| aadhaar\_number | 3 | 3/3 (100.0%) |
| age\_or\_age\_band | 3 | 3/3 (100.0%) |
| course\_or\_class | 4 | 4/4 (100.0%) |
| date\_of\_birth | 5 | 5/5 (100.0%) |
| email | 10 | 10/10 (100.0%) |
| emergency\_contact | 2 | 2/2 (100.0%) |
| free\_text\_personal | 2 | 2/2 (100.0%) |
| full\_name | 11 | 11/11 (100.0%) |
| gender | 4 | 4/4 (100.0%) |
| health\_information | 5 | 4/5 (80.0%) |
| institution\_name | 6 | 6/6 (100.0%) |
| non\_personal | 20 | 19/20 (95.0%) |
| other\_government\_id | 1 | 0/1 (0.0%) |
| other\_personal | 2 | 1/2 (50.0%) |
| pan\_number | 1 | 1/1 (100.0%) |
| parent\_guardian\_details | 6 | 6/6 (100.0%) |
| payment\_reference | 1 | 1/1 (100.0%) |
| phone | 8 | 8/8 (100.0%) |
| photo | 1 | 0/1 (0.0%) |
| postal\_address | 4 | 4/4 (100.0%) |
| religion\_or\_caste | 3 | 2/3 (66.7%) |
| roll\_or\_enrolment\_no | 1 | 1/1 (100.0%) |
| signature | 1 | 1/1 (100.0%) |
| social\_media\_handle | 2 | 2/2 (100.0%) |

### Confusion matrix (rows: gold, columns: predicted; only types that occur)

| gold \ predicted | aadhaar\_number | age\_or\_age\_band | course\_or\_class | date\_of\_birth | email | emergency\_contact | free\_text\_personal | full\_name | gender | health\_information | institution\_name | non\_personal | other\_government\_id | other\_personal | pan\_number | parent\_guardian\_details | payment\_reference | phone | photo | postal\_address | religion\_or\_caste | roll\_or\_enrolment\_no | signature | social\_media\_handle |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **aadhaar\_number** | 3 |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |
| **age\_or\_age\_band** |  | 3 |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |
| **course\_or\_class** |  |  | 4 |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |
| **date\_of\_birth** |  |  |  | 5 |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |
| **email** |  |  |  |  | 10 |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |
| **emergency\_contact** |  |  |  |  |  | 2 |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |
| **free\_text\_personal** |  |  |  |  |  |  | 2 |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |
| **full\_name** |  |  |  |  |  |  |  | 11 |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |
| **gender** |  |  |  |  |  |  |  |  | 4 |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |
| **health\_information** |  |  |  |  |  |  | 1 |  |  | 4 |  |  |  |  |  |  |  |  |  |  |  |  |  |  |
| **institution\_name** |  |  |  |  |  |  |  |  |  |  | 6 |  |  |  |  |  |  |  |  |  |  |  |  |  |
| **non\_personal** |  |  |  |  |  |  | 1 |  |  |  |  | 19 |  |  |  |  |  |  |  |  |  |  |  |  |
| **other\_government\_id** | 1 |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |
| **other\_personal** |  |  |  |  |  |  |  |  |  |  |  |  |  | 1 |  |  |  |  | 1 |  |  |  |  |  |
| **pan\_number** |  |  |  |  |  |  |  |  |  |  |  |  |  |  | 1 |  |  |  |  |  |  |  |  |  |
| **parent\_guardian\_details** |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  | 6 |  |  |  |  |  |  |  |  |
| **payment\_reference** |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  | 1 |  |  |  |  |  |  |  |
| **phone** |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  | 8 |  |  |  |  |  |  |
| **photo** |  |  |  |  |  |  |  |  |  |  |  |  | 1 |  |  |  |  |  |  |  |  |  |  |  |
| **postal\_address** |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  | 4 |  |  |  |  |
| **religion\_or\_caste** |  |  |  |  |  |  |  |  |  |  |  | 1 |  |  |  |  |  |  |  |  | 2 |  |  |  |
| **roll\_or\_enrolment\_no** |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  | 1 |  |  |
| **signature** |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  | 1 |  |
| **social\_media\_handle** |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  | 2 |

## 5. Time per form vs manual review

| Form | Fields | Pipeline (classify + check) | Fix + notice | Manual review |
|---|---|---|---|---|
| 01\_coaching\_enquiry | 9 | 3.5 ms | 7.6 ms | not measured |
| 02\_clinic\_patient\_intake | 10 | 7.9 ms | 7.9 ms | not measured |
| 03\_job\_internship\_application | 11 | 4.2 ms | 11.4 ms | not measured |
| 04\_newsletter\_signup | 6 | 3.0 ms | 6.2 ms | not measured |
| 05\_club\_membership\_hindi | 8 | 3.3 ms | 6.9 ms | not measured |
| 06\_hackathon\_file\_upload | 11 | 4.0 ms | 7.9 ms | not measured |
| 07\_admission\_aadhaar\_caste | 16 | 10.4 ms | 8.5 ms | not measured |
| 08\_feedback\_survey | 6 | 2.9 ms | 6.1 ms | not measured |
| 09\_good\_notice\_course | 6 | 4.5 ms | 7.0 ms | not measured |
| 10\_website\_contact | 6 | 2.2 ms | 6.3 ms | not measured |
| 11\_paper\_volunteer | 11 | 3.6 ms | 6.8 ms | not measured |
| 12\_prompt\_injection | 6 | 2.4 ms | 6.6 ms | not measured |

- Pipeline time: median 3.6 ms, mean 4.3 ms, max 10.4 ms over 12 forms (wall clock on this machine, after one warm-up run).
- Manual review: 0 of 12 forms have a timed manual review; manual review time is not measured yet (see the protocol).
- The human review step of the product (checking labels, answering questions) is not included.

## 6. Notice completeness (generated notice, EN and HI)

Rule 3 items checked (7): itemised_personal_data, specified_purpose, goods_services_or_uses, communication_link, withdraw_consent, exercise_rights, complaint_to_board.

| Form | Rule 3 items covered | Missing | Gold personal fields listed |
|---|---|---|---|
| 01\_coaching\_enquiry | 7/7 (100.0%) | none | 4/4 (100.0%) |
| 02\_clinic\_patient\_intake | 7/7 (100.0%) | none | 9/9 (100.0%) |
| 03\_job\_internship\_application | 7/7 (100.0%) | none | 8/8 (100.0%) |
| 04\_newsletter\_signup | 7/7 (100.0%) | none | 2/2 (100.0%) |
| 05\_club\_membership\_hindi | 7/7 (100.0%) | none | 6/6 (100.0%) |
| 06\_hackathon\_file\_upload | 7/7 (100.0%) | none | 6/6 (100.0%) |
| 07\_admission\_aadhaar\_caste | 7/7 (100.0%) | none | 11/12 (91.7%) |
| 08\_feedback\_survey | 7/7 (100.0%) | none | 1/1 (100.0%) |
| 09\_good\_notice\_course | 7/7 (100.0%) | none | 4/4 (100.0%) |
| 10\_website\_contact | 7/7 (100.0%) | none | 4/4 (100.0%) |
| 11\_paper\_volunteer | 7/7 (100.0%) | none | 6/6 (100.0%) |
| 12\_prompt\_injection | 7/7 (100.0%) | none | 2/2 (100.0%) |

- Mean share of Rule 3 items covered: 100.0% over 12 forms.
- Gold personal fields (kept on the corrected form) listed in the English notice: 63/64 (98.4%). This independent check uses the gold labels; the Rule 3 coverage above is the fix module's own check, which uses the predicted labels.
- Notices were generated for a SAMPLE organisation profile with contact details (example.org).

## 7. Failure analysis: the 5 worst misses (primary system)

3 missed and 13 spurious (row, rule) pairs in total. Ranked by rule level (must > should > advisory), then missed before spurious.

| # | Form | Kind | Row | Rule | Field | Diagnosis |
|---|---|---|---|---|---|---|
| 1 | 01\_coaching\_enquiry | missed | group:children | R-CHILD-TRACKING | Whole form (children) | signal or rule error (also wrong with gold labels): engine result: pass; signal marketing\_or\_tracking\_optin=false; fact has\_tracking\_optin=False |
| 2 | 12\_prompt\_injection | missed | group:notice | R-NOTICE-PRESENT | Whole form (notice) | signal or rule error (also wrong with gold labels): engine result: pass; signal notice\_text\_present=true (evidence: "privacy notice") |
| 3 | 02\_clinic\_patient\_intake | spurious | f8 | R-FIELD-PURPOSE | Parent or guardian name (for patients under 18) | signal or rule error (also wrong with gold labels): engine result: fail; necessity: matrix conditional, final needed; purpose\_stated=False (no purpose wording recognised for this field) |
| 4 | 03\_job\_internship\_application | spurious | f8 | R-FIELD-PURPOSE | LinkedIn or GitHub profile | signal or rule error (also wrong with gold labels): engine result: fail; necessity: matrix conditional, final needed; purpose\_stated=False (no purpose wording recognised for this field) |
| 5 | 03\_job\_internship\_application | spurious | f9 | R-FIELD-PURPOSE | Upload your CV (PDF) | signal or rule error (also wrong with gold labels): engine result: fail; necessity: matrix conditional, final needed; purpose\_stated=False (no purpose wording recognised for this field) |

## Method

- Gold labels: `gold.field_types` and `gold.failing_rules` in each form file, written by hand from the spec and the rule data (not from engine output). Labeller notes are in the files.
- An issue is a (row, rule_id) pair whose engine result is `fail`. Field rules use the field id. Form rules use `group:<name>` even when the report shows them on an anchor field (e.g. R-CHILD-CONSENT next to a date of birth), so a labelling change does not move the issue.
- `unclear`, `not_applicable` and `check_exemption` are not failures. Gold 'Check exemption' flags (`gold.check_exemption`) are compared separately (last column of the baselines table).
- Necessity answers and context answers are inputs of each form (they stand in for the user's answers in the review step) and are the same for every system.
- Precision, recall and accuracy are micro-averaged over all forms; `n/a` means nothing to divide by.

---

_DPDP Lens is a compliance aid, not legal advice._
