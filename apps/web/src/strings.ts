/**
 * All user-visible strings (EN). Shared, navigation, dashboard and auth strings live here;
 * the scan flow and admin screens keep theirs in ./strings/scanFlow.ts and ./strings/admin.ts.
 */
import type { OrgType, ScanStatus, SourceType, StepName, StepState } from './api/types';

export const common = {
  appName: 'DPDP Lens',
  disclaimer: 'DPDP Lens is a compliance aid, not legal advice.',
  sample: 'Sample',
  unverifiedRule: 'Unverified rule',
  reviewTranslation: 'Review translation',
  loading: 'Loading…',
  retry: 'Try again',
  close: 'Close',
  copy: 'Copy',
  copied: 'Copied',
  copyFailed: 'Could not copy. Select the text and copy it yourself.',
  comingSoon: 'Coming soon',
  comingSoonBody: 'This screen is on its way.',
  backToDashboard: 'Back to dashboard',
  genericError: 'Something went wrong. Please try again.',
  networkError: "We couldn't reach DPDP Lens. Check your connection and try again.",
  sampleBanner: 'You are viewing a sample organisation',
  sampleBannerHint: 'Everything here is sample data.',
  outOf100: (n: number) => `${n}/100`,
} as const;

export const nav = {
  general: 'General',
  others: 'Others',
  dashboard: 'Dashboard',
  newScan: 'New Scan',
  reports: 'Reports',
  ledger: 'Consent & Requests',
  rules: 'Rules Library',
  org: 'Organisation profile',
  notices: 'Notice pages',
  settings: 'Settings',
  logout: 'Logout',
  loggingOut: 'Logging out…',
  mainNav: 'Main navigation',
  otherNav: 'More',
  openMenu: 'Open menu',
  closeMenu: 'Close menu',
  search: 'Search rules…',
  searchLabel: 'Search the rules library',
  skipToContent: 'Skip to content',
  notificationsDue: (n: number) =>
    n === 0 ? 'Notifications: nothing due this week' : `Notifications: ${n} requests due this week`,
  notifications: 'Notifications',
  profile: 'Organisation profile',
} as const;

export const statusWords = {
  ok: 'OK',
  flag: 'Flag',
  remove: 'Remove',
  unclear: 'Unclear',
  info: 'Info',
  fail: 'Fail',
  pass: 'Pass',
  check_exemption: 'Check exemption',
  note: 'Note',
} as const;

export const scanStatusLabels: Record<ScanStatus, string> = {
  queued: 'Queued',
  scanning: 'Scanning',
  classifying: 'Reading fields',
  awaiting_review: 'Waiting for your review',
  checking: 'Checking',
  checked: 'Checked',
  fixed: 'Fixed',
  crawled: 'Forms found',
  error: 'Could not finish',
};

export const stepLabels: Record<StepName, string> = {
  scan: 'Scan',
  classify: 'Classify',
  check: 'Check',
  fix: 'Fix',
  prove: 'Prove',
};

export const stepStateLabels: Record<StepState, string> = {
  pending: 'Not started',
  active: 'In progress',
  done: 'Done',
  waiting: 'Waiting for you',
  error: 'Needs attention',
};

export const sourceTypeLabels: Record<SourceType, string> = {
  google_form: 'Google Form',
  website: 'Website',
  paper: 'Paper form',
};

export const orgTypeLabels: Record<OrgType, string> = {
  educational_institution: 'School, college or university',
  coaching_centre: 'Coaching centre',
  clinical_establishment: 'Clinic or hospital',
  healthcare_professional: 'Healthcare professional',
  allied_healthcare_professional: 'Allied healthcare professional',
  creche_or_daycare: 'Crèche or day care',
  child_transport: 'Child transport service',
  shop_or_small_business: 'Shop or small business',
  student_club: 'Student club',
  event_organiser: 'Event or fest organiser',
  startup: 'Startup',
  ngo: 'NGO or non-profit',
  other: 'Something else',
};

