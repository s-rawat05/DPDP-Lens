/**
 * DPDP Lens API contract (canonical).
 *
 * The FastAPI backend (apps/api) MUST return exactly these JSON shapes, and the web app
 * consumes them. Field names are snake_case on the wire. Dates are ISO-8601 strings.
 * Keep this file and docs/API.md in sync.
 */

// ---------- enums ----------
export type SourceType = 'google_form' | 'website' | 'paper';
export type InputType =
  | 'short_text' | 'long_text' | 'email' | 'phone' | 'number' | 'date' | 'choice'
  | 'checkbox' | 'dropdown' | 'file_upload' | 'scale' | 'grid' | 'other';
export type DataType =
  | 'full_name' | 'email' | 'phone' | 'postal_address' | 'date_of_birth' | 'age_or_age_band'
  | 'gender' | 'photo' | 'signature' | 'aadhaar_number' | 'pan_number' | 'other_government_id'
  | 'roll_or_enrolment_no' | 'institution_name' | 'course_or_class' | 'parent_guardian_details'
  | 'emergency_contact' | 'health_information' | 'disability_information' | 'bank_or_upi_details'
  | 'payment_reference' | 'precise_location' | 'social_media_handle' | 'religion_or_caste'
  | 'biometric' | 'free_text_personal' | 'non_personal' | 'other_personal';
export type Purpose =
  | 'event_registration' | 'competition_or_hackathon' | 'admission_application'
  | 'coaching_enquiry' | 'course_enrolment' | 'patient_intake' | 'appointment_booking'
  | 'job_or_internship_application' | 'club_membership' | 'newsletter_signup'
  | 'feedback_survey' | 'volunteer_signup' | 'contact_enquiry' | 'other';
export type OrgType =
  | 'educational_institution' | 'coaching_centre' | 'clinical_establishment'
  | 'healthcare_professional' | 'allied_healthcare_professional' | 'creche_or_daycare'
  | 'child_transport' | 'shop_or_small_business' | 'student_club' | 'event_organiser'
  | 'startup' | 'ngo' | 'other';
export type Necessity = 'needed' | 'conditional' | 'excessive' | 'not_applicable';
export type LabelSource = 'ai' | 'keyword' | 'user';
export type SignalValue = 'true' | 'false' | 'unclear';
export type Level = 'must' | 'should' | 'advisory';
export type FindingResult = 'pass' | 'fail' | 'unclear' | 'check_exemption' | 'not_applicable' | 'note';
export type ScanStatus =
  | 'queued' | 'scanning' | 'classifying' | 'awaiting_review' | 'checking' | 'checked'
  | 'fixed' | 'crawled' /* website parent scan: children created */ | 'error';
export type StepName = 'scan' | 'classify' | 'check' | 'fix' | 'prove';
export type StepState = 'pending' | 'active' | 'done' | 'waiting' | 'error';
export type RequestType = 'access' | 'correction' | 'erasure' | 'grievance' | 'nomination';
export type RequestStatus = 'open' | 'in_progress' | 'closed' | 'rejected';

// ---------- auth / org ----------
export interface User { id: string; email: string; role: 'owner' | 'member'; }
export interface Org {
  id: string; name: string; slug: string; org_type: OrgType;
  contact_name: string; contact_email: string; contact_phone: string; dpo_name: string;
  default_retention_days: number; request_response_days: number; purge_after_days: number;
  is_sample: boolean;
}
export interface Me { user: User; org: Org; }
// POST /api/auth/signup body
export interface SignupBody { email: string; password: string; org_name: string; org_type: OrgType; }
// POST /api/auth/login body
export interface LoginBody { email: string; password: string; }

