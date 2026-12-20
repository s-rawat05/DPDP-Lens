/**
 * Strings for the admin screens (ledger, rules, org, notices, settings) in English, and for the
 * public notice page in English and Hindi. Owned by web-admin.
 * Legal provisions are named only as labels here; clause text always comes from the API.
 */
import type { Level, RequestStatus, RequestType } from '../api/types';

const plural = (n: number, one: string, many: string) => (n === 1 ? one : many);

export const admin = {
  ledgerTitle: 'Consent & Requests',
  rulesTitle: 'Rules Library',
  ruleTitle: 'Rule',
  publicNoticeTitle: 'Privacy notice',
  orgTitle: 'Organisation profile',
  noticesTitle: 'Notice pages',
  settingsTitle: 'Settings',
} as const;

export const requestTypeLabels: Record<RequestType, string> = {
  access: 'Access',
  correction: 'Correction',
  erasure: 'Erasure',
  grievance: 'Grievance',
  nomination: 'Nomination',
};

export const requestStatusLabels: Record<RequestStatus, string> = {
  open: 'Open',
  in_progress: 'In progress',
  closed: 'Closed',
  rejected: 'Rejected',
};

export const levelLabels: Record<Level, string> = {
  must: 'Must',
  should: 'Should',
  advisory: 'Advisory',
};

export const ledgerText = {
  intro:
    'Requests people send from your notice pages, the consent log, and the emails DPDP Lens has sent.',
  tabsLabel: 'Ledger sections',
  tabs: { requests: 'Requests', consents: 'Consents', inbox: 'Inbox' },
  remindersN8n: 'Reminders: n8n connected',
  remindersBuiltIn: 'Reminders: built-in scheduler',
  remindersHint: 'Emails go out 7 days and 1 day before a deadline, and once a request is overdue.',
  runReminders: 'Run reminders now',
  remindersSent: (n: number) =>
    n === 0
      ? 'No reminders were due.'
      : `${n} ${plural(n, 'reminder email', 'reminder emails')} sent.`,
  filterLabel: 'Filter requests by status',
  filterAll: 'All',
  columns: {
    reference: 'Reference',
    type: 'Type',
    form: 'Form',
    received: 'Received',
    due: 'Due',
    deadline: 'Deadline',
    contact: 'Contact',
    status: 'Status',
  },
  statusSelect: (ref: string) => `Status of request ${ref}`,
  statusSaved: (ref: string, status: string) => `Request ${ref} is now ${status.toLowerCase()}.`,
  details: 'Details',
  noDetails: 'No details given.',
  showDetails: 'Show details',
  hideDetails: 'Hide details',
  contactNote:
    'Contact details are masked here. They are stored encrypted and deleted after a request is closed.',
  contactPurgeOn: (date: string) => `Contact details deleted after ${date}`,
  closedOn: (date: string) => `Closed ${date}`,
  emptyRequests: 'No requests yet',
  emptyRequestsBody:
    'When someone uses “Make a request” on one of your notice pages, it appears here with its deadline.',
  emptyFiltered: (status: string) => `No ${status.toLowerCase()} requests`,
  emptyFilteredBody: 'Try another filter.',
  toNotices: 'See your notice pages',
  loadError: "We couldn't load this list.",
  deadline: {
    daysLeft: (n: number) => `${n} ${plural(n, 'day', 'days')} left`,
    dueToday: 'Due today',
    overdueBy: (n: number) => `Overdue by ${n} ${plural(n, 'day', 'days')}`,
    closed: 'Closed',
    rejected: 'Rejected',
  },
  consentsLabel: 'Proof of consent (Section 6(10))',
  consentsIntro:
    'Each row shows who gave or withdrew consent, on which notice, and the exact notice version they saw. People are stored as a scrambled reference made from their email, never the email itself.',
  consentColumns: {
    principal: 'Person (reference)',
    action: 'Action',
    notice: 'Notice',
    version: 'Notice version',
    at: 'When',
  },
  given: 'Given',
  withdrawn: 'Withdrawn',
  emptyConsents: 'No consent records yet',
  emptyConsentsBody: 'Consent given or withdrawn on your notice pages is recorded here.',
  inboxIntro:
    'Emails DPDP Lens has sent: request confirmations, deadline reminders and form-change alerts.',
  smtpNote: 'Emails also go to Mailpit at http://localhost:8025',
  emptyInbox: 'No emails yet',
  emptyInboxBody: 'Emails appear here when a request arrives or a reminder is sent.',
  to: 'To',
  via: { smtp: 'Sent by email', outbox: 'Demo inbox', n8n: 'Sent by n8n' },
  readEmail: 'Read email',
  hideEmail: 'Hide email',
} as const;