export const dashboard = {
  pageTitle: 'Dashboard',
  inputChipsLabel: 'What do you want to check?',
  chips: { google_form: 'Google Form', website: 'Website', paper: 'Paper form' } as Record<
    SourceType,
    string
  >,
  scanTile: 'Scan a form',
  scanTileHint: 'Google Form, website or paper',
  greeting: { morning: 'Good morning', afternoon: 'Good afternoon', evening: 'Good evening' },
  heroQuestion: 'Which form should we check today?',
  urlPlaceholder: 'Paste a Google Form or website link…',
  urlLabel: 'Form or website link',
  scan: 'Scan',
  starting: 'Starting…',
  uploadLink: 'or upload a photo/PDF',
  paperChoose: 'Choose a photo or PDF of a blank form',
  paperChange: 'Change file',
  paperHint: 'JPG, PNG or PDF up to 10 MB. Upload a blank form: we only read the questions.',
  paperTooBig: 'That file is larger than 10 MB. Try a smaller photo or PDF.',
  paperWrongType: 'Please choose a JPG, PNG or PDF file.',
  paperMissing: 'Choose a photo or PDF first.',
  invalidUrl:
    "That doesn't look like a web link. Paste the full address, for example https://forms.gle/…",
  emptyUrl: 'Paste a link to check first.',
  lastScan: 'Last scan',
  noScans: 'No scans yet',
  noScansHint: 'Your latest scan will show here.',
  rescan: 'Re-scan this form',
  openLastScan: 'Open the last scan',
  scoreSuffix: (score: number) => `${score}/100`,
  requestsTile: 'Requests',
  dueThisWeek: (n: number) => (n === 0 ? 'Nothing due this week' : `${n} due this week`),
  openRequests: (n: number) => `${n} open`,
  overdue: (n: number) => `${n} overdue`,
  consentTile: 'Consent log',
  consentSummary: (given: number, withdrawn: number) => `${given} given, ${withdrawn} withdrawn`,
  noConsents: 'No consent records yet',
  countdownTitle: 'DPDP duties',
  countdownDays: (n: number) => (n === 1 ? '1 day' : `${n} days`),
  countdownUntil: (date: string) => `until DPDP duties apply (${date})`,
  countdownToday: (date: string) => `DPDP duties apply from today (${date})`,
  countdownPassed: (date: string) => `DPDP duties have applied since ${date}`,
  countdownLink: 'Browse the rules',
  loadError: "We couldn't load your dashboard.",
} as const;

export const ask = {
  title: 'Ask Lens',
  placeholder: 'Ask about the DPDP Act…',
  inputLabel: 'Your question about the DPDP Act or Rules',
  send: 'Ask',
  you: 'You',
  lens: 'Lens',
  intro: 'Answers come only from the official Act and Rules, with the clause shown.',
  thinking: 'Reading the Act and Rules…',
  helpful: 'Helpful',
  notHelpful: 'Not helpful',
  suggestions: [
    'Do I need a parent’s consent for students under 18?',
    'How long can I keep form responses?',
    'What must a privacy notice say?',
  ],
  suggestionsLabel: 'Try asking',
  tooShort: 'Type a question first.',
  sources: 'Sources',
  openSource: (provision: string) => `Open ${provision} in the official text`,
} as const;

export const auth = {
  tagline: 'Check your forms against the DPDP Act 2023 and DPDP Rules 2025.',
  points: [
    'Paste a Google Form, a website or a photo of a paper form',
    'Every flag points to its Section or Rule',
    'Get a corrected form and an English and Hindi notice',
  ],
  loginTitle: 'Welcome back',
  loginSubtitle: 'Sign in to your organisation.',
  signupTitle: 'Create your organisation',
  signupSubtitle: 'It takes a minute. You can change these details later.',
  email: 'Work email',
  password: 'Password',
  passwordHint: 'At least 8 characters.',
  orgName: 'Organisation name',
  orgNamePlaceholder: 'e.g. Riverside Coaching Centre',
  orgType: 'Type of organisation',
  signIn: 'Sign in',
  signingIn: 'Signing in…',
  createAccount: 'Create account',
  creating: 'Creating…',
  noAccount: 'New to DPDP Lens?',
  toSignup: 'Create an account',
  haveAccount: 'Already have an account?',
  toLogin: 'Sign in',
  or: 'or',
  trySample: 'Try the sample organisation',
  tryingSample: 'Opening sample…',
  sampleHint: 'Explore with sample data. Nothing you do there touches a real organisation.',
  errors: {
    email: 'Enter a valid email address.',
    password: 'Enter your password.',
    passwordShort: 'Use at least 8 characters.',
    orgName: 'Enter your organisation’s name.',
  },
} as const;

export const notFound = {
  title: 'We couldn’t find that page',
  body: 'The link may be old or mistyped.',
} as const;

export const states = {
  emptyTitle: 'Nothing here yet',
  errorTitle: 'That didn’t work',
  loadingTitle: 'Loading',
} as const;

export * from './strings/scanFlow';
export * from './strings/admin';
