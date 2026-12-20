import { Fragment, useMemo, type ReactNode } from 'react';
import { cn } from '../lib/cn';
import { parseMarkdown, type Block, type Inline } from '../lib/markdown';
import { isExternalHref } from '../lib/safeUrl';

export interface NoticeMarkdownProps {
  /** Untrusted notice markdown. Rendered as React elements only, never as HTML. */
  markdown: string;
  /** Hindi notices: sets lang="hi" so Noto Sans Devanagari is used. */
  lang?: 'en' | 'hi';
  /** "#" becomes h{1 + headingOffset}; default 1 keeps the page's own h1 unique. */
  headingOffset?: 0 | 1 | 2;
  className?: string;
}

function renderInline(nodes: Inline[]): ReactNode[] {
  return nodes.map((node, i) => {
    switch (node.type) {
      case 'text':
        return <Fragment key={i}>{node.text}</Fragment>;
      case 'strong':
        return (
          <strong key={i} className="font-semibold">
            {renderInline(node.children)}
          </strong>
        );
      case 'em':
        return <em key={i}>{renderInline(node.children)}</em>;
      case 'link': {
        const external = isExternalHref(node.href);
        return (
          <a
            key={i}
            href={node.href}
            className="font-medium text-[#A8431B] underline decoration-accent/40 underline-offset-2 hover:decoration-accent"
            target={external ? '_blank' : undefined}
            rel={external ? 'noopener noreferrer nofollow' : undefined}
          >
            {renderInline(node.children)}
          </a>
        );
      }
    }
  });
}

const HEADING_CLASSES = [
  'text-[22px] leading-8 font-semibold',
  'text-[17px] leading-6 font-semibold mt-2',
  'text-[15px] leading-6 font-medium',
];

function renderBlock(block: Block, i: number, offset: number): ReactNode {
  switch (block.type) {
    case 'heading': {
      const level = Math.min(block.level + offset, 6);
      const Tag = `h${level}` as 'h1' | 'h2' | 'h3' | 'h4' | 'h5' | 'h6';
      return (
        <Tag key={i} className={cn('text-ink-1', HEADING_CLASSES[block.level - 1])}>
          {renderInline(block.children)}
        </Tag>
      );
    }
    case 'paragraph':
      return <p key={i}>{renderInline(block.children)}</p>;
    case 'list': {
      const Tag = block.ordered ? 'ol' : 'ul';
      return (
        <Tag
          key={i}
          className={cn(
            'flex flex-col gap-1 pl-5',
            block.ordered ? 'list-decimal' : 'list-disc marker:text-accent',
          )}
        >
          {block.items.map((item, j) => (
            <li key={j}>{renderInline(item)}</li>
          ))}
        </Tag>
      );
    }
    case 'rule':
      return <hr key={i} className="border-[color:var(--hairline)]" />;
  }
}

/** Safe renderer for notice markdown (headings, paragraphs, lists, bold, emphasis, links). */
export function NoticeMarkdown({
  markdown,
  lang,
  headingOffset = 1,
  className,
}: NoticeMarkdownProps) {
  const blocks = useMemo(() => parseMarkdown(markdown), [markdown]);
  return (
    <div
      lang={lang}
      className={cn(
        'flex flex-col gap-3 text-body text-ink-1',
        lang === 'hi' && 'font-deva',
        className,
      )}
    >
      {blocks.map((b, i) => renderBlock(b, i, headingOffset))}
    </div>
  );
}