export const rulesText = {
  intro:
    'Every check DPDP Lens runs, stored as data and linked to the DPDP Act 2023 and DPDP Rules 2025. Open a rule to read the exact clause behind it.',
  version: (v: string) => `Rules version ${v}`,
  counts: (total: number, verified: number) =>
    `${total} ${plural(total, 'rule', 'rules')} · ${verified} verified`,
  exportMd: 'Export RULES.md',
  searchLabel: 'Search rules',
  searchPlaceholder: 'Search by topic, rule or provision…',
  levelFilter: 'Filter by level',
  scopeFilter: 'Filter by scope',
  allLevels: 'All levels',
  allScopes: 'Form and fields',
  scopes: { form: 'Whole form', field: 'Each field' },
  hindiTitles: 'Hindi titles',
  hindiTitlesHint: 'Show rule titles in Hindi',
  verifiedBy: (who: string) => `Verified by ${who}`,
  ruleVersion: (n: number) => `Version ${n}`,
  effective: (date: string) => `Applies from ${date}`,
  results: (n: number) => `${n} ${plural(n, 'rule', 'rules')}`,
  noMatch: 'No rules match',
  noMatchBody: 'Try another word, or clear the filters.',
  clearFilters: 'Clear filters',
  loadError: "We couldn't load the rules.",
  back: 'All rules',
  references: 'Legal references',
  unverifiedHint:
    'Nobody has checked this rule against the official text yet. Read the clause below before relying on it.',
  lawTitle: 'What the law says',
  lawIntro: 'Exact text from the official PDF, shown as published.',
  officialPdf: (page: number | null) => (page ? `Official PDF, page ${page}` : 'Official PDF'),
  clauseMissing: (provision: string) =>
    `We couldn't find the text of ${provision} in the official PDFs. Please read the PDF directly.`,
  amendment: 'Amendment',
  relatedTitle: 'Related clauses',
  relatedIntro: 'Found by similarity search. They may or may not apply.',
  noRelated: 'No related clauses found.',
  readFull: 'Read full text',
  readLess: 'Show less',
  checkTitle: 'How the check works',
  checkIntro:
    'The rule engine evaluates these expressions on the reviewed form. The AI only labels fields; it never decides pass or fail.',
  appliesWhen: 'Applies when',
  passesWhen: 'Passes when',
  rationaleTitle: 'Why this rule exists',
  messagesTitle: 'Message shown in reports',
  english: 'English',
  hindi: 'Hindi',
  fixTitle: 'Suggested fix',
  notFound: "We couldn't find that rule",
  notFoundBody: 'It may have been renamed. Pick it from the list.',
  askTitle: 'Ask Lens',
  askIntro: 'Answers come only from the official Act and Rules, with the clause cited.',
  askPlaceholder: 'Ask about the DPDP Act…',
  askLabel: 'Your question about the DPDP Act or Rules',
  ask: 'Ask',
  askThinking: 'Reading the Act and Rules…',
  askEmpty: 'Type a question first.',
  askSources: 'Sources',
  askAbout: (title: string) => `What does the law say about: ${title}?`,
  askSuggestion: 'Try',
  openSource: (provision: string) => `Open ${provision} in the official text`,
} as const;