// ---------- system / dashboard ----------
// GET /api/system  (no auth)
export interface SystemInfo {
  version: string;
  llm_provider: 'none' | 'anthropic' | 'openai_compat' | 'ollama';
  llm_model: string | null;
  embed_provider: string;
  offline_mode: boolean;
  ocr_engine: string;
  email_mode: 'smtp' | 'outbox';
  n8n_enabled: boolean;
  demo_mode: boolean;
  duties_effective_date: string; // "2027-05-13"
}
// GET /api/dashboard
export interface Dashboard {
  last_scan: null | {
    scan_id: string; report_id: string | null; form_title: string; source_type: SourceType;
    status: ScanStatus; score: number | null; at: string;
  };
  requests_due_this_week: number;
  open_requests: number;
  overdue_requests: number;
  consents_given: number;
  consents_withdrawn: number;
  reports_count: number;
  monitored_forms: number;
  duties_effective_date: string;
  days_until_duties: number; // computed server-side from today's date (Asia/Kolkata)
}

// ---------- forms / scans ----------
export interface FormField {
  field_id: string; position: number; label: string; help_text: string; input_type: InputType;
  required: boolean; options: string[]; is_consent_control: boolean; prechecked: boolean;
}
export interface NormalisedForm {
  source_type: SourceType; source_url: string | null; title: string; description_text: string;
  sections: { title: string; text: string }[]; fields: FormField[];
  links: { text: string; href: string }[]; structure_hash: string;
}
export interface Signal {
  name: string; value: SignalValue; evidence: string | null;
  source: 'llm' | 'keyword' | 'both' | 'user'; llm_value: boolean | null; keyword_value: boolean | null; note: string;
}
export interface SuggestedFieldFix {
  action: 'keep' | 'remove' | 'make_optional' | 'replace' | 'state_purpose' | 'justify';
  replacement_label: string | null; replacement_label_hi: string | null;
  replacement_input_type: string | null; replacement_options: string[]; note_en: string;
}
export interface FieldNecessity {
  field_id: string; data_type: DataType; matrix_necessity: Necessity; final_necessity: Necessity;
  reason_en: string; reason_hi: string; question_en: string | null; question_hi: string | null;
  answer: boolean | null; is_high_risk: boolean; fix: SuggestedFieldFix;
}
export interface ReviewField extends FormField {
  data_type: DataType; is_personal_data: boolean; confidence: number; reason: string;
  label_source: LabelSource; necessity: FieldNecessity | null;
  purpose_text: string; // user-entered purpose for this field ('' if none)
  purpose_stated: boolean; // detected (or user-confirmed) purpose statement already on the form
}
export interface ContextQuestion {
  key: 'audience_may_include_children' | 'responses_digitised' | 'upload_safeguards_confirmed';
  question_en: string; question_hi: string; answer: boolean | null; suggested: boolean | null;
}
export interface ScanEvent { step: StepName; state: StepState; message: string; at: string; }
export interface ScanSummary {
  id: string; form_id: string | null; title: string; source_type: SourceType; source_url: string | null;
  status: ScanStatus; purpose: Purpose | null; created_at: string; score: number | null;
  report_id: string | null; parent_scan_id: string | null;
}
// GET /api/scans/{id}
export interface ScanDetail extends ScanSummary {
  org_type: OrgType;
  suggested_purpose: Purpose | null;
  error: string | null; // friendly, plain-language message
  form: NormalisedForm | null;
  fields: ReviewField[];
  signals: Record<string, Signal>;
  context_questions: ContextQuestion[];
  children: ScanSummary[]; // website scans: one child per form found
  site: null | { pages_visited: number; privacy_links: { text: string; href: string }[]; skipped: string[] };
  events: ScanEvent[];
  classifier: string; // "keyword" | "llm:anthropic/claude-opus-5-5" ...
  warnings: string[];
  fix_id: string | null;
  monitor_enabled: boolean;
  sample: boolean;
}
// POST /api/scans  JSON {source_type: 'google_form'|'website', url, purpose?}
//                  or multipart: source_type='paper', file, purpose?
export interface CreateScanBody { source_type: 'google_form' | 'website'; url: string; purpose?: Purpose; }
export interface CreateScanResult { scan_id: string; status: ScanStatus; }
// PATCH /api/scans/{id}/fields/{field_id}
export interface PatchFieldBody {
  data_type?: DataType; is_personal_data?: boolean; label?: string; // label edits for paper forms
  answer?: boolean | null; purpose_text?: string; purpose_stated?: boolean;
}
// PATCH /api/scans/{id}
export interface PatchScanBody {
  purpose?: Purpose;
  context_answers?: Partial<Record<ContextQuestion['key'], boolean | null>>;
  signal_overrides?: Record<string, 'true' | 'false'>;
  add_field?: { label: string; input_type: InputType }; // paper edit step
  remove_field_id?: string; // paper edit step
}
// SSE GET /api/scans/{id}/events : `event: step` data=ScanEvent ; `event: status` data={status} ;
// stream ends after status in (awaiting_review | checked | crawled | error)

