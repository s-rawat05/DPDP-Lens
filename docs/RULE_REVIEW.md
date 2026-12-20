# Rule review: points for the team and a law faculty member

The build prompt says: *"Any rule where the official text seems to differ from the starter table in 7.4.
Show me the clause and propose a change; don't silently change it."* This file lists those points.
**None of the proposals below has been applied.** The rule files in `rules/rules/` still follow the
starter table, and every rule still has `verified_by: null`, which shows the "Unverified rule" badge in the UI.

Quotations are copied from `legal/act.txt` and `legal/rules.txt`. These are `pdftotext -layout`
extractions of the official PDFs in `legal/`. Check them against the PDFs before you sign off.

| # | Rule | What we noticed | Proposal | Status |
|---|---|---|---|---|
| 1 | R-CONTACT | Section 6(3) also asks for contact details *in the consent request itself*. The starter table cites only Sec 8(9) and Rule 9. | Add `Section 6(3)` to the refs of R-CONTACT. | Proposed |
| 2 | R-GRIEVANCE | Level is `should` in the starter table, but Sec 8(10) and Rule 14(3) both use "shall". | Consider level `must`. Keep `should` until verified, because publishing the period on a *form* (not a website) is an interpretation. | Proposed |
| 3 | R-FIELD-PURPOSE | **New rule**, not in the starter table. It produces the golden-test row "Phone: no stated purpose (Sec 5(1)/Rule 3)". It fires only for conditional data the user confirmed is needed. | Keep, but have it verified. The rationale is in the rule file. | Needs verification |
| 4 | All rules | `effective_from: 2027-05-13` comes from Rule 1(4), which covers Rules 3, 5–16, 22 and 23. Act sections (e.g. Sec 5, 6, 8, 9) commence by a separate notification under Section 1(2) of the Act, which we have **not** read. | Get the Act's commencement notification and set `effective_from` per section. | Open question |
| 5 | Scoring | With the specified weights (must 15 / should 8 / advisory 3), a form with no notice fails six notice/contact rules at once and usually scores 0. | No change (the spec says not to tune). Consider collapsing dependent notice rules into one deduction when `R-NOTICE-PRESENT` fails. | Observation |
| 6 | R-NOTICE-ITEMISED / PURPOSE / RIGHTS / LANGUAGE | When there is no notice at all, these rules also fail. The UI groups them under "Whole form → notice", but they count separately in the score. | Same as #5. | Observation |
| 7 | Rule 14(3) wording | The official text appears to leave out the object of "publish" (see the quote below). We quote it exactly as published. | None (shown verbatim). | Note |

## Clause text

**Section 6(3), DPDP Act 2023** (`legal/act.txt`):

> (3) Every request for consent under the provisions of this Act or the rules made thereunder shall be
> presented to the Data Principal in a clear and plain language, giving her the option to access such
> request in English or any language specified in the Eighth Schedule to the Constitution and providing
> the contact details of a Data Protection Officer, where applicable, or of any other person authorised
> by the Data Fiduciary to respond to any communication from the Data Principal for the purpose of
> exercise of her rights under the provisions of this Act.

**Section 8(9) and 8(10), DPDP Act 2023:**

> (9) A Data Fiduciary shall publish, in such manner as may be prescribed, the business contact
> information of a Data Protection Officer, if applicable, or a person who is able to answer on behalf of
> the Data Fiduciary, the questions, if any, raised by the Data Principal about the processing of her
> personal data.
>
> (10) A Data Fiduciary shall establish an effective mechanism to redress the grievances of Data Principals.

**Rule 14(3), DPDP Rules 2025** (as published):

> (3) Every Data Fiduciary and Consent Manager shall prominently publish on its website or app, or both, as
> the case may be, within a reasonable period not exceeding ninety days under its grievance redressal system
> for responding to the grievances of Data Principals and shall, for ensuring the effectiveness of the system
> in responding within such period, implement appropriate technical and organisational measures.

**Rule 1(4), DPDP Rules 2025:**

> (4) Rules 3, 5 to 16, 22 and 23 shall come into force eighteen months after the date of publication …

The Rules were published in the Gazette on 13 November 2025 (G.S.R. 846(E)), so this gives 13 May 2027.
The date lives in config as `DPDP_DUTIES_EFFECTIVE_DATE`.

## Removal of Difficulties Order 2026 (S.O. 5458(E))

This Order makes two wording changes to the Act:
- Section 9(1): "child or a person with disability" becomes "child or of a person with disability".
- Section 10(2)(c)(ii): "audit" becomes "data audit".

Neither change affects a rule. They appear as `amendment_note` on the affected clauses in `legal/clauses.json`.

## How to verify a rule

1. Read the rule file and the clause text that the **Why?** drawer shows.
2. If the rule is correct, set `verified_by: "<name>, <role>, <date>"` and bump `version`.
3. If it is wrong, change the rule, add a line to this file, and bump `version`. The rules version shown on every report changes automatically.
