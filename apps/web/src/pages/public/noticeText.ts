/**
 * Adapts notice Markdown from the API to the shared NoticeMarkdown subset.
 *
 * The notice builder escapes every slot value the CommonMark way ("\-", "\(", "\[") and writes
 * links as [text](<url>). The shared parser knows neither, so this turns escapes back into the
 * literal characters without letting them become Markdown syntax, and unwraps <url> targets.
 * Nothing here produces HTML; NoticeMarkdown still renders React elements only.
 */

const WJ = '\u2060'; // word joiner: invisible, stops a character from starting Markdown syntax
const ESCAPE_RE = /\\([!-/:-@[-`{-~])/g;
const ANGLE_LINK_RE = /\]\(<([^<>\s]+)>\)/g;
const ESCAPED_BLOCK_START_RE = /^(\s*)(?=\\[#>+*-]|\d{1,3}\\[.)])/;

function unescapeLine(line: string): string {
  const guarded = line.replace(ESCAPED_BLOCK_START_RE, `$1${WJ}`);
  return guarded.replace(ESCAPE_RE, (_m, ch: string, offset: number, all: string) => {
    if (ch === '*') return '\u2217'; // a literal star must not open emphasis
    const next = all.slice(offset + 2);
    if (ch === ']' && (next.startsWith('(') || next.startsWith('\\('))) return `]${WJ}`;
    if (ch === '(' && all[offset - 1] === ']') return `${WJ}(`;
    return ch;
  });
}

export function normaliseNoticeMarkdown(markdown: string): string {
  return markdown.replace(ANGLE_LINK_RE, ']($1)').split('\n').map(unescapeLine).join('\n');
}

export type PublicAction = 'consent' | 'withdraw' | 'request';
export const PUBLIC_ACTIONS: PublicAction[] = ['consent', 'withdraw', 'request'];

/** "#withdraw" -> "withdraw"; anything else -> null. */
export function actionFromHash(hash: string): PublicAction | null {
  const h = hash.replace(/^#/, '');
  return PUBLIC_ACTIONS.find((a) => a === h) ?? null;
}