// ---------- rules / clauses ----------
export interface RuleRef { instrument: string; provision: string; note: string; }
export interface RuleFix { action: string; slot: string | null; group: string; label_en: string; label_hi: string; }
export interface Rule {
  id: string; title: string; title_hi: string; refs: RuleRef[]; level: Level; scope: 'form' | 'field';
  applies_if: string; check: string; message_en: string; message_hi: string;
  message_hi_status: 'draft_needs_review' | 'reviewed'; fix: RuleFix; effective_from: string;
  verified_by: string | null; version: number; anchor_data_types: DataType[]; rationale: string;
}
export interface Clause {
  id: string; instrument: string; provision: string; parent: string | null; heading: string; text: string;
  source_url: string; source_file: string; page: number; amended_by: string[]; amendment_note: string;
}
export interface ClauseHit { clause: Clause; score: number; }
// GET /api/why/{rule_id}
export interface WhyResponse {
  rule: Rule;
  clauses: { ref: RuleRef; clause: Clause | null }[]; // deterministic lookup by provision
  related: ClauseHit[]; // 2-3 pgvector neighbours
  verified: boolean;
}
export interface RulesIndex { version: string; rules: Rule[]; }

// ---------- reports ----------
export interface Finding {
  rule_id: string; title: string; scope: 'form' | 'field' | 'note'; field_id: string | null;
  result: FindingResult; level: Level | 'info'; refs: RuleRef[]; message_en: string; message_hi: string;
  message_hi_status: string; fix: RuleFix | null; deduction: number; exemption_id: string | null;
  exemption_note: string | null; verified: boolean; effective_from: string | null; group: string;
  details: Record<string, unknown>;
}
export interface ScoreLine { rule_id: string; level: string; failures: number; counted: number; deduction: number; }
export interface FieldRow {
  field_id: string; position: number; label: string; input_type: string; data_type: DataType;
  is_personal_data: boolean; label_source: string; necessity: FieldNecessity | null;
  status: 'ok' | 'flag' | 'remove' | 'unclear' | 'info'; findings: Finding[];
}
export interface FormGroup {
  group: string; title_en: string; title_hi: string; status: 'ok' | 'flag' | 'unclear' | 'info';
  fix_label_en: string; findings: Finding[];
}
export interface ReportCounts {
  issues: number; field_issues: number; form_issues: number; unclear: number;
  check_exemption: number; notes: number; failed_rules: number;
}
// GET /api/reports/{id}
export interface Report {
  id: string; scan_id: string; form_id: string; form_title: string; source_type: SourceType;
  source_url: string | null; created_at: string; purpose: Purpose;
  score: number; score_label: string; breakdown: ScoreLine[]; findings: Finding[];
  field_rows: FieldRow[]; form_groups: FormGroup[]; notes: Finding[]; counts: ReportCounts;
  necessity: FieldNecessity[]; rules_version: string; duties_effective_from: string; disclaimer: string;
  fix_id: string | null; monitor_enabled: boolean; sample: boolean;
}
export interface ReportSummary {
  id: string; scan_id: string; form_title: string; source_type: SourceType; score: number;
  issues: number; created_at: string; sample: boolean;
}