export const orgText = {
  intro: 'These details appear on your notices and decide request deadlines.',
  sampleNote: 'This is the sample organisation. Changes here only affect sample data.',
  ownerOnly: 'Only the organisation owner can change these details.',
  aboutTitle: 'About your organisation',
  contactTitle: 'Contact for privacy questions',
  limitsTitle: 'Time limits',
  name: 'Organisation name',
  nameHint: 'Shown on your notices and notice pages.',
  orgType: 'Type of organisation',
  orgTypeHint: 'Some rules and exemptions depend on the type of organisation.',
  slug: 'Notice page address',
  slugHint: 'Set when the organisation was created.',
  contactName: 'Contact person',
  contactNameHint: 'The person who answers questions about personal data. Printed on every notice.',
  contactEmail: 'Contact email',
  contactEmailHint: 'New requests and deadline reminders are sent here.',
  contactPhone: 'Contact phone (optional)',
  dpoName: 'Data Protection Officer (optional)',
  dpoNameHint: 'Leave blank if you have not appointed one.',
  retention: 'Keep form responses for (days)',
  retentionHint: 'Used to suggest the deletion date written in new notices.',
  responseDays: 'Reply to requests within (days)',
  responseDaysHint:
    'Each request’s due date is counted from the day it arrives. The default is 90 days, the longest period Rule 14(3) of the DPDP Rules 2025 allows for answering grievances.',
  purgeDays: 'Delete requester contact details after (days)',
  purgeDaysHint: 'Counted from the day a request is closed.',
  save: 'Save changes',
  saved: 'Organisation profile saved.',
  unchanged: 'Nothing to save yet.',
  errors: {
    name: 'Enter a name of at least 2 characters.',
    email: 'Enter a valid email address, or leave it blank.',
    tooLong: (max: number) => `Keep this under ${max} characters.`,
    days: (min: number, max: number) => `Enter a whole number from ${min} to ${max}.`,
  },
} as const;

export const noticesText = {
  intro:
    'Privacy notices created when you fix a form. A published notice gets a public page where people can withdraw consent or make a request.',
  version: (n: number) => `Version ${n}`,
  hash: (h: string) => `Hash ${h}`,
  published: (date: string) => `Published ${date}`,
  publishedState: 'Published',
  draft: 'Draft',
  draftHint: 'Not published yet. Publish it from the form’s Fix page.',
  publicLink: 'Public link',
  openPage: 'Open page',
  copyLink: 'Copy link',
  qr: (title: string) => `QR code for the notice page of ${title}`,
  consentsGiven: 'Consents given',
  consentsWithdrawn: 'Withdrawn',
  openRequests: 'Open requests',
  viewRequests: 'View requests',
  empty: 'No notices yet',
  emptyBody: 'Fix a report to create a notice in English and Hindi.',
  toReports: 'Go to reports',
  loadError: "We couldn't load your notices.",
} as const;

export const settingsText = {
  intro: 'How this copy of DPDP Lens is set up, and what it does with data.',
  systemTitle: 'System',
  rows: {
    version: 'App version',
    llm: 'Field labelling',
    embeddings: 'Clause search',
    ocr: 'Paper-form reading (OCR)',
    email: 'Email',
    reminders: 'Reminders',
    rules: 'Rules version',
    duties: 'DPDP duties apply from',
    offline: 'Offline mode',
  },
  offlineClassifier: 'Offline keyword classifier',
  llmValue: (provider: string, model: string | null) =>
    model ? `${provider} · ${model}` : provider,
  llmProviders: {
    anthropic: 'Anthropic',
    openai_compat: 'OpenAI-compatible API',
    ollama: 'Ollama (local)',
  },
  embeddings: {
    hash: 'Hash embeddings (offline, basic)',
    sentence_transformers: 'Sentence-transformers (local)',
    ollama: 'Ollama embeddings (local)',
    openai_compat: 'OpenAI-compatible embeddings',
  } as Record<string, string>,
  ocr: {
    auto: 'Automatic (PaddleOCR if installed, otherwise Tesseract)',
    paddle: 'PaddleOCR',
    tesseract: 'Tesseract',
    none: 'Off',
  } as Record<string, string>,
  email: { smtp: 'Sent by SMTP (Mailpit in the demo)', outbox: 'Kept in the demo inbox, not sent' },
  n8n: 'n8n connected',
  builtIn: 'Built-in scheduler',
  on: 'On',
  off: 'Off',
  loading: 'Checking…',
  unavailable: 'Not available',
  dataTitle: 'How DPDP Lens handles data',
  dataPoints: (purgeDays: number) => [
    'It reads only a form’s structure: questions, field types and help text. It never reads or stores the answers people submit.',
    'Photos and PDFs of paper forms are deleted after the text is read. Handwritten answers are thrown away and only the question labels are kept.',
    `Requester contact details are stored encrypted and deleted ${purgeDays} ${plural(purgeDays, 'day', 'days')} after a request is closed.`,
    'The consent log stores a scrambled reference made from each email, not the email itself.',
    'The AI only labels fields. Pass or fail is decided by fixed rules, each linked to its Section or Rule.',
  ],
  scopeTitle: 'Not checked',
  scopeIntro: 'DPDP Lens checks your forms and notices. It does not cover:',
  scopePoints: [
    'Server or security audits',
    'Legal sign-off',
    'All 22 scheduled languages (English and Hindi only)',
    'Reading submitted responses',
    'Editing your Google Form directly',
  ],
} as const;

