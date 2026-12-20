<!-- Copy of eval/PROTOCOL.md (the harness keeps its own copy next to the code). -->
# DPDP Lens evaluation protocol

Proposed content for `docs/EVAL_PROTOCOL.md` (owned by the lead). It describes how the team builds the
**real** evaluation set that `docs/SPEC.md` section 12 asks for: 30 real public forms, hand-labelled by
two team members, with disagreements logged.

> **Status.** The forms in `eval/forms/` are **12 SAMPLE (synthetic) forms** for invented organisations,
> labelled by one person. They exercise the harness and the rules. They are **not** the real set, and no
> result computed on them may be described as an accuracy of DPDP Lens on real forms. Every report the
> harness writes on them says so in its header. Manual review time is "not measured" until the team
> times real reviews (section 6).
>
> DPDP Lens is a compliance aid, not legal advice. The gold labels are the team's reading of the rule
> list in `rules/`; they are not a legal verdict either.

## 1. What is measured

`python -m eval.run` (from the repo root, `PYTHONPATH=apps/api`) reports, for a folder of labelled forms:

| Measure | Definition |
|---|---|
| Issue recall / precision | An issue is a `(row, rule_id)` pair whose engine result is `fail`. `row` is a field id for field rules and `group:<name>` (`notice`, `contact`, `erasure`, `consent`, `children`) for whole-form rules. Whole-form rules are always compared at their group, even when the report shows them on an anchor field (R-CHILD-CONSENT next to the date of birth). Micro-averaged over all forms. |
| "Check exemption" agreement | Gold `check_exemption` pairs vs the engine's `check_exemption` results, reported separately (an exemption is not a pass and not a failure). |
| Field-labelling accuracy | Gold data type vs predicted data type, per field: overall, per gold type, a confusion matrix (only types that occur), and personal vs non-personal detection. |
| Time per form | Wall-clock time of classify + check (and, separately, fix + notice), measured by the harness after one warm-up run. Compared with `gold.manual_review_minutes` when present, else "not measured". |
| Notice completeness | Share of the Rule 3 items in `app.schemas.fix.Rule3Coverage` that the generated EN and HI notices cover, for a sample organisation profile with contact details; plus an independent check that every gold personal field which stays on the corrected form is listed in the English notice. |
| Baselines | Keyword classifier + engine (always); LLM labeller + engine (only when an LLM is configured, else "not run: no LLM configured"); and each of these with the field labels replaced by the gold labels ("engine with gold labels", i.e. after user corrections). The gap between a system and its gold-label row is the cost of labelling errors; what remains is signal-detection or rule error. |
| Failure analysis | The 5 worst missed or spurious pairs of the primary system, ranked by rule level (must > should > advisory), missed before spurious, with a one-line diagnosis and whether gold labels fix it. |

Use `--forms-dir` to run on another folder (for example the real set) and `--out` to choose the report
file (default `eval/reports/latest.md`). `--no-llm` skips the LLM baseline.

## 2. Collecting 30 real public forms (structure only)

1. **Spread.** Aim for at least 3 forms from each user group in `docs/SPEC.md` section 3: colleges and
   schools (admissions, fests, clubs), coaching centres, clinics, small shops and websites, student clubs and
   fest organisers, early-stage startups (jobs, newsletters). Include at least 5 website forms, 5 paper forms
   and 2 Hindi or bilingual forms. Write the planned quota in `eval/real/SOURCES.csv` before collecting, so
   the selection is not driven by how well DPDP Lens does on a form.
2. **Public forms only.** A Google Form that opens without sign-in, a form on a public web page, or a blank
   paper form that the organisation hands out or publishes as a PDF. Never sign in to someone else's
   account, never fill in or submit a form, never collect responses.
3. **Use the parsers, keep the structure only.**
   * Google Form: `app.parsers.google_form.fetch_google_form(url)`.
   * Website: `app.parsers.website.crawl_site(url)` (same origin, depth and page limits from Settings).
   * Paper: photograph or scan a **blank** form, run `app.parsers.paper.ocr_upload` and
     `lines_to_form`, then correct the labels by hand exactly as a user would in the review step. Delete
     the image afterwards. If a form has handwriting on it, do not use it.
   Save the resulting `NormalisedForm` JSON as the `form` object of the label file (section 3).
