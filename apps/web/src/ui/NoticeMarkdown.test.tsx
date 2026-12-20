import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { NoticeMarkdown } from './NoticeMarkdown';

describe('NoticeMarkdown', () => {
  it('renders the supported subset as elements', () => {
    render(
      <NoticeMarkdown
        markdown={
          '# Privacy notice\n\nWe collect your **name** and *phone*.\n\n- Name\n- Phone\n\nWrite to [our DPO](mailto:dpo@example.org).'
        }
      />,
    );
    expect(screen.getByRole('heading', { level: 2, name: 'Privacy notice' })).toBeInTheDocument();
    expect(screen.getByText('name').tagName).toBe('STRONG');
    expect(screen.getByText('phone').tagName).toBe('EM');
    expect(screen.getAllByRole('listitem')).toHaveLength(2);
    expect(screen.getByRole('link', { name: 'our DPO' })).toHaveAttribute(
      'href',
      'mailto:dpo@example.org',
    );
  });

  it('opens external links safely in a new tab', () => {
    render(<NoticeMarkdown markdown="[Withdraw](https://lens.example/p/org/n/1)" />);
    const link = screen.getByRole('link', { name: 'Withdraw' });
    expect(link).toHaveAttribute('target', '_blank');
    expect(link.getAttribute('rel')).toContain('noopener');
  });

  it.each([
    '[click me](javascript:alert(1))',
    '[click me](JAVASCRIPT:alert(1))',
    '[click me](java\tscript:alert(1))',
    '[click me](data:text/html;base64,PHNjcmlwdD4=)',
    '[click me](vbscript:x)',
    '[click me](/relative)',
  ])('drops the link but keeps the text for %j', (md) => {
    const { container } = render(<NoticeMarkdown markdown={md} />);
    expect(container.querySelector('a')).toBeNull();
    // Either the link text alone, or the whole thing as literal text (e.g. whitespace in the URL).
    expect(container.textContent).toContain('click me');
  });

  it('shows raw HTML as literal text and never creates elements from it', () => {
    const md =
      '<script>alert(1)</script>\n\n<img src=x onerror="alert(1)">\n\n**<b>bold</b>**\n\n<a href="javascript:alert(1)">x</a>';
    const { container } = render(<NoticeMarkdown markdown={md} />);
    expect(container.querySelector('script')).toBeNull();
    expect(container.querySelector('img')).toBeNull();
    expect(container.querySelector('b')).toBeNull();
    expect(container.querySelector('a')).toBeNull();
    expect(container.textContent).toContain('<script>alert(1)</script>');
    expect(container.textContent).toContain('<img src=x onerror="alert(1)">');
    expect(container.querySelectorAll('[onerror]')).toHaveLength(0);
  });

  it('marks Hindi notices with lang="hi"', () => {
    const { container } = render(<NoticeMarkdown markdown="# सूचना" lang="hi" />);
    expect(container.firstElementChild).toHaveAttribute('lang', 'hi');
  });
});