// ---------- public notice page (English and Hindi) ----------
export type PublicLang = 'en' | 'hi';

export interface PublicText {
  langLabel: string;
  heading: string;
  formLabel: string;
  published: (date: string) => string;
  versionLabel: string;
  actionsLabel: string;
  giveConsent: string;
  withdrawConsent: string;
  makeRequest: string;
  noticeLabel: string;
  contactTitle: string;
  contactPerson: string;
  dpo: string;
  email: string;
  phone: string;
  noContact: string;
  responseDays: (n: number) => string;
  consentTitle: string;
  consentIntro: string;
  consentSubmit: string;
  withdrawTitle: string;
  withdrawIntro: string;
  withdrawSubmit: string;
  emailLabel: string;
  emailHint: string;
  requestTitle: string;
  requestIntro: string;
  typeLabel: string;
  types: Record<RequestType, { label: string; description: string }>;
  contactLabel: string;
  contactHint: string;
  detailsLabel: string;
  detailsHint: string;
  submitRequest: string;
  sending: string;
  doneConsent: string;
  doneWithdraw: string;
  doneRequest: string;
  doneConsentBody: string;
  doneWithdrawBody: string;
  doneRequestBody: (org: string) => string;
  referenceLabel: string;
  keepReference: string;
  dueLabel: string;
  responseWithin: (n: number) => string;
  startOver: string;
  errors: {
    email: string;
    contact: string;
    details: string;
    type: string;
    rateLimited: string;
    notFound: string;
    network: string;
    generic: string;
  };
  loading: string;
  notFoundTitle: string;
  notFoundBody: string;
  errorTitle: string;
  retry: string;
  disclaimer: string;
  madeWith: string;
}