4. **Remove personal data from the form text.** Public forms sometimes show an organiser's name, personal
   phone number or email. Replace them with same-shaped placeholders so the detectors behave the same
   (`Contact Person`, `contact@example.org`, `90000 00000`) and say so in the labeller notes. Replace the
   organisation's name in the title with a neutral description if the team does not want to name it.
5. **Provenance.** One row per form in `eval/real/SOURCES.csv`:
   `form_id, source_type, source (URL, or "paper: blank form photographed on <date>"), org_group, collected_by, collected_on, placeholders_used (yes/no)`.
   Keep `eval/real/` private to the team (do not publish it) unless every organisation is anonymised.
6. **Freeze.** When all 30 are collected, record the `structure_hash` of each form in `SOURCES.csv`. The
   form structure is not edited after labelling starts.
7. **Hold-out.** Pick 10 of the 30 at random (write the seed and the list in `SOURCES.csv`). The team does
   not look at DPDP Lens's output on those 10 while changing rules or keywords; results on them are
   reported separately, because rules tuned on the other 20 will look better than they are.

## 3. Label format (same JSON schema as `eval/forms/*.json`)

```json
{
  "_comment": "Real public form, collected <date>; see SOURCES.csv",
  "sample": false,
  "id": "r07_coaching_enquiry",
  "purpose": "coaching_enquiry",
  "org_type": "coaching_centre",
  "necessity_answers": {"f3": true},
  "context_answers": {"audience_may_include_children": true, "upload_safeguards_confirmed": false},
  "field_purposes": {},
  "form": { "...": "NormalisedForm, exactly as the parser produced it (after section 2.4)" },
  "gold": {
    "labelled_by": "labeller A",
    "field_types": {"f1": "full_name", "f2": "course_or_class"},
    "failing_rules": [{"row": "f3", "rule_id": "R-FIELD-PURPOSE", "note": "optional"},
                      {"row": "group:notice", "rule_id": "R-NOTICE-PRESENT"}],
    "check_exemption": [{"row": "group:children", "rule_id": "R-CHILD-CONSENT"}],
    "manual_review_minutes": 12.5,
    "notes": ["free text, including UNSURE: ... for doubtful items"]
  }
}
```

* `field_types` gives one `DataType` (from `app.schemas.classify`) for **every** field.
* `failing_rules` lists every rule the labeller expects to **fail**. Rules that pass, are not applicable or
  are unclear are not listed. `check_exemption` lists failures that an exemption in `rules/exemptions.yaml`
  turns into "Check exemption".
* `manual_review_minutes` is optional (section 6). Leave it out rather than guessing.
* The **inputs** (`purpose`, `org_type`, `necessity_answers`, `context_answers`, `field_purposes`) stand in
  for the organisation's answers in the review step. They are fixed **before** labelling by one person (the
  scenario owner) from the form and its page, written into both labellers' files, and never changed by a
  labeller. Answer every conditional item and every context question that a rule depends on, so that gold
  results are pass or fail rather than "unclear".

### Labelling conventions

* Label from `docs/SPEC.md`, `rules/rules/*.yaml`, `rules/purposes.yaml`, `rules/taxonomy.yaml` and
  `rules/exemptions.yaml`. Legal text only from `legal/act.txt`, `legal/rules.txt` (English part) and
  `legal/clauses.json`; never from memory.
* **Label blind.** Do not run DPDP Lens on a form before your labels are saved and frozen.
* Consent checkboxes are `non_personal` (they are consent controls). A parent's phone or email is
  `parent_guardian_details`, not `phone`/`email`. Free-text questions about the event or product are
  `non_personal`; free text about the person is `free_text_personal`.
* *Notice present*: the form, or a link on it, carries a passage addressed to the person about how their
  personal data is used. One sentence is enough for "present"; completeness is judged by the other notice
  rules. A mere claim that a notice exists ("this form has a privacy notice") is not a notice. A linked
  policy that the parser does not read counts for "present" only.
* *Purpose stated* (R-NOTICE-PURPOSE, R-FIELD-PURPOSE, R-HIGH-RISK-FIELD): the text says what the data,
  or that field, is used for, in any wording ("so the doctor can prescribe safely" counts). A title or a
  call to action ("Register now") does not.
* *Contact* (R-CONTACT): an email or phone number published for questions. *Grievance* (R-GRIEVANCE): a
  grievance route **and** a response period.
