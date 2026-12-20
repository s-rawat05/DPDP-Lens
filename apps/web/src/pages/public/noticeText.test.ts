import { describe, expect, it } from 'vitest';
import { parseMarkdown } from '../../lib/markdown';
import { actionFromHash, normaliseNoticeMarkdown } from './noticeText';

describe('normaliseNoticeMarkdown', () => {
  it('turns CommonMark escapes back into plain characters', () => {
    expect(normaliseNoticeMarkdown('TechnoFest 2026 \\- Registration \\(sample\\)')).toBe(
      'TechnoFest 2026 - Registration (sample)',
    );
  });

  it('unwraps <url> link targets so the link survives', () => {
    const md = normaliseNoticeMarkdown('See [http://x.org/p/a\\-b](<http://x.org/p/a-b#withdraw>)');
    const [block] = parseMarkdown(md);
    expect(block).toEqual({
      type: 'paragraph',
      children: [
        { type: 'text', text: 'See ' },
        {
          type: 'link',
          href: 'http://x.org/p/a-b#withdraw',
          children: [{ type: 'text', text: 'http://x.org/p/a-b' }],
        },
      ],
    });
  });

  it('keeps escaped brackets and stars literal instead of making links or emphasis', () => {
    const md = normaliseNoticeMarkdown('Phone: \\[State why\\]\\(javascript:x\\) and \\*a\\* b');
    const [block] = parseMarkdown(md);
    expect(block.type).toBe('paragraph');
    if (block.type !== 'paragraph') return;
    expect(block.children).toHaveLength(1);
    const text = block.children[0].type === 'text' ? block.children[0].text : '';
    expect(text.replace(/\u2060/g, '')).toBe(
      'Phone: [State why](javascript:x) and \u2217a\u2217 b',
    );
  });

  it('does not let an escaped marker at the start of a line become a heading or list', () => {
    const blocks = parseMarkdown(normaliseNoticeMarkdown('\\# not a heading\n1\\. not a list'));
    expect(blocks.map((b) => b.type)).toEqual(['paragraph']);
  });
});

describe('actionFromHash', () => {
  it('maps the notice anchors to actions', () => {
    expect(actionFromHash('#withdraw')).toBe('withdraw');
    expect(actionFromHash('#request')).toBe('request');
    expect(actionFromHash('#other')).toBeNull();
  });
});
