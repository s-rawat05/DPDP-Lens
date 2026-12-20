"""DOM helpers for the website form extractor: labels, visibility, text without control content."""

from __future__ import annotations

import re

from bs4 import BeautifulSoup, NavigableString, Tag
from bs4.element import PreformattedString

from app.parsers._text import one_line

NON_TEXT_TAGS = {"script", "style", "noscript", "template", "select", "option", "optgroup", "textarea",
                 "button", "svg", "iframe", "object"}
CONTROL_TAGS = ("input", "select", "textarea")
HEADINGS = ["h1", "h2", "h3", "h4", "h5", "h6"]
_HIDDEN_STYLE = re.compile(r"display\s*:\s*none|visibility\s*:\s*hidden", re.I)
_PUA = re.compile("[\ue000-\uf8ff]")  # icon-font glyphs
_HIDDEN_CLASS = {"hidden", "d-none", "is-hidden", "visually-hidden-honeypot", "hide"}


def attr_of(el: Tag, name: str) -> str:
    """An attribute as plain text ("" when missing; multi-valued attributes such as class are joined)."""
    value = el.get(name)
    if value is None:
        return ""
    return " ".join(str(v) for v in value) if isinstance(value, list) else str(value)


def text_of(el: Tag | None, exclude: Tag | None = None) -> str:
    """Visible text of ``el`` without option lists, scripts or a nested control's content."""
    if el is None:
        return ""
    parts: list[str] = []
    for s in el.descendants:
        if not isinstance(s, NavigableString) or isinstance(s, PreformattedString):
            continue
        parents = [p for p in s.parents if p is not None]
        stop = False
        for p in parents:
            if p is el:
                break
            if p.name in NON_TEXT_TAGS or p is exclude or is_hidden(p):
                stop = True
                break
        if not stop:
            parts.append(str(s))
    return one_line(_PUA.sub("", " ".join(parts)))


def is_hidden(el: Tag) -> bool:
    if el.has_attr("hidden") or attr_of(el, "aria-hidden") == "true" or attr_of(el, "data-dpdp-hidden") == "1":
        return True
    if _HIDDEN_STYLE.search(attr_of(el, "style")):
        return True
    return any(c in _HIDDEN_CLASS for c in attr_of(el, "class").split())


def hidden_in(el: Tag, stop: Tag | None) -> bool:
    """True if ``el`` or an ancestor (up to ``stop``) is hidden."""
    node: Tag | None = el
    while node is not None and node is not stop and node.name != "[document]":
        if is_hidden(node):
            return True
        node = node.parent
    return False


def by_ids(soup: BeautifulSoup, ids: str | None) -> list[Tag]:
    out: list[Tag] = []
    for i in (ids or "").split():
        el = soup.find(id=i)
        if isinstance(el, Tag):
            out.append(el)
    return out


def humanise(name: str) -> str:
    name = re.sub(r"\[\]$", "", name or "")
    name = re.sub(r".*\[([^\]]+)\]$", r"\1", name)  # contact[email] -> email
    words = re.sub(r"([a-z])([A-Z])", r"\1 \2", name).replace("_", " ").replace("-", " ").split()
    text = " ".join(words).strip()
    return text[:1].upper() + text[1:].lower() if text else ""


def own_label(ctrl: Tag, soup: BeautifulSoup, labels_for: dict[str, Tag]) -> tuple[str, str]:
    """Label text by precedence: <label for>, wrapping <label>, aria-label, aria-labelledby,
    placeholder, title, name. Returns (text, source)."""
    cid = attr_of(ctrl, "id")
    if cid and cid in labels_for:
        t = text_of(labels_for[cid], exclude=ctrl)
        if t:
            return t, "label_for"
    wrap = ctrl.find_parent("label")
    if wrap is not None:
        t = text_of(wrap, exclude=ctrl)
        if t:
            return t, "label_wrap"
    if one_line(attr_of(ctrl, "aria-label")):
        return one_line(attr_of(ctrl, "aria-label")), "aria_label"
    t = one_line(" ".join(text_of(e) for e in by_ids(soup, attr_of(ctrl, "aria-labelledby"))))
    if t:
        return t, "aria_labelledby"
    for attr in ("placeholder", "title"):
        if one_line(attr_of(ctrl, attr)):
            return one_line(attr_of(ctrl, attr)), attr
    name = humanise(attr_of(ctrl, "name"))
    return (name, "name") if name else ("", "")


def help_for(ctrl: Tag, soup: BeautifulSoup, used: str) -> str:
    parts = [text_of(e) for e in by_ids(soup, attr_of(ctrl, "aria-describedby"))]
    for attr in ("placeholder", "title"):
        if used != attr and one_line(attr_of(ctrl, attr)):
            parts.append(one_line(attr_of(ctrl, attr)))
    return " ".join(p for p in dict.fromkeys(parts) if p)


def group_label(first: Tag, container: Tag, soup: BeautifulSoup,
                member_labels: set[Tag]) -> tuple[str, Tag | None]:
    """Question text (and its element) for a radio/checkbox group: fieldset legend, ARIA group,
    or the nearest preceding short text that is not one of the options."""
    for anc in first.parents:
        if anc is container or anc is None:
            break
        if anc.name == "fieldset":
            legend = anc.find("legend")
            if legend is not None and text_of(legend):
                return text_of(legend), legend
        if attr_of(anc, "role") in ("radiogroup", "group"):
            refs = by_ids(soup, attr_of(anc, "aria-labelledby"))
            t = one_line(attr_of(anc, "aria-label")) or one_line(" ".join(text_of(e) for e in refs))
            if t:
                return t, (refs[0] if refs else None)
    ancestors = set(id(p) for p in first.parents)
    for cand in first.find_all_previous(["label", "legend", "p", "span", "div", "strong", "b", *HEADINGS],
                                        limit=40):
        if id(cand) in ancestors or cand in member_labels:
            continue
        if cand.find(CONTROL_TAGS) is not None or cand.find_parent("label") in member_labels:
            continue
        if not any(p is container for p in cand.parents):
            break
        if cand.name == "label" and attr_of(cand, "for"):
            break  # belongs to another control: the group has no visible question text
        t = text_of(cand)
        if t and len(t) <= 200:
            return t, cand
    return "", None


def _inside(node: Tag, anc: Tag) -> bool:
    return any(p is anc for p in node.parents)


def cluster_loose(ctrls: list[Tag], max_merge: int = 15) -> list[tuple[Tag, list[Tag]]]:
    """Group controls that are not inside a <form>: each control joins the lowest ancestor that holds
    another loose control; nested small groups are merged (a card whose rows each hold one field)."""
    groups: dict[int, tuple[Tag, list[Tag]]] = {}
    for c in ctrls:
        for anc in c.parents:
            if anc is None or anc.name in ("body", "html", "[document]"):
                break
            if any(o is not c and _inside(o, anc) for o in ctrls):
                groups.setdefault(id(anc), (anc, []))[1].append(c)
                break
    roots = sorted(groups.values(), key=lambda g: len(list(g[0].parents)))  # outermost first
    merged: list[tuple[Tag, list[Tag]]] = []
    for root, members in roots:
        outer = next((m for m in merged if _inside(root, m[0])
                      and sum(1 for c in ctrls if _inside(c, m[0])) <= max_merge), None)
        if outer is not None:
            outer[1].extend(members)
        else:
            merged.append((root, list(members)))
    for _, members in merged:  # keep document order
        members.sort(key=lambda c: ctrls.index(c))
    return merged
