import { useId, useRef, useState, type ChangeEvent, type DragEvent } from 'react';
import { FileImage, FileText, UploadCloud, X } from 'lucide-react';
import { cn } from '../../lib/cn';
import { newScanText as t } from '../../strings';
import { IconButton } from '../../ui';
import { ACCEPT_ATTR, validatePaperFile } from './newScanLogic';

export interface PaperDropzoneProps {
  file: File | null;
  onFile: (file: File | null) => void;
  error: string | null;
  onError: (message: string | null) => void;
  disabled?: boolean;
}

/** Drop or choose one JPG, PNG or PDF of a blank paper form (checked here, sniffed again server-side). */
export function PaperDropzone({ file, onFile, error, onError, disabled }: PaperDropzoneProps) {
  const inputId = useId();
  const inputRef = useRef<HTMLInputElement>(null);
  const [over, setOver] = useState(false);

  const take = (f: File | undefined | null) => {
    if (!f) return;
    const problem = validatePaperFile(f);
    onError(problem);
    onFile(problem ? null : f);
  };

  const onChange = (e: ChangeEvent<HTMLInputElement>) => {
    take(e.target.files?.[0]);
    e.target.value = '';
  };

  const onDrop = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setOver(false);
    if (!disabled) take(e.dataTransfer.files?.[0]);
  };

  if (file) {
    const Icon = file.type === 'application/pdf' ? FileText : FileImage;
    return (
      <div className="flex items-center gap-3 rounded-[22px] border border-white bg-white/80 px-4 py-3 shadow-pill">
        <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-accent-soft text-[#A8431B]">
          <Icon className="h-5 w-5" strokeWidth={1.5} aria-hidden="true" />
        </span>
        <span className="flex min-w-0 flex-1 flex-col">
          <span className="truncate text-[14px] font-medium text-ink-1">{file.name}</span>
          <span className="text-[12px] text-ink-2">{t.fileSize(file.size)}</span>
        </span>
        <IconButton
          label={t.dropRemove}
          tone="white"
          disabled={disabled}
          icon={<X className="h-4 w-4" strokeWidth={1.75} />}
          onClick={() => {
            onFile(null);
            onError(null);
          }}
        />
      </div>
    );
  }

  return (
    <div
      onDragOver={(e) => {
        e.preventDefault();
        if (!disabled) setOver(true);
      }}
      onDragLeave={() => setOver(false)}
      onDrop={onDrop}
      className={cn(
        'flex flex-col items-center gap-2 rounded-[22px] border-2 border-dashed px-6 py-8 text-center transition-colors',
        over ? 'border-accent bg-accent-soft/60' : 'border-[rgba(43,42,51,0.16)] bg-white/45',
        error && 'border-[color:var(--fail-fg)]',
      )}
    >
      <span className="flex h-12 w-12 items-center justify-center rounded-full bg-white shadow-pill">
        <UploadCloud className="h-5 w-5 text-accent" strokeWidth={1.5} aria-hidden="true" />
      </span>
      <p className="text-[15px] font-medium text-ink-1">{t.dropTitle}</p>
      <p className="flex items-center gap-2 text-body text-ink-2">
        <span>{t.dropOr}</span>
        <input
          ref={inputRef}
          id={inputId}
          type="file"
          accept={ACCEPT_ATTR}
          onChange={onChange}
          disabled={disabled}
          className="peer sr-only"
          aria-describedby={`${inputId}-hint`}
          aria-invalid={error ? true : undefined}
        />
        <label
          htmlFor={inputId}
          className="cursor-pointer rounded-pill bg-white px-4 py-1.5 text-[13px] font-medium text-ink-1 shadow-pill hover:bg-white/90 peer-focus-visible:outline peer-focus-visible:outline-2 peer-focus-visible:outline-offset-2 peer-focus-visible:outline-accent"
        >
          {t.dropChoose}
        </label>
      </p>
      <p id={`${inputId}-hint`} className="text-[12px] text-ink-2">
        {t.dropHint}
      </p>
    </div>
  );
}
