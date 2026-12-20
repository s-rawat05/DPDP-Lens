import { describe, expect, it } from 'vitest';
import { parseInline, parseMarkdown } from './markdown';
import { safeHref } from './safeUrl';

describe('safeHref', () => {
  it.each([
    ['https://example.org/a?b=1', 'https://example.org/a?b=1'],
    ['http://example.org', 'http://example.org/'],
    ['mailto:dpo@example.org', 'mailto:dpo@example.org'],
  ])('allows %s', (raw, expected) => {
    expect(safeHref(raw)).toBe(expected);
  });

  it.each([
    'javascript:alert(1)',
    'JaVaScRiPt:alert(1)',
    'java\tscript:alert(1)',
    ' \u0001javascript:alert(1)',
    'data:text/html,<script>alert(1)</script>',
    'vbscript:msgbox(1)',
    'file:///etc/passwd',
    '/relative/path',
    '&#106;avascript:alert(1)',
    '',
  ])('rejects %j', (raw) => {
    expect(safeHref(raw)).toBeNull();
  });
});

describe('parseMarkdown', () => {
  it('parses headings, paragraphs and lists', () => {
    const blocks = parseMarkdown(
      '# Title\n\nFirst line\nsecond line\n\n## Data we collect\n- Name\n- Phone\n\n1. One\n2. Two\n\n---',
    );
    expect(blocks.map((b) => b.type)).toEqual([
      'heading',
      'paragraph',
      'heading',
      'list',
      'list',
      'rule',
    ]);
    expect(blocks[0]).toEqual({
      type: 'heading',
      level: 1,
      children: [{ type: 'text', text: 'Title' }],
    });
    expect(blocks[1]).toEqual({
      type: 'paragraph',
      children: [{ type: 'text', text: 'First line second line' }],
    });
    expect(blocks[3]).toMatchObject({
      type: 'list',
      ordered: false,
      items: [[{ text: 'Name' }], [{ text: 'Phone' }]],
    });
    expect(blocks[4]).toMatchObject({ type: 'list', ordered: true });
  });

  it('clamps #### to level 3', () => {
    expect(parseMarkdown('#### Deep')[0]).toMatchObject({ type: 'heading', level: 3 });
  });

  it('parses bold, emphasis and safe links', () => {
    expect(parseInline('a **b** *c* [d](https://x.org)')).toEqual([
      { type: 'text', text: 'a ' },
      { type: 'strong', children: [{ type: 'text', text: 'b' }] },
      { type: 'text', text: ' ' },
      { type: 'em', children: [{ type: 'text', text: 'c' }] },
      { type: 'text', text: ' ' },
      { type: 'link', href: 'https://x.org/', children: [{ type: 'text', text: 'd' }] },
    ]);
  });

  it('keeps only the text of unsafe links', () => {
    expect(parseInline('[click](javascript:alert(1))')).toEqual([{ type: 'text', text: 'click' }]);
    expect(parseInline('go [here](data:text/html,x) now')).toEqual([
      { type: 'text', text: 'go here now' },
    ]);
    expect(parseInline('[wiki](https://en.wikipedia.org/wiki/A_(b))')).toEqual([
      {
        type: 'link',
        href: 'https://en.wikipedia.org/wiki/A_(b)',
        children: [{ type: 'text', text: 'wiki' }],
      },
    ]);
  });

  it('never interprets HTML', () => {
    const blocks = parseMarkdown('<script>alert(1)</script>');
    expect(blocks).toEqual([
      { type: 'paragraph', children: [{ type: 'text', text: '<script>alert(1)</script>' }] },
    ]);
  });
});

describe('API notice syntax (CommonMark escapes and <url> link targets)', () => {
  const text = (md: string) =>
    parseInline(md)
      .map((n) => (n.type === 'text' ? n.text : `[${n.type}]`))
      .join('');

  it('turns backslash escapes into literal characters', () => {
    expect(text('Phone \\(optional\\) \\- for reminders')).toBe('Phone (optional) - for reminders');
    expect(text('\\*not emphasis\\*')).toBe('*not emphasis*');
    expect(text('\\<script\\>alert(1)\\</script\\>')).toBe('<script>alert(1)</script>');
  });

  it('never lets an escaped character become syntax', () => {
    expect(parseInline('\\[not a link\\]\\(https://x.org\\)')).toEqual([
      { type: 'text', text: '[not a link](https://x.org)' },
    ]);
    const blocks = parseMarkdown('\\- not a bullet\n\n1\\. not a list\n\n\\# not a heading');
    expect(blocks.map((b) => b.type)).toEqual(['paragraph', 'paragraph', 'paragraph']);
  });

  it('accepts [text](<url>) links and keeps them safe', () => {
    expect(parseInline('[Withdraw consent](<https://lens.example.org/p/club/n/1#withdraw>)')).toEqual([
      {
        type: 'link',
        href: 'https://lens.example.org/p/club/n/1#withdraw',
        children: [{ type: 'text', text: 'Withdraw consent' }],
      },
    ]);
    expect(parseInline('[x](<javascript:alert(1)>)')).toEqual([{ type: 'text', text: 'x' }]);
  });

  it('handles escapes inside link text', () => {
    const [link] = parseInline('[Fest \\[2027\\] notice](https://x.org/n)');
    expect(link).toMatchObject({ type: 'link', children: [{ type: 'text', text: 'Fest [2027] notice' }] });
  });
});