* *Children*: set `audience_may_include_children` in the inputs from the form and its page. A date of
  birth answers the age question; guardian consent needs a consent control or declaration by the guardian.
* Mark every doubtful decision with `UNSURE:` in `notes`. These are the first items to discuss.

## 4. Two independent labellers

1. The scenario owner prepares one file per form with `form` and the inputs, and copies it to
   `eval/real/labels/A/` and `eval/real/labels/B/`.
2. Labellers A and B fill in `gold` independently, without talking about specific forms and without
   looking at each other's files or at DPDP Lens's output. Each sets `labelled_by`.
3. When both are done, run
   `PYTHONPATH=apps/api apps/api/.venv/bin/python -m eval.agreement --a eval/real/labels/A --b eval/real/labels/B --out eval/disagreements.csv`.
   It prints field-type agreement with Cohen's kappa and the positive agreement on failing
   `(row, rule)` pairs, and writes one CSV row per disagreement (it refuses to overwrite an existing log).
   Put these agreement numbers in the final evaluation write-up, **before** adjudication.

## 5. Logging and resolving disagreements

`eval/disagreements.csv` (UTF-8, comma-separated, one row per disagreement):

| Column | Meaning |
|---|---|
| `form_id` | Form `id` |
| `item_kind` | `field_type`, `issue`, `check_exemption`, `input`, `form_structure`, or `correction` (section 5.4) |
| `item` | Field id for `field_type`; `"<row> <rule_id>"` for `issue` / `check_exemption`; the key for `input` |
| `labeller_a`, `labeller_b` | Each labeller's value (`fail` / `not listed` for issues) |
| `discussion` | One or two sentences: the reasons on each side, citing the rule file or the clause id |
| `resolution` | The final value that goes into the gold file |
| `resolved_by` | `A+B` when the labellers agreed after discussion, else the adjudicator's name |
| `resolved_on` | Date (YYYY-MM-DD) |

1. A and B meet, go through the rows in order, and try to agree by re-reading the rule data and, where
   needed, the clause text in `legal/`. Write the reasons in `discussion`.
2. Rows they cannot settle go to an adjudicator (a third team member or the faculty mentor), whose
   decision is final. If the disagreement comes from an ambiguous rule, add it to `docs/RULE_REVIEW.md`
   (via the lead) instead of quietly picking a side.
3. The final gold file goes to `eval/real/forms/<id>.json` with `labelled_by: "A+B (adjudicated)"`. The
   harness is then run with `--forms-dir eval/real/forms`.
4. **Corrections after freezing.** If running DPDP Lens later suggests a gold label is wrong, do **not**
   edit the gold file directly. Add a `correction` row (old value, proposed value, reason) and let the other
   labeller or the adjudicator decide. Report how many gold labels changed after the first run. (The SAMPLE
   set follows this too: see the `REVIEW` note in `eval/forms/02_clinic_patient_intake.json`.)

## 6. Timing manual reviews

The spec compares DPDP Lens's time per form with a timed manual review.

1. **Reviewer.** A team member who did not label that form. Before starting, they read the plain-language
   rule checklist (the rule titles and messages in `rules/rules/*.yaml`); this preparation time is
   recorded once, separately, and not added to each form.
2. **Task.** With the same inputs (purpose, organisation type, answers), list every field with its data type
   and every rule the form fails, on paper or in a spreadsheet. No DPDP Lens output, no search engine.
3. **Clock.** Start when the form is first opened; stop when the list is complete. Record minutes to one
   decimal in `gold.manual_review_minutes` of the final gold file. If two reviewers time the same form, use
   the median and note both times.
4. **Fair comparison.** The harness measures machine time only. For the same forms, also time a person
   doing DPDP Lens's own review step (checking labels, answering questions) and report it next to the
   machine time; the harness does not read that number yet, so put it in the write-up.
5. Keep the reviewer's issue list: comparing it with the gold labels gives the recall of an unaided manual
   review, a useful extra baseline.

## 7. Reporting

* Always state the number of forms, whether they are SAMPLE or real, single- or double-labelled, the
  agreement numbers from section 4, the hold-out results separately, and the rules version printed in the
  report header.
* Report every number the harness prints; do not drop forms after seeing results. If a form crashes the
  pipeline, the report lists the error type and the form still counts.
* Never hard-code or round results by hand; regenerate `eval/reports/latest.md` with `make eval`.
* Every report carries: *DPDP Lens is a compliance aid, not legal advice.*
