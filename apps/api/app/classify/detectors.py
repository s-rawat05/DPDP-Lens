"""Deterministic EN + HI detectors for form-level signals.

Each detector returns (value, evidence). Evidence is an exact substring of the form text, so it
always passes `quote_in_form`. Detectors are conservative: a mere mention of "privacy" or a field
that *asks for* a phone number is not a notice or a contact person.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from app.classify.evidence import normalise_text
from app.schemas.classify import ALL_SIGNAL_NAMES
from app.schemas.form import NormalisedForm

# Word boundaries that also work for Devanagari (Python's \b breaks on vowel signs such as "े").
_WORD = r"[\w\u0900-\u0963\u0966-\u097F]"  # Devanagari letters/marks/digits, not the danda
_START, _END = rf"(?<!{_WORD})", rf"(?!{_WORD})"
_EMAIL = r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}"
_PHONE = r"(?:\+91[\s-]?)?(?:[6-9]\d{4}[\s-]?\d{5}|0\d{2,4}[\s-]?\d{6,8})"
_REACH = rf"(?:{_EMAIL}|{_PHONE})"
_LANGS = (
    r"(?:hindi|english|bengali|bangla|tamil|telugu|marathi|gujarati|kannada|malayalam|odia|oriya|"
    r"punjabi|urdu|assamese|konkani|manipuri|nepali|sanskrit|sindhi|kashmiri|maithili|santali|dogri|bodo)"
)
_DATA = r"(?:data|information|info|details|responses?|records|entries|submissions?)"
_KEEP_VERB = r"(?:deleted|erased|destroyed|purged|removed|retained|kept|stored)"
_HI_DATA = r"(?:डेटा|डाटा|जानकारी|विवरण|प्रतिक्रियाएँ|प्रतिक्रियाएं|उत्तर)"
_CLASS_NUM = r"(?:[1-9]|1[0-2])(?:st|nd|rd|th)?"


def _rx(*alternatives: str) -> re.Pattern[str]:
    return re.compile(_START + "(?:" + "|".join(alternatives) + ")" + _END, re.IGNORECASE)


@dataclass(frozen=True)
class _Texts:
    form: tuple[str, ...]  # title, description, section titles/texts
    links: tuple[str, ...]
    help: tuple[str, ...]  # help text of ordinary fields
    consent: tuple[str, ...]  # label/help/options of consent controls
    labels: tuple[str, ...]  # labels of ordinary fields
    options: tuple[str, ...]


def _collect(form: NormalisedForm) -> _Texts:
    sections = [t for s in form.sections for t in (s.title, s.text)]
    help_, consent, labels, options = [], [], [], []
    for f in form.fields:
        if f.is_consent_control:
            consent += [f.label, f.help_text, *f.options]
        else:
            labels.append(f.label)
            help_.append(f.help_text)
            options += f.options
    clean = lambda xs: tuple(x for x in xs if x and x.strip())  # noqa: E731
    return _Texts(
        form=clean([form.title, form.description_text, *sections]),
        links=clean(link.text for link in form.links),
        help=clean(help_), consent=clean(consent), labels=clean(labels), options=clean(options),
    )


_SPECS: dict[str, tuple[tuple[str, ...], re.Pattern[str]]] = {
    "notice_text_present": (("form", "links"), _rx(
        r"privacy\s+(?:notice|policy|statement)",
        r"data\s+(?:protection|privacy)\s+(?:notice|policy|statement)",
        r"how\s+we\s+(?:use|collect|process|handle|store|protect)\s+(?:your\s+)?(?:personal\s+)?(?:data|information|details)",
        r"we\s+(?:will\s+)?use\s+your\s+(?:personal\s+)?(?:data|information|details)\s+(?:only\s+)?(?:to|for)",
        r"(?:गोपनीयता|निजता)\s+(?:सूचना|नीति|नोटिस)",
        r"डेटा\s+संरक्षण\s+(?:सूचना|नीति)",
        r"हम\s+(?:आपके|आपकी|आपका)\s+(?:व्यक्तिगत\s+)?(?:डेटा|जानकारी)\s+का\s+(?:उपयोग|इस्तेमाल)",
    )),
    "purpose_stated": (("form", "consent"), _rx(
        rf"we\s+(?:collect|need|ask\s+for|use|are\s+collecting|will\s+use)\s+(?:this\s+|your\s+|the\s+following\s+)?(?:personal\s+)?{_DATA}\s+(?:only\s+)?(?:to|for|so\s+that|in\s+order\s+to)",
        rf"{_DATA}\s+(?:will|shall|would)\s+(?:only\s+)?be\s+(?:used|collected|processed)\s+(?:only\s+|solely\s+|strictly\s+)?(?:to|for)",
        r"we\s+(?:collect|are\s+collecting|ask\s+(?:you\s+)?for)\s+[^.\n]{1,80}?\s(?:to|so\s+that|in\s+order\s+to|because)\s+\w+",
        r"(?:is|are)\s+(?:being\s+)?collected\s+(?:only\s+|solely\s+)?(?:to|for)",
        r"purpose\s+of\s+(?:this\s+form|collecting|collection|data\s+collection|this\s+data)",
        r"(?:used|collected)\s+(?:only|solely|strictly)\s+for",
        r"for\s+the\s+purpose\s+of",
        r"(?:डेटा|जानकारी|विवरण)\s+(?:का|की)\s+(?:उपयोग|इस्तेमाल)\s+(?:केवल\s+)?[^।\n]{0,60}?के\s+लिए",
        r"(?:के\s+लिए|हेतु)\s+(?:एकत्र|एकत्रित|ली|लिया)\s+(?:की|किया|जा|जाती|जाता)",
        r"(?:इस\s+(?:फ़ॉर्म|फॉर्म)|डेटा\s+संग्रह)\s+का\s+उद्देश्य",
    )),
    "withdrawal_means": (("form", "help", "consent", "links"), _rx(
        r"withdraw(?:al\s+of)?\s+(?:your\s+|this\s+|my\s+)?consent",
        r"withdraw\s+(?:at\s+any\s+time|anytime)",
        r"(?:revoke|take\s+back|change)\s+(?:your\s+|my\s+)?consent",
        r"(?:unsubscribe|opt[\s-]?out)\s+(?:at\s+any\s+time|anytime)",
        r"सहमति[^।\n]{0,30}?(?:वापस|रद्द)",
    )),
    "rights_and_complaint_info": (("form", "help", "consent", "links"), _rx(
        r"right\s+to\s+(?:access|correct|correction|update|erase|erasure|delete|deletion|nominate)",
        rf"(?:request|ask\s+for|ask\s+us\s+to)\s+(?:access\s+to|a\s+copy\s+of|the\s+)?(?:correction|erasure|deletion|correct|erase|delete|update)\s+(?:of\s+)?(?:your\s+)?(?:personal\s+)?{_DATA}",
        rf"(?:access|correct|update|erase|delete)(?:\s*,\s*|\s+(?:or|and)\s+)(?:correct|update|erase|delete|access)\b[^.\n]{{0,30}}?{_DATA}",
        r"data\s+protection\s+board",
        r"complain(?:t)?\s+to\s+(?:the\s+)?(?:data\s+protection\s+)?board",
        r"डेटा\s+संरक्षण\s+बोर्ड",
        r"(?:सुधार|संशोधन|मिटाने|हटाने|पहुँच|पहुंच|सुधारने)[^।\n]{0,25}?अधिकार",
    )),
    "contact_person": (("form", "help", "links"), _rx(
        r"data\s+protection\s+officer", r"DPO",
        r"contact\s+person\s*[:\-–]\s*\S+",
        rf"(?:questions?|queries|query|doubts?|concerns?|clarifications?)[^\n]{{0,80}}?{_REACH}",
        rf"(?:contact|reach(?:\s+out\s+to)?|write\s+to|e-?mail|mail|call|whatsapp|message)(?:\s+(?:us|me|our\s+\w+(?:\s+\w+)?|the\s+\w+(?:\s+\w+)?|\w+(?:\s+\w+)?))?\s*(?:at|on|via|:|-)?\s*{_REACH}",
        rf"(?:संपर्क|सम्पर्क|प्रश्न|सवाल)[^\n।]{{0,80}}?{_REACH}",
        r"डेटा\s+संरक्षण\s+अधिकारी",
    )),
    "retention_or_deletion_date": (("form", "help", "consent"), _rx(
        rf"{_DATA}\s+(?:will|shall)\s+be\s+(?:\w+\s+){{0,2}}?{_KEEP_VERB}\b[^.\n]{{0,40}}?\b(?:until|till|for|after|within|by|on|before|at\s+the\s+end)",
        r"we\s+(?:will|shall)\s+(?:delete|erase|destroy|purge|remove|retain|keep|store)\b[^.\n]{0,50}?\b(?:until|till|after|within|by|before|at\s+the\s+end)",
        r"retention\s+period",
        r"(?:retained|kept|stored)\s+(?:only\s+)?(?:until|till)",
        r"(?:deleted|erased|destroyed|purged)\s+(?:automatically\s+)?(?:within|after|by|on|before)\s+(?:\d+|the\s+end|one|two|three|six|a)",
        rf"{_HI_DATA}[^।\n]{{0,60}}?(?:हटा|मिटा|नष्ट\s*कर)\s*(?:दिया|दी|दिए)\s+जा(?:एगा|एगी|एँगे|एंगे|एँगी|एंगी)",
        r"तक\s+(?:ही\s+)?(?:रखा|रखी|रखे|सुरक्षित\s+रखा|संग्रहीत\s+किया)\s+जा(?:एगा|एगी|एँगे|एंगे)",
    )),
    "audience_may_include_children": (("form", "help"), _rx(
        r"school(?:\s*(?:and|&|/|or)\s*(?:college|university|junior\s+college)s?)?\s+(?:students?|pupils|kids|children|going)",
        r"(?:college|university)s?\s*(?:and|&|/|or)\s*school\s+(?:students?|pupils)",
        r"school\s*children|schoolkids",
        rf"students?\s+(?:of|from|in|studying\s+in)\s+(?:classes?|grades?|std\.?|standards?)\s*{_CLASS_NUM}",
        rf"(?:classes?|grades?|std\.?|standards?)\s*{_CLASS_NUM}\s*(?:-|–|to|and)\s*{_CLASS_NUM}",
        r"(?:under|below|less\s+than)[\s-]*(?:the\s+age\s+of\s+)?(?:18|eighteen)",
        r"minors?", r"children", r"kids", r"teen(?:s|agers?)",
        r"parental\s+consent", r"(?:parent|guardian)(?:'s|’s|s)?\s+(?:consent|permission)",
        r"बच्च(?:े|ों|ा)", r"नाबालिग", r"18\s+वर्ष\s+से\s+कम",
        r"कक्षा\s*(?:[1-9]|1[0-2])\s*(?:-|–|से)\s*(?:[1-9]|1[0-2])",
        r"(?:स्कूल|विद्यालय)\s+(?:के\s+)?(?:छात्र|छात्रों|छात्राओं|विद्यार्थी|विद्यार्थियों)",
        r"(?:छात्र|छात्रों|छात्राओं|विद्यार्थी|विद्यार्थियों)[^।\n]{0,20}?(?:स्कूल|विद्यालय|कक्षा)",
    )),
    "marketing_or_tracking_optin": (("form", "help", "consent", "labels", "options"), _rx(
        r"(?:promotional|marketing|advertising)\s+(?:messages?|e-?mails?|sms|texts?|offers?|updates?|communications?|calls?|materials?|content|purposes?)",
        r"(?:receive|get|send\s+(?:me|you))\s+(?:\w+\s+){0,2}?(?:offers|promotions|deals|discounts|newsletters?)",
        r"personali[sz]ed\s+(?:ads|advertisements?|advertising|offers|recommendations|marketing)",
        r"targeted\s+(?:ads|advertisements?|advertising|marketing)",
        r"(?:track|tracking|monitor|monitoring)\s+(?:of\s+)?(?:your\s+|my\s+)?(?:activity|activities|behaviou?r|browsing|usage|location)",
        r"(?:analytics|advertising|marketing|tracking)\s+cookies", r"cookies\s+for\s+(?:analytics|advertising|tracking|marketing)",
        r"(?:share|sharing)\s+(?:my|your)\s+(?:data|details|information)\s+with\s+(?:our\s+)?(?:sponsors|partners)",
        r"updates\s+about\s+(?:future|upcoming|other)\s+(?:events|courses|offers|programmes|programs|products)",
        r"प्रचार(?:\s*(?:संदेश|सामग्री|ईमेल|एसएमएस))?", r"विज्ञापन", r"मार्केटिंग", r"ऑफ़र|ऑफर",
        r"(?:गतिविधि|व्यवहार)\s+(?:को\s+)?ट्रैक",
    )),
    "language_option": (("form", "help", "consent", "links"), _rx(
        rf"(?:available|read\s+(?:this|it))\s+(?:also\s+)?in\s+{_LANGS}",
        rf"{_LANGS}\s+(?:version|translation)",
        rf"in\s+{_LANGS}\s*(?:and|&|or|/)\s*{_LANGS}",
        r"(?:हिंदी|हिन्दी|अंग्रेज़ी|अंग्रेजी)\s+(?:संस्करण|अनुवाद)",
        r"(?:हिंदी|हिन्दी|अंग्रेज़ी|अंग्रेजी)\s+में\s+(?:भी\s+)?(?:उपलब्ध|पढ़ें|पढ़ें)",
    )),
    "grievance_info": (("form", "help", "consent", "links"), _rx(
        r"grievance\s+(?:officer|redress(?:al)?|mechanism|cell|committee|portal|form|e-?mail|contact)",
        r"grievances?\s+(?:can|may|should|will)\s+be\s+(?:sent|raised|submitted|addressed|emailed|filed)",
        r"(?:raise|file|submit|send)\s+(?:a\s+|your\s+)?grievances?",
        r"(?:respond|reply|resolve|address)(?:ed|s)?\s+(?:to\s+)?(?:\w+\s+){0,3}?within\s+\d+\s+(?:working\s+|business\s+)?days",
        r"शिकायत\s+(?:अधिकारी|निवारण|प्रकोष्ठ)",
        r"शिकायत[^।\n]{0,40}?\d+\s+दिनों?\s+(?:के\s+)?(?:भीतर|अंदर)",
    )),
}

_AGE_RANGE = re.compile(
    r"(?:aged?|ages|age\s+group|age\s+limit)\s*(?:of\s+|between\s+|from\s+)?(\d{1,2})\s*(?:-|–|to|and)\s*(\d{1,2})"
    r"|(\d{1,2})\s*(?:-|–|to)\s*(\d{1,2})\s*(?:years|yrs|वर्ष|साल)",
    re.IGNORECASE,
)
# Field labels are checked with a narrower list: "Number of children" on a job form is not a
# child audience, but "Are you under 18?" or "Parent's consent" is.
_CHILD_LABEL = _rx(
    r"(?:under|below|less\s+than)[\s-]*(?:the\s+age\s+of\s+)?(?:18|eighteen)",
    r"minors?", r"parental\s+consent", r"(?:parent|guardian)(?:'s|’s|s)?\s+(?:consent|permission)",
    rf"(?:classes?|grades?|std\.?|standards?)\s*{_CLASS_NUM}\s*(?:-|–|to|and)\s*{_CLASS_NUM}",
    r"नाबालिग", r"18\s+वर्ष\s+से\s+कम", r"कक्षा\s*(?:[1-9]|1[0-2])\s*(?:-|–|से)\s*(?:[1-9]|1[0-2])",
)
_CLASS_OPTION = re.compile(rf"^\s*(?:class|std\.?|standard|grade|कक्षा)\s*{_CLASS_NUM}\s*$", re.IGNORECASE)
_DEVANAGARI = re.compile(r"[\u0900-\u097F]")
_LATIN = re.compile(r"[A-Za-z]")
_SENTENCE_END = ".!?।\n"
_MAX_EVIDENCE = 160


def _evidence(text: str, start: int, end: int) -> str:
    """The match, or (if very short, e.g. "DPO") the surrounding sentence, capped at 160 chars."""
    snippet = text[start:end].strip()
    if len(normalise_text(snippet)) >= 8:
        return snippet
    left = max(text.rfind(c, 0, start) for c in _SENTENCE_END) + 1
    rights = [i for i in (text.find(c, end) for c in _SENTENCE_END) if i != -1]
    sentence = text[left:min(rights) if rights else len(text)].strip()
    if len(sentence) > _MAX_EVIDENCE:
        cut = sentence.rfind(" ", 0, _MAX_EVIDENCE)
        sentence = sentence[: cut if cut > 0 else _MAX_EVIDENCE]
        if snippet not in sentence:
            return snippet
    return sentence


def _search(pattern: re.Pattern[str], texts: Iterable[str]) -> str | None:
    for text in texts:
        m = pattern.search(text)
        if m:
            return _evidence(text, m.start(), m.end())
    return None


def _children_extra(t: _Texts) -> str | None:
    found = _search(_CHILD_LABEL, t.labels)
    if found:
        return found
    for text in (*t.form, *t.help, *t.labels):
        for m in _AGE_RANGE.finditer(text):
            low = m.group(1) or m.group(3)
            if low is not None and int(low) < 18:
                return _evidence(text, m.start(), m.end())
    hits = [o for o in t.options if _CLASS_OPTION.match(o)]
    if len(hits) >= 2:  # e.g. options "Class 6", "Class 7", ...
        return hits[0].strip()
    return None


def _bilingual(texts: Sequence[str]) -> str | None:
    """The form itself is written in both Devanagari and Latin script (e.g. "पिता का नाम / Father's name")."""
    joined = " ".join(texts)
    dev, lat = len(_DEVANAGARI.findall(joined)), len(_LATIN.findall(joined))
    if dev < 15 or lat < 15 or min(dev, lat) / (dev + lat) < 0.15:
        return None
    for text in texts:
        if _DEVANAGARI.search(text) and len(normalise_text(text)) >= 4:
            snippet = text.strip()
            if len(snippet) > _MAX_EVIDENCE:
                cut = snippet.rfind(" ", 0, _MAX_EVIDENCE)
                snippet = snippet[: cut if cut > 0 else _MAX_EVIDENCE]
            return snippet
    return None


def detect_signals(form: NormalisedForm) -> dict[str, tuple[bool, str | None]]:
    """(value, evidence quote) for every name in ALL_SIGNAL_NAMES."""
    t = _collect(form)
    out: dict[str, tuple[bool, str | None]] = {}
    for name in ALL_SIGNAL_NAMES:
        scopes, pattern = _SPECS[name]
        texts = [x for scope in scopes for x in getattr(t, scope)]
        found = _search(pattern, texts)
        if found is None and name == "audience_may_include_children":
            found = _children_extra(t)
        if found is None and name == "language_option":
            found = _bilingual([*t.form, *t.labels, *t.help, *t.options, *t.consent])
        out[name] = (found is not None, found)
    return out
