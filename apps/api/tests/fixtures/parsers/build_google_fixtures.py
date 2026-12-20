"""Regenerate the SYNTHETIC Google Forms fixture pages used by test_parsers_google_form.py.

    cd apps/api && .venv/bin/python tests/fixtures/parsers/build_google_fixtures.py

No third-party form HTML is committed. These pages reproduce the *structure* of a real public
viewform page (the ``FB_PUBLIC_LOAD_DATA_`` array layout observed on live forms in Dec 2026) with
sample content written for DPDP Lens. Item type codes: 0 short, 1 paragraph, 2 multiple choice,
3 dropdown, 4 checkboxes, 5 linear scale, 6 title/description, 7 grid, 8 section, 9 date, 10 time,
11 image, 12 video (layout assumed; not seen live), 13 file upload, 18 rating.
"""

from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[4]
_next_id = [1000]


def _id() -> int:
    _next_id[0] += 7
    return _next_id[0]


def item(title: str, gtype: int, *, help_text: str | None = None, required: bool = False,
         options: list[str] | None = None, other: bool = False, validation: list[Any] | None = None,
         rows: list[str] | None = None, scale_labels: list[str] | None = None) -> list[Any]:
    entry: list[Any] = [_id(), None, 1 if required else 0]
    if gtype in (2, 3, 4):
        opts: list[Any] = [[o, None, None, None, 0] for o in options or []]
        if other:
            opts.append(["", None, None, None, 1])
        entry = [entry[0], opts, entry[2], None, None, None, None, None, 0]
    elif gtype in (5, 18):
        entry = [entry[0], [[o] for o in options or []], entry[2], scale_labels or ["", ""]]
    elif gtype == 9:
        entry = [entry[0], None, entry[2], None, None, None, None, [0, 1]]
    elif gtype == 10:
        entry = [entry[0], None, entry[2], None, None, None, [0]]
    elif gtype == 13:
        entry = [entry[0], None, entry[2], None, None, None, None, None, None, None,
                 ["sample-folder-id", [0], 1, "10485760"]]
    elif validation is not None:
        entry = [entry[0], None, entry[2], None, [validation]]
    entries = [entry]
    if gtype == 7:
        entries = [[_id(), [[o] for o in options or []], 1 if required else 0, [r]] for r in rows or []]
    tail: list[Any] = [None] * 6 + [[None, html.escape(title)]]
    if help_text:
        tail.append([None, html.escape(help_text)])
    return [_id(), title, help_text, gtype, entries, *tail]


def block(title: str, gtype: int, text: str | None = None) -> list[Any]:
    if gtype == 11:
        return [_id(), title, None, 11, None, None, ["sample-image-id", 0, [740, 523, 0]], None, None, None,
                None, [None, html.escape(title)]]
    if gtype == 12:
        return [_id(), title, text, 12, None, None, ["sample-video-id", [320, 180, 0]]]
    return [_id(), title, text, gtype, None, -2 if gtype == 8 else None, None, None, None, None, None,
            [None, html.escape(title)]]


def page(title: str, description: str, items: list[list[Any]], *, email_mode: int = 1,
         description_html: str | None = None, form_id: str = "e/1FAIpQLSc_SAMPLE_FORM_ID_0001") -> str:
    settings = [None, None, None, 2, None, None, email_mode]
    root: list[Any] = [description, items, ["Your response has been recorded.", 1, 0, 1, 0], None, None,
                       None, None, None, title, 76, settings] + [None] * 13
    root += [[None, description_html or html.escape(description)], [None, html.escape(title)]]
    data = [None, root, "/forms", title, None, None, None, "", None, 0, 0, None, "", 0, form_id, 0, "[]", 0, 1, 1]
    email_box = ""
    if email_mode == 3:
        email_box = '<input type="email" aria-label="Your email" required>'
    elif email_mode == 2:
        email_box = '<div aria-label="Record my email address with my response" role="checkbox"></div>'
    blob = json.dumps(data, ensure_ascii=False)
    return (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>{html.escape(title)}</title>'
            f'<meta property="og:title" content="{html.escape(title)}"></head><body>'
            f'<!-- SYNTHETIC fixture for DPDP Lens tests: sample content, not a real form. -->'
            f'<div class="freebirdFormviewerViewFormCard">{email_box}</div>'
            f'<script type="text/javascript" nonce="sample">var FB_PUBLIC_LOAD_DATA_ = {blob};\n</script>'
            f'</body></html>')


