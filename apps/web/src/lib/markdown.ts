/**
 * A deliberately tiny Markdown subset for notices: # / ## / ### headings, paragraphs,
 * "- " and "1. " lists, **bold**, *emphasis*, [text](url) and [text](<url>) links, --- rules,
 * and CommonMark backslash escapes ("\-", "\(", "\*" ...), which the API's notice builder
 * uses for every slot value. An escaped character is always literal text, never syntax.
 *
 * The output is a plain data tree that NoticeMarkdown turns into React elements. Nothing is
 * ever interpreted as HTML: "<script>" stays literal text. Links survive only when their URL
 * is absolute http, https or mailto (see safeHref); otherwise only the link text is kept.
 */
import { safeHref } from './safeUrl';

export type Inline =
  | { type: 'text'; text: string }
  | { type: 'strong'; children: Inline[] }
  | { type: 'em'; children: Inline[] }
  | { type: 'link'; href: string; children: Inline[] };

export type Block =
  | { type: 'heading'; level: 1 | 2 | 3; children: Inline[] }
  | { type: 'paragraph'; children: Inline[] }
  | { type: 'list'; ordered: boolean; items: Inline[][] }
  | { type: 'rule' };

const MAX_INPUT = 100_000;
const MAX_DEPTH = 4;

// Leftmost match wins; an escape is tried first, and at the same position "**" before "*".
// Groups: 1 escaped char, 2 strong, 3 em, 4 link text, 5 <url> target, 6 bare url target.
// Bare link URLs may contain one level of balanced parentheses, e.g. https://x.org/a_(b).
const INLINE_RE =
  /\\([!-/:-@[-`{-~])|\*\*(.+?)\*\*|\*(?![\s*])(.+?)\*|\[((?:\\.|[^\]\\\n])+)\]\((?:<([^<>\s]+)>|((?:[^()\s]|\([^()\s]*\))+))\)/;

function pushText(out: Inline[], text: string): void {
  if (!text) return;
  const last = out[out.length - 1];
  if (last && last.type === 'text') last.text += text;
  else out.push({ type: 'text', text });
}

export function parseInline(text: string, depth = 0): Inline[] {
  const out: Inline[] = [];
  let rest = text;
  while (rest.length > 0) {
    const m = depth < MAX_DEPTH ? INLINE_RE.exec(rest) : null;
    if (!m) {
      pushText(out, rest);
      break;
    }
    pushText(out, rest.slice(0, m.index));
    if (m[1] !== undefined) {
      pushText(out, m[1]);
    } else if (m[2] !== undefined) {
      out.push({ type: 'strong', children: parseInline(m[2], depth + 1) });
    } else if (m[3] !== undefined) {
      out.push({ type: 'em', children: parseInline(m[3], depth + 1) });
    } else {
      const children = parseInline(m[4], depth + 1);
      const href = safeHref(m[5] ?? m[6]);
      if (href) out.push({ type: 'link', href, children });
      else
        for (const child of children) {
          if (child.type === 'text') pushText(out, child.text);
          else out.push(child);
        }
    }
    rest = rest.slice(m.index + m[0].length);
  }
  return out;
}

const HEADING_RE = /^(#{1,6})\s+(.*?)\s*#*\s*$/;
const BULLET_RE = /^\s*[-+*]\s+(.*)$/;
const ORDERED_RE = /^\s*\d{1,3}[.)]\s+(.*)$/;
const RULE_RE = /^\s*(-{3,}|\*{3,}|_{3,})\s*$/;

export function parseMarkdown(source: string): Block[] {
  const lines = source.slice(0, MAX_INPUT).replace(/\r\n?/g, '\n').split('\n');
  const blocks: Block[] = [];
  let para: string[] = [];
  let list: { ordered: boolean; items: string[] } | null = null;

  const flushPara = () => {
    if (para.length) blocks.push({ type: 'paragraph', children: parseInline(para.join(' ')) });
    para = [];
  };
  const flushList = () => {
    if (list) {
      blocks.push({
        type: 'list',
        ordered: list.ordered,
        items: list.items.map((i) => parseInline(i)),
      });
    }
    list = null;
  };

  for (const raw of lines) {
    const line = raw.replace(/\t/g, '    ');
    if (!line.trim()) {
      flushPara();
      flushList();
      continue;
    }
    if (RULE_RE.test(line)) {
      flushPara();
      flushList();
      blocks.push({ type: 'rule' });
      continue;
    }
    const heading = HEADING_RE.exec(line);
    if (heading) {
      flushPara();
      flushList();
      const level = Math.min(heading[1].length, 3) as 1 | 2 | 3;
      blocks.push({ type: 'heading', level, children: parseInline(heading[2]) });
      continue;
    }
    const bullet = BULLET_RE.exec(line);
    const ordered = bullet ? null : ORDERED_RE.exec(line);
    const item = bullet ?? ordered;
    if (item) {
      flushPara();
      const isOrdered = Boolean(ordered);
      if (!list || list.ordered !== isOrdered) {
        flushList();
        list = { ordered: isOrdered, items: [] };
      }
      list.items.push(item[1]);
      continue;
    }
    if (list && /^\s{2,}\S/.test(line)) {
      // Indented continuation of the previous list item.
      list.items[list.items.length - 1] += ` ${line.trim()}`;
      continue;
    }
    flushList();
    para.push(line.trim());
  }
  flushPara();
  flushList();
  return blocks;
}