// ---------- fix ----------
export interface FieldChange {
  kind: 'keep' | 'remove' | 'make_optional' | 'replace' | 'add' | 'edit';
  field_id: string | null; position: number; before_label: string | null; after_label: string | null;
  after_label_hi: string | null; after_input_type: string | null; after_required: boolean | null;
  after_options: string[]; after_help_text: string | null; prechecked: boolean; reason_en: string; rule_ids: string[];
}
export interface NoticeDocument {
  lang: 'en' | 'hi'; markdown: string; html: string; plain_text: string;
  review_translation_slots: string[]; missing_slots: string[];
}
export interface Rule3Coverage {
  itemised_personal_data: boolean; specified_purpose: boolean; goods_services_or_uses: boolean;
  communication_link: boolean; withdraw_consent: boolean; exercise_rights: boolean;
  complaint_to_board: boolean; missing: string[];
}
// POST /api/reports/{id}/fix  body: { deletion_date?: 'YYYY-MM-DD'; field_purposes?: Record<field_id, string> }
export interface FixBody { deletion_date?: string; field_purposes?: Record<string, string>; }
// GET /api/fixes/{id}
export interface Fix {
  id: string; report_id: string; scan_id: string; form_title: string; created_at: string;
  corrected_form: { title: string; changes: FieldChange[]; summary_en: string };
  notice_en: NoticeDocument; notice_hi: NoticeDocument; notice_version_hash: string;
  rule3_coverage: Rule3Coverage; google_form_description: string; html_snippet: string;
  notice_id: string; notice_published: boolean; public_url: string | null; disclaimer: string;
  // exports: GET /api/fixes/{id}/notice?lang=en|hi&format=txt|html|pdf   and  GET /api/fixes/{id}/export.json
}
// POST /api/notices/{notice_id}/publish
export interface PublishResult { notice_id: string; public_url: string; published_at: string; version_hash: string; }
export interface NoticeSummary {
  id: string; form_title: string; version: number; version_hash: string; published_at: string | null;
  public_url: string | null; consents_given: number; consents_withdrawn: number; open_requests: number;
}

// ---------- ledger ----------
export interface ConsentRecord {
  id: string; notice_id: string; form_title: string; principal_ref: string; action: 'given' | 'withdrawn';
  notice_version_hash: string; at: string;
}
export interface RightsRequest {
  id: string; reference: string; notice_id: string; form_title: string; type: RequestType;
  status: RequestStatus; received_at: string; due_at: string; closed_at: string | null;
  purge_after: string | null; days_left: number; // negative when overdue
  deadline_state: 'ok' | 'soon' | 'overdue' | 'closed'; // soon = within 7 days
  requester_contact_masked: string; // e.g. "a***@gmail.com" - full value never sent to the list view
  details: string;
}
// PATCH /api/requests/{id} body
export interface PatchRequestBody { status: RequestStatus; }
export interface OutboxEmail { id: string; to: string; subject: string; body: string; created_at: string; via: 'smtp' | 'outbox' | 'n8n'; }

// ---------- ask lens ----------
export interface AskCitation { instrument: string; provision: string; heading: string; page: number | null; source_url: string; }
// POST /api/ask {question}
export interface AskAnswer { answer: string; citations: AskCitation[]; grounded: boolean; mode: 'llm' | 'extractive'; disclaimer: string; }

// ---------- monitors ----------
// POST /api/forms/{form_id}/monitor {enabled}
export interface MonitorRunResult { checked: number; changed: { form_id: string; title: string; new_score: number | null; scan_id: string }[]; }

// ---------- public notice pages (no auth) ----------
// GET /p/{org_slug}/n/{notice_id}  with header Accept: application/json
export interface PublicNotice {
  org_name: string; org_slug: string; notice_id: string; form_title: string;
  notice_en: { html: string; markdown: string }; notice_hi: { html: string; markdown: string };
  version_hash: string; published_at: string; request_types: RequestType[];
  contact: { name: string; email: string; phone: string; dpo_name: string };
  response_days: number; disclaimer: string;
}
// POST /p/{org}/n/{id}/consent   {email}            -> PublicActionResult
// POST /p/{org}/n/{id}/withdraw  {email}            -> PublicActionResult
// POST /p/{org}/n/{id}/request   {type, contact, details} -> PublicActionResult (with due_at)
export interface PublicActionResult { reference: string; message: string; due_at?: string; }

// ---------- errors ----------
// Non-2xx responses: { detail: string } where detail is a friendly, plain-language message.
export interface ApiError { detail: string; }