const en: PublicText = {
  langLabel: 'Language',
  heading: 'Privacy notice',
  formLabel: 'For the form',
  published: (date) => `Published ${date}`,
  versionLabel: 'Notice version',
  actionsLabel: 'What you can do',
  giveConsent: 'Give consent',
  withdrawConsent: 'Withdraw consent',
  makeRequest: 'Make a request',
  noticeLabel: 'The notice',
  contactTitle: 'Who to contact',
  contactPerson: 'Contact person',
  dpo: 'Data Protection Officer',
  email: 'Email',
  phone: 'Phone',
  noContact: 'The organisation has not published contact details yet.',
  responseDays: (n) => `They should reply to requests within ${n} days.`,
  consentTitle: 'Give consent',
  consentIntro:
    'Usually you give consent on the form itself. Use this if the organisation asked you to confirm it here.',
  consentSubmit: 'I give my consent',
  withdrawTitle: 'Withdraw consent',
  withdrawIntro: 'You can withdraw at any time. Use the email you gave on the form.',
  withdrawSubmit: 'Withdraw my consent',
  emailLabel: 'Your email',
  emailHint: 'We keep only a scrambled code made from your email, not the email itself.',
  requestTitle: 'Make a request',
  requestIntro: 'Ask the organisation about the personal data it holds about you.',
  typeLabel: 'What do you need?',
  types: {
    access: {
      label: 'See my data',
      description: 'A summary of the personal data they hold about you and how they use it.',
    },
    correction: {
      label: 'Correct my data',
      description: 'Fix details that are wrong, incomplete or out of date.',
    },
    erasure: { label: 'Delete my data', description: 'Ask them to erase your personal data.' },
    grievance: {
      label: 'Raise a complaint',
      description: 'Tell them about a problem with how they handled your data.',
    },
    nomination: {
      label: 'Nominate someone',
      description:
        'Name a person who can use these rights for you if you die or cannot act for yourself.',
    },
  },
  contactLabel: 'How should they contact you?',
  contactHint:
    'An email or phone number. It is stored encrypted and deleted after your request is closed.',
  detailsLabel: 'Details (optional)',
  detailsHint:
    'Anything that helps them find your data, such as the event you registered for. Do not include passwords or ID numbers.',
  submitRequest: 'Send request',
  sending: 'Sending…',
  doneConsent: 'Consent recorded',
  doneWithdraw: 'Consent withdrawn',
  doneRequest: 'Request sent',
  doneConsentBody: 'Thank you. Your consent has been recorded.',
  doneWithdrawBody:
    'Your consent has been withdrawn. The organisation should stop using your details unless a law requires it to keep them.',
  doneRequestBody: (org) => `Your request has been sent to ${org}.`,
  referenceLabel: 'Your reference number',
  keepReference: 'Keep this number. You may need it if you contact the organisation.',
  dueLabel: 'They should respond by',
  responseWithin: (n) => `Response time: up to ${n} days`,
  startOver: 'Done',
  errors: {
    email: 'Enter a valid email address.',
    contact: 'Enter an email or phone number we can use to reach you.',
    details: 'Please keep the details under 2,000 characters.',
    type: 'Choose what you need.',
    rateLimited: 'Too many tries from your connection. Please wait a minute and try again.',
    notFound: 'This notice is no longer published.',
    network: 'We couldn’t connect. Check your internet and try again.',
    generic: 'Something went wrong. Please try again.',
  },
  loading: 'Loading the notice…',
  notFoundTitle: 'We couldn’t find this notice',
  notFoundBody: 'The link may be old, or the notice is no longer published.',
  errorTitle: 'The notice didn’t load',
  retry: 'Try again',
  disclaimer: 'DPDP Lens is a compliance aid, not legal advice.',
  madeWith: 'Notice page made with DPDP Lens',
};

