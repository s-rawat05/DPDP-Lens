import type { PublicLang } from '../../strings';
import { ChipGroup, type ChipOption } from '../../ui';

const OPTIONS: ChipOption<PublicLang>[] = [
  { value: 'en', label: 'EN' },
  { value: 'hi', label: 'हिंदी' },
];

/** EN | हिंदी switch; the labels stay in their own language so both are always readable. */
export function LangToggle({
  value,
  onChange,
  label,
  className,
}: {
  value: PublicLang;
  onChange: (lang: PublicLang) => void;
  label: string;
  className?: string;
}) {
  return (
    <ChipGroup
      label={label}
      options={OPTIONS}
      value={value}
      onChange={onChange}
      className={`glass rounded-pill p-1 [&>button]:h-[30px] ${className ?? ''}`}
    />
  );
}
