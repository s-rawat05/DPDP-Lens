"""Extract every user-facing <form> on a web page into a NormalisedForm (pure: no browser, no network)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup, Tag
from bs4.element import PreformattedString

from app.parsers._html_labels import (
    CONTROL_TAGS,
    HEADINGS,
    NON_TEXT_TAGS,
    attr_of,
    by_ids,
    cluster_loose,
    group_label,
    help_for,
    humanise,
    is_hidden,
    own_label,
    text_of,
)
from app.parsers._text import (
    PRIVACY_LINK_RE,
    clean,
    dedupe_links,
    looks_like_consent,
    one_line,
    refine_text_type,
)
from app.schemas.form import FormField, FormLink, InputType, NormalisedForm, SourceType

SKIP_TYPES = {"hidden", "submit", "button", "reset", "image"}
TYPE_MAP = {
    "email": InputType.email, "tel": InputType.phone, "number": InputType.number, "range": InputType.scale,
    "date": InputType.date, "datetime-local": InputType.date, "month": InputType.date, "week": InputType.date,
    "time": InputType.other, "file": InputType.file_upload, "password": InputType.other,
    "color": InputType.other,
}
_TOKEN_NAME = re.compile(r"csrf|xsrf|authenticity_token|requestverificationtoken|^_token$|nonce|"
                         r"recaptcha|captcha|turnstile|^_wp", re.I)
_HONEYPOT = re.compile(r"honey|hpot|(^|[_-])hp([_-]|$)|bot[_-]?field|leave[_ -]?(this[_ -]?)?(blank|empty)|"
                       r"do[_-]?not[_-]?fill|^fax_only$", re.I)
_SEARCH_NAMES = {"q", "s", "search", "query", "keyword", "keywords", "term"}
_SEARCHY = re.compile(r"\b(search|filter|find)\b|खोज", re.I)


@dataclass
class _Draft:
    label: str
    input_type: InputType
    required: bool = False
    help_text: str = ""
    options: list[str] = field(default_factory=list)
    consent: bool = False
    prechecked: bool = False
    used: set[int] = field(default_factory=set)  # ids of label tags consumed (excluded from description)


def _abs(href: str, base: str) -> str | None:
    href = (href or "").strip()
    if not href or href.startswith("#"):
        return None
    url = urljoin(base, href)
    scheme = urlsplit(url).scheme.lower()
    return url if scheme in ("http", "https", "mailto", "tel") else None


def _is_noise(ctrl: Tag, form: Tag) -> bool:
    ident = " ".join(attr_of(ctrl, a) for a in ("name", "id"))
    ident += " " + attr_of(ctrl, "class")
    if _TOKEN_NAME.search(attr_of(ctrl, "name")) or _HONEYPOT.search(ident):
        return True
    if attr_of(ctrl, "type").lower() in ("checkbox", "radio"):
        return False  # custom-styled boxes are often visually hidden; keep them
    if attr_of(ctrl, "tabindex") == "-1" and attr_of(ctrl, "autocomplete") == "off":
        return True
    # A hidden control, or a hidden wrapper around just this one control, is a honeypot. Hidden
    # containers holding several controls are usually later steps of a multi-step form: keep them.
    node: Tag | None = ctrl
    while node is not None and node is not form and node.name != "[document]":
        if is_hidden(node):
            return node is ctrl or len(node.find_all(CONTROL_TAGS)) == 1
        node = node.parent
    return False


def _required(ctrl: Tag, label: str) -> bool:
    return ctrl.has_attr("required") or attr_of(ctrl, "aria-required") == "true" or label.rstrip().endswith("*")


def _strip_star(label: str) -> str:
    """Drop a trailing required-marker and colon: "Full name *" / "Phone:" -> "Full name" / "Phone"."""
    return one_line(re.sub(r"[\s*:：]+$", "", label))


def _text_control(ctrl: Tag, soup: BeautifulSoup, labels_for: dict[str, Tag]) -> _Draft:
    raw, source = own_label(ctrl, soup, labels_for)
    if ctrl.name == "textarea":
        itype = InputType.long_text
    elif ctrl.name == "select":
        itype = InputType.checkbox if ctrl.has_attr("multiple") else InputType.dropdown
    else:
        t = (attr_of(ctrl, "type") or "text").lower()
        itype = TYPE_MAP.get(t, InputType.short_text)
        auto = attr_of(ctrl, "autocomplete").lower()
        if itype == InputType.short_text:
            if "email" in auto:
                itype = InputType.email
            elif auto.startswith("tel") or " tel" in auto:
                itype = InputType.phone
            elif auto.startswith("bday"):
                itype = InputType.date
    label = _strip_star(raw)
    draft = _Draft(label=label, input_type=refine_text_type(label, itype), required=_required(ctrl, raw),
                   help_text=help_for(ctrl, soup, source))
    if ctrl.name == "select":
        opts = ctrl.find_all("option")
        for i, o in enumerate(opts):
            text = one_line(o.get_text(" "))
            if not text or (i == 0 and not attr_of(o, "value").strip()):
                continue  # "Select..." placeholder
            draft.options.append(text)
    return draft


def _group(members: list[Tag], container: Tag, soup: BeautifulSoup, labels_for: dict[str, Tag]) -> _Draft:
    first = members[0]
    kind = attr_of(first, "type").lower()
    option_labels: list[str] = []
    label_tags: set[Tag] = set()
    checked_consent = False
    for m in members:
        text, _ = own_label(m, soup, labels_for)
        text = _strip_star(text) or one_line(attr_of(m, "value"))
        option_labels.append(text)
        if attr_of(m, "id") in labels_for:
            label_tags.add(labels_for[attr_of(m, "id")])
        wrap = m.find_parent("label")
        if wrap is not None:
            label_tags.add(wrap)
        if m.has_attr("checked") and looks_like_consent(text):
            checked_consent = True
    required = any(_required(m, "") for m in members)
    question_el: Tag | None = None
    if len(members) == 1:
        question, question_el = group_label(first, container, soup, label_tags) if kind == "radio" else ("", None)
        label = option_labels[0] or question or humanise(attr_of(first, "name")) or "Checkbox"
        options = [option_labels[0]] if kind == "radio" and question else []
        label = question or label
    else:
        question, question_el = group_label(first, container, soup, label_tags)
        label = question or humanise(attr_of(first, "name"))
        options = [o for o in option_labels if o]
    if label.endswith("*"):
        required = True
    label = _strip_star(label) or "Choose an option"
    consent = looks_like_consent(label, *options)
    prechecked = checked_consent or (consent and looks_like_consent(label) and any(
        m.has_attr("checked") for m in members) and kind == "checkbox")
    draft = _Draft(label=label, input_type=InputType.checkbox if kind == "checkbox" else InputType.choice,
                   required=required, options=options, consent=consent, prechecked=prechecked)
    draft.used = {id(t) for t in label_tags} | ({id(question_el)} if question_el is not None else set())
    return draft


def _controls(container: Tag, soup: BeautifulSoup, is_form: bool) -> list[Tag]:
    if is_form:
        ctrls = [c for c in container.find_all(CONTROL_TAGS) if not attr_of(c, "form") or attr_of(c, "form") == attr_of(container, "id")]
        if attr_of(container, "id"):
            ctrls += [c for c in soup.find_all(CONTROL_TAGS, attrs={"form": container["id"]}) if c not in ctrls]
    else:
        ctrls = [c for c in container.find_all(CONTROL_TAGS) if c.find_parent("form") is None]
    out = []
    for c in ctrls:
        if c.name == "input" and (attr_of(c, "type") or "text").lower() in SKIP_TYPES:
            continue
        if c.has_attr("disabled") and c.name == "input" and attr_of(c, "type") in ("", "text"):
            continue
        if not _is_noise(c, container):
            out.append(c)
    return out


def _drafts(container: Tag, soup: BeautifulSoup, ctrls: list[Tag], labels_for: dict[str, Tag]) -> list[_Draft]:
    drafts: list[_Draft] = []
    groups: dict[str, list[Tag]] = {}
    order: list[tuple[str, Tag | str]] = []
    for c in ctrls:
        kind = attr_of(c, "type").lower() if c.name == "input" else ""
        if kind in ("radio", "checkbox") and attr_of(c, "name"):
            key = f"{kind}:{c['name']}"
            if key not in groups:
                groups[key] = []
                order.append(("group", key))
            groups[key].append(c)
        elif kind in ("radio", "checkbox"):
            order.append(("single", c))
        else:
            order.append(("ctrl", c))
    for what, ref in order:
        if what == "group":
            drafts.append(_group(groups[str(ref)], container, soup, labels_for))
        elif what == "single" and isinstance(ref, Tag):
            drafts.append(_group([ref], container, soup, labels_for))
        elif isinstance(ref, Tag):
            drafts.append(_text_control(ref, soup, labels_for))
    return [d for d in drafts if d.label]


def _is_search(container: Tag, ctrls: list[Tag]) -> bool:
    if attr_of(container, "role") == "search":
        return True
    kinds = [attr_of(c, "type").lower() for c in ctrls]
    names = [attr_of(c, "name").lower() for c in ctrls]
    return all(k == "search" for k in kinds) or (len(ctrls) == 1 and names[0] in _SEARCH_NAMES)


_BLOCK_TAGS = {"p", "div", "li", "td", "th", "dd", "dt", "section", "article", "header", "footer",
               "fieldset", "blockquote", "pre", "tr", "ul", "ol", *HEADINGS}


def _description(container: Tag, skip_ids: set[int], title_el: Tag | None) -> str:
    """Visible text inside the container that is not a label, legend, option, control or the title."""
    blocks: dict[int, list[str]] = {}
    for s in container.find_all(string=True):
        if isinstance(s, PreformattedString) or not s.strip():
            continue
        block: Tag | None = None
        skip = False
        for p in s.parents:
            if p is None:
                break
            if (p.name in NON_TEXT_TAGS or p.name in ("label", "legend") or id(p) in skip_ids
                    or p is title_el or is_hidden(p)):
                skip = True
                break
            if block is None and p.name in _BLOCK_TAGS:
                block = p
            if p is container:
                break
        if not skip:
            blocks.setdefault(id(block or container), []).append(str(s))
    lines = [one_line("".join(parts)) for parts in blocks.values()]
    return clean("\n".join(dict.fromkeys(line for line in lines if line)))


def _preceding(form: Tag) -> tuple[Tag | None, str]:
    heading, para = None, ""
    for el in form.find_all_previous(["p", *HEADINGS, "form"], limit=8):
        if el.name == "form" or el.find_parent("form") is not None:
            break
        if el.name == "p" and not para and not heading:
            para = text_of(el)
        elif el.name in HEADINGS and heading is None:
            heading = el
            break
    return heading, para


def _page_links(soup: BeautifulSoup, base: str) -> list[FormLink]:
    out = []
    for a in soup.find_all("a", href=True):
        href = _abs(str(a["href"]), base)
        text = text_of(a) or one_line(attr_of(a, "aria-label")) or one_line(attr_of(a, "title"))
        if href and (PRIVACY_LINK_RE.search(text) or PRIVACY_LINK_RE.search(urlsplit(href).path)
                     or href.startswith("mailto:")):
            out.append(FormLink(text=text or href, href=href))
    return out


def privacy_links(html: str, page_url: str) -> list[FormLink]:
    """Links on a page that look like a privacy notice, contact or grievance page (EN + HI)."""
    return dedupe_links(_page_links(BeautifulSoup(html or "", "lxml"), page_url))


def _build(container: Tag, ctrls: list[Tag], soup: BeautifulSoup, page_url: str, is_form: bool,
           labels_for: dict[str, Tag], page_links: list[FormLink]) -> NormalisedForm | None:
    if not ctrls or _is_search(container, ctrls):
        return None
    drafts = _drafts(container, soup, ctrls, labels_for)
    searchy = sum(1 for d in drafts if _SEARCHY.search(d.label))
    if not drafts or searchy == len(drafts) or (not is_form and searchy * 2 >= len(drafts)):
        return None  # site search / filter boxes, not data collection
    used = set().union(*(d.used for d in drafts)) | {id(t) for t in labels_for.values()}
    for c in ctrls:  # aria-labelledby / aria-describedby targets are label or help text, not description
        used |= {id(e) for e in by_ids(soup, attr_of(c, 'aria-labelledby') + ' ' + attr_of(c, 'aria-describedby'))}
    inner_heading = container.find(HEADINGS)
    heading, para = _preceding(container)
    aria_title = one_line(attr_of(container, "aria-label")) or one_line(" ".join(
        text_of(e) for e in by_ids(soup, attr_of(container, "aria-labelledby"))))
    page_title = one_line(soup.title.get_text(" ")) if soup.title else ""
    title = (aria_title or text_of(inner_heading) or text_of(heading) or page_title or "Website form")[:300]
    desc_parts = [para, _description(container, used, inner_heading)]
    if heading is not None and text_of(heading) != title:
        desc_parts.insert(0, text_of(heading))
    links = [FormLink(text=text_of(a) or str(a["href"]), href=h) for a in container.find_all("a", href=True)
             if (h := _abs(str(a["href"]), page_url))]
    fields = [FormField(field_id=f"f{i + 1}", position=i, label=d.label[:500], help_text=d.help_text[:1000],
                        input_type=d.input_type, required=d.required, options=d.options[:200],
                        is_consent_control=d.consent, prechecked=d.prechecked)
              for i, d in enumerate(drafts)]
    return NormalisedForm(source_type=SourceType.website, source_url=page_url, title=title,
                          description_text=clean("\n".join(p for p in desc_parts if p)), fields=fields,
                          links=dedupe_links(links + page_links)).with_hash()


def extract_forms_from_html(html: str, page_url: str) -> list[NormalisedForm]:
    """One NormalisedForm per <form> with at least one user-facing field, plus clusters of loose
    controls (single-page apps that do not use a <form> tag)."""
    soup = BeautifulSoup(html or "", "lxml")
    for junk in soup(["script", "style", "noscript", "template"]):
        junk.decompose()
    labels_for: dict[str, Tag] = {}
    for lb in soup.find_all("label", attrs={"for": True}):
        labels_for.setdefault(str(lb["for"]), lb)  # browsers use the first label pointing at an id
    page_links = _page_links(soup, page_url)
    out: list[NormalisedForm] = []
    for form in soup.find_all("form"):
        if form.find_parent("form") is None:
            built = _build(form, _controls(form, soup, True), soup, page_url, True, labels_for, page_links)
            if built is not None:
                out.append(built)
    body = soup.body or soup
    if isinstance(body, Tag):
        for root, members in cluster_loose(_controls(body, soup, False)):
            built = _build(root, members, soup, page_url, False, labels_for, page_links)
            if built is not None and len(built.fields) >= 2:
                out.append(built)
    return out
