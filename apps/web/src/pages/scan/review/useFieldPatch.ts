import { errorMessage } from '../../../api/client';
import { usePatchField, usePatchScan } from '../../../api/hooks';
import type { PatchFieldBody, PatchScanBody } from '../../../api/types';
import { useToast } from '../../../ui';

/** PATCH one field of the review; errors become a toast. One instance per row (own pending state). */
export function useFieldPatch(scanId: string) {
  const patch = usePatchField(scanId);
  const toast = useToast();
  const send = (fieldId: string, body: PatchFieldBody, onSuccess?: () => void) =>
    patch.mutate(
      { fieldId, body },
      { onSuccess, onError: (err) => toast.show(errorMessage(err), 'error') },
    );
  /** The value being saved for a key, so selects show the new choice straight away. */
  const pendingValue = <K extends keyof PatchFieldBody>(fieldId: string, key: K) =>
    patch.isPending && patch.variables?.fieldId === fieldId ? patch.variables.body[key] : undefined;
  return { send, pending: patch.isPending, pendingValue };
}

/** PATCH the scan (purpose, context answers, signal overrides, paper add/remove). */
export function useScanPatch(scanId: string) {
  const patch = usePatchScan(scanId);
  const toast = useToast();
  const send = (body: PatchScanBody, opts?: { onSuccess?: () => void; onError?: () => void }) =>
    patch.mutate(body, {
      onSuccess: opts?.onSuccess,
      onError: (err) => {
        toast.show(errorMessage(err), 'error');
        opts?.onError?.();
      },
    });
  return { send, pending: patch.isPending };
}
