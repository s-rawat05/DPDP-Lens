import type { ReactNode } from 'react';
import { ArtCanvas, Disclaimer, GlassCard, Orb, Stagger, Rise, type ArtPalette } from '../../ui';
import { auth as t, common } from '../../strings';

const FRAMES: { palette: ArtPalette; text: string }[] = [
  { palette: 'scan', text: t.points[0] },
  { palette: 'rules', text: t.points[1] },
  { palette: 'consent', text: t.points[2] },
];

/** Split layout for sign-in and sign-up: brand story on the left, the form card on the right. */
export function AuthShell({ children }: { children: ReactNode }) {
  return (
    <div className="mx-auto flex min-h-screen max-w-[1240px] flex-col px-5 py-6 lg:px-10">
      <Stagger className="grid flex-1 items-center gap-10 lg:grid-cols-[minmax(0,1.15fr)_minmax(0,440px)] lg:gap-16">
        <Rise className="flex flex-col">
          <div className="flex items-center gap-3">
            <Orb size={44} />
            <span className="text-[24px] font-medium tracking-[-0.01em] text-ink-1">
              {common.appName}
            </span>
          </div>
          <p className="mt-8 max-w-[560px] text-[28px] font-normal leading-[38px] text-ink-1 lg:text-hero">
            {t.tagline}
          </p>
          <ul className="mt-9 hidden grid-cols-3 gap-4 lg:grid">
            {FRAMES.map((f) => (
              <li
                key={f.palette}
                className="rounded-tile border border-white/90 bg-white/80 p-[5px] shadow-glass"
              >
                <div className="relative h-[210px] overflow-hidden rounded-[19px]">
                  <ArtCanvas palette={f.palette} />
                  <span
                    className="absolute inset-x-0 bottom-0 h-[60%]"
                    style={{
                      background:
                        'linear-gradient(to top, rgba(255,255,255,0.86) 0%, rgba(255,255,255,0.5) 50%, rgba(255,255,255,0) 100%)',
                    }}
                    aria-hidden="true"
                  />
                  <p className="absolute bottom-3.5 left-4 right-4 text-[14px] font-medium leading-5 text-ink-1">
                    {f.text}
                  </p>
                </div>
              </li>
            ))}
          </ul>
          <ul className="mt-6 flex flex-col gap-2 lg:hidden">
            {t.points.map((p) => (
              <li key={p} className="flex items-start gap-2 text-body text-ink-2">
                <Orb size={10} className="mt-1.5" />
                {p}
              </li>
            ))}
          </ul>
        </Rise>
        <GlassCard as="section" variant="strong" className="px-7 py-8 sm:px-9">
          {children}
        </GlassCard>
      </Stagger>
      <Disclaimer className="mt-8 justify-center" />
    </div>
  );
}
