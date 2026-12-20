import type { Level, Rule } from '../../api/types';

export type LevelFilter = 'all' | Level;
export type ScopeFilter = 'all' | Rule['scope'];

export interface RuleQuery {
  q: string;
  level: LevelFilter;
  scope: ScopeFilter;
}

const LEVELS: LevelFilter[] = ['all', 'must', 'should', 'advisory'];
const SCOPES: ScopeFilter[] = ['all', 'form', 'field'];

export const parseLevel = (v: string | null): LevelFilter => LEVELS.find((l) => l === v) ?? 'all';
export const parseScope = (v: string | null): ScopeFilter => SCOPES.find((s) => s === v) ?? 'all';

/** Lower-cases and expands common short forms ("sec 6" -> "section 6", "r 3" -> "rule 3"). */
export function normaliseTerm(term: string): string {
  return term
    .toLowerCase()
    .replace(/\bsec(?:tion)?\.?\s*(?=\d)/g, 'section ')
    .replace(/\br(?:ule)?\.?\s*(?=\d)/g, 'rule ')
    .trim();
}

function haystack(rule: Rule): string {
  return [
    rule.id,
    rule.title,
    rule.title_hi,
    rule.message_en,
    rule.rationale,
    rule.fix.label_en,
    ...rule.refs.flatMap((r) => [r.instrument, r.provision, r.note]),
  ]
    .join(' \u0000 ')
    .toLowerCase();
}

// "section 9(1)" and "rule 3" stay one term so "sec 9" does not match "Section 8(9)" + "Rule 9".
const TERM_RE = /(?:section|rule)\s+\d+[a-z]?(?:\([^)\s]*\))*|\S+/g;

export function searchTerms(q: string): string[] {
  return normaliseTerm(q).match(TERM_RE) ?? [];
}

/** Every term of the search must appear somewhere in the rule (id, titles, refs, message, rationale). */
export function filterRules(rules: Rule[], query: RuleQuery): Rule[] {
  const terms = searchTerms(query.q);
  return rules.filter((rule) => {
    if (query.level !== 'all' && rule.level !== query.level) return false;
    if (query.scope !== 'all' && rule.scope !== query.scope) return false;
    if (terms.length === 0) return true;
    const text = haystack(rule);
    return terms.every((term) => text.includes(term));
  });
}
