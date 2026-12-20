import { common } from '../strings';
import { SampleBadge } from '../ui';

/** Shown on every signed-in screen while the sample organisation is open. */
export function SampleBanner() {
  return (
    <div
      role="note"
      className="glass-strong flex flex-wrap items-center gap-x-3 gap-y-1 rounded-[22px] px-4 py-2 sm:rounded-pill"
    >
      <SampleBadge />
      <p className="text-[13px] font-medium text-ink-1">{common.sampleBanner}</p>
      <p className="text-[13px] text-ink-2">{common.sampleBannerHint}</p>
    </div>
  );
}
