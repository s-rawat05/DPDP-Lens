import { useState, type FormEvent } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { Link2, ShieldCheck } from 'lucide-react';
import { errorMessage } from '../../api/client';
import { useCreateScan, useUploadPaperScan } from '../../api/hooks';
import type { Purpose, SourceType } from '../../api/types';
import { TopbarSlot } from '../../layout/TopbarSlot';
import { isGoogleFormUrl, normaliseScanUrl } from '../../lib/scanUrl';
import { newScanText as t } from '../../strings';
import {
  Button,
  ChipGroup,
  GlassCard,
  Orb,
  PillInput,
  Select,
  Stagger,
  type ChipOption,
} from '../../ui';
import { checkScanUrl } from './newScanLogic';
import { NewScanAside } from './NewScanAside';
import { parseSourceType, purposeOptions, SOURCE_TYPES } from './options';
import { PaperDropzone } from './PaperDropzone';

const TYPE_OPTIONS: ChipOption<SourceType>[] = SOURCE_TYPES.map((value) => ({
  value,
  label: t.types[value],
}));

/** /scan/new: pick Google Form, website or paper; start the scan; then go to /scans/:id. */
export default function NewScanPage() {
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();
  const type = parseSourceType(params.get('type'));
  const createScan = useCreateScan();
  const upload = useUploadPaperScan();
  const [url, setUrl] = useState('');
  const [file, setFile] = useState<File | null>(null);
  const [purpose, setPurpose] = useState<Purpose | ''>('');
  const [error, setError] = useState<string | null>(null);
  const [note, setNote] = useState<string | null>(null);
  const busy = createScan.isPending || upload.isPending;

  const setType = (next: SourceType) => {
    setParams({ type: next }, { replace: true });
    setError(null);
    setNote(null);
  };

  const onUrlChange = (value: string) => {
    setUrl(value);
    setError(null);
    const normalised = normaliseScanUrl(value);
    if (type === 'website' && normalised && isGoogleFormUrl(normalised)) {
      setParams({ type: 'google_form' }, { replace: true });
      setNote(t.switchedToForm);
    }
  };

  const go = (r: { scan_id: string }) => navigate(`/scans/${encodeURIComponent(r.scan_id)}`);
  const fail = (err: unknown) => setError(errorMessage(err));

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    const chosen = purpose || undefined;
    if (type === 'paper') {
      if (!file) return setError(t.paperMissing);
      upload.mutate({ file, purpose: chosen }, { onSuccess: go, onError: fail });
      return;
    }
    const checked = checkScanUrl(type, url);
    if (!checked.ok) return setError(checked.error);
    createScan.mutate(
      { source_type: checked.sourceType, url: checked.url, purpose: chosen },
      { onSuccess: go, onError: fail },
    );
  };

  const errorId = 'new-scan-error';

  return (
    <>
      <TopbarSlot>
        <ChipGroup label={t.typeLabel} options={TYPE_OPTIONS} value={type} onChange={setType} />
      </TopbarSlot>

      <Stagger className="grid grid-cols-1 gap-5 xl:grid-cols-[minmax(0,1.55fr)_minmax(0,1fr)]">
        <GlassCard
          as="section"
          variant="strong"
          halftone
          aria-labelledby="new-scan-title"
          className="px-6 py-8 sm:px-10"
        >
          <div className="relative flex items-center gap-4">
            <Orb size={52} breathing={busy} />
            <div className="min-w-0">
              <h1 id="new-scan-title" className="text-[26px] font-medium leading-9 text-ink-1">
                {t.title}
              </h1>
              <p className="text-body text-ink-2">{t.subtitle}</p>
            </div>
          </div>

          <form onSubmit={onSubmit} noValidate className="relative mt-8 flex flex-col gap-5">
            {type === 'paper' ? (
              <div className="flex flex-col gap-2">
                <PaperDropzone
                  file={file}
                  onFile={setFile}
                  error={error}
                  onError={setError}
                  disabled={busy}
                />
                <p className="text-[13px] text-ink-2">{t.paperEditNote}</p>
              </div>
            ) : (
              <div className="flex flex-col gap-2">
                <PillInput
                  size="lg"
                  tone="white"
                  label={t.urlLabel[type]}
                  placeholder={t.urlPlaceholder[type]}
                  value={url}
                  onChange={(e) => onUrlChange(e.target.value)}
                  inputMode="url"
                  autoComplete="url"
                  spellCheck={false}
                  invalid={Boolean(error)}
                  aria-describedby={error ? errorId : 'new-scan-url-hint'}
                  icon={<Link2 className="h-[18px] w-[18px]" strokeWidth={1.5} />}
                />
                <p id="new-scan-url-hint" className="px-4 text-[13px] text-ink-2">
                  {note ?? t.urlHint[type]}
                </p>
              </div>
            )}

            <Select
              label={t.purposeLabel}
              hint={t.purposeHint}
              options={[{ value: '', label: t.purposePlaceholder }, ...purposeOptions]}
              value={purpose}
              onChange={(e) => setPurpose(e.target.value as Purpose | '')}
              disabled={busy}
              fieldClassName="max-w-[420px]"
            />

            {error && (
              <p id={errorId} role="alert" className="text-[13px] leading-5 text-fail-fg">
                {error}
              </p>
            )}

            <div className="flex flex-col-reverse items-start gap-4 border-t border-white/70 pt-5 sm:flex-row sm:items-center sm:justify-between">
              <p className="flex items-start gap-2 text-[13px] leading-5 text-ink-2">
                <ShieldCheck
                  className="mt-0.5 h-4 w-4 shrink-0 text-ok-fg"
                  strokeWidth={1.75}
                  aria-hidden="true"
                />
                {t.privacy}
              </p>
              <Button type="submit" size="lg" loading={busy} className="min-w-[132px]">
                {busy ? t.starting : t.scan}
              </Button>
            </div>
          </form>
        </GlassCard>

        <NewScanAside />
      </Stagger>
    </>
  );
}
