import { Mail, Phone, UserRound } from 'lucide-react';
import type { PublicNotice } from '../../api/types';
import { safeHref } from '../../lib/safeUrl';
import type { PublicText } from '../../strings';
import { GlassCard, SectionLabel } from '../../ui';

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

/** Who to contact: contact person, DPO, email and phone, plus the response time. */
export function ContactCard({ notice, t }: { notice: PublicNotice; t: PublicText }) {
  const c = notice.contact;
  const mail = EMAIL_RE.test(c.email) ? safeHref(`mailto:${c.email}`) : null;
  const tel = c.phone.replace(/[^\d+]/g, '');
  const rows = [
    c.name && { icon: UserRound, label: t.contactPerson, value: c.name, href: null },
    c.dpo_name && { icon: UserRound, label: t.dpo, value: c.dpo_name, href: null },
    c.email && { icon: Mail, label: t.email, value: c.email, href: mail },
    c.phone && {
      icon: Phone,
      label: t.phone,
      value: c.phone,
      href: tel.length >= 6 ? `tel:${tel}` : null,
    },
  ].filter(Boolean) as { icon: typeof Mail; label: string; value: string; href: string | null }[];

  return (
    <GlassCard
      as="section"
      variant="strong"
      rise={false}
      aria-labelledby="contact-title"
      className="px-5 py-5 sm:px-6"
    >
      <SectionLabel as="h2" id="contact-title">
        {t.contactTitle}
      </SectionLabel>
      {rows.length === 0 ? (
        <p className="mt-2 text-body text-ink-2">{t.noContact}</p>
      ) : (
        <dl className="mt-3 flex flex-col gap-3">
          {rows.map(({ icon: Icon, label, value, href }) => (
            <div key={label} className="flex items-start gap-3">
              <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-white shadow-pill">
                <Icon className="h-4 w-4 text-ink-2" strokeWidth={1.5} aria-hidden="true" />
              </span>
              <div className="min-w-0">
                <dt className="text-[12px] text-ink-2">{label}</dt>
                <dd className="break-words text-[15px] font-medium text-ink-1">
                  {href ? (
                    <a
                      href={href}
                      className="underline decoration-accent/40 underline-offset-2 hover:decoration-accent"
                    >
                      {value}
                    </a>
                  ) : (
                    value
                  )}
                </dd>
              </div>
            </div>
          ))}
        </dl>
      )}
      <p className="mt-4 text-[13px] text-ink-2">{t.responseDays(notice.response_days)}</p>
    </GlassCard>
  );
}