def fest_page() -> str:
    fixture = json.loads((REPO / "fixtures" / "fest_registration_form.json").read_text())["form"]
    items = []
    for f in fixture["fields"]:
        kw: dict[str, Any] = {"help_text": f["help_text"] or None, "required": f["required"],
                              "options": f["options"]}
        gtype = {"short_text": 0, "email": 0, "phone": 0, "date": 9, "checkbox": 4, "dropdown": 3}[f["input_type"]]
        if f["input_type"] == "email":
            kw["validation"] = [2, 102, None, "Please enter a valid email address"]
        if f["input_type"] == "phone":
            kw["validation"] = [1, 10]
        items.append(item(f["label"], gtype, **kw))
    return page(fixture["title"], fixture["description_text"], items, form_id="e/1FAIpQLSc_SAMPLE_FEST_2026")


def hindi_page() -> str:
    items = [
        item("पूरा नाम", 0, required=True),
        item("मोबाइल नंबर", 0, required=True, help_text="10 अंकों का नंबर"),
        item("जन्म तिथि", 9, required=True),
        item("लिंग", 2, options=["महिला", "पुरुष", "अन्य"]),
        block("सहमति", 8, "हम आपका नाम और मोबाइल नंबर केवल कार्यशाला पंजीकरण के लिए उपयोग करेंगे।"),
        item("क्या आप ऊपर दी गई जानकारी से सहमत हैं?", 4, required=True, options=["मैं सहमत हूँ"]),
    ]
    desc = ("यह एक नमूना (sample) पंजीकरण फ़ॉर्म है। गोपनीयता सूचना: https://example.org/hi/privacy")
    return page("कार्यशाला पंजीकरण फ़ॉर्म (नमूना)", desc, items, email_mode=3,
                form_id="e/1FAIpQLSc_SAMPLE_HINDI_0002")


def all_types_page() -> str:
    items = [
        item("Your name", 0, required=True),
        item("Tell us about yourself", 1),
        item("Which track?", 2, options=["Web", "AI"], other=True, required=True),
        item("Hostel block", 3, options=["A", "B"]),
        item("Workshops", 4, options=["Git", "Docker"]),
        item("Rate the venue", 5, options=["1", "2", "3", "4", "5"], scale_labels=["Poor", "Great"]),
        block("About this form", 6, "Sample form covering every question type."),
        item("Session ratings", 7, options=["Good", "Okay", "Bad"], rows=["Day 1", "Day 2"], required=True),
        block("Part 2", 8, "Logistics"),
        item("Arrival date", 9),
        item("Arrival time", 10),
        block("Campus map", 11),
        block("Welcome video", 12, "Watch before you arrive"),
        item("Upload your ID card", 13, required=True),
        item("Overall rating", 18, options=["1", "2", "3", "4", "5"]),
        item("Roll number", 0, validation=[1, 7]),
        item("I agree to the event rules and consent to photographs", 4, options=["I agree"], required=True),
        item("Pick one", 2, options=["Yes, I agree", "No"]),
    ]
    desc_html = ('Sample form. Read our <a href="https://example.org/privacy-notice">privacy notice</a>. '
                 'Questions? <a href="mailto:dpo@example.org">Email the DPO</a>.')
    return page("All question types (sample)", "Sample form. Read our privacy notice. Questions? Email the DPO.",
                items, email_mode=2, description_html=desc_html, form_id="e/1FAIpQLSc_SAMPLE_TYPES_0003")


CLOSED = """<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>Sample Feedback Form</title>
<meta property="og:title" content="Sample Feedback Form"></head><body>
<!-- SYNTHETIC fixture: mimics Google's 'closedform' page. Sample content. -->
<div class="RH5hzf RLS9Fe"><div class="idZHHb"><div>Sample Feedback Form</div>
<div class="UatU5d">The form Sample Feedback Form is no longer accepting responses.<br>
Try contacting the owner of the form if you think this is a mistake.</div></div></div>
</body></html>"""

SIGNIN = """<!DOCTYPE html><html><head><meta charset="utf-8"></head><body>
<!-- SYNTHETIC fixture: mimics the sign-in interstitial Google shows (HTTP 401) for forms that need sign-in. -->
<div class="document-root show-login-page"><div class="login"><div class="title-text">Sign in to your Google Account</div>
<div class="subtitle-text">You must sign in to access this content</div>
<a class="button primary-button" href="https://accounts.google.com/ServiceLogin?continue=https://docs.google.com/forms/d/SAMPLE/viewform">Sign in</a>
</div></div></body></html>"""


def main() -> None:
    out = {
        "gf_fest_registration.html": fest_page(),
        "gf_hindi_form.html": hindi_page(),
        "gf_all_types.html": all_types_page(),
        "gf_closed.html": CLOSED,
        "gf_signin.html": SIGNIN,
    }
    for name, content in out.items():
        (HERE / name).write_text(content, encoding="utf-8")
        print("wrote", name)


if __name__ == "__main__":
    main()
