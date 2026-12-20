import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import type { Finding } from '../../api/types';
import { FindingItem } from './FindingItem';

const base: Finding = {
  rule_id: 'R-NECESSITY',
  title: 'Each field is necessary for the specified purpose',
  scope: 'field',
  field_id: 'f6',
  result: 'fail',
  level: 'must',
  refs: [{ instrument: 'DPDP Act 2023', provision: 'Section 6(1)', note: '' }],
  message_en: 'Aadhaar number: not needed for this purpose.',
  message_hi: '',
  message_hi_status: 'draft_needs_review',
  fix: null,
  deduction: 15,
  exemption_id: null,
  exemption_note: null,
  verified: false,
  effective_from: '2027-05-13',
  group: 'field',
  details: {},
};

describe('FindingItem', () => {
  it('shows the provision, the unverified badge and opens Why? for the rule', () => {
    const onWhy = vi.fn();
    render(<FindingItem finding={base} onWhy={onWhy} />);
    expect(screen.getByText('Section 6(1)')).toBeInTheDocument();
    expect(screen.getByText('Unverified rule')).toBeInTheDocument();
    expect(screen.getByText('Fail')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: /Why\?/ }));
    expect(onWhy).toHaveBeenCalledWith('R-NECESSITY');
  });

  it('shows the exemption note and hides the unverified badge for verified rules', () => {
    render(
      <FindingItem
        finding={{
          ...base,
          verified: true,
          result: 'check_exemption',
          exemption_note: 'Fourth Schedule may apply.',
        }}
        onWhy={() => undefined}
      />,
    );
    expect(screen.queryByText('Unverified rule')).not.toBeInTheDocument();
    expect(screen.getByText('Fourth Schedule may apply.')).toBeInTheDocument();
  });

  it('has no Why? button for notes', () => {
    render(
      <FindingItem
        finding={{ ...base, rule_id: 'NOTE-SEC7A', result: 'note' }}
        onWhy={() => undefined}
      />,
    );
    expect(screen.queryByRole('button', { name: /Why\?/ })).not.toBeInTheDocument();
  });
});
