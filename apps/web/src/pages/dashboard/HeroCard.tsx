import { useRef, useState, type ChangeEvent, type FormEvent } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Link2, Paperclip } from 'lucide-react';
import { errorMessage } from '../../api/client';
import { useCreateScan, useUploadPaperScan } from '../../api/hooks';
import type { SourceType } from '../../api/types';
import { greetingForHour } from '../../lib/greeting';
import { cn } from '../../lib/cn';
import { detectSourceType, normaliseScanUrl } from '../../lib/scanUrl';
import { dashboard as t } from '../../strings';
import { Button, GlassCard, Orb, PillInput } from '../../ui';

const MAX_UPLOAD = 10 * 1024 * 1024;
const ACCEPT = 'image/jpeg,image/png,application/pdf';

export interface HeroCardProps {
  name: string;
  mode: SourceType;
  onModeChange: (mode: SourceType) => void;
}

/** Orb, greeting by local time, and the one thing to do here: start a scan. */
export function HeroCard({ name, mode, onModeChange }: HeroCardProps) {
  const navigate = useNavigate();
  const createScan = useCreateScan();
  const upload = useUploadPaperScan();
  const fileRef = useRef<HTMLInputElement>(null);
  const [url, setUrl] = useState('');
  const [file, setFile] = useState<File | null>(null);
  const [error, setError] = useState<string | null>(null);
  const busy = createScan.isPending || upload.isPending;
  const greeting = greetingForHour(new Date().getHours());

  const onUrlChange = (e: ChangeEvent<HTMLInputElement>) => {
    setUrl(e.target.value);
    setError(null);
    const normalised = normaliseScanUrl(e.target.value);
    if (normalised) onModeChange(detectSourceType(normalised));
  };

  const onFile = (e: ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0] ?? null;
    setError(null);
    if (f && !ACCEPT.split(',').includes(f.type)) return setError(t.paperWrongType);
    if (f && f.size > MAX_UPLOAD) return setError(t.paperTooBig);
    setFile(f);
  };

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    const go = (r: { scan_id: string }) => navigate(`/scans/${encodeURIComponent(r.scan_id)}`);
    const fail = (err: unknown) => setError(errorMessage(err));
    if (mode === 'paper') {
      if (!file) return setError(t.paperMissing);
      upload.mutate({ file }, { onSuccess: go, onError: fail });
      return;
    }
    if (!url.trim()) return setError(t.emptyUrl);
    const normalised = normaliseScanUrl(url);
    if (!normalised) return setError(t.invalidUrl);
    createScan.mutate(
      { source_type: detectSourceType(normalised), url: normalised },
      { onSuccess: go, onError: fail },
    );
  };

  // Inside the pill from 640px up; a full-width button under the input on phones.
  const scanButton = (
    <Button type="submit" size="md" loading={busy} className="hidden sm:inline-flex">
      {busy ? t.starting : t.scan}
    </Button>
  );

  return (
    <GlassCard
      as="section"
      variant="strong"
      halftone
      aria-labelledby="hero-greeting"
      className="flex flex-col items-center px-6 pb-7 pt-9 text-center sm:px-10 xl:px-7 2xl:px-10"
    >
      <Orb size={72} breathing={busy} className="relative" />
      <h1
        id="hero-greeting"
        className="relative mt-6 max-w-[460px] text-[28px] font-normal leading-[36px] text-ink-1 sm:text-hero"
      >
        {greeting}
        {name && (
          <>
            , <span className="font-semibold">{name}</span>
          </>
        )}
        . {t.heroQuestion}
      </h1>

      <form onSubmit={onSubmit} noValidate className="relative mt-7 w-full max-w-[480px]">
        {mode === 'paper' ? (
          <div
            className={cn(
              'glass-strong flex h-14 items-center gap-2.5 rounded-pill pl-2 pr-1.5',
              error && 'outline outline-2 outline-offset-2 outline-[color:var(--fail-fg)]',
            )}
          >
            <input
              ref={fileRef}
              id="hero-file"
              type="file"
              accept={ACCEPT}
              onChange={onFile}
              className="peer sr-only"
              aria-describedby="hero-paper-hint"
            />
            <label
              htmlFor="hero-file"
              className="flex min-w-0 flex-1 cursor-pointer items-center gap-2.5 rounded-pill py-2 pl-3 text-left text-[15px] text-ink-2 hover:text-ink-1 peer-focus-visible:outline peer-focus-visible:outline-2 peer-focus-visible:outline-accent"
            >
              <Paperclip className="h-4 w-4 shrink-0" strokeWidth={1.5} aria-hidden="true" />
              <span className="truncate">{file ? file.name : t.paperChoose}</span>
            </label>
            {scanButton}
          </div>
        ) : (
          <PillInput
            size="lg"
            label={t.urlLabel}
            placeholder={t.urlPlaceholder}
            value={url}
            onChange={onUrlChange}
            inputMode="url"
            autoComplete="url"
            spellCheck={false}
            invalid={Boolean(error)}
            aria-describedby={error ? 'hero-error' : undefined}
            icon={<Link2 className="h-[18px] w-[18px]" strokeWidth={1.5} />}
            trailing={scanButton}
          />
        )}
        <Button type="submit" size="lg" loading={busy} className="mt-3 w-full sm:hidden">
          {busy ? t.starting : t.scan}
        </Button>
        {error && (
          <p id="hero-error" role="alert" className="mt-3 text-[13px] leading-5 text-fail-fg">
            {error}
          </p>
        )}
        {mode === 'paper' ? (
          <p id="hero-paper-hint" className="mt-3 text-[13px] leading-5 text-ink-2">
            {t.paperHint}
          </p>
        ) : (
          <Link
            to="/scan/new?type=paper"
            className="mt-3 inline-block rounded-pill px-2 text-[13px] text-ink-2 underline decoration-[color:var(--hairline)] underline-offset-4 hover:text-ink-1 hover:decoration-accent"
          >
            {t.uploadLink}
          </Link>
        )}
      </form>
    </GlassCard>
  );
}