const hi: PublicText = {
  langLabel: 'भाषा',
  heading: 'गोपनीयता सूचना',
  formLabel: 'इस फ़ॉर्म के लिए',
  published: (date) => `प्रकाशित: ${date}`,
  versionLabel: 'सूचना संस्करण',
  actionsLabel: 'आप क्या कर सकते हैं',
  giveConsent: 'सहमति दें',
  withdrawConsent: 'सहमति वापस लें',
  makeRequest: 'अनुरोध करें',
  noticeLabel: 'सूचना',
  contactTitle: 'किससे संपर्क करें',
  contactPerson: 'संपर्क व्यक्ति',
  dpo: 'डेटा संरक्षण अधिकारी',
  email: 'ईमेल',
  phone: 'फ़ोन',
  noContact: 'संस्था ने अभी संपर्क विवरण प्रकाशित नहीं किया है।',
  responseDays: (n) => `वे ${n} दिनों के भीतर अनुरोधों का उत्तर देंगे।`,
  consentTitle: 'सहमति दें',
  consentIntro:
    'आम तौर पर सहमति फ़ॉर्म पर ही दी जाती है। अगर संस्था ने आपसे यहाँ पुष्टि करने को कहा है, तो इसका उपयोग करें।',
  consentSubmit: 'मैं अपनी सहमति देता/देती हूँ',
  withdrawTitle: 'सहमति वापस लें',
  withdrawIntro: 'आप कभी भी सहमति वापस ले सकते हैं। वही ईमेल लिखें जो आपने फ़ॉर्म में दिया था।',
  withdrawSubmit: 'मेरी सहमति वापस लें',
  emailLabel: 'आपका ईमेल',
  emailHint: 'हम आपका ईमेल नहीं, केवल उससे बना एक गुप्त कोड रखते हैं।',
  requestTitle: 'अनुरोध करें',
  requestIntro: 'संस्था के पास आपके बारे में जो निजी डेटा है, उसके बारे में अनुरोध करें।',
  typeLabel: 'आपको क्या चाहिए?',
  types: {
    access: {
      label: 'मेरा डेटा देखें',
      description: 'उनके पास आपका कौन-सा निजी डेटा है और वे उसका उपयोग कैसे करते हैं, इसका सारांश।',
    },
    correction: {
      label: 'मेरा डेटा सुधारें',
      description: 'गलत, अधूरी या पुरानी जानकारी ठीक करवाएँ।',
    },
    erasure: { label: 'मेरा डेटा मिटाएँ', description: 'अपना निजी डेटा मिटाने के लिए कहें।' },
    grievance: {
      label: 'शिकायत करें',
      description: 'आपके डेटा को संभालने में हुई किसी समस्या के बारे में बताएँ।',
    },
    nomination: {
      label: 'किसी को नामित करें',
      description:
        'ऐसे व्यक्ति का नाम दें जो आपकी मृत्यु होने पर या आपके स्वयं कार्य न कर पाने पर आपकी ओर से इन अधिकारों का उपयोग कर सके।',
    },
  },
  contactLabel: 'वे आपसे कैसे संपर्क करें?',
  contactHint:
    'ईमेल या फ़ोन नंबर। इसे सुरक्षित (एन्क्रिप्टेड) रखा जाता है और अनुरोध बंद होने के बाद मिटा दिया जाता है।',
  detailsLabel: 'विवरण (वैकल्पिक)',
  detailsHint:
    'ऐसी कोई भी जानकारी जिससे आपका डेटा ढूँढने में मदद मिले, जैसे जिस कार्यक्रम के लिए आपने पंजीकरण किया था। पासवर्ड या पहचान-पत्र नंबर न लिखें।',
  submitRequest: 'अनुरोध भेजें',
  sending: 'भेजा जा रहा है…',
  doneConsent: 'सहमति दर्ज हो गई',
  doneWithdraw: 'सहमति वापस ले ली गई',
  doneRequest: 'अनुरोध भेज दिया गया',
  doneConsentBody: 'धन्यवाद। आपकी सहमति दर्ज कर ली गई है।',
  doneWithdrawBody:
    'आपकी सहमति वापस ले ली गई है। जब तक किसी कानून के अनुसार रखना ज़रूरी न हो, संस्था को आपके विवरण का उपयोग बंद कर देना चाहिए।',
  doneRequestBody: (org) => `आपका अनुरोध ${org} को भेज दिया गया है।`,
  referenceLabel: 'आपकी संदर्भ संख्या',
  keepReference: 'यह संख्या संभाल कर रखें। संस्था से संपर्क करते समय इसकी ज़रूरत पड़ सकती है।',
  dueLabel: 'उत्तर देने की अंतिम तिथि',
  responseWithin: (n) => `उत्तर का समय: अधिकतम ${n} दिन`,
  startOver: 'ठीक है',
  errors: {
    email: 'सही ईमेल पता लिखें।',
    contact: 'ऐसा ईमेल या फ़ोन नंबर लिखें जिस पर आपसे संपर्क हो सके।',
    details: 'कृपया विवरण 2,000 अक्षरों से कम रखें।',
    type: 'चुनें कि आपको क्या चाहिए।',
    rateLimited: 'आपके कनेक्शन से बहुत अधिक प्रयास हुए हैं। कृपया एक मिनट रुककर फिर कोशिश करें।',
    notFound: 'यह सूचना अब प्रकाशित नहीं है।',
    network: 'कनेक्ट नहीं हो सका। अपना इंटरनेट जाँचें और फिर कोशिश करें।',
    generic: 'कुछ गलत हो गया। कृपया फिर कोशिश करें।',
  },
  loading: 'सूचना लोड हो रही है…',
  notFoundTitle: 'यह सूचना नहीं मिली',
  notFoundBody: 'लिंक पुराना हो सकता है, या सूचना अब प्रकाशित नहीं है।',
  errorTitle: 'सूचना लोड नहीं हुई',
  retry: 'फिर कोशिश करें',
  disclaimer: 'DPDP Lens अनुपालन में मदद करने वाला एक साधन है, कानूनी सलाह नहीं।',
  madeWith: 'यह सूचना पेज DPDP Lens से बनाया गया है',
};

export const publicText: Record<PublicLang, PublicText> = { en, hi };
